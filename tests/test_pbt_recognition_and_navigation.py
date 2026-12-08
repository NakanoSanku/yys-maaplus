"""Property-based tests for Historical Bugs #66-#73 and algorithmic oracle equivalence:
Recognition pixel/integral/prefilter soundness, StableLink cooldown/scope isolation,
Scene graph reachability/cache soundness, and DP/grid/log-filter oracle equivalence.
"""
from __future__ import annotations

from itertools import combinations
import json
from statistics import median

from maaplus import ExecutionContext, Tick
import numpy as np
import pytest

from yys import decisions, recognition
from yys.console.logs import filter_log_entries
from yys.navigation import Scene, create_navigator
from yys.routes import RECLICK_DELAY_MS, STALE_OBSERVATION_MS, StableLink
from yys.settings import Settings
from yys.tasks import CUT_IN_KEYS

from .fakes import FakeDevice, Frame, evidence
from .pbt import booleans, dicts, forall, integers, lists, sampled_from, text, tuples


def _reference_multi_color(image: np.ndarray, roi: tuple[int, int, int, int], params: dict) -> tuple[int, int, int, int] | None:
    """Brute-force exact row-major pixel scan oracle (no bounds shortcuts, no NumPy wrap)."""
    h, w = image.shape[:2]
    rx, ry, rw, rh = roi
    if rw == 0 and rh == 0:
        rx, ry, rw, rh = 0, 0, w, h
    tol = int(params['tolerance'])
    checks = [(0, 0, recognition.bgr(params['first']))] + [
        (dx, dy, recognition.bgr(c)) for dx, dy, c in params['points']
    ]
    left, top, right, bottom = max(0, rx), max(0, ry), min(w, rx + rw), min(h, ry + rh)
    for y in range(top, bottom):
        for x in range(left, right):
            ok = True
            for dx, dy, target in checks:
                nx, ny = x + dx, y + dy
                if not (0 <= nx < w and 0 <= ny < h):
                    ok = False
                    break
                px = image[ny, nx]
                if any(abs(int(px[ch]) - int(target[ch])) > tol for ch in range(3)):
                    ok = False
                    break
            if ok:
                return x, y, min(25, w - x), min(25, h - y)
    return None


# ── Bugs #66 & #67: Negative offsets never wrap + uint8 byte-extreme tolerance ─
@forall(
    examples=60,
    w=integers(6, 24),
    h=integers(6, 20),
    roi_x=integers(-4, 10),
    roi_y=integers(-4, 10),
    roi_w=integers(0, 20),
    roi_h=integers(0, 18),
    tol=sampled_from((0, 1, 5, 15, 250, 255)),
    dx=integers(-5, 5),
    dy=integers(-5, 5),
    seed_img=integers(0, 10000),
)
def test_pbt_bugs_66_67_multicolor_matches_exact_oracle_at_extremes_and_neg_offsets(
    w, h, roi_x, roi_y, roi_w, roi_h, tol, dx, dy, seed_img,
):
    """[Bugs #66, #67 / 2f1ffe2, b3959ba] multi_color equals brute-force scan with negative offsets & 0/255 extremes."""
    rng = np.random.default_rng(seed_img)
    # Mix byte extremes 0 and 255 with random values to stress uint8 underflow/overflow!
    palette = np.array([0, 1, 2, 127, 253, 254, 255], dtype=np.uint8)
    image = rng.choice(palette, size=(h, w, 3))
    snap = image.copy()
    py, px = int(rng.integers(0, h)), int(rng.integers(0, w))
    b, g, r = map(int, image[py, px])
    first_hex = f'#{r:02x}{g:02x}{b:02x}'
    b2, g2, r2 = map(int, image[(py + dy) % h, (px + dx) % w])
    second_hex = f'#{r2:02x}{g2:02x}{b2:02x}'
    params = {'first': first_hex, 'points': [(dx, dy, second_hex)], 'tolerance': tol}
    roi = (roi_x, roi_y, roi_w, roi_h)
    got = recognition.multi_color(image, roi, params)
    expected = _reference_multi_color(image, roi, params)
    assert got == expected
    assert np.array_equal(image, snap)  # Bug #68: input immutability


# ── Bug #68: _masked_color_boxes non-canonical ROI & sequential mask equivalence
@forall(
    examples=35,
    rx=integers(0, 12),
    ry=integers(0, 12),
    max_boxes=integers(1, 5),
    seed_img=integers(0, 10000),
)
def test_pbt_bug_68_masked_color_boxes_immutable_and_non_canonical_roi_safe(rx, ry, max_boxes, seed_img):
    """[Bug #68 + Counterexample #14] _masked_color_boxes never mutates image and never duplicates on (x,y,0,0) ROI."""
    rng = np.random.default_rng(seed_img)
    image = rng.integers(0, 256, size=(40, 50, 3), dtype=np.uint8)
    # Plant a guaranteed match at (10, 10)
    image[10, 10] = [50, 100, 150]
    snap = image.copy()
    params = {
        'first': '#966432', 'points': [], 'tolerance': 0,
        'macMax': max_boxes, 'maskWidth': 12, 'maskHeight': 8,
    }
    _, results = recognition._multi_color_results(image, (rx, ry, 0, 0), params)
    assert np.array_equal(image, snap)
    # Non-canonical (rx, ry, 0, 0) must mask properly and NEVER return duplicate identical anchors!
    anchors = [tuple(item['detail']['anchor']) for item in results]
    assert len(anchors) == len(set(anchors))


