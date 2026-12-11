"""Process metrics with fixed histogram bounds and opt-in task spans."""
from collections import Counter
from datetime import datetime
import math
import re
from threading import RLock
from urllib.parse import urlsplit


active = None
_BUCKETS = (.1, .5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 5000)
_COUNTERS = ('yys_ticks_total', 'yys_task_outcomes_total', 'yys_guard_triggers_total', 'yys_adb_repairs_total')
_HISTOGRAMS = ('yys_recognition_latency_ms', 'yys_capture_latency_ms', 'yys_ocr_queue_wait_ms')
_GAUGES = ('yys_resource_balance', *(f'yys_health_{name}' for name in (
    'rss_bytes', 'handles', 'threads', 'wal_bytes', 'queue_items', 'log_entries',
)))
_LABEL_NAME = re.compile(r'[a-zA-Z_][a-zA-Z0-9_]*\Z')


def _label_key(values):
    if any(not _LABEL_NAME.fullmatch(key) or key.startswith('__') for key in values):
        raise ValueError('Prometheus 标签名无效')
    return tuple(sorted(values.items()))


def _labels(values):
    result = []
    for key, value in sorted(values.items()):
        safe = str(value)[:64].replace('\\', '\\\\').replace('\n', '\\n').replace('"', '\\"')
        result.append(f'{key}="{safe}"')
    return '{' + ','.join(result) + '}' if result else ''


class Metrics:
    def __init__(self, *, traces=None):
        self.lock = RLock()
        self.counters = Counter()
        self.histograms = {}
        self.gauges = {}
        self.traces = traces

    def count(self, name, **labels):
        key = name, _label_key(labels)
        with self.lock:
            if key in self.counters or len(self.counters) < 512:
                self.counters[key] += 1

    def observe(self, name, duration, **labels):
        if type(duration) not in (int, float) or not math.isfinite(duration) or duration < 0:
            return
        if 'le' in labels:
            raise ValueError('直方图保留 le 标签')
        key = name, _label_key(labels)
        with self.lock:
            if key not in self.histograms and len(self.histograms) >= 512:
                return
            bucket_counts, count, total = self.histograms.get(key, ([0] * len(_BUCKETS), 0, 0.0))
            for index, upper in enumerate(_BUCKETS):
                if duration <= upper:
                    bucket_counts[index] += 1
            self.histograms[key] = bucket_counts, count + 1, total + duration

    def gauge(self, name, value, **labels):
        if type(value) not in (int, float) or not math.isfinite(value):
            return
        key = name, _label_key(labels)
        with self.lock:
            if key in self.gauges or len(self.gauges) < 512:
                self.gauges[key] = value

    def exposition(self):
        lines = []
        with self.lock:
            for name in _COUNTERS:
                lines.append(f'# TYPE {name} counter')
                samples = [(labels, value) for (key, labels), value in self.counters.items() if key == name]
                for labels, value in samples or [((), 0)]:
                    lines.append(f'{name}{_labels(dict(labels))} {value}')
            for name in _HISTOGRAMS:
                lines.append(f'# TYPE {name} histogram')
                rows = [(labels, stats) for (key, labels), stats in self.histograms.items() if key == name]
                for labels, (counts, total, value) in rows or [((), ([0] * len(_BUCKETS), 0, 0.0))]:
                    names = dict(labels)
                    for boundary, sample in zip((*_BUCKETS, '+Inf'), (*counts, total)):
                        lines.append(f'{name}_bucket{_labels({**names, "le": boundary})} {sample}')
                    suffix = _labels(names)
                    lines.extend((f'{name}_count{suffix} {total}', f'{name}_sum{suffix} {value}'))
            for name in _GAUGES:
                lines.append(f'# TYPE {name} gauge')
                for (key, labels), value in self.gauges.items():
                    if key == name:
                        lines.append(f'{name}{_labels(dict(labels))} {value}')
        return '\n'.join(lines) + '\n'

    def task_finished(self, item, *, device_id=''):
        labels = {'device_id': device_id} if device_id else {}
        self.count('yys_task_outcomes_total', task=item.task, outcome=item.status, **labels)
        provider = self.traces
        if provider is None:
            return
        try:
            start = datetime.fromisoformat(item.started_at).timestamp()
            end = datetime.fromisoformat(item.finished_at).timestamp()
        except (ValueError, TypeError, OSError, OverflowError):
            return
        if start > end:
            return
        tracer = provider.get_tracer('yys-maaplus')
        span = tracer.start_span('yys.task', start_time=int(start * 1e9),
                                 attributes={'yys.task': item.task, 'yys.outcome': item.status})
        span.end(end_time=int(end * 1e9))

    def close(self):
        with self.lock:
            provider, self.traces = self.traces, None
        if provider is not None:
            provider.shutdown()


def otlp_tracing(endpoint, *, allow_private=False):
    import ssl
    from http.client import HTTPException
    from pathlib import Path
    from urllib.request import Request

    from . import webhook_transport

    if not re.fullmatch(r'https?://[^\s@?#]+', endpoint):
        raise ValueError('OTLP 地址须为明确的 HTTP(S) collector 地址')
    parts = urlsplit(endpoint)
    webhook_transport.validate_host(parts.hostname, allow_private)
    try:
        import requests
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError:
        raise ValueError('OTLP 导出需要安装 observability 可选依赖') from None

    class PinnedSession(requests.Session):
        def request(self, method, url, *, headers=None, data=None, timeout=None, **_kwargs):
            if url != endpoint or method.upper() != 'POST':
                raise ValueError('OTLP 请求超出指定采集端点')
            context = None
            if parts.scheme == 'https':
                ca = Path(self.verify) if isinstance(self.verify, str) else None
                context = ssl.create_default_context(
                    capath=str(ca) if ca and ca.is_dir() else None,
                    cafile=str(ca) if ca and not ca.is_dir() else None,
                )
                if self.cert:
                    cert, key = self.cert if isinstance(self.cert, tuple) else (self.cert, None)
                    context.load_cert_chain(cert, key)
            try:
                status, response_headers, content = webhook_transport.exchange(
                    Request(url, data=data, headers=headers or {}, method=method),
                    timeout=timeout if timeout is not None else 5, allow_private=allow_private,
                    max_bytes=64 * 1024, context=context,
                )
            except (OSError, HTTPException) as error:
                raise requests.ConnectionError('无法连接 OTLP 采集端点') from error
            response = requests.Response()
            response.url = url
            response.status_code = status
            response.headers.update(response_headers)
            response._content = content
            return response

    provider = TracerProvider(resource=Resource.create({'service.name': 'yys-maaplus'}), shutdown_on_exit=False)
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, timeout=5, session=PinnedSession()),
                                                   max_queue_size=256, max_export_batch_size=64))
    return provider
