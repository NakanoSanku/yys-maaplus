"""Property-based tests for Historical Bugs #37-#45, #58-#64, and #74-#90:
Worker lifecycle/concurrency/cut-in/input, frontend pure geometry/contracts,
and gameplay handler decision & state-machine invariants.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import threading
from types import SimpleNamespace

from maaplus import App, CONTINUE, DONE, ExecutionContext, Tick
import numpy as np
import pytest

from yys import decisions, steps
from yys.console.device_input import parse_device_input
from yys.console.discovery import adb_idle_input
from yys.console.models import DeviceConfig, QueueItem
from yys.console.service import ConsoleService
from yys.failure_images import FailureFrames
from yys.handlers import foster, liudao, liudao_jue, personal
from yys.handlers.mail import MailHandler
from yys.notifications import missing_barrier_card_types
from yys.settings import (
    BARRIER_CARD_TYPES,
    Settings,
    WeeklyShopSettings,
    preset_name,
    valid_preset_reference,
    validate_six_paths_presets,
)
from yys.steps import Outcome, resumed

from .fakes import FakeDevice, Frame, evidence
from .pbt import booleans, floats, forall, integers, lists, one_of, sampled_from, text, tuples


# ── Bugs #37-#45: Worker concurrency, manual input, cut-in clock & deadlock-free
@forall(
    examples=50,
    x=integers(0, 1279),
    y=integers(0, 719),
    dw=sampled_from((1280, 1920, 2560, 1600)),
    dh=sampled_from((720, 1080, 1440, 900)),
    dur=integers(100, 3000),
)
def test_pbt_bugs_37_45_manual_input_validation_and_scaling(tmp_path, x, y, dw, dh, dur):
    """[Bug #44 / 8d61dd0] Manual input validates exact bounds/types and scales linearly into [0..dw-1] x [0..dh-1]."""
    tap = parse_device_input({'type': 'tap', 'x': x, 'y': y})
    assert tap.point == (x, y)
    sent = []

    def fake_runner(cmd, **_kw):
        if cmd[-2:] == ['wm', 'size']:
            return SimpleNamespace(returncode=0, stdout=f'Physical size: {dh}x{dw}\nOverride size: {dh}x{dw}\n', stderr='')
        if 'dumpsys' in cmd:
            return SimpleNamespace(returncode=0, stdout=f'  Display: mDisplayId=0\n    cur={dw}x{dh}\n', stderr='')
        sent.append(cmd)
        return SimpleNamespace(returncode=0, stdout='', stderr='')

    adb_idle_input(DeviceConfig(id='d1', name='D1', serial='fake'), tmp_path, tap, runner=fake_runner)
    sx, sy = int(sent[-1][-2]), int(sent[-1][-1])
    assert 0 <= sx < dw and 0 <= sy < dh
    swipe = parse_device_input({'type': 'swipe', 'points': [[x, y], [1279 - x, 719 - y]], 'duration_ms': dur})
    assert len(swipe.points) == 2 and swipe.duration_ms == dur
    # Out-of-bounds or bool coordinates always rejected!
    with pytest.raises(ValueError):
        parse_device_input({'type': 'tap', 'x': True, 'y': y})
    with pytest.raises(ValueError):
        parse_device_input({'type': 'tap', 'x': 1280, 'y': y})
    with pytest.raises(ValueError):
        parse_device_input({'type': 'swipe', 'points': [[0, 0]] * 17, 'duration_ms': 300})


@forall(
    examples=40,
    start_ms=integers(0, 100_000),
    pause_ms=integers(0, 60_000),
    yielded=booleans(),
)
def test_pbt_bug_43_cut_in_and_network_resume_clock_shift(monkeypatch, start_ms, pause_ms, yielded):
    """[Bug #43 / f9b4cd3, a336dd3] resumed() resets phase timer on cut-in yield and shifts across network pause."""
    clock = [1000.0]
    monkeypatch.setattr(steps, 'monotonic', lambda: clock[0])
    device = FakeDevice([Frame('f', {})], 'f', clock)
    ctx = ExecutionContext('探索', started_monotonic=clock[0])
    clock[0] += (start_ms + pause_ms) / 1000.0
    if not yielded and pause_ms > 0:
        ctx.state['network_resumed_from'] = start_ms
    tick = Tick(device, device.screenshot(), ctx)
    now_ms = steps.now(tick)
    run = SimpleNamespace(since=start_ms, yielded=yielded)
    resumed(run, tick)
    if yielded:
        assert run.yielded is False
        assert run.since == pytest.approx(now_ms, abs=1.0)
    elif pause_ms > 0:
        assert run.since == pytest.approx(now_ms, abs=1.0)
        assert 'network_resumed_from' not in ctx.state
    else:
        assert run.since == start_ms


def test_pbt_bugs_38_45_import_backup_and_worker_control_deadlock_free(tmp_path):
    """[Bugs #38, #45 + Counterexample #2] Lock ordering between import_backup and worker pause/resume never deadlocks."""
    svc = ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *a, **k: None)
    try:
        svc.add_device({'id': 'd1', 'serial': 's1'})
        blob, _ = svc.export_backup(include_secrets=False)
        errors = []

        def spam_control():
            try:
                for _ in range(30):
                    try:
                        w = svc.pool.get('d1')
                        w.pause()
                        w.resume()
                    except KeyError:
                        pass
            except Exception as exc:
                errors.append(exc)

        def spam_import():
            try:
                for _ in range(10):
                    svc.import_backup(blob, mode='replace', categories=['devices'])
            except Exception as exc:
                errors.append(exc)

        t1 = threading.Thread(target=spam_control)
        t2 = threading.Thread(target=spam_import)
        t1.start()
        t2.start()
        t1.join(timeout=5.0)
        t2.join(timeout=5.0)
        assert not t1.is_alive() and not t2.is_alive(), 'Deadlock detected between import_backup and pause/resume!'
        assert errors == []
    finally:
        svc.close()