# ── Bug #69: Packed uint64 window energy exactness under multi-wraparound ─────
@forall(
    examples=30,
    win_h=integers(2, 16),
    win_w=integers(2, 16),
    seed_img=integers(0, 10000),
)
def test_pbt_bug_69_packed_uint64_window_energy_exact_under_wraparound(win_h, win_w, seed_img):
    """[Bug #69 / 126b37e] Packed uint64 bit-field integral window_energy matches exact int64 even across uint64 wraps."""
    rng = np.random.default_rng(seed_img)
    # High brightness pixels so cumulative sum easily overflows 2^25 low field!
    img = rng.integers(200, 256, size=(80, 96, 3), dtype=np.uint8)
    fft_shape = (recognition._fft_length(img.shape[0]), recognition._fft_length(img.shape[1]))
    exact = recognition._project_frame(img, fft_shape).window_energy(win_h, win_w)
    packed = recognition._project_frame_with_packed_sums(img, fft_shape).window_energy(win_h, win_w)
    assert np.array_equal(packed, exact)


# ── Bugs #70 & #71: StableLink staleness, cooldown & cross-hop scope isolation
@forall(
    examples=35,
    dt1=integers(0, STALE_OBSERVATION_MS - 100),
    dt2=integers(0, RECLICK_DELAY_MS - 100),
)
def test_pbt_bugs_70_71_stable_link_cooldown_and_scope_isolation(dt1, dt2):
    """[Bugs #70, #71 + Counterexample #9] StableLink commits within 15s, enforces 4s cooldown, isolates scopes."""
    clock = [1000.0]
    hit_map = evidence(('契灵', '契灵返回'))
    device = FakeDevice([Frame('s', hit_map)], 's', clock)
    ctx = ExecutionContext('契灵')
    link_a = StableLink('契灵', ('契灵返回',), scope=Scene.CONTRACT)
    link_b = StableLink('契灵', ('契灵返回',), scope=Scene.CONTRACT_SELECT)

    # First observation on screen A records box, 0 clicks
    link_a(Tick(device, device.screenshot(), ctx))
    assert len(device.actions) == 0
    # Second observation within STALE_OBSERVATION_MS commits 1 click
    clock[0] += dt1 / 1000.0
    link_a(Tick(device, device.screenshot(), ctx))
    assert len(device.actions) == 1
    # Immediate re-observation on screen A within RECLICK_DELAY_MS does NOT double-click
    clock[0] += dt2 / 1000.0
    link_a(Tick(device, device.screenshot(), ctx))
    assert len(device.actions) == 1
    # Consecutive hop on screen B has its own isolated state (NOT blocked by screen A's cooldown!)
    link_b(Tick(device, device.screenshot(), ctx))
    link_b(Tick(device, device.screenshot(), ctx))
    assert len(device.actions) == 2


# ── Bugs #72 & #73: Scene graph structural invariants & CUT_IN connectivity ───
def test_pbt_bugs_72_73_scene_graph_reachability_and_no_broken_edges():
    """[Bugs #72, #73] Every edge endpoint is registered and every CUT_IN_KEYS scene is strongly connected to COURTYARD."""
    nav = create_navigator(Settings())
    registered = set(nav._scenes)
    adj = {u: [link[0] for link in links] for u, links in nav._links.items()}
    for u, targets in adj.items():
        assert u in registered
        for v in targets:
            assert v in registered

    def reachable(start, graph):
        seen = {start}
        q = [start]
        while q:
            cur = q.pop(0)
            for nxt in graph.get(cur, ()):
                if nxt not in seen:
                    seen.add(nxt)
                    q.append(nxt)
        return seen

    rev: dict[Scene, list[Scene]] = {}
    for u, targets in adj.items():
        for v in targets:
            rev.setdefault(v, []).append(u)
    fwd_from_home = reachable(Scene.COURTYARD, adj)
    can_return_home = reachable(Scene.COURTYARD, rev)

    from yys.tasks import ALL_TASKS
    by_key = {t.key: t for t in ALL_TASKS}
    for key in CUT_IN_KEYS:
        scene = by_key[key].scene
        if scene in registered:
            assert scene in fwd_from_home, f'CUT_IN {key} ({scene}) unreachable from COURTYARD'
            assert scene in can_return_home, f'CUT_IN {key} ({scene}) cannot return to COURTYARD'


