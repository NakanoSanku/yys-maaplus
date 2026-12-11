from dataclasses import replace
from types import SimpleNamespace
import pytest
from maaplus import App, DONE, GuardResult, TaskFailedError, Tick, script
from maaplus.task import ExecutionContext
from yys.settings import Settings
from yys.steps import Outcome
from yys.presets import apply, apply_preset_souls, choose_numbered_preset, offset, preset_label
from yys.handlers.qiling import summon
from yys.handlers.qiling import CaptureHook
from yys.handlers.dungeon import challenge, fight, Phase
from yys.guards import register_guards
from yys.guards import team_dialog_guard
from yys.ui import locator
from .fakes import FakeDevice, Frame, evidence


def test_dungeon_does_not_retry_a_challenge_closed_by_the_disconnect_dialog(fake_clock):
    group, key = '秘闻副本', '秘闻挑战'
    page = evidence((group, key))
    reconnect = 'battle_reconnect_dialog'
    dialog = evidence((reconnect, '战斗断线'), (reconnect, '战斗已结束'), (reconnect, '战斗已结束确认'))
    device = FakeDevice([Frame('challenge', page, 'offline'), Frame('offline', dialog, 'returned'),
                         Frame('returned', page)], 'challenge', fake_clock)
    settings = Settings()
    results = []

    @script
    def run(s):
        results.append((yield from fight(s, settings.secret, page=lambda tick: tick.match(locator(group, key)),
                                        start=lambda session: challenge(session, group, (key,)),
                                        success=('通用达摩奖励',))))
        return DONE

    with App.from_runtime(device) as app:
        register_guards(app, settings)
        app.task('秘闻副本', run).submit()
        app.run(interval=0, raise_on_failure=True)
    result, = results
    assert result.outcome is Outcome.NONE and result.entered and result.attempts == 1
    assert '返回挑战页后未见结算' in result.reason
    assert [name for name, _ in device.actions] == ['challenge', 'offline']


def test_dungeon_records_battle_on_the_first_frame_with_the_automatic_hud(fake_clock):
    frame = Frame('battle', evidence(('battle', '自动战斗_战斗界面鬼火8')))
    device = FakeDevice([frame], frame.name, fake_clock)
    context = ExecutionContext('契灵探查')
    session = SimpleNamespace(tick=Tick(device, device.screenshot(), context))
    loop = fight(session, Settings().qiling, page=lambda _: False, start=None, success=())
    next(loop)
    assert context.state['battle_phase'] == 'BATTLE'
    assert not device.actions


@pytest.mark.parametrize('interrupted', [False, True])
def test_buff_close_requires_all_requested_labels_to_disappear_on_one_frame(fake_clock, interrupted):
    from yys.steps import BuffRowsUI, ROWS, switch_buffs

    first = id(locator('加成管理', '觉醒加成'))
    second = id(locator('加成管理', '御魂加成'))
    first_hit = {first: (356, 134, 90, 25)}
    second_hit = {second: (356, 207, 90, 25)}
    panel = {**first_hit, **second_hit, id(BuffRowsUI.ON_0): ROWS[0][2], id(BuffRowsUI.ON_1): ROWS[1][2]}
    if interrupted:
        # The first label disappears as the second becomes visible at the shared deadline.
        close_frames = [Frame('closing', first_hit, after_captures=(2, 'still-open')), Frame('still-open', second_hit)]
    else:
        close_frames = [Frame('closing', second_hit, after_captures=(1, 'first-reappears')),
                        Frame('first-reappears', first_hit, after_captures=(1, 'closed')), Frame('closed')]
    device = FakeDevice([Frame('panel', panel, 'closing'), *close_frames], 'panel', fake_clock)

    @script
    def run(s):
        yield from switch_buffs(s, ('觉醒加成', '御魂加成'), True, timeout=1000)
        return DONE

    with App.from_runtime(device) as app:
        app.task('加成切换', run).submit()
        if interrupted:
            with pytest.raises(TaskFailedError, match='未确认加成面板已关闭'):
                app.run(interval=0, raise_on_failure=True)
        else:
            app.run(interval=0, raise_on_failure=True)
            assert device.current == 'closed'

    assert device.captures == 4
    assert [name for name, _ in device.actions] == ['panel']