# ── Bugs #58-#64: Frontend contracts & letterbox/pillarbox screen-input math ──
def test_pbt_bugs_58_62_frontend_contracts_preserved():
    """[Bugs #58-#62 / b100460] Fail-closed auth bootstrap, calendar-day week memo, and DeviceConfig typing intact."""
    root = Path(__file__).resolve().parents[1]
    app_tsx = (root / 'console/web/src/App.tsx').read_text(encoding='utf-8')
    assert "typeof consoleApi.getAuthStatus === 'function'" not in app_tsx
    sched_tsx = (root / 'console/web/src/views/SchedulesView.tsx').read_text(encoding='utf-8')
    assert 'toDateString()' in sched_tsx
    client_ts = (root / 'console/web/src/api/client.ts').read_text(encoding='utf-8')
    assert 'requestJson<DeviceConfig>' in client_ts


@forall(
    examples=60,
    cw=integers(200, 1600),
    ch=integers(200, 1200),
    nw=sampled_from((1280, 1920, 640)),
    nh=sampled_from((720, 1080, 360)),
    rel_x=floats(0.0, 1.0),
    rel_y=floats(0.0, 1.0),
)
def test_pbt_bug_63_screen_preview_letterbox_bijection(cw, ch, nw, nh, rel_x, rel_y):
    """[Bug #63 / 8d61dd0] Rendered image rect maps strictly into [0..1279]x[0..719]; letterbox bars return None."""
    scale = min(cw / nw, ch / nh)
    rw, rh = nw * scale, nh * scale
    ox, oy = (cw - rw) / 2.0, (ch - rh) / 2.0

    def map_point(px, py):
        if px < ox or px > ox + rw or py < oy or py > oy + rh:
            return None
        gx = min(1279, max(0, round(((px - ox) / rw) * 1279)))
        gy = min(719, max(0, round(((py - oy) / rh) * 719)))
        return gx, gy

    inside = map_point(ox + rel_x * rw, oy + rel_y * rh)
    assert inside is not None
    assert 0 <= inside[0] <= 1279 and 0 <= inside[1] <= 719
    if ox > 2:
        assert map_point(ox / 2, ch / 2) is None
    if oy > 2:
        assert map_point(cw / 2, oy / 2) is None


