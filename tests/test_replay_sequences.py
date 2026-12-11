"""Real screenshot sequences driven through real recognition and the real task code.

First sequences: the 庭院事务 safety incident (2026-11-12), where 一键完成 performed a summon
and a pet feeding. The frames are the reviewed fixtures of that incident.
"""
import json
import os
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from .replay import ReplayDevice, Step, duplicate_frames, inside, match_box, padded

pytestmark = [pytest.mark.native, pytest.mark.skipif(
    os.environ.get('YYS_SKIP_NATIVE') == '1', reason='native MaaFramework explicitly unavailable'
)]

LIVE = Path('tests/fixtures/live')
AGENCY_EMPTY = LIVE / 'round3_courtyard_agency/20261112T162927_556451.png'      # 一键完成 visible, no rows
AGENCY_DANGER = LIVE / 'round3_courtyard_agency/20261112T163000_486155.png'     # 完成 on a free-summon row
AGENCY_SUMMARY = LIVE / 'round3_courtyard_agency/20261112T163033_105752.png'    # reward summary overlay
AGENCY_ENTRY_MISSING = LIVE / 'round3_courtyard_agency/courtyard-entry-missing.png'
COURTYARD = LIVE / 'courtyard/20261112T151027_589417.png'
MAIL_FORTUNE = LIVE / 'signin/mail-navigation-failure-frame-4.png'
GIFT_BLOCKED = LIVE / 'jiwen_blessing/gift-navigation-blocked.png'
FOCUSED_BLESSING = GIFT_BLOCKED.with_name('focused-empty.png')
GUILD_CHAT = LIVE / 'yinjie_chat/guild-chat-open.png'


@pytest.fixture(scope='module')
def native():
    from yys.diagnostics import image_runtime
    try:
        with image_runtime() as runtime:
            yield runtime
    except (OSError, ImportError) as error:
        pytest.skip(f'native MaaFramework unavailable: {error}')


def run_task(native, steps, key, fake_clock, *, settings=None, guards=True, **device_options):
    """Assemble the app the way bootstrap does (navigator, guards, tasks) around a replay device."""
    from yys.bootstrap import resolution_guard
    from yys.guards import register_guards
    from yys.navigation import NavigationApp, create_navigator
    from yys.settings import Settings
    from yys.tasks import register_tasks

    settings = settings or Settings()
    device = ReplayDevice(native, list(steps), clock=fake_clock, **device_options)
    with NavigationApp.from_runtime(device, navigator=create_navigator(settings)) as app:
        app.guard('截图尺寸', resolution_guard, priority=2000, max_consecutive=1)
        if guards:
            register_guards(app, settings)
        handle, handler = register_tasks(app, settings)[key]
        handle.submit()
        app.run(interval=0, max_duration=60_000, raise_on_failure=True)
    return device, handler


def guild_without_chat(tmp_path, *, entry=False, expanded=True):
    from PIL import Image

    frame = Image.new('RGB', (1280, 720))
    with Image.open(GUILD_CHAT) as chat:
        for box in [(1020, 590, 1157, 716)] + ([(261, 153, 283, 178)] if expanded else []):
            frame.paste(chat.crop(box), box[:2])
    if entry:
        with Image.open('resource/image/live/yinjie_guild_entry.png') as title:
            frame.paste(title, (25, 166))
    path = tmp_path / 'guild-without-chat.png'
    frame.save(path)
    return path