# ── Algorithmic Oracle Equivalence: decisions.formation DP == O(n^5) brute force
def _brute_force_formation(entries, anchor):
    players = [item for item in entries if item is not anchor and (anchor is None or 0 < anchor.y - item.y <= 144)]
    if len(players) < 5:
        return []
    candidates = []
    for group in combinations(players, 5):
        ordered = sorted(group, key=lambda item: item.x)
        if any(b.x - a.x < 102 * .72 for a, b in zip(ordered, ordered[1:])):
            continue
        span = ordered[-1].x - ordered[0].x
        bias = abs((ordered[-1].x + ordered[0].x) / 2 - 640)
        mid_y = median(item.y for item in ordered)
        score = span - bias * .35 - sum(abs(item.y - mid_y) for item in ordered) * .12
        score += sum(item.quality for item in ordered) * 30
        candidates.append((score, ordered))
    if not candidates:
        return []
    return max(candidates, key=lambda item: item[0])[1]


def _formation_score(ordered):
    span = ordered[-1].x - ordered[0].x
    bias = abs((ordered[-1].x + ordered[0].x) / 2 - 640)
    mid_y = median(item.y for item in ordered)
    return span - bias * .35 - sum(abs(item.y - mid_y) for item in ordered) * .12 + sum(item.quality for item in ordered) * 30


@forall(
    examples=80,
    boxes=lists(
        tuples(integers(0, 1200), integers(420, 540), integers(40, 130), integers(3, 12)),
        min_size=5,
        max_size=12,
    ),
)
def test_pbt_oracle_formation_dp_matches_brute_force(boxes):
    """Exactness proof: O(|Y|*n^2) DP formation() achieves the identical optimal score as O(n^5) brute force."""
    anchor = decisions.Bar((640, 550, 102, 6))
    bars_dp = [decisions.Bar(b) for b in boxes]
    bars_bf = [decisions.Bar(b) for b in boxes]
    got = decisions.formation(bars_dp, anchor)
    exp = _brute_force_formation(bars_bf, anchor)
    if not exp:
        assert got == []
    else:
        assert len(got) == 5
        assert [b.role for b in got] == [0, 1, 2, 3, 4]
        assert all(b.x - a.x >= 102 * .72 for a, b in zip(got, got[1:]))
        assert abs(_formation_score(got) - _formation_score(exp)) < 1e-9


# ── Algorithmic Oracle Equivalence: decisions.steady_box grid == O(n*m) scan ──
@forall(
    examples=60,
    prev=lists(tuples(integers(-50, 300), integers(-50, 300), integers(5, 20), integers(5, 20)), min_size=0, max_size=20),
    curr=lists(tuples(integers(-50, 300), integers(-50, 300), integers(5, 20), integers(5, 20)), min_size=0, max_size=20),
    tol=integers(-2, 20),
)
def test_pbt_oracle_steady_box_matches_quadratic_scan(prev, curr, tol):
    """Exactness proof: spatial-grid steady_box() equals naive O(n*m) scan for all inputs and tolerances."""
    def naive():
        for b in curr:
            for o in prev:
                if abs(b[0] - o[0]) <= tol and abs(b[1] - o[1]) <= tol:
                    return b
        return None

    assert decisions.steady_box(prev, curr, tol) == naive()


# ── Algorithmic Oracle Equivalence: filter_log_entries fast path == naive scan
@forall(
    examples=60,
    n=integers(0, 30),
    after_seq=integers(0, 35),
    limit=sampled_from((0, 1, 3, 10, 50)),
    level=sampled_from(('', 'INFO', 'ERROR', 'INFO,WARNING')),
    search=sampled_from(('', 'alpha', 'INFO', '{}', 'alpha beta', 'k1', 'notfound')),
)
def test_pbt_oracle_filter_log_entries_matches_naive(n, after_seq, limit, level, search):
    """Exactness proof: backward-scan filter_log_entries() equals naive forward scan on every filter combination."""
    entries = [
        {
            'seq': i + 1, 'ts': f'2026-12-01T00:00:{i:02d}', 'device_id': 'd1',
            'level': ('INFO', 'WARNING', 'ERROR')[i % 3], 'logger': 'yys',
            'task': ('solo', 'mail')[i % 2], 'message': f'alpha {i}' if i % 2 == 0 else f'beta {i}',
            'kind': 'log', 'event': 'ev', 'run_id': f'r{i % 3}',
            'fields': ({'k1': f'v{i}'} if i % 3 == 0 else {}),
        }
        for i in range(n)
    ]

    def naive():
        lvls = {v for p in level.split(',') if (v := p.strip().upper())}
        ndl = search.strip().lower()
        out = []
        for e in entries:
            if e['seq'] <= after_seq:
                continue
            if lvls and e['level'] not in lvls:
                continue
            if ndl:
                ctx = json.dumps(e.get('fields', {}), ensure_ascii=False, separators=(',', ':'))
                hay = ' '.join(str(e.get(k, '')) for k in (
                    'message', 'logger', 'task', 'event', 'run_id', 'device_id', 'kind', 'level', 'ts',
                )) + ' ' + ctx
                if ndl not in hay.lower():
                    continue
            out.append(e)
        return out[-limit:] if limit > 0 and len(out) > limit else out

    expected = naive()
    assert filter_log_entries(entries, after_seq=after_seq, limit=limit, level=level, search=search) == expected
    assert filter_log_entries(
        entries, after_seq=after_seq, limit=limit, level=level, search=search, _monotonic_seq=True,
    ) == expected