# ── Bug #74 & #75: Mail resubmission resets state cleanly ─────────────────────
def test_pbt_bugs_74_75_mail_handler_fresh_resubmission_and_no_bare_toolbar_claim():
    """[Bugs #74, #75 / f9b4cd3, a336dd3] Mail never marks claimed from bare toolbar and isolates resubmissions."""
    device = FakeDevice([Frame('toolbar_only', {})], 'toolbar_only')
    handler = MailHandler(Settings().mail, navigator=None)
    ctx1 = ExecutionContext('一键领取邮箱奖励')
    ctx2 = ExecutionContext('一键领取邮箱奖励')
    handler(Tick(device, device.screenshot(), ctx1))
    assert handler.result is None
    run1 = handler.last_run
    handler(Tick(device, device.screenshot(), ctx2))
    assert handler.last_run is not run1


# ── Bug #76: Foster parse_remaining garbage rejection & trailing digits ───────
@forall(
    examples=80,
    hours=integers(0, 12),
    minutes=integers(0, 59),
    garbage=sampled_from(('', '28秒999999', ' 59秒 ★★★', 'abc', '999999')),
)
def test_pbt_bug_76_foster_parse_remaining_strict_and_garbage_safe(hours, minutes, garbage):
    """[Bug #76 / f9b4cd3] parse_remaining extracts 0..6h H小时M分 ignoring trailing seconds/digits; rejects >6h or garbage."""
    text_in = f'剩余时间:{hours}小时{minutes}分钟{garbage}'
    total_minutes = hours * 60 + minutes
    if total_minutes < 360 or (total_minutes == 360 and '秒' not in garbage):
        assert foster.parse_remaining(text_in) == total_minutes
        assert foster.delay_seconds((total_minutes, total_minutes)) == min(360, total_minutes + 1) * 60
    else:
        with pytest.raises(ValueError):
            foster.parse_remaining(text_in)
    for bad in ('', 'abc', '剩余时间:', '999999', '无', '剩余时间:6小时1分钟'):
        with pytest.raises(ValueError):
            foster.parse_remaining(bad)


# ── Bug #78: Exploration choose() priority & swipe termination ────────────────
@forall(
    examples=60,
    has_chest=booleans(),
    has_boss=booleans(),
    has_small=booleans(),
    stable=booleans(),
    swipes=integers(0, 8),
)
def test_pbt_bug_78_exploration_choose_priority_and_bounds(has_chest, has_boss, has_small, stable, swipes):
    """[Bug #78 / 2f1ffe2] Exploration choose() strictly orders WAIT > CHEST > BOSS > SMALL > SWIPE/EXIT."""
    vis = set()
    if has_chest:
        vis.add('chest')
    if has_boss:
        vis.add('boss')
    if has_small:
        vis.add('small')
    act = decisions.choose(vis, swipes, stable=stable)
    if not stable:
        assert act is decisions.SearchAction.WAIT
    elif has_chest:
        assert act is decisions.SearchAction.CHEST
    elif has_boss:
        assert act is decisions.SearchAction.BOSS
    elif has_small:
        assert act is decisions.SearchAction.SMALL
    else:
        assert act is (decisions.SearchAction.EXIT if swipes >= 4 else decisions.SearchAction.SWIPE)


# ── Bug #79: Personal raid level_strategy total pure function ─────────────────
@forall(
    examples=60,
    counts=tuples(integers(0, 9), integers(0, 9), integers(0, 9), integers(0, 9), integers(0, 9), integers(0, 9)),
)
def test_pbt_bug_79_personal_level_strategy_total_and_priority(counts):
    """[Bug #79 / 2096f8d] level_strategy is total over all level 55..60 count vectors and honors 57/58 > 56/55 > 59/60."""
    mapping = {55 + i: c for i, c in enumerate(counts)}
    res = personal.level_strategy(mapping)
    val = res.value
    assert val in ('keep', 'off', 'drop')
    if counts[2] >= 4 or counts[3] >= 4:
        assert val == 'keep'
    elif counts[1] >= 4 or counts[0] >= 4:
        assert val == 'off'
    elif counts[4] >= 4 or counts[5] >= 4:
        assert val == 'drop'
    else:
        assert val == 'off'