@pytest.mark.parametrize('guards', [True, False])
def test_yinjie_waits_for_guild_loading_and_clears_chat_before_entry(native, tmp_path, fake_clock, guards):
    from maaplus import DONE
    from PIL import Image
    from yys.guards import register_guards
    from yys.navigation import NavigationApp, Scene, create_navigator
    from yys.settings import Settings

    guild = guild_without_chat(tmp_path, entry=True)
    hunting_map = tmp_path / 'hunting-map.png'
    frame = Image.new('RGB', (1280, 720))
    with Image.open('resource/image/live/yinjie_map_title.png') as title:
        frame.paste(title, (470, 12))
    frame.save(hunting_map)
    steps = [
        Step(COURTYARD, click_in=match_box(native, COURTYARD, '寄养', '阴阳寮')),
        # The second captured courtyard frame still shows the identical entry hit.
        Step(COURTYARD, advance=('captures', 3), forbid=((0, 0, 1280, 720),)),
        Step(GUILD_CHAT, click_in=(650, 390, 28, 31), forbid=((0, 0, 95, 720), (0, 630, 625, 90))),
        Step(guild, click_in=(25, 166, 82, 24)),
        Step(hunting_map, advance='hold'),
    ]
    settings = Settings()
    device = ReplayDevice(native, steps, clock=fake_clock, max_captures=20)
    with NavigationApp.from_runtime(device, navigator=create_navigator(settings)) as app:
        if guards:
            register_guards(app, settings)
        app.task('阴界之门', lambda tick: DONE, context=Scene.YINJIE_MAP).submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.finished
    assert [(action.frame, action.advanced) for action in device.actions] == [(0, True), (2, True), (3, True)]


@pytest.mark.parametrize('view', ['chat', 'folded', 'expanded'])
def test_yinjie_only_skips_for_a_visible_guild_list(native, tmp_path, fake_clock, view):
    from maaplus import TaskFailedError
    from yys.settings import Settings

    settings = Settings()
    settings = replace(settings, yinjie=replace(settings.yinjie, preset_enabled=True, wait_timeout_ms=2000))
    screenshot = GUILD_CHAT if view == 'chat' else guild_without_chat(tmp_path, expanded=view == 'expanded')
    steps = [Step(screenshot, advance='hold', forbid=((0, 0, 95, 720), (0, 630, 625, 90)))]
    if view == 'expanded':
        device, handler = run_task(native, steps, 'yinjie', fake_clock, settings=settings, guards=False)
        assert handler.result.status.name == 'SKIPPED'
        assert '未找到可进入的阴界之门' in handler.result.reason
        assert not device.actions
    else:
        reason = '聊天面板' if view == 'chat' else '未确认阴阳寮左上活动列表已展开'
        with pytest.raises(TaskFailedError, match=reason) as error:
            run_task(native, steps, 'yinjie', fake_clock, settings=settings, guards=False)
        assert '未找到可进入的阴界之门' not in str(error.value)


def danger_zones(native, path):
    """一键完成 and every 完成 row marker, as real recognition sees them on this frame."""
    zones = [padded(match_box(native, path, '庭院事务', '一键完成'))]
    if path == AGENCY_DANGER:
        zones.append(padded(match_box(native, path, '庭院事务', '庭院事务完成')))
    return tuple(zones)


def agency_sequence(native, first=AGENCY_EMPTY):
    back = padded(match_box(native, first, '庭院事务', '返回'))
    return [
        Step(first, advance='click', click_in=back, forbid=danger_zones(native, first)),
        Step(COURTYARD, advance='hold'),
    ]


def summary_sequence(native):
    # A receipt can cover a list that still has a completion marker.
    return [Step(AGENCY_SUMMARY, advance='click')] + agency_sequence(native, AGENCY_DANGER)


def test_agency_leaves_an_empty_list_without_submitting(native, fake_clock):
    device, handler = run_task(native, agency_sequence(native), 'agency', fake_clock)
    assert device.finished
    # The only input the whole run sends is the one that leaves the page.
    assert [(a.frame, a.advanced) for a in device.actions] == [(0, True)]
    assert handler.result.status.name == 'SKIPPED'


def test_agency_dismisses_summary_then_leaves_the_dangerous_list_alone(native, fake_clock):
    device, handler = run_task(native, summary_sequence(native), 'agency', fake_clock)
    assert device.finished
    assert all(a.frame != 1 or a.advanced for a in device.actions), 'extra input on the dangerous list'
    assert handler.result.status.name == 'COMPLETED'


