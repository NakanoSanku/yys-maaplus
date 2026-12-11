"""Bounded run-local latency distributions and read-only stall observations."""
from collections import Counter, deque
from dataclasses import dataclass, field
import json
import math
from threading import RLock
from time import monotonic

import numpy as np

from .atomic_io import atomic_write_bytes
from . import metrics


@dataclass
class Samples:
    calls: int = 0
    total: float = 0
    values: deque = field(default_factory=lambda: deque(maxlen=128))

    def add(self, value):
        self.calls += 1
        self.total += value
        self.values.append(value)

    def summary(self):
        values = sorted(self.values)
        return [self.calls, round(values[(len(values)-1)//2], 3),
                round(values[max(0, math.ceil(len(values)*.95)-1)], 3)]


class RunProfiler:
    def __init__(self, *, device_id='', clock=monotonic):
        self.lock = RLock()
        self.metric_labels = {'device_id': device_id} if device_id else {}
        self.groups = {}
        self.matches = self.cache_hits = self.prefilter_rejects = 0
        self.last_pixels = self.last_hash = None
        self.still = self.inputs = 0
        self._clock = clock
        self._frames = 0
        self._still_since = self._frame_at = 0.0
        self._frozen_reads = 0
        self._last_frozen_frame = 0
        self._last_frozen_at = 0.0
        self.point = self.scene = self.network = None
        self.phases = deque(maxlen=8)
        self.anomalies = Counter()

    def _sample(self, category, name, value):
        if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
            return
        key = category, str(name or 'unknown')[:96]
        if key not in self.groups:
            if len(self.groups) >= 768:
                key = category, 'other'
            self.groups.setdefault(key, Samples())
        self.groups[key].add(value)

    def frame(self, image):
        if (collector := metrics.active) is not None:
            collector.count('yys_ticks_total', **self.metric_labels)
        if not isinstance(image, np.ndarray) or image.ndim != 3 or min(image.shape[:2]) < 16:
            return
        h, w = image.shape[:2]
        grid = image[h//18::max(1,h//9), w//32::max(1,w//16), :3][:9, :16].astype(np.int16)
        gray = grid.mean(axis=2)
        fingerprint = gray > gray.mean()
        with self.lock:
            self._frames += 1
            self._frame_at = self._clock()
            if self.last_pixels is not None and grid.shape == self.last_pixels.shape:
                changed = np.max(np.abs(grid-self.last_pixels), axis=2) > 12
                if changed.mean() < .035 and np.mean(self.last_hash != fingerprint) < .05:
                    self.still += 1
                else:
                    self.still = self.inputs = 0
                    self.network = None
            else:
                self.still = self.inputs = 0
                self.network = None
            if not self.still:
                self._still_since = self._frame_at
                self._frozen_reads = 0
            self.last_pixels, self.last_hash = grid, fingerprint

    def event(self, event, fields):
        collector = metrics.active
        if collector is not None:
            if event == 'recognition':
                collector.observe('yys_recognition_latency_ms', fields.get('elapsed_ms'), **self.metric_labels)
            elif event == 'screenshot':
                collector.observe('yys_capture_latency_ms', fields.get('elapsed_ms'), **self.metric_labels)
            elif event in ('task.guard', 'guard.handled'):
                collector.count('yys_guard_triggers_total', guard=str(fields.get('guard') or 'unknown')[:64])
        with self.lock:
            if event == 'recognition':
                name = fields.get('name')
                self.matches += 1
                self.cache_hits += bool(fields.get('cached'))
                self.prefilter_rejects += bool(fields.get('prefiltered'))
                self._sample('recognizer', name, fields.get('elapsed_ms'))
                self._sample('algorithm', fields.get('algorithm'), fields.get('elapsed_ms'))
                if fields.get('hit') and any(word in str(name) for word in ('正在连接', '断线', '过场插画')):
                    self.network = str(name)
            elif event == 'profile.scene':
                self.scene = fields.get('scene')
                self._sample('scene', self.scene, fields.get('elapsed_ms'))
            elif event == 'profile.anomaly':
                kind, scene = str(fields['kind'])[:64], str(fields['scene'])[:64]
                self.anomalies[(kind, scene, None)] += 1
            elif event == 'screenshot':
                self._sample('capture', 'screenshot', fields.get('elapsed_ms'))
            elif event == 'controller.action':
                self.inputs += 1
                self._frozen_reads = 0
                self.point = fields.get('point') or next(iter(fields.get('points') or []), None)
                self._sample('input', fields.get('action'), fields.get('elapsed_ms', fields.get('duration_ms')))
            elif event == 'task.phase' and fields.get('phase') and (
                    not self.phases or self.phases[-1] != fields['phase']):
                self.phases.append(fields['phase'])
            elif event == 'task.progress':
                self.phases.clear()
                self._frozen_reads = 0

    def stall(self):
        with self.lock:
            phases = list(self.phases)
            if len(phases) >= 6 and phases[-6:-4] == phases[-4:-2] == phases[-2:]:
                reason = 'PHASE_LOOP_OSCILLATION'
            elif self.network:
                reason = 'LOADING_OR_NETWORK'
            elif self.still >= 2 and self.inputs:
                reason = 'INPUT_INEFFECTIVE'
            elif self.still >= 2:
                reason = 'SCREEN_FROZEN_NO_INPUT'
                if (self._frames > self._last_frozen_frame
                        and (not self._frozen_reads or self._frame_at - self._last_frozen_at >= 5)):
                    self._frozen_reads = min(2, self._frozen_reads + 1)
                    self._last_frozen_frame = self._frames
                    self._last_frozen_at = self._frame_at
            else:
                reason = 'UNRECOGNIZED_SCENE_OR_POPUP'
            if reason != 'SCREEN_FROZEN_NO_INPUT':
                self._frozen_reads = 0
            point = self.point if reason == 'INPUT_INEFFECTIVE' else None
            tile = (int(point[0])//80, int(point[1])//80) if isinstance(point, (list, tuple)) and len(point)==2 else None
            self.anomalies[(reason, str(self.scene or 'unknown')[:64], tile)] += 1
            return reason

    def confirmed_frozen(self):
        with self.lock:
            return (self._frozen_reads >= 2 and not self.inputs and not self.network
                    and self._frame_at - self._still_since >= 20
                    and self._clock() - self._frame_at <= 5)

    def save(self, path):
        with self.lock:
            output = {'schema': 1, 'columns': ['calls', 'p50_ms', 'p95_ms'], 'sample_window': 128,
                      **self.metric_labels,
                      'recognitions': self.matches, 'cache_hits': self.cache_hits,
                      'prefilter_rejects': self.prefilter_rejects,
                      'cache_hit_rate': round(self.cache_hits/max(self.matches, 1), 4),
                      'prefilter_reject_rate': round(self.prefilter_rejects/max(self.matches,1), 4),
                      'anomalies': [{'type': key, 'scene': scene, 'tile': tile, 'count': count}
                                    for (key, scene, tile), count in self.anomalies.most_common(32)],
                      'latency': {}, 'omitted_groups': 0}
            groups = sorted(self.groups.items(), key=lambda item: (item[0][0] != 'recognizer', item[1].total),
                            reverse=True)
            used = len(json.dumps(output, ensure_ascii=False).encode())
            for (kind, name), samples in groups:
                row = samples.summary()
                cost = len(json.dumps([kind, name, row], ensure_ascii=False).encode()) + 5
                if used + cost > 14_500:
                    output['omitted_groups'] += 1
                    continue
                output['latency'].setdefault(kind, {})[name] = row
                used += cost
        atomic_write_bytes(path, json.dumps(output, ensure_ascii=False, separators=(',', ':')).encode())