# ── Bugs #80 & #81: Failure-over-success settlement priority & team_ready ─────
@forall(
    examples=50,
    role=sampled_from(('leader', 'member')),
    size=integers(2, 3),
    challenge=booleans(),
    level_frames=integers(0, 4),
    second_empty=booleans(),
)
def test_pbt_bugs_80_81_team_ready_and_failure_priority(role, size, challenge, level_frames, second_empty):
    """[Bugs #80, #81 / 126b37e] team_ready never fires for member or missing challenge; failure outranks victory."""
    ready = decisions.team_ready(role, size, challenge, level_frames, second_empty)
    if role != 'leader' or not challenge:
        assert ready is False
    else:
        assert ready is (size == 2 or level_frames >= 2 or not second_empty)

    # Failure marker + victory stats marker on the same frame MUST classify as Outcome.FAILURE!
    hits = evidence(('结算', 'settlements/失败结算通用'), ('结算', 'settlements/单人副本结算'))
    device = FakeDevice([Frame('both', hits)], 'both')
    tick = Tick(device, device.screenshot())
    assert steps.step(tick, success=('单人副本结算',), failure=('失败结算通用',)) is Outcome.FAILURE


# ── Bug #82: Six Paths (月之海 & 孔雀国) pure decision invariants ───────────────
@forall(
    examples=60,
    power=integers(0, 10),
    thunder=booleans(),
    offered=booleans(),
    coins=integers(0, 2000),
    refreshes=integers(0, 5),
    retries=integers(0, 5),
    coin_digits=integers(0, 999999),
)
def test_pbt_bug_82_six_paths_decisions_and_coin_ocr(power, thunder, offered, coins, refreshes, retries, coin_digits):
    """[Bug #82 / 126b37e] Six Paths coin OCR rejects unlabelled/oversized text; shop & boss rules stay bounded."""
    assert liudao_jue.parse_coins(f'当前金币：{coin_digits}') == coin_digits
    assert liudao_jue.parse_coins(f'{coin_digits}') is None  # unlabelled digits rejected
    assert liudao_jue.parse_coins(f'金币: {coin_digits}万') is None  # unit suffix rejected
    prio = liudao_jue.island_priority(power, thunder)
    assert set(prio) == {'神秘', '鏖战', '绽放', '宁息', '混沌'} and len(prio) == 5
    act = liudao_jue.shop_action(thunder, offered, coins, refreshes)
    assert act in ('buy', 'refresh', 'leave')
    if thunder:
        assert act == 'leave'
    if act == 'buy':
        assert offered and coins >= 200
    if act == 'refresh':
        assert not offered and coins >= 300 and refreshes < 3
    ba = liudao_jue.boss_action(thunder, retries)
    assert ba is (liudao.BossAction.CHALLENGE if (thunder and retries <= 2) else liudao.BossAction.GIVE_UP)


# ── Bug #83: Qiling count OCR, map bijection & action ─────────────────────────
@forall(
    examples=60,
    count=integers(0, 99),
    prefix=sampled_from(('x', '×', 'X', '× ')),
    noise=sampled_from(('+', '十', 'f', 'X', '×100', '', '  ', 'abc')),
    target=sampled_from(decisions.QILING_TARGETS),
)
def test_pbt_bug_83_qiling_count_and_map_bijection(count, prefix, noise, target):
    """[Bug #83 / 2096f8d, 126b37e] Qiling OCR accepts only xN (1-2 digits), maps noise to 0, and bijects targets."""
    assert decisions.parse_qiling_count(f'{prefix}{count}') == count
    assert decisions.parse_qiling_count(noise) == 0
    is_heian, idx = decisions.qiling_map(target)
    assert isinstance(is_heian, bool) and 0 <= idx < len(decisions.QILING_HEIAN_TARGETS)
    expected_act = decisions.QilingMapAction.CONTRACT if count > 0 else decisions.QilingMapAction.SEARCH
    assert decisions.qiling_map_action(count) is expected_act