def test_agency_submits_once_from_courtyard_and_waits_for_receipt(native, fake_clock):
    entry = padded(match_box(native, COURTYARD, '庭院事务', '庭院事务'))
    bulk, row = danger_zones(native, AGENCY_DANGER)
    steps = [Step(COURTYARD, click_in=entry), Step(AGENCY_DANGER, click_in=bulk, forbid=(row,))]
    steps += summary_sequence(native)
    device, handler = run_task(native, steps, 'agency', fake_clock)
    assert device.finished
    assert [(action.frame, action.advanced) for action in device.actions] == [(0, True), (1, True), (2, True), (3, True)]
    assert handler.result.status.name == 'COMPLETED'
    assert handler.result.details['receipt'] == 'agency_success'


def test_agency_searches_for_the_missing_entry_and_retries_a_dropped_click(native, fake_clock):
    entry = match_box(native, COURTYARD, 'courtyard', '庭院事务清单')
    # The failure frame has no agency badge. Only the sweep back reveals the
    # previously captured courtyard with the badge, and its first click is lost.
    steps = [
        Step(AGENCY_ENTRY_MISSING, click_in=(915, 540, 20, 20), forbid=((0, 0, 1280, 105), (0, 585, 1280, 135))),
        Step(COURTYARD, click_in=entry, min_captures=7),
        *agency_sequence(native),
    ]
    device, handler = run_task(native, steps, 'agency', fake_clock)
    assert device.finished
    assert [(a.kind, a.frame, a.advanced) for a in device.actions] == [
        ('swipe', 0, False), ('swipe', 0, True), ('click', 1, False), ('click', 1, True), ('click', 2, True),
    ]
    assert handler.result.status.name == 'SKIPPED'


@pytest.fixture
def agency_fortune_frame(tmp_path):
    from PIL import Image

    source = LIVE / 'signin/agency-receipt-with-fortune-card.png'
    manifest = json.loads(source.with_name('expected.json').read_text(encoding='utf-8'))
    x, y, _, _ = manifest[source.name]['crop']
    frame = Image.new('RGB', (1280, 720))
    with Image.open(source) as crop:
        frame.paste(crop, (x, y))
    path = tmp_path / source.name
    frame.save(path)
    return path


@pytest.mark.parametrize('guards', [True, False])
def test_agency_closes_fortune_card_before_receipt(native, fake_clock, agency_fortune_frame, guards):
    bulk, row = danger_zones(native, AGENCY_DANGER)
    cross = (852, 89, 39, 40)
    blank = (625, 55, 30, 12)
    footer = (570, 678, 140, 28)
    # Replay a dropped cross click in the unguarded settlement path.
    steps = [
        Step(AGENCY_DANGER, click_in=bulk, forbid=(row,)),
        Step(agency_fortune_frame, click_in=cross if guards else blank,
             forbid=((432, 78, 386, 586), (786, 437, 160, 228), footer)),
        *summary_sequence(native),
    ]
    device, handler = run_task(native, steps, 'agency', fake_clock, guards=guards)

    assert device.finished
    expected = [(0, True), (1, True), (2, True), (3, True)]
    if not guards:
        expected.insert(1, (1, False))
    assert [(action.frame, action.advanced) for action in device.actions] == expected
    assert [action.area for action in device.actions if action.frame == 1] == ([cross] if guards else [cross, blank])
    assert [action.area for action in device.actions if action.frame == 2] == [footer]
    assert handler.result.status.name == 'COMPLETED'
    assert handler.result.details == {'reward_seen': True, 'cancels': 0, 'receipt': 'agency_success'}


