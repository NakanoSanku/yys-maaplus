"""Property-based tests for Historical Bugs #1-#10 and #47-#52:
Guards, Confirmation Policy, Safety Gates, Config/Form Parity, Paths & Type Strictness.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import re
from types import SimpleNamespace

from maaplus import App, DONE, ExecutionContext, GuardResult, Tick
import pytest

from yys import guards, settings as settings_mod
from yys.cli import require_cli_approval
from yys.console.config_store import dump_toml, save_raw_toml, settings_to_dict, validate_toml_text
from yys.console.models import QueueItem, validate_schedule_retry_settings
from yys.console.paths import config_path, validate_adb_path, validate_device_id
from yys.console.safety import active_safety_warnings, approve_config, require_config_approval
from yys.console.scheduler import ScheduleManager, ScheduleRule
from yys.console.service import ConsoleService
from yys.handlers.agency import AgencyHandler
from yys.maintenance import CleanupPolicy
from yys.navigation import create_navigator, navigation_overlays
from yys.persistence import FosterDeadline, RefreshCooldown
from yys.settings import BondSettings, GuardSettings, Settings, parse_toml
from yys.tasks import ALL_TASKS, CUT_IN_KEYS, DEFAULT_CUT_IN_KEYS, find_task, validate_task_options
from yys.ui import GROUPS, locator
from yys.ui.live import LiveUI

from .fakes import FakeDevice, Frame, evidence
from .pbt import (
    booleans,
    dicts,
    floats,
    forall,
    integers,
    lists,
    one_of,
    sampled_from,
    text,
)


# ── Bug #1: Courtyard Agency forbidden-zone & consent under fault injection ──────
@forall(
    examples=30,
    duplication=integers(1, 3),
    has_one_click_btn=booleans(),
    has_completed_receipt=booleans(),
)
def test_pbt_bug_01_agency_never_touches_bulk_when_no_ready_evidence(
    duplication, has_one_click_btn, has_completed_receipt,
):
    """[Bug #1 / 2f1ffe2, 0180925, f9b4cd3] Agency must never click 一键完成 without agency screen evidence."""
    frames = []
    # Courtyard-only frames (with or without unrelated overlays) must never click agency bulk controls.
    courtyard_hits = evidence(('庭院灯笼', '加成'))
    if has_completed_receipt:
        courtyard_hits = {**courtyard_hits, **evidence(('一键每日', '获得奖励'))}
    for idx in range(duplication):
        frames.append(Frame(f'c{idx}', courtyard_hits))
    device = FakeDevice(frames, 'c0')
    nav = create_navigator(Settings())
    handler = AgencyHandler(Settings().agency, nav)
    ctx = ExecutionContext('一键完成庭院事务')
    tick = Tick(device, device.screenshot(), ctx)
    # Observing non-agency screens never emits clicks inside agency's 一键完成 area.
    forbidden = GROUPS['一键每日'].CLICK_AREAS.get('一键完成')
    handler(tick)
    for _, target in device.actions:
        if forbidden is not None:
            assert target != forbidden


# ── Bug #2: Compound dialog evidence for 不再提醒1 ──────────────────────────────
@forall(
    examples=40,
    task_name=sampled_from(tuple(guards.GENERIC_CONFIRM_TASKS)),
    include_confirm=booleans(),
)
def test_pbt_bug_02_lone_bu_zai_ti_xing_never_clicks(task_name, include_confirm):
    """[Bug #2 / 0180925, 91a22f9] 不再提醒1 alone (e.g. agency '!' icon) must never be clicked without 确定."""
    pairs = [('battle_reminder_dialog', '单人挑战_不再提醒1')]
    if include_confirm:
        pairs.append(('battle_reminder_dialog', '单人挑战_确定'))
    device = FakeDevice([Frame('f', evidence(*pairs))], 'f')
    tick = Tick(device, device.screenshot(), ExecutionContext(task_name))
    res = guards.popup_guard(tick)
    if include_confirm:
        assert res is GuardResult.HANDLED
        assert len(device.actions) == 1
    else:
        assert res is GuardResult.IGNORE
        assert device.actions == []


# ── Bug #3: Default-deny confirmation policy partition & arbitrary task names ───
@forall(
    examples=60,
    random_name=text(min_size=0, max_size=24),
    reminder_variant=sampled_from(('单人挑战_不再提醒1', '单人挑战_不再提醒2')),
)
def test_pbt_bug_03_default_deny_generic_confirm(random_name, reminder_variant):
    """[Bug #3 / 91a22f9] Generic confirm partitions ALL_TASKS and denies every unlisted/random task name."""
    all_names = {t.name for t in ALL_TASKS}
    assert guards.GENERIC_CONFIRM_TASKS.isdisjoint(guards.OWN_CONFIRM_TASKS)
    assert guards.GENERIC_CONFIRM_TASKS | guards.OWN_CONFIRM_TASKS == all_names

    if random_name in guards.GENERIC_CONFIRM_TASKS:
        return
    pairs = [('battle_reminder_dialog', reminder_variant), ('battle_reminder_dialog', '单人挑战_确定')]
    device = FakeDevice([Frame('f', evidence(*pairs))], 'f')
    tick = Tick(device, device.screenshot(), ExecutionContext(random_name))
    assert guards.popup_guard(tick) is GuardResult.IGNORE
    assert device.actions == []


# ── Bug #4: Unexpected purchase prompts abort with 0 clicks & outrank popup_guard
@forall(
    examples=60,
    prompt_idx=integers(0, len(guards.PURCHASE_PROMPTS) - 1),
    task_name=one_of(sampled_from(tuple(t.name for t in ALL_TASKS)), text(min_size=1, max_size=12)),
    with_generic_confirm=booleans(),
)
def test_pbt_bug_04_purchase_prompts_abort_with_zero_clicks(prompt_idx, task_name, with_generic_confirm):
    """[Bug #4 / 91a22f9] Purchase prompts outside owning tasks abort with 0 clicks even alongside confirm dialogs."""
    (group, key), owners = guards.PURCHASE_PROMPTS[prompt_idx]
    if task_name in owners or not task_name.strip():
        return
    pairs = [(group, key)]
    if with_generic_confirm:
        pairs.extend([('battle_reminder_dialog', '单人挑战_不再提醒1'), ('battle_reminder_dialog', '单人挑战_确定')])
    device = FakeDevice([Frame('shop_prompt', evidence(*pairs))], 'shop_prompt')
    ran = []
    with App.from_runtime(device) as app:
        guards.register_guards(app, Settings())
        app.task(task_name, lambda t: ran.append(1) or DONE, retries=0).submit()
        app.run(interval=0, raise_on_failure=False)
    assert ran == []
    assert device.actions == []


# ── Bug #5: Content-bound approval gate + single-byte mutation + CLI/worker parity
@forall(
    examples=40,
    use_crlf=booleans(),
    use_bom=booleans(),
    mutation_char=sampled_from((' ', '\n', '#', '1', 'a')),
)
def test_pbt_bug_05_content_bound_approval_and_single_byte_invalidation(
    tmp_path, use_crlf, use_bom, mutation_char,
):
    """[Bug #5 / edd0a74 + Counterexample #5] Confirmed save passes approval (incl. CRLF/BOM); any mutation invalidates it."""
    nl = '\r\n' if use_crlf else '\n'
    raw = ('\ufeff' if use_bom else '') + f'[guards]{nl}auto_login = true{nl}restart_on_disconnect = true{nl}'
    cfg_path = tmp_path / f'cfg_{int(use_crlf)}_{int(use_bom)}.toml'
    res = save_raw_toml(cfg_path, raw, confirmed=True)
    assert res['saved'] is True
    # Re-read exactly as worker/CLI do.
    reread = cfg_path.read_text(encoding='utf-8-sig')
    parsed = parse_toml(reread, source=cfg_path)
    # Must pass BOTH console worker gate and CLI gate without --confirm-risky.
    require_config_approval(cfg_path, reread, parsed, 'solo')
    require_cli_approval(cfg_path, parsed, 'solo', confirmed=False)
    # Any 1-char edit to the saved config invalidates the receipt!
    mutated = reread + f'{mutation_char}'
    with pytest.raises(ValueError):
        require_config_approval(cfg_path, mutated, parsed, 'solo')
    # One-shot --confirm-risky on mutated file succeeds WITHOUT overwriting the receipt!
    cfg_path.write_text(mutated, encoding='utf-8', newline='\n')
    old_receipt = cfg_path.with_name(cfg_path.name + '.console-approval').read_text(encoding='utf-8')
    try:
        parsed_mut = parse_toml(mutated, source=cfg_path)
    except ValueError:
        return  # Non-TOML mutation char (e.g. '1'/'a') won't parse anyway
    require_cli_approval(cfg_path, parsed_mut, 'solo', confirmed=True)
    assert cfg_path.with_name(cfg_path.name + '.console-approval').read_text(encoding='utf-8') == old_receipt
    with pytest.raises(ValueError):
        require_cli_approval(cfg_path, parsed_mut, 'solo', confirmed=False)


# ── Bug #6: IllustrationDownloadGuard at-most-once checkbox toggle ──────────────
@forall(
    examples=50,
    appearances=lists(tuples := lists(booleans(), min_size=1, max_size=6), min_size=1, max_size=4),
)
def test_pbt_bug_06_illustration_guard_ticks_at_most_once_per_appearance(appearances):
    """[Bug #6 / 2f1ffe2] Checkbox clicked <= 1 time per dialog appearance even if unchecked keeps matching."""
    guard = guards.IllustrationDownloadGuard()
    for streak in appearances:
        checkbox_clicks = 0
        cancel_clicks = 0
        for still_unchecked in streak:
            visible = {id(LiveUI.illustration_download_title), id(LiveUI.illustration_download_cancel)}
            if still_unchecked:
                visible.add(id(LiveUI.illustration_download_unchecked))

            def make_tick(vis):
                def match(marker):
                    if id(marker) not in vis:
                        return None
                    return SimpleNamespace(
                        hit=True, __bool__=lambda: True,
                        click=lambda: nonlocal_cancel(),
                    )
                return SimpleNamespace(match=match, click_area=lambda area: nonlocal_box(area))

            def nonlocal_box(area):
                nonlocal checkbox_clicks
                assert area == guards.IllustrationDownloadGuard.CHECKBOX
                checkbox_clicks += 1
                return True

            def nonlocal_cancel():
                nonlocal cancel_clicks
                cancel_clicks += 1
                return True

            assert guard(make_tick(visible)) is GuardResult.HANDLED
        assert checkbox_clicks <= 1
        # Dialog disappears -> resets guard.ticked
        empty_tick = SimpleNamespace(match=lambda _m: None, click_area=lambda _a: False)
        assert guard(empty_tick) is GuardResult.IGNORE
        assert guard.ticked is False


# ── Bug #7: Legacy bounty checkmark specificity & invitation policy ───────────
@forall(
    examples=40,
    policy=sampled_from(('accept', 'refuse', 'jade_only')),
    jade=booleans(),
    real_popup=booleans(),
)
def test_pbt_bug_07_bounty_checkmark_and_invitation_policy(policy, jade, real_popup):
    """[Bug #7 / 2f1ffe2] Legacy bounty checkmark never triggers fatal_guard; real invitation follows policy."""
    # Accept and reject are input areas guarded by the same visual marker as the popup.
    pairs = [('结算', 'guards/悬赏封印')]
    if real_popup:
        pairs.append(('悬赏协作', '悬赏封印'))
    if jade:
        pairs.append(('悬赏协作', '勾协图色'))
    device = FakeDevice([Frame('f', evidence(*pairs))], 'f')
    tick = Tick(device, device.screenshot())
    assert guards.fatal_guard(tick) is GuardResult.IGNORE
    res = guards.invitation_guard(tick, policy)
    if not real_popup:
        assert res is GuardResult.IGNORE
        assert device.actions == []
    else:
        assert res is GuardResult.HANDLED
        expected = '悬赏封印接受' if (policy == 'accept' or (policy == 'jade_only' and jade)) else '悬赏封印拒绝'
        assert device.actions == [('f', GROUPS['悬赏协作'].CLICK_AREAS[expected])]


# ── Bug #8: Disconnected battle dialog single-ack & zero restart ──────────────
@forall(
    examples=35,
    repeat_frames=integers(1, 8),
    auto_login=booleans(),
    restart=booleans(),
)
def test_pbt_bug_08_disconnected_battle_ack_once_never_restarts(repeat_frames, auto_login, restart):
    """[Bug #8 / 2096f8d, de3b845] Disconnected battle dialog clicks at most once and never stops/starts app."""
    clock = [100.0]
    reconnect = 'battle_reconnect_dialog'
    end = evidence((reconnect, '战斗断线'), (reconnect, '战斗已结束'), (reconnect, '战斗已结束确认'))
    frames = [Frame(f'd{i}', end, after_captures=(1, f'd{i+1}' if i + 1 < repeat_frames else 'after'))
              for i in range(repeat_frames)]
    frames.append(Frame('after', {}))
    device = FakeDevice(frames, 'd0', clock)
    cfg = Settings(guards=GuardSettings(auto_login=auto_login, restart_on_disconnect=restart))
    guard = guards.RecoveryGuard(cfg)
    ctx = ExecutionContext('御灵', started_monotonic=clock[0])
    for _ in range(repeat_frames + 1):
        res = guard(Tick(device, device.screenshot(), ctx))
        assert res in (GuardResult.HANDLED, GuardResult.IGNORE)
    assert len(device.actions) == 1
    assert not any(a[0] in ('stop_app', 'start_app') for a in device.actions)
    assert ctx.state.get('battle_ended_offline') is True


# ── Bug #9: Manual hold blocks start/start_all/wrong run_id ───────────────────
@forall(
    examples=25,
    wrong_id=text(alphabet='abcdef0123456789', min_size=1, max_size=12),
)
def test_pbt_bug_09_manual_hold_blocks_unauthorized_starts(tmp_path, wrong_id):
    """[Bug #9 / 126b37e, a336dd3] Active manual hold blocks start_all, wrong manual_run_id, and survives queue clear."""
    if wrong_id == 'hold-run-1':
        return
    svc = ConsoleService(tmp_path / f'w_{wrong_id}', start_scheduler=False, discovery_runner=lambda *a, **k: None)
    try:
        svc.add_device({'id': 'd1', 'serial': 'fake1'})
        svc.enqueue('d1', task='solo', times=1)
        with svc._lock:
            svc._manual_holds['d1'] = {'run_id': 'hold-run-1', 'reason': '花合战礼盒待手动选择', 'waiting_to_start': True}
        assert svc.start_all() == []
        with pytest.raises(ValueError):
            svc.start_device('d1', manual_run_id=wrong_id)
        svc.clear_queue('d1', only_finished=True)
        assert 'd1' in svc._manual_holds
    finally:
        svc.close()


# ── Bug #10: Navigation overlay detection covers all blocking overlays ────────
@forall(
    examples=30,
    has_reward=booleans(),
    has_connecting=booleans(),
    has_loading=booleans(),
)
def test_pbt_bug_10_navigation_overlays_detects_all_blockers(has_reward, has_connecting, has_loading):
    """[Bug #10 / 2f1ffe2] Any subset of blocking overlays is surfaced by navigation_overlays()."""
    pairs = []
    expected = set()
    if has_reward:
        pairs.append(('一键每日', '获得奖励'))
        expected.add('获得奖励')
    if has_connecting:
        pairs.append(('监听游戏异常', '正在连接'))
        expected.add('正在连接')
    if has_loading:
        pairs.append(('监听游戏异常', '过场插画'))
        expected.add('过场插画')
    device = FakeDevice([Frame('f', evidence(*pairs))], 'f')
    found = set(navigation_overlays(Tick(device, device.screenshot())))
    assert expected.issubset(found)


# ── Bug #47: Frontend–backend schema bijection ────────────────────────────────
def test_pbt_bug_47_frontend_backend_cut_in_and_options_parity():
    """[Bug #47 / 5b6ed80] Frontend SchedulesView cut-in keys and Settings defaults match backend exactly."""
    root = Path(__file__).resolve().parents[1]
    sched_tsx = (root / 'console/web/src/views/SchedulesView.tsx').read_text(encoding='utf-8')
    from yys.console.task_info import task_catalog
    assert '?.supports_cut_in' in sched_tsx and '?.default_cut_in' in sched_tsx
    tasks = task_catalog()
    assert {item['key'] for item in tasks if item['supports_cut_in']} == CUT_IN_KEYS
    assert {item['key'] for item in tasks if item['default_cut_in']} == DEFAULT_CUT_IN_KEYS
    defaults = Settings()
    assert defaults.device.interval_ms == 300
    assert defaults.guards.restart_on_disconnect is True
    assert defaults.personal.strategy in settings_mod.PERSONAL_STRATEGIES
    assert defaults.exploration.fodder in settings_mod.EXPLORATION_FODDER_MODES


# ── Bugs #48 & #49: Path traversal & ADB executable allow-list fuzzing ────────
@forall(
    examples=80,
    candidate=one_of(
        text(alphabet='abc./\\:;\n\r\t -_0123456789', min_size=0, max_size=30),
        sampled_from((
            '../escape.toml', '..\\escape.toml', 'yys/cli.py', 'a.console-approval',
            'a:b.toml', '/etc/passwd', 'C:/Windows/win.ini', 'cmd.exe', 'powershell.exe',
            'adb.cmd', 'adb; echo hi', '../adb.exe', 'adb', 'tools/adb.exe',
        )),
    ),
)
def test_pbt_bugs_48_49_path_and_adb_boundaries(tmp_path, candidate):
    """[Bugs #48, #49 / 2f1ffe2] config_path confines strictly to workspace .toml; validate_adb_path allows only adb."""
    root = tmp_path.resolve()
    try:
        resolved = config_path(candidate, root)
    except (ValueError, OSError):
        pass
    else:
        assert resolved.is_relative_to(root)
        assert resolved.suffix.lower() == '.toml'
        assert ':' not in resolved.name

    try:
        adb = validate_adb_path(candidate, root)
    except (ValueError, OSError):
        pass
    else:
        if candidate == 'adb':
            assert adb == 'adb'
        else:
            p = Path(adb)
            assert p.is_relative_to(root)
            assert p.name.lower() in ('adb', 'adb.exe')


# ── Bug #50: Strict exact-type validation (no bool-as-int / truthy-string) ────
@forall(
    examples=60,
    bad_int=one_of(booleans(), sampled_from(('1', 'true', 'false', float('nan'), float('inf'), None, []))),
    bad_bool=one_of(integers(-2, 2), sampled_from(('true', 'false', '0', '1', None, []))),
)
def test_pbt_bug_50_strict_type_validation_no_bool_or_string_coercion(tmp_path, bad_int, bad_bool):
    """[Bug #50 / 2f1ffe2, 1401c1a, ddf8d6f] Exact-type checks reject bool-as-int and non-bool truthy values."""
    with pytest.raises(ValueError):
        validate_schedule_retry_settings(bad_int, 5)
    with pytest.raises(ValueError):
        validate_schedule_retry_settings(1, bad_int)
    with pytest.raises(ValueError):
        CleanupPolicy.from_dict({'images_days': bad_int})
    with pytest.raises(ValueError):
        ScheduleManager.validate_rule(ScheduleRule(
            id='r', name='r', device_id='d1', kind='daily', time_hhmm='08:00',
            weekdays=[bad_int], interval_minutes=10, target_type='task', target_key='solo',
        ))
    with pytest.raises(ValueError):
        FosterDeadline(tmp_path).save(bad_int, 'test')
    with pytest.raises(ValueError):
        RefreshCooldown(tmp_path / 'p.json').start(bad_int)
    with pytest.raises(ValueError):
        GuardSettings(auto_login=bad_bool)


# ── Bug #51: explicit_keys non-forgery & queue option allow-listing ───────────
@forall(
    examples=50,
    task_key=sampled_from(tuple(t.key for t in ALL_TASKS)),
    smuggled_key=sampled_from(('auto_summon', 'rest_s', 'auto_login', 'double_chest', 'upgrade_skill', '__evil__')),
    smuggled_val=one_of(booleans(), integers(-5, 50), text(min_size=0, max_size=8)),
)
def test_pbt_bug_51_explicit_keys_non_forgery_and_option_allowlist(task_key, smuggled_key, smuggled_val):
    """[Bug #51 / 20447c4, 2f1ffe2] replace(settings) clears explicit_keys; smuggled queue options are rejected."""
    s = parse_toml('[guards]\nauto_login = true\n', source='mem.toml')
    assert 'guards.auto_login' in s.explicit_keys
    mutated = replace(s, guards=replace(s.guards, auto_confirm_kicked=True))
    assert mutated.explicit_keys == frozenset()
    with pytest.raises(ValueError):
        validate_task_options(task_key, {smuggled_key: smuggled_val})


# ── Bug #52: TOML control-char & BOM round-trip ───────────────────────────────
@forall(
    examples=60,
    blessing=text(
        alphabet='abc春风有信\x00\x07\x08\x0b\x0c\x1b\x1f\x7f"\\\t\n\r',
        min_size=1,
        max_size=20,
    ),
)
def test_pbt_bug_52_dump_toml_always_roundtrips_through_parse_toml(tmp_path, blessing):
    """[Bug #52 + Counterexample #12] Any valid Settings string round-trips cleanly through dump_toml -> parse_toml."""
    if not blessing.strip():
        return
    cfg = Settings(bond=BondSettings(blessing_text=blessing))
    dumped = dump_toml(settings_to_dict(cfg))
    reparsed = validate_toml_text(dumped, tmp_path / 'rt.toml')
    assert reparsed.bond.blessing_text == blessing
