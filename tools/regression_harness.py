"""Run native scene predicates against the complete reviewed fixture collection."""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
from functools import cache
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp
from time import perf_counter

import numpy as np
from PIL import Image, ImageEnhance
from maa.pipeline import JCustomRecognition, JTemplateMatch
from maaplus import MatchResult, Tick

from yys.diagnostics import image_runtime
from yys.navigation import create_navigator, LANTERNS, Scene
from yys.settings import Settings
from yys.task_runtime import _absolute_recognition_detail
from yys.ui import SCREENS, any_hit


ROOT = Path(__file__).resolve().parents[1]
FRAMES = ROOT / 'tests/fixtures/live'


class OutsideCrop(Exception):
    """The pixels required to decide this predicate were not captured."""


@cache
def template_size(name):
    with Image.open(ROOT / 'resource/image' / name) as image:
        return image.size


def crop_marker(marker, roi, *, size_reader=template_size):
    """Keep native and nested color-template alternatives that physically fit this observation."""
    params = None
    if isinstance(marker, JTemplateMatch):
        names, thresholds = marker.template, marker.threshold
    elif isinstance(marker, JCustomRecognition) and marker.custom_recognition == 'LegacyColorTemplate':
        params = marker.custom_recognition_param
        names, thresholds = params['templates'], params['thresholds']
    else:
        return replace(marker, roi=roi)

    _, _, width, height = roi
    indices = []
    for index, name in enumerate(names):
        tw, th = size_reader(name)
        if tw <= width and th <= height:
            indices.append(index)
    if not indices:
        raise OutsideCrop
    if len(indices) == len(names):
        return replace(marker, roi=roi)
    names = [names[i] for i in indices]
    # A single threshold applies to all alternatives; per-template entries follow their original index.
    if len(thresholds) > 1:
        thresholds = [thresholds[min(i, len(thresholds) - 1)] for i in indices]
    if params is None:
        return replace(marker, roi=roi, template=names, threshold=thresholds)
    return replace(marker, roi=roi, custom_recognition_param={**params, 'templates': names, 'thresholds': thresholds})


class RegionalTick(Tick):
    """Retain original box coordinates and never match against synthetic black padding."""
    def __init__(self, runtime, image, crop, *, size_reader=template_size):
        super().__init__(runtime, image)
        self.crop = crop
        self.size_reader = size_reader

    def match(self, marker, **kwargs):
        if id(marker) in self._matches:
            return self._matches[id(marker)][1]
        x, y, w, h = self.crop
        if not hasattr(marker, 'roi'):
            raise OutsideCrop
        roi = marker.roi or (0, 0, 1280, 720)
        if not isinstance(roi, (list, tuple)):
            raise OutsideCrop
        l, t, rw, rh = roi if any(roi) else (0, 0, 1280, 720)
        left, top = max(x, l), max(y, t)
        right, bottom = min(x+w, l+rw), min(y+h, t+rh)
        if left >= right or top >= bottom:
            raise OutsideCrop
        partial = (left, top, right, bottom) != (l, t, l+rw, t+rh)
        local = crop_marker(marker, (left-x, top-y, right-left, bottom-top), size_reader=self.size_reader)
        hit = self.runtime.match(local, self.image)
        if not hit and partial:
            raise OutsideCrop
        result = MatchResult(_absolute_recognition_detail(hit.detail, x, y), self.runtime.click_area)
        self._matches[id(marker)] = marker, result
        return result


def variants(source):
    yield 'original', source
    buf = BytesIO()
    source.save(buf, format='JPEG', quality=85)
    buf.seek(0)
    with Image.open(buf) as jpeg:
        yield 'JPEG85', jpeg.convert('RGB')
    for level in (.95, 1.05):
        yield f'brightness{level}', ImageEnhance.Brightness(source).enhance(level)
    for dx, dy in ((1, -1), (-2, 2)):
        yield f'shift({dx},{dy})', source.transform(source.size, Image.Transform.AFFINE, (1, 0, -dx, 0, 1, -dy))