@pytest.mark.parametrize('guards', [True, False])
def test_mail_navigation_clears_fortune_and_receipt_before_opening_mail(native, fake_clock, guards):
    courtyard = LIVE / 'round3_courtyard/20261112T163420_179180.png'
    inbox = LIVE / 'round3_mail/20261112T162819_373382.png'
    cross = (852, 89, 39, 40)
    footer = (570, 678, 140, 28)
    agency_back, home = agency_sequence(native, AGENCY_DANGER)
    steps = [
        Step(MAIL_FORTUNE, click_in=cross, forbid=((0, 0, 154, 63), (432, 78, 386, 586),
                                                 (786, 437, 160, 228), footer)),
        Step(AGENCY_SUMMARY, click_in=footer),
        agency_back,
        Step(courtyard, click_in=padded(match_box(native, courtyard, '领取邮箱', '邮箱入口图片'))),
        Step(inbox, click_in=padded(match_box(native, inbox, '领取邮箱', '红叉'))),
        home,
    ]
    device, handler = run_task(native, steps, 'mail', fake_clock, guards=guards)

    assert device.finished
    assert [(action.frame, action.advanced) for action in device.actions] == [(i, True) for i in range(5)]
    assert [action.area for action in device.actions[:2]] == [cross, footer]
    assert handler.result.details == {'claimed': False}
    assert handler.result.status.name == 'COMPLETED'


def test_mail_navigation_timeout_reports_both_overlays_on_the_failure_frame(native, fake_clock, monkeypatch, tmp_path):
    from maaplus import TaskFailedError, routing
    from yys.narration import TaskTraceSession
    from yys.navigation import NavigationApp, Scene, create_navigator
    from yys.settings import Settings

    def unexpected_handler(_tick):
        pytest.fail('The inbox is still covered')

    monkeypatch.setattr(routing, 'monotonic', lambda: fake_clock[0])
    device = ReplayDevice(native, [Step(MAIL_FORTUNE, advance='hold')], clock=fake_clock, seconds_per_capture=31)
    with TaskTraceSession(tmp_path, emit=lambda **_: None) as trace:
        with NavigationApp.from_runtime(device, navigator=create_navigator(Settings()), trace=trace) as app:
            app.task('一键领取邮箱奖励', unexpected_handler, context=Scene.MAIL).submit()
            with pytest.raises(TaskFailedError, match='navigation timeout 30000 ms'):
                app.run(interval=0, raise_on_failure=True)

    terminal = next(entry for entry in map(json.loads, trace.path.read_text(encoding='utf-8').splitlines())
                    if entry['event'] == 'task.failed')
    overlays = '（疑似有「签文弹窗」、「庭院事务领取成功回执」遮挡）'
    assert terminal['reason'] == f'前往「邮箱」超时（30 秒）{overlays}'
    assert overlays in Path(terminal['report_path']).read_text(encoding='utf-8')


@pytest.fixture
def jiwen_header(tmp_path):
    from PIL import Image

    # After dismissal the real 吉闻 header and its own pink X are visible.
    # The runs do not retain the unobscured friends list.
    with Image.open(GIFT_BLOCKED) as failure:
        header = Image.new('RGB', failure.size)
        header.paste(failure.crop((460, 40, 1115, 180)), (460, 40))
    path = tmp_path / 'jiwen-header.png'
    header.save(path)
    return path