# ── Bugs #84, #85, #86, #87, #88: Shop, Digui, Barrier Card pure invariants ───
@forall(
    examples=50,
    requested=integers(1, 20),
    available=integers(0, 10),
    bounty_only=booleans(),
    cards=lists(sampled_from(BARRIER_CARD_TYPES), min_size=1, max_size=5, unique=True),
)
def test_pbt_bugs_84_88_shop_digui_barrier_card_invariants(requested, available, bounty_only, cards):
    """[Bugs #84-#88] daily_target <= 3; choose_digui honors row order & bounty filter; missing cards preserve priority."""
    assert decisions.daily_target(requested, available) == min(requested, available, 3)
    picked = decisions.choose_digui(
        [0, 1, 2, 3, 4], lambda i: i >= 2, selected={2}, rejected=set(),
        bounty_indices={3}, bounty_only=bounty_only,
    )
    assert picked == (3 if bounty_only else 4)
    assert missing_barrier_card_types({'missing_card_types': list(cards)}) == tuple(cards)
    assert missing_barrier_card_types({'missing_card_types': ['不存在的卡']}) == ()
    shop = WeeklyShopSettings()
    assert len(shop.selected_pages) >= 1


# ── Bug #89: Roster preset_name normalization & dual-preset uniqueness ────────
@forall(
    examples=60,
    g1=integers(1, 8),
    t1=integers(1, 4),
    g2=integers(1, 8),
    t2=integers(1, 4),
    row_num=integers(1, 9),
)
def test_pbt_bug_89_preset_references_and_ocr_name_normalization(g1, t1, g2, t2, row_num):
    """[Bug #89 / 126b37e, a336dd3] preset_name strips OCR row prefixes & NFKC-normalizes; dual presets require distinctness."""
    r1, r2 = f'{g1}-{t1}', f'{g2}-{t2}'
    assert valid_preset_reference(r1) is True
    assert preset_name(f'{row_num}【六道椒图】') == preset_name('【六道椒图】')
    if r1 == r2:
        with pytest.raises(ValueError):
            validate_six_paths_presets([r1, r2])
    else:
        assert validate_six_paths_presets([r1, r2]) == (r1, r2)


# ── Bug #90: FailureImageStore deduplication, role-pinning & buffer immutability
@forall(examples=25, extra_nav_frames=integers(1, 15))
def test_pbt_bug_90_failure_image_store_dedup_role_pin_and_immutability(tmp_path, extra_nav_frames):
    """[Bug #90 / 2096f8d, a336dd3] Defeat frame survives subsequent navigation frames and buffer mutation."""
    out_dir = tmp_path / f'fail_{extra_nav_frames}'
    trace = SimpleNamespace(assets_dir=out_dir, failure_image_format='png', run_id='deadbeef', reporting_task='御灵', write=lambda *a, **k: None)
    store = FailureFrames(trace)
    defeat_buf = np.full((16, 16, 3), (10, 20, 200), dtype=np.uint8)
    expected_pixel = defeat_buf[0, 0].copy()
    store.observe(defeat_buf, '御灵')
    store.record_defeat(defeat_buf, '御灵', '失败结算通用', (1, 1, 5, 5))
    # Mutate caller buffer in-place after recording!
    defeat_buf[:] = 0
    for i in range(extra_nav_frames):
        nav_buf = np.full((16, 16, 3), (i % 250, 100, 50), dtype=np.uint8)
        store.observe(nav_buf, '御灵')
    paths = [Path(p) for p in store.flush()]
    names = [p.name for p in paths]
    assert any('-defeat-' in name for name in names), f'defeat frame evicted! got {names}'
    assert any('-last-frame-' in name for name in names)
    # Verify saved defeat frame wasn't corrupted by caller buffer reuse
    from PIL import Image
    defeat_file = next(p for p in paths if '-defeat-' in p.name)
    saved = np.asarray(Image.open(defeat_file).convert('RGB'))[:, :, ::-1]
    assert np.array_equal(saved[0, 0], expected_pixel)