def test_preset_group_soul_confirm_team_deploy_sequence(fake_clock, monkeypatch):
    monkeypatch.setattr('yys.presets.numbered_teams_at_top', lambda tick, _: tick.image['frame'] in ('rows', 'team'))
    panel = evidence(('预设阵容', '预设滑块'), ('preset', '地鬼预设滑块')) | {
        id(locator('preset', '预设轨道底角')): (926, 448, 20, 16),
    }
    group = panel | {id(locator('preset', '地鬼选中小组边框')): (411, 510, 25, 25)}
    team = group | {id(locator('preset', '地鬼选中队伍边框')): (534, 448, 17, 26),
                    id(locator('preset', '地鬼御魂快捷更换')): (880, 457, 29, 29)}
    frames = [Frame('entry', evidence(('预设阵容', '地鬼预设')), 'panel'),
              Frame('panel', panel, 'top'), Frame('top', panel, 'group'),
              Frame('group', group, 'rows'), Frame('rows', group, 'team'),
              Frame('team', team, 'confirm'),
              Frame('confirm', evidence(('预设阵容', '更换确定'), ('preset_confirm', '更换预设御魂')), 'applying'),
              Frame('applying', panel, 'confirm', after_captures=(3, 'applied')),
              Frame('applied', panel, 'verified'),
              Frame('verified', {**panel, **evidence(('preset', '地鬼出战'), ('preset', '预设御魂已使用'))}, 'done'),
              Frame('done', evidence(('preset', '预设出战成功')))]
    device = FakeDevice(frames, 'entry', fake_clock)
    results = []
    @script
    def run(s):
        results.append((yield from apply(s, '8-4')))
        return DONE
    with App.from_runtime(device) as app:
        app.task('preset', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert results == [True]
    assert [name for name, _ in device.actions] == [
        'entry', 'panel', 'top', 'group', 'rows', 'team', 'confirm', 'applied', 'verified',
    ]
    assert offset((417, 167, 515, 206), (934,192,25,26)) == (427,177,98,39)


def test_preset_contract_confirmation_can_lead_directly_to_gear_confirmation(fake_clock):
    panel = evidence(('preset', '预设滑块'))
    contract = panel | evidence(('preset_confirm', '契灵替换'), ('preset_confirm', '契灵替换确定'))
    gear = panel | evidence(('preset_confirm', '更换预设御魂'), ('preset_confirm', '更换确定'))
    received = panel | evidence(('preset', '预设御魂已使用'))
    device = FakeDevice([Frame('picker', panel, 'contract'), Frame('contract', contract, 'gear'),
                         Frame('gear', gear, 'received'), Frame('received', received)], 'picker', fake_clock)

    @script
    def run(s):
        yield from apply_preset_souls(s, (874, 163, 29, 29), '御魂/业原火')
        return DONE

    with App.from_runtime(device) as app:
        app.task('换装', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert [name for name, _ in device.actions] == ['picker', 'contract', 'gear']


def test_preset_observes_a_brief_receipt_after_returning_to_the_panel(fake_clock):
    panel = evidence(('preset', '预设滑块'))
    gear = panel | evidence(('preset_confirm', '更换预设御魂'), ('preset_confirm', '更换确定'))
    received = panel | evidence(('preset', '预设御魂已使用'))
    device = FakeDevice([
        Frame('picker', panel, 'gear'),
        Frame('gear', gear, 'applying'),
        Frame('applying', panel, after_captures=(1, 'old-confirmation')),
        Frame('old-confirmation', gear, after_captures=(1, 'receipt')),
        Frame('receipt', received, after_captures=(1, 'settled')),
        Frame('settled', panel),
    ], 'picker', fake_clock)

    @script
    def run(s):
        yield from apply_preset_souls(s, (874, 163, 29, 29), '御魂/业原火')
        return DONE

    with App.from_runtime(device) as app:
        app.task('换装', run).submit()
        app.run(interval=0, raise_on_failure=True)

    assert device.current == 'receipt'
    assert device.captures == 5
    assert [name for name, _ in device.actions] == ['picker', 'gear']


def test_stale_preset_toast_does_not_count_for_the_next_team(fake_clock):
    panel = evidence(('preset', '预设滑块'))
    toast = panel | evidence(('preset', '预设御魂已使用'))
    device = FakeDevice([Frame('old_toast', toast, after_captures=(3, 'picker')),
                         Frame('picker', panel, 'new_toast'), Frame('new_toast', toast)], 'old_toast', fake_clock)

    @script
    def run(s):
        yield from apply_preset_souls(s, (874, 163, 29, 29), '御魂/业原火')
        return DONE

    with App.from_runtime(device) as app:
        app.task('换装', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.actions == [('picker', (874, 163, 29, 29))]


def test_preset_reports_missing_saved_souls_without_deploying(fake_clock):
    panel = evidence(('preset', '预设滑块'), ('preset', '出战'))
    rejected = panel | evidence(('preset', '预设御魂未保存'))
    device = FakeDevice([Frame('picker', panel, 'rejected'), Frame('rejected', rejected)], 'picker', fake_clock)

    @script
    def run(s):
        yield from apply_preset_souls(s, (886, 282, 29, 29), '契灵/火灵')
        return DONE

    with App.from_runtime(device) as app:
        app.task('换装', run).submit()
        with pytest.raises(TaskFailedError, match='尚未保存全队式神的预设御魂'):
            app.run(interval=0, raise_on_failure=True)
    assert device.actions == [('picker', (886, 282, 29, 29))]


@pytest.mark.parametrize(('samples', 'capture'), [
    ((12, 12), 3),      # moved and settled on the next frame
    ((12, 24), 4),      # still moving
    ((0, 0), 4),        # swipe did not visibly change the list
])
def test_preset_search_reads_rows_early_only_after_the_list_moves_and_settles(samples, capture, fake_clock):
    import numpy as np
    from yys.presets import find_preset_label

    panel = evidence(('preset', '预设滑块'))
    key = id(locator('preset', '预设队名'))
    target = (592, 293, 96, 24)
    visible = {**panel, key: {'box': target, 'text': '【目标预设】'}}
    frames = [Frame('picker', panel, 'first'), Frame('first', visible, after_captures=(1, 'second')),
              Frame('second', visible, after_captures=(1, 'last')), Frame('last', visible)]
    images = {frame.name: np.full((720, 1280, 3), value, dtype=np.uint8)
              for frame, value in zip(frames, (0, *samples, 36))}

    class CapturedDevice(FakeDevice):
        def screenshot(self):
            self.observed = super().screenshot()
            return images[self.current]

        def match(self, marker, image, **kwargs):
            return super().match(marker, self.observed, **kwargs)

    device = CapturedDevice(frames, 'picker', fake_clock)

    @script
    def run(s):
        assert (yield from find_preset_label(s, '预设队名', '目标预设', scrolls=10)) == target
        return DONE

    with App.from_runtime(device) as app:
        app.task('预设搜索', run).submit()
        app.run(interval=0, raise_on_failure=True)

    assert device.captures == capture
    assert [name for name, _ in device.actions] == ['picker']


@pytest.mark.parametrize(('same_badge', 'same_rows'), [(True, True), (False, True), (True, False)])
def test_named_preset_skips_the_upward_scan_only_at_a_stable_top(same_badge, same_rows, monkeypatch, fake_clock):
    import numpy as np
    from yys import presets

    panel = evidence(('preset', '预设滑块'))
    target = (592, 293, 96, 24)
    key = '预设队名'
    visible = {**panel, id(locator('preset', key)): {'box': target, 'text': '【目标预设】'}}
    frames = [Frame('first', panel, after_captures=(1, 'second')),
              Frame('second', panel, 'found'), Frame('found', visible)]
    first = np.zeros((720, 1280, 3), dtype=np.uint8)
    second = first if same_rows else np.full_like(first, 48)

    class CapturedDevice(FakeDevice):
        def screenshot(self):
            self.observed = super().screenshot()
            return first if self.current == 'first' else second

        def match(self, marker, image, **kwargs):
            return super().match(marker, self.observed, **kwargs)

    device = CapturedDevice(frames, 'first', fake_clock)
    monkeypatch.setattr(presets, 'numbered_teams_at_top', lambda _tick, _anchor: device.current == 'first' or same_badge)

    @script
    def run(s):
        assert (yield from presets.find_preset_label(s, key, '目标预设', scrolls=10, verify_team_top=True)) == target
        return DONE

    with App.from_runtime(device) as app:
        app.task('命名预设搜索', run).submit()
        app.run(interval=0, raise_on_failure=True)

    [(scene, (start, end))] = device.actions
    assert scene == 'second'
    assert (start[1] > end[1]) == (same_badge and same_rows)


@pytest.mark.parametrize(('miss_first_swipe', 'swipe_directions'), [
    (False, [True]),
    (True, [True, False, False, False, False, True]),
])
def test_ready_group_order_guides_one_swipe_and_keeps_the_fallback(fake_clock, miss_first_swipe, swipe_directions):
    from maaplus import MatchResult
    from yys.presets import select_preset_group

    panel = evidence(('preset', '备战预设滑块'))
    group_key = locator('preset', '备战预设组名')
    target = (56, 329, 92, 31)
    selected = panel | {id(locator('preset', '备战选中小组边框')): (36, 323, 25, 25)}

    class ReadyGroups(FakeDevice):
        def match(self, marker, image, **kwargs):
            if marker is not group_key:
                return super().match(marker, image, **kwargs)
            assert image['capture'] not in self.acted
            rows = [('【活动】', (54, 246, 90, 30)), ('【斗技】', (54, 310, 90, 30))]
            if self.current != 'top':
                rows = [('【六道】', (54, 263, 90, 30)), ('【秘闻】', target)]
            return MatchResult(SimpleNamespace(hit=True, box=rows[0][1], best_result=None,
                               filtered_results=[SimpleNamespace(text=text, box=box) for text, box in rows]))

        def swipe(self, points, *args, **kwargs):
            ok = super().swipe(points, *args, **kwargs)
            if points[0][1] > points[-1][1] and (not miss_first_swipe or len(self.actions) > 1):
                self.current = 'visible'
            return ok

    device = ReadyGroups([Frame('top', panel), Frame('visible', panel, 'selected'), Frame('selected', selected)],
                         'top', fake_clock)

    @script
    def run(s):
        yield from select_preset_group(s, '秘闻', prefix='备战', panel_key='备战预设滑块',
                                      group_order=('活动', '斗技', '六道', '秘闻'))
        return DONE

    with App.from_runtime(device) as app:
        app.task('备战选组', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert [start[1] > end[1] for _, (start, end) in device.actions[:-1]] == swipe_directions
    assert device.actions[-1] == ('visible', target)
    assert device.current == 'selected'


def test_group_click_cannot_be_confirmed_by_a_different_row_moving_under_the_highlight(fake_clock):
    from yys.presets import select_preset_group

    panel = evidence(('preset', '备战预设滑块'))
    key = id(locator('preset', '备战预设组名'))
    target = (56, 329, 92, 31)
    before = panel | {key: {'box': target, 'text': '【秘闻】'}}
    after = panel | {key: {'box': target, 'text': '【英杰】'},
                     id(locator('preset', '备战选中小组边框')): (36, 323, 25, 25)}
    device = FakeDevice([Frame('first', before, 'shifted'), Frame('shifted', after)], 'first', fake_clock)

    @script
    def run(s):
        yield from select_preset_group(s, '秘闻', prefix='备战', panel_key='备战预设滑块')
        return DONE

    with App.from_runtime(device) as app:
        app.task('备战选组', run).submit()
        with pytest.raises(TaskFailedError, match='没有确认已切换到预设组'):
            app.run(interval=0, raise_on_failure=True)
    assert device.actions == [('first', target)]


@pytest.mark.parametrize(('names', 'target', 'index'), [
    (('【探查】', '【镇墓兽】因幡锁3瑰锁1'), '镇墓兽', 1),
    (('【镇墓兽】一队', '【镇墓兽】'), '镇墓兽', 1),
    (('【镇墓兽】一队', '2【镇墓兽】二队'), '镇墓兽', None),
    (('【地鬼】/【悬赏】',), '地鬼', None),
    (('【地鬼】/【悬赏】',), '地鬼悬赏', 0),
])
def test_named_presets_allow_unique_annotations_and_preserve_composite_names(names, target, index):
    boxes = tuple((10, 50 * i, 90, 25) for i in range(len(names)))
    tick = SimpleNamespace(match=lambda _: SimpleNamespace(texts=names, boxes=boxes))
    assert preset_label(tick, '结契预设队名', target) == (boxes[index] if index is not None else None)


def test_named_preset_rereads_a_split_title_before_swiping(fake_clock):
    from yys.presets import find_preset_label

    panel = evidence(('preset', '预设滑块'), ('preset', '御魂快捷更换'))
    group_key = id(locator('preset', '预设队名'))
    panel[id(locator('preset', '御魂快捷更换'))] = (872, 293, 29, 29)
    first = panel | {group_key: {'text': '【覚醒】Ss', 'box': (590, 291, 94, 23)}}
    second = panel | {group_key: {'results': [
        {'text': '【觉醒】', 'box': (590, 291, 68, 23)}, {'text': '５s', 'box': (669, 292, 19, 20)},
    ]}}
    device = FakeDevice([Frame('noisy', first, after_captures=(1, 'correct')), Frame('correct', second)],
                        'noisy', fake_clock)

    @script
    def run(s):
        assert (yield from find_preset_label(s, '预设队名', '觉醒5s', scrolls=4,
                                             row_marker='御魂快捷更换')) == (590, 291, 98, 23)
        return DONE

    with App.from_runtime(device) as app:
        app.task('预设', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.actions == []


@pytest.mark.parametrize('teams, expected', [
    (['【地鬼】1【悬赏】'], ('地鬼', '悬赏')),
    (['【地鬼】1【悬赏】', '【地鬼】/【悬赏】'], None),
    (['【地鬼】2【悬赏】'], None),
])
def test_compound_separator_fallback_needs_one_team_in_the_saved_group(teams, expected, monkeypatch):
    from yys import presets

    monkeypatch.setattr(presets, '_saved_preset_groups', lambda: [{'name': '日常', 'teams': teams}])
    assert presets.catalog_compound_team('日常', '【地鬼】1【悬赏】') == expected
    assert presets.catalog_compound_team('活动', '【地鬼】1【悬赏】') is None


def test_numbered_secret_preset_disambiguates_same_named_rows_with_the_ready_badge():
    team = locator('preset', '备战预设队名')
    named_rows = ((270, 362, 103, 29), (269, 481, 106, 25))
    labels = SimpleNamespace(texts=('山兔待测试', '山兔待测试'), boxes=named_rows)
    badge = SimpleNamespace(boxes=((231, 487, 14, 18),))
    tick = SimpleNamespace(match=lambda marker: labels if marker is team else badge)
    assert preset_label(tick, '备战预设队名', '山兔待测试') is None
    assert preset_label(tick, '备战预设队名', '山兔待测试', row_marker='备战第3队编号') == named_rows[1]
    labels.texts = ('山兔待测试', '【山兔待测试】另一队')
    assert preset_label(tick, '备战预设队名', '山兔待测试', row_marker='备战第3队编号') is None


def test_hero_skill_logs_a_confirmed_upgrade_once_across_repeated_frames(fake_clock):
    from yys.handlers.hero_skill import SkillHook

    receipt = '【天下布武·刀降】已升至Lv.2'
    marker = locator('hero_skill_challenge', '升级成功')
    device = FakeDevice([Frame('returned', {id(marker): {'text': receipt}})], 'returned', fake_clock)
    written = []
    device.trace = SimpleNamespace(write=lambda event, **fields: written.append((event, fields['message'])))
    context = ExecutionContext('英杰技能本')
    hook = SkillHook('英杰技能本', Settings().hero_skill)
    for _ in range(2):
        frame = SimpleNamespace(tick=Tick(device, device.screenshot(), context))
        assert list(hook.dialog(frame, Phase.RESULT)) == []
    assert written == [('logic.step', f'英杰技能升级 · {receipt}')]
    assert not device.actions


def test_hero_skill_retries_a_missed_reward_tap_and_confirms_only_after_selection(fake_clock):
    from yys.handlers.dungeon import Hook
    from yys.handlers.hero_skill import SkillHook

    confirm = evidence(('英杰技能本', '技能确定'))
    before = {**confirm, **evidence(('hero_skill_upgrade', '首张奖励未选'))}
    selected = {**confirm, **evidence(('hero_skill_upgrade', '首张奖励已选'))}

    class MissedSelection(FakeDevice):
        def click_area(self, area, **kwargs):
            scene = self.current
            sent = super().click_area(area, **kwargs)
            if scene == 'choice' and len(self.actions) == 1:
                self.current = scene
            return sent

    device = MissedSelection([
        Frame('choice', before, 'selected'), Frame('selected', selected, 'applying'),
        Frame('applying', selected, after_captures=(2, 'finished')), Frame('finished'),
    ], 'choice', fake_clock)
    hook = SkillHook('英杰技能本', Settings().hero_skill)
    outcomes = []

    @script
    def run(s):
        outcomes.append((yield from hook.dialog(s, Phase.RESULT)))
        return DONE

    with App.from_runtime(device) as app:
        app.task('英杰技能本', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert outcomes == [Hook.HANDLED]
    assert device.current == 'finished'
    assert device.actions == [
        ('choice', (88, 426, 190, 150)), ('choice', (88, 426, 190, 150)), ('selected', (10, 20, 30, 40)),
    ]


@pytest.mark.parametrize('resolves', [False, True])
def test_hero_skill_waits_for_reward_submission_without_more_input(fake_clock, resolves):
    from yys.handlers.dungeon import Hook
    from yys.handlers.hero_skill import SkillHook

    covered = evidence(('英杰技能本', '技能确定'), ('hero_skill_upgrade', '首张奖励提交中'))
    device = FakeDevice([
        Frame('submitting', covered, after_captures=(6, 'returned') if resolves else None),
        Frame('returned'),
    ], 'submitting', fake_clock)
    hook = SkillHook('英杰技能本', replace(Settings().hero_skill, wait_timeout_ms=4000))

    @script
    def run(session):
        assert (yield from hook.dialog(session, Phase.RESULT)) is Hook.HANDLED
        assert session.tick.image['frame'] == 'returned'
        return DONE

    with App.from_runtime(device) as app:
        app.task('英杰技能本', run, retries=0).submit()
        if resolves:
            app.run(interval=0, raise_on_failure=True)
            assert device.captures == 7
        else:
            with pytest.raises(TaskFailedError, match='英杰技能奖励提交后未确认结果'):
                app.run(interval=0, raise_on_failure=True)

    assert not device.actions


def test_hero_skill_uses_the_first_confirmed_choice_after_loading(fake_clock):
    from yys.handlers.hero_skill import SkillHook

    confirm = evidence(('英杰技能本', '技能确定'))
    device = FakeDevice([
        Frame('loading', confirm, after_captures=(1, 'choice')),
        Frame('choice', confirm | evidence(('hero_skill_upgrade', '首张奖励未选')), 'selected'),
        Frame('selected', confirm | evidence(('hero_skill_upgrade', '首张奖励已选')), 'returned'),
        Frame('returned'),
    ], 'loading', fake_clock)
    hook = SkillHook('英杰技能本', Settings().hero_skill)

    @script
    def run(session):
        yield from hook.dialog(session, Phase.RESULT)

    with App.from_runtime(device) as app:
        app.task('英杰技能本', run).submit()
        app.run(interval=0, raise_on_failure=True)

    assert device.acted == {2, 3}
    assert [frame for frame, _ in device.actions] == ['choice', 'selected']


@pytest.mark.parametrize(('after_tap', 'confirmation_gap'), [('selected', 1), ('legacy', 2), ('applying', None)])
def test_hero_skill_observes_legacy_selection_before_the_settle_deadline(fake_clock, after_tap, confirmation_gap):
    from yys.handlers.hero_skill import select_reward

    confirm = evidence(('英杰技能本', '技能确定'))
    selected = confirm | evidence(('hero_skill_upgrade', '首张奖励已选'))
    applying = confirm | evidence(('hero_skill_upgrade', '首张奖励提交中'))
    area = (88, 426, 190, 150)
    device = FakeDevice([
        Frame('opening', confirm, after_tap), Frame('selected', selected, 'finished'),
        Frame('legacy', confirm, 'finished'), Frame('applying', applying, after_captures=(1, 'uncovered')),
        Frame('uncovered', selected, after_captures=(3, 'finished')), Frame('finished'),
    ], 'opening', fake_clock)

    @script
    def run(session):
        yield from select_reward(session, '英杰技能本', area, 4000)

    with App.from_runtime(device) as app:
        app.task('英杰技能本', run).submit()
        app.run(interval=0, raise_on_failure=True)

    assert device.current == 'finished'
    assert device.actions[0] == ('opening', area)
    if confirmation_gap is None:
        assert len(device.actions) == 1
    else:
        assert device.actions[1:] == [(after_tap, (10, 20, 30, 40))]
        first, second = sorted(device.acted)
        assert second - first == confirmation_gap


@pytest.mark.parametrize('case', ['already-deployed', 'newly-deployed', 'wrong-row'])
@pytest.mark.parametrize('numbered', [False, True])
def test_secret_preparation_verifies_the_deployed_row_before_releasing_the_drum(fake_clock, case, numbered):
    from yys.handlers.roster_presets import RosterPreset, deploy_ready_preset

    lamp = evidence(('preset', '备战预设灯笼'))
    picker = evidence(('preset', '备战预设滑块'), ('preset', '备战预设出战'))
    picker.update({
        id(locator('preset', '备战预设组名')): {'box': (55, 329, 88, 36), 'text': '【秘闻】'},
        id(locator('preset', '备战预设队名')): {'box': (269, 481, 202, 25), 'text': '【山兔】[待测试]'},
        id(locator('preset', '备战选中小组边框')): (36, 326, 25, 25),
        id(locator('preset', '备战选中队伍边框')): (181, 470, 18, 29),
        id(locator('preset', '备战预设已出战')): (610, 475 if case == 'already-deployed' else 234, 40, 37),
        id(locator('preset', '备战第3队编号')): (231, 487, 14, 18),
    })
    confirmation = dict(picker)
    if case == 'newly-deployed':
        confirmation[id(locator('preset', '备战预设已出战'))] = (610, 475, 40, 37)
    frames = [Frame('prep', lamp, 'picker'), Frame('picker', picker, 'ready' if case == 'already-deployed' else 'back'),
              Frame('back', lamp, 'verify'), Frame('verify', confirmation, 'ready'), Frame('ready', lamp)]
    device = FakeDevice(frames, 'prep', fake_clock)

    @script
    def run(s):
        value = RosterPreset('8-3' if numbered else '秘闻/山兔待测试', '秘闻', '山兔待测试', 3 if numbered else None)
        yield from deploy_ready_preset(s, value)
        return DONE

    with App.from_runtime(device) as app:
        app.task('备战出战', run).submit()
        if case == 'wrong-row':
            with pytest.raises(TaskFailedError, match='未确认秘闻备战'):
                app.run(interval=0, raise_on_failure=True)
        else:
            app.run(interval=0, raise_on_failure=True)
    clicks = [name for name, _ in device.actions]
    assert clicks == {
        'already-deployed': ['prep', 'picker'],
        'newly-deployed': ['prep', 'picker', 'back', 'verify'],
        'wrong-row': ['prep', 'picker', 'back'],
    }[case]


def test_numbered_secret_preparation_exposes_a_clipped_fourth_row_before_checking_deployment(fake_clock):
    from yys.handlers.roster_presets import RosterPreset, deploy_ready_preset

    lamp = evidence(('preset', '备战预设灯笼'))
    group = evidence(('preset', '备战预设滑块')) | {
        id(locator('preset', '备战预设组名')): {'box': (55, 329, 88, 36), 'text': '【秘闻】'},
        id(locator('preset', '备战选中小组边框')): (36, 326, 25, 25),
    }

    def picker(y):
        return group | {
            id(locator('preset', '备战预设队名')): {'box': (269, y, 202, 25), 'text': '【青行灯】[待测试]'},
            id(locator('preset', '备战第4队编号')): (231, y + 7, 14, 18),
            id(locator('preset', '备战选中队伍边框')): (181, y - 11, 18, 29),
        }

    visible = picker(505) | {id(locator('preset', '备战预设已出战')): (610, 499, 40, 37)}
    device = FakeDevice([Frame('prep', lamp, 'clipped'), Frame('clipped', picker(601), 'visible'),
                         Frame('visible', visible, 'ready'), Frame('ready', lamp)], 'prep', fake_clock)

    @script
    def run(s):
        yield from deploy_ready_preset(s, RosterPreset('8-4', '秘闻', '青行灯待测试', 4))
        return DONE

    with App.from_runtime(device) as app:
        app.task('备战核对第四队', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert [frame for frame, _ in device.actions] == ['prep', 'clipped', 'visible']
    start, end = device.actions[1][1]
    assert start[1] > end[1]


def test_secret_numbered_preset_rejects_an_aligned_group_list_when_every_swipe_is_ignored(fake_clock, monkeypatch):
    from yys.handlers import roster_presets

    rows = {str(index): (1120, 100 + index * 70, 99, 38) for index in range(8)}
    monkeypatch.setattr(roster_presets, 'roster_labels', lambda *_: rows)
    device = FakeDevice([Frame('scrolled')], 'scrolled', fake_clock)

    @script
    def run(s):
        yield from roster_presets.numbered_roster_group(s, 8)
        return DONE

    with App.from_runtime(device) as app:
        app.task('式神录分组回顶', run).submit()
        with pytest.raises(TaskFailedError, match='未确认预设分组已回到顶部'):
            app.run(interval=0, raise_on_failure=True)
    assert device.actions and all(len(points) == 2 for _, points in device.actions)


@pytest.mark.parametrize(('acknowledged', 'ocr_team', 'configured'), [
    (True, '6【觉醒】5s', '日常/觉醒5s'),
    (False, '6【觉醒】5s', '日常/觉醒5s'),
    (True, '3【地鬼】/【悬赏】', '日常/【地鬼】/【悬赏】'),
])
def test_named_preset_needs_positive_soul_confirmation_before_deploy(fake_clock, acknowledged, ocr_team, configured):
    config = replace(Settings().digui, preset_enabled=True, preset=configured)
    panel = evidence(('preset', '预设滑块'), ('preset', '出战'))
    panel.update({
        id(locator('preset', '预设组名')): {'box': (430, 168, 69, 30), 'text': '【日常】'},
        id(locator('preset', '预设队名')): {'box': (595, 291, 95, 24), 'text': ocr_team},
        id(locator('preset', '选中小组边框')): (411, 163, 22, 22),
        id(locator('preset', '选中队伍边框')): (534, 283, 17, 26),
        id(locator('preset', '御魂快捷更换')): (872, 293, 29, 29),
    })
    verified = {**panel, **evidence(('preset', '预设御魂已使用'))} if acknowledged else panel
    device = FakeDevice([Frame('panel', panel, 'verify'), Frame('verify', verified, 'done'),
                         Frame('done', evidence(('preset', '预设出战成功')))], 'panel', fake_clock)

    @script
    def run(s):
        yield from apply(s, config.preset)
        return DONE

    with App.from_runtime(device) as app:
        app.task('预设', run).submit()
        if acknowledged:
            app.run(interval=0, raise_on_failure=True)
        else:
            with pytest.raises(TaskFailedError, match='未出现确认或成功提示'):
                app.run(interval=0, raise_on_failure=True)
    assert [scene for scene, _ in device.actions] == (['panel', 'verify'] if acknowledged else ['panel'])
    assert device.actions[0] == ('panel', (872, 293, 29, 29))


@pytest.mark.parametrize('requested_team_selected', [False, True])
def test_named_preset_checks_the_team_name_again_after_the_list_moves(fake_clock, requested_team_selected):
    from yys.presets import choose_named_preset

    team_name = id(locator('preset', '预设队名'))
    selected = id(locator('preset', '选中队伍边框'))
    shortcut = id(locator('preset', '御魂快捷更换'))
    panel = evidence(('preset', '预设滑块')) | {
        id(locator('preset', '预设组名')): {'box': (430, 168, 69, 30), 'text': '【日常】'},
        id(locator('preset', '选中小组边框')): (411, 163, 22, 22),
    }
    before = panel | {team_name: {'text': '【觉醒】5s', 'box': (590, 291, 99, 29)},
                      selected: (534, 182, 17, 26), shortcut: (872, 293, 29, 29)}
    moved_soul = (872, 192, 29, 29)
    after = panel | {
        team_name: {'results': [{'text': '【觉醒】5s', 'box': (590, 190, 99, 29)},
                                {'text': '【其他】', 'box': (590, 291, 72, 29)}]},
        selected: (534, 182 if requested_team_selected else 283, 17, 26),
        shortcut: {'results': [{'box': moved_soul}, {'box': (872, 293, 29, 29)}]},
    }
    device = FakeDevice([Frame('picker', before, 'moved'), Frame('moved', after)], 'picker', fake_clock)

    @script
    def run(s):
        assert (yield from choose_named_preset(s, '日常/觉醒5s')) == moved_soul
        return DONE

    with App.from_runtime(device) as app:
        app.task('预设', run).submit()
        if requested_team_selected:
            app.run(interval=0, raise_on_failure=True)
        else:
            with pytest.raises(TaskFailedError, match='没有确认已选中预设队伍'):
                app.run(interval=0, raise_on_failure=True)

    assert device.actions == [('picker', (784, 291, 20, 29))]


@pytest.mark.parametrize('case', ['already-selected', 'newly-selected', 'wrong-row-gear'])
def test_numbered_preset_reuses_an_observed_selection_and_requires_its_shortcut(fake_clock, case, monkeypatch):
    monkeypatch.setattr('yys.presets.numbered_teams_at_top', lambda tick, _: tick.image['frame'] not in ('start', 'group'))
    group = {id(locator('preset', '预设滑块')): (924, 419, 25, 26),
             id(locator('preset', '预设轨道底角')): (926, 448, 20, 16),
             id(locator('preset', '地鬼选中小组边框')): (411, 167, 25, 25)}
    team = id(locator('preset', '地鬼选中队伍边框'))
    gear = id(locator('preset', '地鬼御魂快捷更换'))
    shortcut = (880, 176, 29, 29)
    device = FakeDevice([
        Frame('start', group, 'group'),
        Frame('group', group, 'selected' if case == 'already-selected' else 'other-team'),
        Frame('other-team', {**group, team: (534, 263, 17, 26), gear: shortcut}, 'pending'),
        Frame('pending', {**group, team: (534, 168, 17, 26), gear: (880, 270, 29, 29)},
              after_captures=(1, 'selected') if case == 'newly-selected' else None),
        Frame('selected', {**group, team: (534, 168, 17, 26), gear: shortcut}),
    ], 'start', fake_clock)

    @script
    def run(s):
        assert (yield from choose_numbered_preset(s, '1-1', verify_prefix='地鬼')) == shortcut
        return DONE

    with App.from_runtime(device) as app:
        app.task('编号预设', run, retries=0).submit()
        if case == 'wrong-row-gear':
            with pytest.raises(TaskFailedError, match='第 1 队与同排御魂按钮'):
                app.run(interval=0, raise_on_failure=True)
        else:
            app.run(interval=0, raise_on_failure=True)
    expected = ['start', 'group'] + ([] if case == 'already-selected' else ['other-team'])
    assert [name for name, _ in device.actions] == expected


@pytest.mark.parametrize('stays_at_top', [True, False])
def test_numbered_preset_changes_team_without_resetting_a_confirmed_top(fake_clock, monkeypatch, stays_at_top):
    from yys import presets

    anchor = (924, 182, 25, 26)
    team_area = offset(presets.TEAM_REGIONS[0], anchor)
    group = {id(locator('preset', '预设滑块')): anchor,
             id(locator('preset', '预设轨道底角')): (926, 448, 20, 16),
             id(locator('preset', '地鬼选中小组边框')): (411, 167, 25, 25)}
    edge = id(locator('preset', '地鬼选中队伍边框'))
    gear = id(locator('preset', '地鬼御魂快捷更换'))
    shortcut = (880, 176, 29, 29)
    unselected = {**group, edge: (534, 263, 17, 26), gear: shortcut}
    selected = {**group, edge: (534, 168, 17, 26), gear: shortcut}
    device = FakeDevice([Frame('start', unselected, 'top'),
                         Frame('top', unselected, 'selected'),
                         Frame('selected', selected)], 'start', fake_clock)
    # The viewport loses its top marker after the tap in the transient case.
    monkeypatch.setattr(presets, 'numbered_teams_at_top', lambda tick, _: tick.image['frame'] == 'top' or stays_at_top)

    @script
    def run(s):
        assert (yield from choose_numbered_preset(s, '1-1', verify_prefix='地鬼')) == shortcut

    with App.from_runtime(device) as app:
        app.task('编号预设换队', run, retries=0).submit()
        if stays_at_top:
            app.run(interval=0, raise_on_failure=True)
        else:
            with pytest.raises(TaskFailedError, match='第 1 队与同排御魂按钮'):
                app.run(interval=0, raise_on_failure=True)
    assert device.actions == [('start', ((466, 230), (466, 680))), ('top', team_area)]


@pytest.mark.parametrize('team', [1, 4])
def test_standard_numbered_preset_reuses_a_confirmed_team_at_the_top(fake_clock, monkeypatch, team):
    from yys import presets

    row = offset(presets.TEAM_REGIONS[team - 1], (924, 182))
    box = (873, row[1], 26, 21)
    key = '第四队御魂按钮' if team == 4 else '御魂快捷更换'
    # A short team list can draw the thumb at the bottom even when team one is visible.
    slider = (925, 434 if team == 1 else 182, 25, 26)
    panel = {id(locator('preset', '预设滑块')): slider,
             id(locator('preset', '紧凑预设边框')): (923, 512, 34, 26),
             id(locator('preset', '选中小组边框')): (415, 167, 25, 25),
             id(locator('preset', '选中队伍边框')): (534, row[1] - 10, 17, 26),
             id(locator('preset', key)): box}
    device = FakeDevice([Frame('panel', panel)], 'panel', fake_clock)
    monkeypatch.setattr(presets, 'numbered_teams_at_top', lambda _tick, anchor: anchor == (924, 182))

    @script
    def run(s):
        assert (yield from choose_numbered_preset(s, f'1-{team}')) == box

    with App.from_runtime(device) as app:
        app.task('标准编号预设', run, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)

    assert device.actions == [('panel', ((466, 230), (466, 680)))]


def test_standard_numbered_preset_refuses_a_row_when_the_team_scroll_did_not_reach_the_top(fake_clock, monkeypatch):
    from yys import presets

    panel = {id(locator('preset', '预设滑块')): (925, 434, 25, 26),
             id(locator('preset', '紧凑预设边框')): (923, 512, 34, 26),
             id(locator('preset', '选中小组边框')): (415, 167, 25, 25),
             id(locator('preset', '选中队伍边框')): (534, 168, 17, 26),
             id(locator('preset', '御魂快捷更换')): (872, 165, 29, 29)}
    device = FakeDevice([Frame('scrolled', panel)], 'scrolled', fake_clock)
    monkeypatch.setattr(presets, 'numbered_teams_at_top', lambda *_args: False)

    @script
    def run(s):
        yield from choose_numbered_preset(s, '1-1')

    with App.from_runtime(device) as app:
        app.task('未到首队的预设列表', run, retries=0).submit()
        with pytest.raises(TaskFailedError, match='未确认队伍列表首队'):
            app.run(interval=0, raise_on_failure=True)

    assert device.actions == [('scrolled', ((466, 230), (466, 680))), ('scrolled', ((735, 208), (735, 654)))]


@pytest.mark.parametrize('enabled', [False, True])
def test_qiling_summon_setting_and_no_purchase(fake_clock, enabled):
    config = replace(Settings().qiling, auto_summon=enabled)
    frames = [Frame('summon', evidence(('契灵', '全部召唤'), ('契灵', '契灵红叉')), 'stone' if enabled else 'done'),
              Frame('stone', evidence(('契灵', '鸣契召唤')), 'purchase'),
              Frame('purchase', evidence(('契灵', '购买鸣契石')), 'close'),
              Frame('close', evidence(('契灵', '契灵红叉')), 'done'),
              Frame('done', evidence(('qiling_map', 'qiling_title')))]
    device = FakeDevice(frames, 'summon', fake_clock)
    results = []
    @script
    def run(s):
        results.append((yield from summon(s, config)))
        return DONE
    with App.from_runtime(device) as app:
        app.task('summon', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert results == [False]
    assert device.actions[0][0] == 'summon'
    if enabled:
        assert dict(device.actions)['purchase'] == (925, 211, 215, 271)
        _, _, dismissed_at, exited_at = sorted(device.acted)
        assert exited_at == dismissed_at + 1


@pytest.mark.parametrize('clears', [True, False], ids=['slow-dismissal', 'stuck-offer'])
def test_qiling_stone_offer_never_clicks_through_the_overlay(fake_clock, clears):
    config = replace(Settings().qiling, auto_summon=True, wait_timeout_ms=3000)
    close = evidence(('qiling_challenge', '契灵红叉'))
    offer = close | evidence(('qiling_stone_dialog', '购买鸣契石'))
    device = FakeDevice([
        Frame('summon', evidence(('qiling_summon', '鸣契召唤')), 'purchase'),
        Frame('purchase', offer, 'dismissing'),
        Frame('dismissing', offer, after_captures=(3, 'close') if clears else None),
        Frame('close', close, 'map'),
        Frame('map', evidence(('qiling_map', 'qiling_title'))),
    ], 'summon', fake_clock)

    @script
    def run(s):
        assert (yield from summon(s, config)) is False
        return DONE

    with App.from_runtime(device) as app:
        app.task('契灵鸣契石提示', run, retries=0).submit()
        if clears:
            app.run(interval=0, raise_on_failure=True)
        else:
            with pytest.raises(TaskFailedError, match='未确认购买鸣契石弹窗已关闭'):
                app.run(interval=0, raise_on_failure=True)
    assert [name for name, _ in device.actions] == (['summon', 'purchase', 'close'] if clears else ['summon', 'purchase'])


@pytest.mark.parametrize('destination', ['map', 'contract', None], ids=['map', 'contract', 'unresponsive'])
def test_qiling_refresh_waits_for_summon_to_settle(fake_clock, destination):
    from yys.handlers.qiling import QilingHandler, QilingRun

    config = replace(Settings().qiling, auto_summon=True, wait_timeout_ms=1500)
    map_page = evidence(('qiling_map', 'qiling_title'))
    contract = evidence(('契灵', '挑战'), ('契灵', '契灵上锁'))
    returned = contract if destination == 'contract' else map_page
    confirm = evidence(('battle_reminder_dialog', '契灵_确定'))
    overlay = evidence(('preset', '结契预设滑块')) if destination == 'contract' else confirm
    frames = [Frame('entry', contract | evidence(('qiling_summon', '召唤按钮')), 'summon'),
              Frame('summon', evidence(('qiling_summon', '鸣契召唤')), 'confirm'),
              Frame('confirm', confirm, 'pending'),
              Frame('pending', overlay | returned, after_captures=(2, 'returned') if destination else None),
              Frame('returned', returned)]
    device = FakeDevice(frames, 'entry', fake_clock)
    handler = QilingHandler(config, None)
    state = QilingRun(summoned_at=-1_800_001)
    next_phase = []

    @script
    def run(s):
        next_phase.append((yield from handler.prepare_battle(s, state)))
        return DONE

    with App.from_runtime(device) as app:
        app.task('契灵', run, retries=0).submit()
        if destination is None:
            with pytest.raises(TaskFailedError, match='鸣契后未确认返回地图或结契界面'):
                app.run(interval=0, raise_on_failure=True)
        else:
            app.run(interval=0, raise_on_failure=True)
            assert next_phase == [handler.find_target if destination == 'map' else handler.battle]
            assert device.captures - max(device.acted) == 4
    assert [name for name, _ in device.actions] == ['entry', 'summon', 'confirm']


def test_qiling_intermediate_compass_waits_then_draws_one_line_from_recommended_portrait(fake_clock):
    line = evidence(('qiling_compass', '连线三名'), ('qiling_compass', '连线推荐'))
    line[id(locator('qiling_compass', '连线推荐'))] = (860, 239, 44, 27)
    device = FakeDevice([Frame('compass', evidence(('契灵', '中级罗盘_图色')), 'line'),
                         Frame('line', line, 'same'), Frame('same', line)], 'compass', fake_clock)
    capture = CaptureHook(replace(Settings().qiling, intermediate_compass=True))
    @script
    def run(s):
        for _ in range(50):
            yield from capture.run(s, Phase.BATTLE)
            yield
        return DONE
    with App.from_runtime(device) as app:
        app.task('capture', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert capture.intermediate_used
    assert device.actions == [('compass', (618, 430, 87, 90)),
                              ('line', ((847, 292), (768, 535), (510, 535)))]
    assert device.captures >= 31


def test_qiling_retries_available_intermediate_capture_once_per_confirmed_attempt(fake_clock):
    line = evidence(('qiling_compass', '连线三名'))
    failed = evidence(('qiling_challenge', '放弃结契'), ('qiling_compass', '再次结契'))
    counter = id(locator('qiling_compass', '连续结契次数'))
    attempt_one = {**failed, counter: {'box': (829, 557, 55, 23), 'text': '1/5次'}}
    last_attempt = {**failed, counter: {'box': (829, 557, 55, 23), 'text': '5/5次'}}
    frames = [Frame('line', line, 'retry'), Frame('retry', attempt_one, 'unanswered'),
              Frame('unanswered', attempt_one, after_captures=(4, 'next_line')),
              Frame('next_line', line, 'last_attempt'), Frame('last_attempt', last_attempt, 'exit'), Frame('exit')]
    device = FakeDevice(frames, 'line', fake_clock)
    capture = CaptureHook(replace(Settings().qiling, intermediate_compass=True))

    @script
    def run(s):
        for _ in range(30):
            yield from capture.run(s, Phase.BATTLE)
            yield
        return DONE

    with App.from_runtime(device) as app:
        app.task('capture', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert [frame for frame, _ in device.actions] == ['line', 'retry', 'next_line', 'last_attempt']
    assert capture.capture_failed


def test_qiling_compass_left_to_game_settings_by_default(fake_clock):
    device = FakeDevice([Frame('compass', evidence(('契灵','中级罗盘_图色')))], 'compass', fake_clock)
    capture = CaptureHook(Settings().qiling)
    @script
    def run(s):
        for _ in range(50):
            yield from capture.run(s, Phase.BATTLE)
            yield
        return DONE
    with App.from_runtime(device) as app:
        app.task('capture', run).submit()
        app.run(interval=0, raise_on_failure=True)
    assert not capture.intermediate_used
    assert device.actions == []


@pytest.mark.parametrize('name,key,group,markers', [
    ('组队战斗','team','副本组队',('默认邀请','组队确认','不再提醒')),
    ('契灵','qiling','契灵',('不再提醒1',)),
])
def test_default_invite_confirmation_requires_manual_input(name, key, group, markers):
    base = Settings()
    role = {'role': 'leader'} if key == 'team' else {'mode': 'leader'}
    config = replace(getattr(base, key), **role, auto_invite=True)
    settings = replace(base, **{key: config})
    device = FakeDevice([Frame('prompt', evidence(*((group, marker) for marker in markers)))], 'prompt')
    tick = Tick(device, device.screenshot(), execution=ExecutionContext(task_name=name))
    assert team_dialog_guard(tick, settings) is GuardResult.ABORT
    assert not device.actions


@pytest.mark.parametrize('mode', ['single', 'leader', 'member'])
def test_qiling_only_leaves_the_prompt_visible_during_manual_member_wait(mode):
    base = Settings()
    settings = replace(base, qiling=replace(base.qiling, mode=mode, accept_invites=True))
    prompt = evidence(('契灵', '契灵邀请'), ('契灵', '接受邀请1'))
    device = FakeDevice([Frame('invitation', prompt)], 'invitation')
    tick = Tick(device, device.screenshot(), execution=ExecutionContext(task_name='契灵'))
    assert team_dialog_guard(tick, settings) is (GuardResult.IGNORE if mode == 'member' else GuardResult.ABORT)
    assert tick.state['team_invitation_visible'] and not device.actions
    tick.state['waiting_for_team_invite'] = False
    assert team_dialog_guard(tick, settings) is GuardResult.ABORT
    assert not device.actions