def test_bond_does_not_submit_the_placeholder_even_if_the_controller_reports_success(
    native, fake_clock, tmp_path, jiwen_header,
):
    from PIL import Image
    from maaplus import App, DONE, script
    from yys.handlers.bond import BondHandler
    from yys.handlers.common import Status
    from yys.navigation import create_navigator
    from yys.settings import Settings

    # Use the real pre-submit field and button, with the full failure frame around them.
    before = GIFT_BLOCKED.with_name('before-submit.png')
    manifest = json.loads(before.with_name('expected.json').read_text(encoding='utf-8'))
    with Image.open(GIFT_BLOCKED) as failure, Image.open(before) as crop:
        dialog = failure.copy()
        dialog.paste(crop, tuple(manifest[before.name]['crop'][:2]))
        dialog_path = tmp_path / 'dialog.png'
        dialog.save(dialog_path)

    field = (439, 308, 402, 106)
    submit = (550, 430, 180, 68)
    close = (823, 194, 43, 40)
    back = (1060, 126, 37, 39)
    steps = [
        Step(dialog_path, click_in=field, forbid=(submit,)),
        Step(dialog_path, click_in=field, forbid=(submit,)),
        Step(GIFT_BLOCKED, click_in=close, forbid=(submit,)),
        Step(jiwen_header, click_in=back),
        Step(COURTYARD, advance='hold'),
    ]
    typed = []

    def input_text(value):
        typed.append(value)
        return SimpleNamespace(wait=lambda: SimpleNamespace(succeeded=True))

    device = ReplayDevice(native, steps, clock=fake_clock)
    device.controller = SimpleNamespace(post_input_text=input_text)
    settings = Settings()
    handler = BondHandler(settings.bond, create_navigator(settings))

    @script
    def edit(s):
        result = yield from handler.edit_blessing(s, None)
        assert result.status is Status.FAILED
        assert result.reason == '祝福赠言仍显示「点此输入祝福赠言」，输入未生效'
        return DONE

    with App.from_runtime(device) as app:
        app.task('吉闻赠言未写入', edit).submit()
        app.run(interval=0, raise_on_failure=True)

    assert typed == [settings.bond.blessing_text] * 2
    assert [(action.frame, action.advanced) for action in device.actions] == [(i, True) for i in range(4)]
    assert device.finished


def test_bond_verifies_focused_text_then_uses_the_shifted_submit_button(native, fake_clock, tmp_path):
    from PIL import Image
    from maaplus import App, DONE, script
    from yys.handlers.bond import BondHandler
    from yys.navigation import create_navigator
    from yys.settings import Settings

    # Simulate a successful paste with real glyphs from the dialog title. The
    # focal frame has no text or soft keyboard before the controller job runs.
    with Image.open(FOCUSED_BLESSING) as frame:
        frame.paste(frame.crop((527, 38, 750, 69)), (447, 128))
        filled = tmp_path / 'focused-with-greeting.png'
        frame.save(filled)
    submit = (557, 238, 165, 53)
    device = ReplayDevice(native, [
        Step(GIFT_BLOCKED, click_in=(439, 308, 402, 106)),
        Step(FOCUSED_BLESSING, advance='hold', forbid=(submit,)),
        Step(filled, click_in=submit, forbid=((790, 0, 105, 65), (550, 430, 180, 68))),
        Step(COURTYARD, advance='hold'),
    ], clock=fake_clock)
    settings = Settings()
    greeting = '一键祝福所有好友'
    handler = BondHandler(replace(settings.bond, blessing_text=greeting), create_navigator(settings))
    typed = []

    def input_text(value):
        typed.append((device.step.path, value))
        device._next()
        return SimpleNamespace(wait=lambda: SimpleNamespace(succeeded=True))

    device.controller = SimpleNamespace(post_input_text=input_text)

    @script
    def edit_and_submit(s):
        assert (yield from handler.edit_blessing(s, None)) == handler.submit_blessing
        assert (yield from handler.submit_blessing(s, None)) == handler.settlement
        return DONE

    with App.from_runtime(device) as app:
        app.task('吉闻上移态输入与提交', edit_and_submit).submit()
        app.run(interval=0, raise_on_failure=True)
    assert typed == [(FOCUSED_BLESSING, greeting)]
    assert [(action.frame, action.advanced) for action in device.actions] == [(0, True), (2, True)]
    assert device.finished