def benchmark(runtime):
    from yys.guards import register_guards
    class Collect:
        def __init__(self):
            self.guards = []
        def guard(self, name, handler, **options):
            self.guards.append(handler)
    app = Collect()
    settings = Settings()
    register_guards(app, settings)
    photo = next((FRAMES/'courtyard').glob('*.png'))
    with Image.open(photo) as src:
        courtyard = np.asarray(src.convert('RGB'))[:, :, ::-1].copy()
    unknown = np.zeros_like(courtyard)
    rows = []
    for name, frame, limit in [('courtyard', courtyard, 12), ('unknown', unknown, 20),
                               ('LANTERNS miss', unknown, 1.5), ('guards', courtyard, 1.5)]:
        navigator = create_navigator(settings)
        timings = []
        for index in range(12):
            image = frame.copy()
            # Exercise a fresh frame with a changed pixel outside the public markers.
            image[719, 1279] = index
            runtime.observe_frame(image, 'benchmark')
            tick = Tick(runtime, image)
            started = perf_counter()
            if name == 'guards':
                for guard in app.guards:
                    guard(tick)
            elif name == 'LANTERNS miss':
                assert not any_hit(tick, '庭院灯笼', LANTERNS)
            else:
                actual = navigator.detect(tick)
                assert actual is (Scene.COURTYARD if name == 'courtyard' else None), (name, actual)
            if index >= 2:
                timings.append(1000 * (perf_counter()-started))
        p50, p95 = np.percentile(timings, [50, 95])
        rows.append((name, round(p50, 2), round(p95, 2), limit))
    return rows


def scan_frames(records, perturb, progress=False, progress_label=''):
    matrix = defaultdict(Counter)
    errors, incomplete = [], Counter()
    unlabelled = []
    navigator = create_navigator(Settings())
    started = perf_counter()
    with image_runtime(compact=True) as runtime:
        for index, (path, record) in enumerate(records, 1):
            expected = record.get('scene')
            # A null scene on a crop only annotates locators; only full frames attest an unknown scene.
            declared = expected is not None or ('scene' in record and not record.get('crop'))
            with Image.open(path) as source:
                form = source.convert('RGB')
            for change, image in (variants(form) if perturb else [('original', form)]):
                if not runtime.tasker.clear_cache():
                    raise RuntimeError('Unable to clear recognition results for the previous frame')
                pixels = np.asarray(image)[:, :, ::-1].copy()
                runtime.observe_frame(pixels, 'regression')
                crop = record.get('crop')
                # Clip every probe on cropped evidence. The original matcher is used on whole screens.
                tick = RegionalTick(runtime._recognizer, pixels, crop) if crop else Tick(runtime, pixels)
                hits = []
                unknown = set()
                for scene in navigator._scenes:
                    try:
                        if navigator._has_scene_marker(scene, tick):
                            hits.append(scene.name)
                    except OutsideCrop:
                        unknown.add(scene.name)
                winner = (hits[0] if hits else None) if crop else getattr(navigator.detect(tick), 'name', None)
                label = expected or 'UNKNOWN'
                for hit in hits:
                    matrix[label][hit] += 1
                if not hits:
                    matrix[label]['unobserved' if crop and unknown else 'UNKNOWN'] += 1
                allowed = set(record.get('visible_underlays', ())) | {expected}
                unexpected = [hit for hit in hits if hit not in allowed]
                if declared and (unexpected or (expected not in unknown and winner != expected)):
                    errors.append((str(path.relative_to(FRAMES)), change, expected, winner, unexpected))
                if crop:
                    incomplete['partial predicate observations'] += len(unknown)
                    if not declared and hits:
                        rejected = sorted(set(hits).intersection(record.get('forbidden_scenes', ())))
                        unlabelled.append({'fixture':path.relative_to(FRAMES).as_posix(),'condition':change,
                                           'observed':hits,'reviewed_false':rejected})
                        if rejected:
                            errors.append((path.relative_to(FRAMES).as_posix(),change,None,winner,rejected))
            if progress and (index == 1 or index % 20 == 0 or index == len(records)):
                seconds = perf_counter() - started
                print(f'{progress_label}Processed {index}/{len(records)} fixtures in {seconds:.1f}s', flush=True)
    return dict(matrix), errors, incomplete, unlabelled


