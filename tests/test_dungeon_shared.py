from dataclasses import replace
from types import SimpleNamespace
import pytest
from maaplus import App, DONE, GuardResult, TaskFailedError, Tick, script
from maaplus.task import ExecutionContext
from yys.settings import Settings
from yys.steps import apply, apply_preset_souls, choose_numbered_preset, offset, Outcome, preset_label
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


def test_preset_group_soul_confirm_team_deploy_sequence(fake_clock):
    panel = evidence(('预设阵容', '预设滑块'))
    frames = [Frame('entry', evidence(('预设阵容', '地鬼预设')), 'panel'),
              Frame('panel', panel, 'top'), Frame('top', panel, 'group'),
              Frame('group', panel, 'rows'), Frame('rows', panel, 'team'),
              Frame('team', panel, 'confirm'),
              Frame('confirm', evidence(('预设阵容', '更换确定'), ('preset_confirm', '更换预设御魂')), 'applying'),
              Frame('applying', panel, 'confirm', after_captures=(3, 'applied')),
              Frame('applied', panel, 'verified'),
              Frame('verified', {**panel, **evidence(('预设阵容', '出战'), ('preset', '预设御魂已使用'))}, 'done'),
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
    from yys.steps import find_preset_label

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


@pytest.mark.parametrize('deployed', [True, False])
def test_secret_preparation_verifies_the_deployed_row_before_releasing_the_drum(fake_clock, deployed):
    from yys.handlers.secret import deploy_ready_preset

    lamp = evidence(('preset', '备战预设灯笼'))
    picker = evidence(('preset', '备战预设滑块'), ('preset', '备战预设出战'))
    picker.update({
        id(locator('preset', '备战预设组名')): {'box': (55, 329, 88, 36), 'text': '【秘闻】'},
        id(locator('preset', '备战预设队名')): {'box': (269, 481, 202, 25), 'text': '【山兔】[待测试]'},
        id(locator('preset', '备战选中小组边框')): (36, 326, 25, 25),
        id(locator('preset', '备战选中队伍边框')): (181, 470, 18, 29),
        id(locator('preset', '备战预设已出战')): (610, 234, 40, 37),
    })
    confirmation = dict(picker)
    if deployed:
        confirmation[id(locator('preset', '备战预设已出战'))] = (610, 475, 40, 37)
    frames = [Frame('prep', lamp, 'picker'), Frame('picker', picker, 'back'),
              Frame('back', lamp, 'verify'), Frame('verify', confirmation, 'ready'), Frame('ready', lamp)]
    device = FakeDevice(frames, 'prep', fake_clock)

    @script
    def run(s):
        yield from deploy_ready_preset(s, '秘闻/山兔待测试')
        return DONE

    with App.from_runtime(device) as app:
        app.task('备战出战', run).submit()
        if deployed:
            app.run(interval=0, raise_on_failure=True)
        else:
            with pytest.raises(TaskFailedError, match='未确认秘闻备战'):
                app.run(interval=0, raise_on_failure=True)
    clicks = [name for name, _ in device.actions]
    assert clicks == ['prep', 'picker', 'back'] + (['verify'] if deployed else [])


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


@pytest.mark.parametrize('case', ['already-selected', 'newly-selected', 'wrong-row-gear'])
def test_numbered_preset_reuses_an_observed_selection_and_requires_its_shortcut(fake_clock, case):
    group = {id(locator('preset', '预设滑块')): (924, 182, 25, 26),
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
def test_auto_invite_global_guard_obeys_setting(name,key,group,markers):
    base = Settings()
    config = replace(getattr(base,key), **({'role':'leader'} if key == 'team' else {'mode':'leader'}), auto_invite=False)
    settings = replace(base, **{key: config})
    device = FakeDevice([Frame('prompt', evidence(*((group, marker) for marker in markers)))], 'prompt')
    tick = Tick(device, device.screenshot(), execution=ExecutionContext(task_name=name))
    assert team_dialog_guard(tick, settings) is GuardResult.ABORT
    assert not device.actions
    settings = replace(settings, **{key: replace(config, auto_invite=True)})
    tick = Tick(device, device.screenshot(), execution=ExecutionContext(task_name=name))
    assert team_dialog_guard(tick, settings) is GuardResult.HANDLED
    assert len(device.actions) == 1