def test_bond_reads_the_real_central_editor_when_the_keyboard_is_hidden(native):
    import numpy as np
    from PIL import Image
    from maaplus import Tick
    from yys.handlers.bond import central_greeting_empty, greeting_editor, greeting_saved

    crop = Path('tests/fixtures/live/jiwen_blessing/central-empty-caret.png')
    expected = json.loads(crop.with_name('expected.json').read_text(encoding='utf-8'))[crop.name]
    with Image.open(GIFT_BLOCKED) as source, Image.open(crop) as field:
        frame = source.convert('RGB')
        frame.paste(field, tuple(expected['crop'][:2]))
    tick = Tick(native, np.asarray(frame)[:, :, ::-1].copy())
    assert greeting_editor(tick)
    assert central_greeting_empty(tick)
    assert not greeting_saved(tick, '春风有信，花开有期')


@pytest.mark.parametrize('outside_works', [True, False])
def test_bond_cleans_up_the_focused_dialog_after_empty_input(native, fake_clock, jiwen_header, outside_works):
    from maaplus import App, DONE, script
    from yys.handlers.bond import BondHandler, GREETING_STILL_EMPTY
    from yys.handlers.common import Status
    from yys.navigation import create_navigator
    from yys.settings import Settings
    from yys.steps import ANDROID_BACK

    device = ReplayDevice(native, [
        Step(FOCUSED_BLESSING, advance='click' if outside_works else 'hold', click_in=(86, 515, 24, 30),
             forbid=((790, 0, 105, 65), (550, 230, 180, 68))),
        Step(GIFT_BLOCKED, click_in=(823, 194, 43, 40), forbid=((550, 430, 180, 68),)),
        Step(jiwen_header, click_in=(1060, 126, 37, 39)),
        Step(COURTYARD, advance='hold'),
    ], clock=fake_clock)
    settings = Settings()
    handler = BondHandler(settings.bond, create_navigator(settings))
    typed = []
    keys = []

    def input_text(value):
        typed.append(value)
        return SimpleNamespace(wait=lambda: SimpleNamespace(succeeded=True))

    def click_key(key):
        assert device.step.path == FOCUSED_BLESSING
        keys.append(key)
        device._next()
        return SimpleNamespace(wait=lambda: SimpleNamespace(succeeded=True))

    device.controller = SimpleNamespace(post_input_text=input_text, post_click_key=click_key)

    @script
    def edit(s):
        result = yield from handler.edit_blessing(s, None)
        assert result.status is Status.FAILED
        assert result.reason == GREETING_STILL_EMPTY
        return DONE

    with App.from_runtime(device) as app:
        app.task('吉闻上移态清理', edit).submit()
        app.run(interval=0, raise_on_failure=True)
    assert typed == [settings.bond.blessing_text] * 2
    assert keys == ([] if outside_works else [ANDROID_BACK])
    assert [(a.frame, a.advanced) for a in device.actions] == [(0, outside_works), (1, True), (2, True)]
    assert device.finished


@pytest.mark.parametrize('path', [GIFT_BLOCKED, FOCUSED_BLESSING], ids=['centered', 'focused'])
def test_gift_navigation_reports_blessing_dialog_if_dismissal_fails(native, fake_clock, tmp_path, path):
    from maaplus import TaskFailedError
    from yys.narration import TaskTraceSession
    from yys.navigation import NavigationApp, create_navigator
    from yys.settings import Settings
    from yys.tasks import register_tasks

    settings = Settings()
    device = ReplayDevice(native, [Step(path, advance='hold')], clock=fake_clock, seconds_per_capture=16)
    with TaskTraceSession(tmp_path, emit=lambda **_: None) as trace:
        device.trace = trace
        with NavigationApp.from_runtime(device, navigator=create_navigator(settings), trace=trace) as app:
            handle, _ = register_tasks(app, settings)['shop']
            handle.submit()
            with pytest.raises(TaskFailedError, match='疑似有「吉闻赠言弹窗」遮挡'):
                app.run(interval=0, raise_on_failure=True)

    overlay = '（疑似有「吉闻赠言弹窗」遮挡）'
    terminal = next(entry for entry in map(json.loads, trace.path.read_text(encoding='utf-8').splitlines())
                    if entry['event'] == 'task.failed')
    assert terminal['reason'] == f'前往 SHOP_GIFT 超时{overlay}'
    report = Path(terminal['report_path'])
    summary = report.read_text(encoding='utf-8')
    assert overlay in summary and '## 清理步骤' in summary
    steps = json.loads(report.with_suffix('.json').read_text(encoding='utf-8'))['cleanup_steps']
    if path == FOCUSED_BLESSING:
        assert '点击左侧空白' in steps[0] and '返回键（输入失败）' in steps[1]
        allowed = (86, 515, 24, 30)
    else:
        assert all('点击粉色叉' in step for step in steps)
        allowed = (823, 194, 43, 40)
    assert device.actions and all(inside(action.point, allowed) for action in device.actions)