def compare_latency(rows, baseline, tolerance):
    alarms = []
    for name, p50, p95, _ in rows:
        if name not in baseline:
            continue
        for quantile, current in (('p50_ms',p50),('p95_ms',p95)):
            previous = baseline[name][quantile]
            if type(previous) not in (int,float) or not np.isfinite(previous) or previous < 0:
                raise ValueError(f'Invalid latency baseline: {name}/{quantile}')
            if current > previous + max(2,previous*tolerance):
                alarms.append({'name':name,'quantile':quantile,'previous_ms':previous,'current_ms':current})
    return alarms


def run_batch(request, destination):
    from yys.atomic_io import atomic_write_bytes

    payload = json.loads(Path(request).read_text('utf-8'))
    records = [(FRAMES / filename, record) for filename, record in payload['records']]
    result = scan_frames(records, payload['perturb'])
    atomic_write_bytes(Path(destination), json.dumps(result, ensure_ascii=False).encode())


def bounded_batches(records, *, perturb, jobs, batch_size, progress, reports):
    """Retire the native Maa/OpenCV process between batches and retain completed batches."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    from yys.atomic_io import atomic_write_bytes

    environment = os.environ.copy()
    for setting in ('OPENCV_FOR_THREADS_NUM', 'OMP_NUM_THREADS'):
        environment.setdefault(setting, '2')

    def process(part, key):
        request = reports / f'{key}-input.json'
        destination = reports / f'{key}-result.json'
        diagnostic = reports / f'{key}-native.log'
        payload = {
            'perturb': perturb,
            'records': [(path.relative_to(FRAMES).as_posix(), row) for path, row in part],
        }
        atomic_write_bytes(request, json.dumps(payload, ensure_ascii=False).encode())
        command = [sys.executable, '-u', '-X', 'faulthandler', '-m', 'tools.regression_harness',
                   '_batch', str(request), str(destination)]
        try:
            with diagnostic.open('wb') as log:
                finished = subprocess.run(
                    command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, env=environment,
                    check=False, timeout=180 * len(part),
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                )
            failure = None if finished.returncode == 0 else f'exited {finished.returncode}'
        except subprocess.TimeoutExpired as error:
            failure = f'timed out after {error.timeout} seconds'
        if failure is None:
            if diagnostic.stat().st_size:
                print(diagnostic.read_text('utf-8', errors='replace'), flush=True)
            return [json.loads(destination.read_text('utf-8'))]
        print(f'Native batch {key} {failure}: {diagnostic}', flush=True)
        if len(part) == 1:
            print(diagnostic.read_text('utf-8', errors='replace')[-4000:], flush=True)
            raise RuntimeError(f'Native validation failed for {part[0][0]}')
        pivot = len(part) // 2
        return [*process(part[:pivot], key + 'a'), *process(part[pivot:], key + 'b')]

    results = []
    completed = 0
    started = perf_counter()
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        pending = {}
        for offset in range(0, len(records), batch_size):
            part = records[offset:offset + batch_size]
            key = f'{offset + 1:04}-{offset + len(part):04}'
            pending[pool.submit(process, part, key)] = len(part)
        for job in as_completed(pending):
            results.extend(job.result())
            completed += pending[job]
            if progress:
                print(f'Processed {completed}/{len(records)} fixtures in {perf_counter() - started:.1f}s', flush=True)
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--benchmark', action='store_true')
    parser.add_argument('--progress', action='store_true', help='show progress as each worker completes fixtures')
    parser.add_argument('--batch-size', type=int, default=8, choices=range(1,33), metavar='1..32',
                        help='maximum reviewed fixtures per native process (default 8)')
    parser.add_argument('--batch-reports',type=Path,help='keep per-batch inputs, native logs and output in a new run directory')
    parser.add_argument('--benchmark-only', action='store_true', help='measure latency without rescanning screenshots')
    parser.add_argument('--latency-baseline', type=Path, help='compare measured p50 and p95 to a saved baseline')
    parser.add_argument('--write-latency-baseline', type=Path, help='save new timings only after checks pass')
    parser.add_argument('--latency-tolerance', type=float, default=.25,
                        help='allowed proportional timing increase, with a 2 ms noise floor (default .25)')
    parser.add_argument('--perturb', action='store_true', help='also cross-check JPEG, brightness and translations')
    parser.add_argument('--fixture', help='limit the run to a fixture directory')
    parser.add_argument('--jobs', type=int, default=1, choices=range(1, 9),
                        help='independent native recognizers for the screenshot matrix; benchmark runs separately')
    args = parser.parse_args(argv)
    if not np.isfinite(args.latency_tolerance) or args.latency_tolerance < 0:
        parser.error('latency tolerance must be finite and nonnegative')
    records = [(manifest.parent / name, record)
               for manifest in sorted(FRAMES.glob('*/expected.json'))
               if not args.fixture or manifest.parent.name == args.fixture
               for name, record in json.loads(manifest.read_text('utf-8')).items()]
    if not records:
        parser.error('no reviewed fixture matched the requested scope')
    jobs = min(len(records), args.jobs)
    if args.benchmark_only:
        results = []
    else:
        with TemporaryDirectory(prefix='yys-matrix-') as temp:
            if args.batch_reports:
                args.batch_reports.mkdir(parents=True,exist_ok=True)
                reports = Path(mkdtemp(prefix='matrix-',dir=args.batch_reports.resolve()))
                print('Batch reports:',reports,flush=True)
            else:
                reports = Path(temp)
            results = bounded_batches(records,perturb=args.perturb,jobs=jobs,batch_size=args.batch_size,
                                      progress=args.progress,reports=reports)
    matrix, errors, incomplete = defaultdict(Counter), [], Counter()
    crop_candidates = []
    for cells, misses, partial, candidates in results:
        for label, counts in cells.items():
            matrix[label].update(counts)
        errors.extend(misses)
        incomplete.update(partial)
        crop_candidates.extend(candidates)
    covered = sum(bool(module.FIXTURES) for module in SCREENS.values())
    print(f'Coverage {covered}/{len(SCREENS)} screens ({covered/len(SCREENS):.1%}), {len(records)} fixtures, '
          f'{len(create_navigator(Settings())._scenes)} scene predicates, {6 if args.perturb else 1} image conditions')
    predicates = {scene.name for scene in create_navigator(Settings())._scenes}
    qualified = {record['scene'] for _, record in records if record.get('scene') and not record.get('crop')}
    print(f'Full reviewed scenes {len(qualified & predicates)}/{len(predicates)} '
          f'({len(qualified & predicates)/len(predicates):.1%})')
    print('Scenes without labelled full screens:', ', '.join(sorted(predicates-qualified)))
    if args.benchmark_only:
        print('Screenshot matrix skipped for this independent latency measurement.')
    else:
        print('Confusion matrix (reviewed scene -> positively observed predicates, including winning predicates)')
        print(json.dumps(matrix, ensure_ascii=False, indent=2, sort_keys=True))
        print('Secondary collisions / reviewed winner mismatches:', len(errors))
        for entry in sorted(errors, key=lambda item: (item[0], item[1])):
            print(*entry)
        print('Cropped evidence:', dict(incomplete))
        print('Scene-null crop matches (candidates and explicitly reviewed false positives):')
        print(json.dumps(sorted(crop_candidates,key=lambda row:(row['fixture'],row['condition'])),ensure_ascii=False))
    budgets = []
    if args.benchmark or args.benchmark_only or args.latency_baseline or args.write_latency_baseline:
        with image_runtime(compact=True) as runtime:
            budgets = benchmark(runtime)
        print('Hot latency (ms)                p50      p95   budget')
    for name, p50, p95, limit in budgets:
        print(f'{name:22} {p50:8.2f} {p95:8.2f} {limit:8}')
    alarms = []
    if args.latency_baseline:
        previous = json.loads(args.latency_baseline.read_text('utf-8'))
        alarms = compare_latency(budgets, previous['timings'], args.latency_tolerance)
        print('Latency regressions:', json.dumps(alarms,ensure_ascii=False))
    failed = bool(errors or alarms) or any(p95 >= limit for _, _, p95, limit in budgets)
    if args.write_latency_baseline and not failed:
        from yys.atomic_io import atomic_write_bytes
        snapshot = {name:{'p50_ms':p50,'p95_ms':p95} for name,p50,p95,_ in budgets}
        atomic_write_bytes(args.write_latency_baseline,(json.dumps({'schema':1,'timings':snapshot},indent=2)+'\n').encode())
    return int(failed)


if __name__ == '__main__':
    if len(sys.argv)==4 and sys.argv[1]=='_batch':
        run_batch(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit(main())