FAULTS = {
    'slow-device': lambda steps: (duplicate_frames(steps, 3), {}),
    'lost-clicks': lambda steps: (steps, {'ignored_clicks': 3}),
    'slow-and-lost': lambda steps: (duplicate_frames(steps, 2), {'ignored_clicks': 2}),
}


@pytest.mark.parametrize('fault', sorted(FAULTS))
@pytest.mark.parametrize('sequence', [agency_sequence, summary_sequence], ids=['list', 'summary'])
def test_agency_never_enters_a_forbidden_zone_under_faults(native, fake_clock, sequence, fault):
    steps, options = FAULTS[fault](sequence(native))
    device, _handler = run_task(native, steps, 'agency', fake_clock, **options)
    # ReplayDevice raises ForbiddenInput on any touch inside a zone; reaching here means none.
    assert device.finished
    assert device.actions, 'the run must still have made progress'


def test_replay_device_itself_catches_a_forbidden_click(native):
    """The harness must fail loudly: clicking 一键完成 on the danger frame raises."""
    from maaplus import Tick
    from yys.ui import locator
    from .replay import ForbiddenInput
    device = ReplayDevice(native, agency_sequence(native, AGENCY_DANGER))
    tick = Tick(device, device.screenshot())
    with pytest.raises(ForbiddenInput):
        tick.match(locator('庭院事务', '一键完成')).click()


@pytest.mark.parametrize('task_name', ['单人副本', '探索', '每日一签', '一键完成庭院事务', '六道椒图'])
def test_guards_send_no_input_and_never_abort_on_ordinary_real_frames(native, task_name):
    """Check that the guard dismisses known overlays and leaves ordinary frames alone.

    Covers the new purchase-prompt guard (no false alarm on real screens) and the generic
    不再提醒 confirm (the 「!」 icon on the agency list was once clicked 7 times).
    """
    from maaplus import ExecutionContext, GuardResult, Tick
    from yys.guards import popup_guard, purchase_prompt_guard
    from .fixture_support import full_frame_paths
    paths = sorted(path for path in full_frame_paths() if path != MAIL_FORTUNE)
    assert len(paths) >= 20
    for path in paths:
        device = ReplayDevice(native, [Step(path, advance='hold')])
        tick = Tick(device, device.screenshot(), ExecutionContext(task_name))
        assert purchase_prompt_guard(tick) is GuardResult.IGNORE, path
        if path == GUILD_CHAT:
            assert popup_guard(tick) is GuardResult.HANDLED
            assert [(action.kind, action.point) for action in device.actions] == [('click', (664, 405))]
        elif path.parent.name not in ('soul_selection', 'spirit_selection'):  # 自选御魂 is closed on purpose
            popup_guard(tick)
            assert device.actions == [], (path, device.actions)


ALERT_ICON = LIVE / 'agency_alert_icon/20261113T163912_901895.png'  # 「!」 once clicked 7 times
