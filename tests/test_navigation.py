from types import SimpleNamespace
from dataclasses import replace

import pytest
from maaplus import ExecutionContext, Tick, NavigationState
from yys.navigation import SOLO_CHALLENGES, Scene, SceneNavigator, create_navigator, detect_scene_among
from yys.settings import Settings
from yys.ui import locator
from yys.ui.live import LiveUI
from yys.ui.screens.spirit.spirit_selection import SPIRIT_BOSS_PANELS
from .fakes import FakeDevice, Frame, evidence, live


@pytest.mark.parametrize('target,frames', [
    (Scene.SOUGENBI, [
        ('home', [('庭院灯笼','加成'),('庭院灯笼','庭院灯笼')]),
        ('explore', [('加成管理','探索主界面加成'),('业原火','御魂入口')]),
        ('selection', [('业原火', '御魂选择界面'), ('soul_selection', '御魂页标题')]),
        ('challenge', [('业原火','业原火式神录')])]),
    (Scene.SPIRIT, [
        ('home', [('庭院灯笼','加成'),('庭院灯笼','庭院灯笼')]),
        ('explore', [('加成管理','探索主界面加成'),('御灵','御灵入口')]),
        ('selection', [('御灵','御灵选择界面')]),
        ('challenge', [('御灵','御灵挑战按钮')])]),
    (Scene.AWAKENING, [
        ('home', [('庭院灯笼','加成'),('庭院灯笼','庭院灯笼')]),
        ('explore', [('加成管理','探索主界面加成'),('觉醒副本','觉醒入口')]),
        ('selection', [('觉醒副本','觉醒之塔'),('觉醒副本','选择火麒麟')]),
        ('challenge', [('觉醒副本','觉醒挑战界面')])]),
])
def test_courtyard_routes(target, frames):
    script = [Frame(name, evidence(*hits), frames[i+1][0] if i+1 < len(frames) else None) for i,(name,hits) in enumerate(frames)]
    if target is Scene.SPIRIT:
        script[-1].hits[id(LiveUI.spirit_title)] = (158, 23, 57, 30)
    device = FakeDevice(script, 'home')
    nav = create_navigator(Settings())
    results = [nav.ensure(target, Tick(device, device.screenshot())) for _ in range(4)]
    assert results == [NavigationState.WAITING]*3 + [NavigationState.READY]
    assert len(device.actions) == 3


def test_spirit_enters_the_configured_panel_in_one_action():
    initial = Settings()
    settings = replace(initial, spirit=replace(initial.spirit, boss='暗孔雀'))
    device = FakeDevice([Frame('picker', evidence(('御灵', '御灵选择界面')))], 'picker')
    nav = create_navigator(settings)
    assert nav.ensure(Scene.SPIRIT, Tick(device, device.screenshot())) is NavigationState.WAITING
    assert device.actions == [('picker', SPIRIT_BOSS_PANELS['暗孔雀'])]


def test_returns_through_hub_for_another_task():
    frames = [Frame('s', evidence(('业原火','业原火式神录'),('业原火','业原火返回')), 'selection'),
              Frame('selection', evidence(('业原火','御魂选择界面'),('业原火','业原火返回')), 'explore'),
              Frame('explore', evidence(('加成管理','探索主界面加成'),('进入突破界面','返回庭院')), 'home'),
              Frame('home', evidence(('庭院灯笼','加成')))]
    device = FakeDevice(frames,'s')
    nav = create_navigator(Settings())
    trace = []
    device.trace = SimpleNamespace(write=lambda event, **fields: trace.append((event, fields)))
    context = ExecutionContext('返庭院')
    for _ in range(3):
        assert nav.ensure(Scene.COURTYARD, Tick(device, device.screenshot(), context)) is NavigationState.WAITING
    for _ in range(2):
        assert nav.ensure(Scene.COURTYARD, Tick(device, device.screenshot(), context)) is NavigationState.READY
    assert [fields['scene'] for event, fields in trace if event == 'navigation.scene'] == [
        '业原火挑战', '御魂选择界面', '探索主界面', '庭院',
    ]


def test_guild_breakthrough_returns_from_vehicle_workshop_before_entering_exploration():
    back = (24, 18, 35, 38)
    breakthrough = (270, 623, 63, 40)
    guild_tab = (1209, 383, 42, 91)
    explore = evidence(('加成管理', '探索主界面加成')) | {
        id(locator('进入突破界面', '结界突破')): breakthrough,
    }
    vehicle = explore | {id(locator('explore', 'explore_back')): back}
    personal = evidence(('personal_board', '达摩'), ('personal_board', '进入突破界面_个人突破')) | {
        id(locator('进入突破界面', '寮突')): guild_tab,
    }
    device = FakeDevice([
        Frame('workshop', vehicle | evidence(('vehicle_workshop', '标题')), 'library'),
        Frame('library', vehicle | evidence(('vehicle_library', '标题')), 'vehicle_explore'),
        Frame('vehicle_explore', vehicle | evidence(('vehicle_explore', '标题')), 'explore'),
        Frame('explore', explore, 'personal'),
        Frame('personal', personal, 'guild'),
        Frame('guild', evidence(('personal_board', '进入突破界面_寮突一'))),
    ], 'workshop')
    nav = create_navigator(Settings())
    context = ExecutionContext('寮突')

    for _ in range(8):
        assert nav.ensure(Scene.GUILD_BREAKTHROUGH, Tick(device, device.screenshot(), context)) is NavigationState.WAITING
    assert nav.ensure(Scene.GUILD_BREAKTHROUGH, Tick(device, device.screenshot(), context)) is NavigationState.READY
    assert device.actions == [
        ('workshop', back), ('library', back), ('vehicle_explore', back),
        ('explore', breakthrough), ('personal', guild_tab),
    ]


def test_guild_breakthrough_returns_from_a_confirmed_dojo_overview():
    explore_marker = ('加成管理', '探索主界面加成')
    device = FakeDevice([
        Frame('dojo', evidence(('dojo_overview', '标题'), ('dojo_overview', '我的道馆'),
                               ('dojo_overview', '返回'), explore_marker), 'shrine'),
        Frame('shrine', evidence(('shrine', '功勋商店卡片'), ('每周商店', '一键返回')), 'guild_home'),
        Frame('guild_home', evidence(('寄养', '进入结界'), ('庭院事务', '阴阳寮返回')), 'courtyard'),
        Frame('courtyard', evidence(('庭院灯笼', '加成'), ('庭院灯笼', '庭院灯笼')), 'explore'),
        Frame('explore', evidence(explore_marker, ('进入突破界面', '结界突破')), 'personal'),
        Frame('personal', evidence(('personal_board', '达摩'), ('personal_board', '进入突破界面_个人突破'),
                                   ('进入突破界面', '寮突')), 'guild_board'),
        Frame('guild_board', evidence(('personal_board', '进入突破界面_寮突一'))),
    ], 'dojo')
    nav = create_navigator(Settings())
    context = ExecutionContext('寮突')
    assert nav.detect(Tick(device, device.screenshot(), context)) is Scene.DOJO_OVERVIEW
    for _ in range(7):
        assert nav.ensure(Scene.GUILD_BREAKTHROUGH, Tick(device, device.screenshot(), context)) is NavigationState.WAITING
    assert nav.ensure(Scene.GUILD_BREAKTHROUGH, Tick(device, device.screenshot(), context)) is NavigationState.READY
    assert device.actions[0] == ('dojo', (27, 15, 43, 41))
    assert [scene for scene, _ in device.actions] == ['dojo', 'shrine', 'guild_home', 'courtyard', 'explore', 'personal']


def test_mail_navigation_closes_an_agency_receipt_without_a_recognized_scene():
    device = FakeDevice([
        Frame('receipt', evidence(('reward_dialog', '庭院事务领取成功标题'),
                                  ('reward_dialog', '庭院事务领取关闭提示')), 'agency'),
        Frame('agency', evidence(('庭院事务', '日常已点击'), ('庭院事务', '返回')), 'courtyard'),
        Frame('courtyard', evidence(('庭院灯笼', '加成'), ('领取邮箱', '邮箱入口图片')), 'mail'),
        Frame('mail', evidence(('领取邮箱', '无邮件'))),
    ], 'receipt')
    nav = create_navigator(Settings())
    context = ExecutionContext('一键领取邮箱奖励')

    tick = Tick(device, device.screenshot(), context)
    assert nav.detect(tick) is None
    assert nav.ensure(Scene.MAIL, tick) is NavigationState.WAITING
    for _ in range(2):
        assert nav.ensure(Scene.MAIL, Tick(device, device.screenshot(), context)) is NavigationState.WAITING
    assert nav.ensure(Scene.MAIL, Tick(device, device.screenshot(), context)) is NavigationState.READY
    assert [scene for scene, _ in device.actions] == ['receipt', 'agency', 'courtyard']
    assert device.actions[0][1] == (570, 678, 140, 28)


def test_sougenbi_navigation_acknowledges_the_unlock_and_uses_the_confirmed_soul_tab():
    notice = evidence(('加成管理', '探索主界面加成'), ('业原火', '御魂入口'), ('soul_selection', '虚无大蛇开启'))
    tab = evidence(('单人挑战', SOLO_CHALLENGES[0]), ('soul_selection', '业原火页签'))
    soul = tab | evidence(('soul_selection', '御魂页标题'), ('加成管理', '探索主界面加成'))
    device = FakeDevice([
        Frame('notice', notice, 'soul'),
        Frame('soul', soul, 'sougenbi'),
        Frame('sougenbi', evidence(('业原火', '业原火式神录'))),
        Frame('other solo', tab),
    ], 'notice')
    nav = create_navigator(Settings())
    context = ExecutionContext('业原火')
    for expected in (NavigationState.WAITING, NavigationState.WAITING, NavigationState.READY):
        assert nav.ensure(Scene.SOUGENBI, Tick(device, device.screenshot(), context)) is expected
    device.current = 'other solo'
    nav.ensure(Scene.SOUGENBI, Tick(device, device.screenshot(), context))
    assert device.actions == [('notice', (639, 521)), ('soul', (10, 20, 30, 40))]


@pytest.mark.parametrize(('target', 'expected_box'), [
    (Scene.COURTYARD, (29, 12, 45, 32)),
    (Scene.MAIL, (29, 12, 45, 32)),
    (Scene.FOSTER_FRIEND, (840, 542, 130, 44)),
])
def test_foster_list_uses_the_friend_entry_only_for_a_friend_destination(target, expected_box):
    visible = {
        **evidence(('foster_friends', '列表标题')),
        id(locator('寄养', '寄养返回')): (29, 12, 45, 32),
        id(locator('guild', '进入结界2')): (840, 542, 130, 44),
    }
    device = FakeDevice([Frame('foster-list', visible)], 'foster-list')
    nav = create_navigator(Settings())
    assert nav.ensure(target, Tick(device, device.screenshot())) is NavigationState.WAITING
    assert device.actions == [('foster-list', expected_box)]


def test_foster_reaches_own_panel_with_a_friends_foster_card_present():
    sign = (601, 301, 25, 84)
    barrier = evidence(('寄养', '结界换肤')) | {id(locator('barrier', '式神育成界面')): sign}
    panel = evidence(('寄养', '寄养界面'), ('寄养', '寄养成功_友'), ('寄养', '寄养返回'))
    device = FakeDevice([Frame('barrier', barrier, 'own-panel'), Frame('own-panel', panel)], 'barrier')
    nav = create_navigator(Settings())
    context = ExecutionContext('寄养')

    assert nav.ensure(Scene.FOSTER, Tick(device, device.screenshot(), context)) is NavigationState.WAITING
    assert nav.ensure(Scene.FOSTER, Tick(device, device.screenshot(), context)) is NavigationState.WAITING
    assert nav.ensure(Scene.FOSTER, Tick(device, device.screenshot(), context)) is NavigationState.READY
    assert device.actions == [('barrier', sign)]


def test_unknown_waits_and_manual_solo_has_no_invented_entry():
    nav = create_navigator(Settings())
    device = FakeDevice([Frame('unknown', evidence(('explore', 'explore_back'))),
                         Frame('home', evidence(('庭院灯笼', '加成')))], 'unknown')
    assert nav.ensure(Scene.SOLO,Tick(device,device.screenshot())) is NavigationState.WAITING
    device.current='home'
    assert nav.ensure(Scene.SOLO,Tick(device,device.screenshot())) is NavigationState.FAILED
    with pytest.raises(ValueError,match='not registered'):
        nav.ensure(Scene.DARK_REALM,Tick(device,device.screenshot()))
    assert not device.actions


def test_scene_detection_reuses_each_snapshot_and_refreshes_for_a_new_rule_or_frame():
    device = FakeDevice([Frame('unknown'), Frame('home', evidence(('庭院灯笼', '加成')))], 'unknown')
    seen = []

    def courtyard(tick):
        seen.append(tick.image['capture'])
        return bool(tick.match(locator('庭院灯笼', '加成')))

    nav = SceneNavigator().scene(Scene.COURTYARD, courtyard)
    first = Tick(device, device.screenshot())
    assert nav.detect(first) is None and nav.detect(first) is None
    assert seen == [1]

    nav.scene(Scene.EXPLORE, lambda _: True)
    assert nav.detect(first) is Scene.EXPLORE
    assert nav.ensure(Scene.EXPLORE, first) is NavigationState.READY
    assert seen == [1, 1]

    device.current = 'home'
    fresh = Tick(device, device.screenshot())
    assert nav.detect(fresh) is Scene.COURTYARD
    assert seen == [1, 1, 2]


def test_built_in_compound_scenes_declare_a_necessary_pixel_observation():
    from maa.pipeline import JOCR

    nav = create_navigator(Settings())
    for scene, marker in nav._scenes.items():
        if callable(marker):
            assert nav._scene_anchors[scene] or getattr(marker, 'templates', ()), scene
        elif isinstance(marker, JOCR):
            assert marker.roi and any(marker.roi), scene


def test_scene_ocr_requires_contrast_in_two_directions_and_the_actual_reader(monkeypatch):
    import numpy as np
    from maa.pipeline import JOCR
    from maaplus import MatchResult
    from yys.task_runtime import TaskRuntime

    marker = JOCR(roi=(3, 3, 24, 17), expected=['庭院'])
    runtime = TaskRuntime(tasker=None, controller=None, resource=None, trace=None, debug=None)
    nav = SceneNavigator().scene(Scene.COURTYARD, lambda tick: bool(tick.match(marker)), anchors=(marker,))
    called = []

    def match(runtime, field, image, **options):
        called.append(field)
        return MatchResult(SimpleNamespace(hit=False, box=None), runtime.click_area)

    monkeypatch.setattr(TaskRuntime, 'match', match)
    # A solid ROI and a horizontal divider both lack two-dimensional glyphs.
    frame = np.zeros((30, 50, 3), np.uint8)
    for fill_row in (False, True):
        if fill_row:
            frame[8, :] = 233
        runtime.observe_frame(frame, 'text')
        assert nav.detect(Tick(runtime, frame)) is None
    assert not called
    frame[4:11, 12] = 221
    runtime.observe_frame(frame, 'text')
    assert nav.detect(Tick(runtime, frame)) is None and called == [marker]


def test_template_aliases_share_misses_and_changes_search_every_affected_placement():
    import numpy as np
    from maa.pipeline import JTemplateMatch
    from yys.task_runtime import TaskRuntime

    art = SimpleNamespace(template=lambda _: np.zeros((3, 4, 3), np.uint8))
    runtime = TaskRuntime(tasker=None, controller=None, resource=SimpleNamespace(color_templates=art), trace=None, debug=None)
    frame = np.zeros((40, 60, 3), np.uint8)
    region = (4, 2, 30, 25)
    markers = tuple(JTemplateMatch(template=['same.png'], roi=region, threshold=[.9]) for _ in range(2))
    calls = []

    def match(batch, crop):
        calls.append([(part['recognition']['param']['any_of'][0]['recognition']['param']['roi'], crop.shape)
                      for part in batch.all_of])
        branch = {'algorithm': 'Or', 'detail': [
            {'algorithm': 'TemplateMatch', 'box': None}, {'algorithm': 'DirectHit', 'box': [0, 0, 1, 1]},
        ]}
        return SimpleNamespace(hit=True, detail=SimpleNamespace(raw_detail=[branch] * len(batch.all_of),
                               raw_image=np.empty(0), draw_images=()))

    runtime._recognizer = SimpleNamespace(match=match)
    def scan():
        runtime.observe_frame(frame, 'aliases')
        result = runtime.match_template_groups(frame, tuple((marker,) for marker in markers), label='alias')
        assert all(hit.index is None for hit in result)

    scan()
    frame[-1, -1] = 11
    scan()
    assert len(calls) == 1
    # An arbitrary changed interior pixel can affect all four-by-three placements covering it.
    frame[10, 16] = 25
    scan()
    assert len(calls) == 2 and all(shape == (5, 7, 3) for _, shape in calls[-1])
    # A changed pixel at the real ROI edge must still be compared with a complete template.
    frame[2, 4] = 44
    scan()
    assert len(calls) == 3 and all(shape == (3, 4, 3) for _, shape in calls[-1])


def test_region_reuse_cannot_trust_a_read_only_view_with_a_mutable_owner():
    import numpy as np
    from yys.task_runtime import TaskRuntime

    runtime = TaskRuntime(tasker=None, controller=None, resource=None, trace=None, debug=None)
    owner = np.zeros((40, 60, 3), np.uint8)
    view = owner.view()
    view.setflags(write=False)
    region = (4, 3, 12, 10, 0)
    runtime.observe_frame(view, 'capture')
    original = runtime._region_digest(view, region)
    owner[6, 8] = 125
    current = owner.copy()
    current[-1, -1] = 230
    runtime.observe_frame(current, 'capture')
    assert runtime._region_digest(current, region) != original


def test_scene_detection_reuses_identical_observed_frames_until_pixels_or_rules_change(tmp_path, monkeypatch):
    import numpy as np
    from maaplus import MatchResult
    from yys.failure_images import FailureFrames
    from yys.task_runtime import TaskRuntime

    checks = []
    markers = (locator('庭院灯笼', '加成'), locator('加成管理', '探索主界面加成'), None)

    def match(runtime, marker, image, **kwargs):
        checks.append(marker)
        hit = marker is markers[image[0, 0, 0]]
        return MatchResult(SimpleNamespace(hit=hit, box=(10, 20, 30, 40) if hit else None), runtime.click_area)

    monkeypatch.setattr(TaskRuntime, 'match', match)
    debug = FailureFrames(SimpleNamespace(assets_dir=tmp_path, run_id='identical-scenes'))
    runtime = TaskRuntime(tasker=None, controller=None, resource=None, trace=None, debug=debug)
    nav = create_navigator(Settings())
    context = ExecutionContext('场景回放')

    def capture(image, execution=context):
        runtime.observe_frame(image, execution.task_name)
        return Tick(runtime, image, execution)

    image = np.zeros((12, 18, 3), dtype=np.uint8)
    assert nav.detect(capture(image)) is Scene.COURTYARD
    first_checks = len(checks)
    same = image.copy()
    assert nav.is_scene(Scene.COURTYARD, capture(same))
    assert len(checks) == first_checks

    same[0, 0, 0] = 1  # The controller can republish the same buffer with new pixels.
    assert nav.detect(capture(same)) is Scene.EXPLORE
    changed_checks = len(checks)
    assert changed_checks > first_checks
    other_context = ExecutionContext('下一任务')
    assert nav.detect(capture(same.copy(), other_context)) is Scene.EXPLORE
    assert len(checks) > changed_checks

    unknown = np.full_like(image, 2)
    assert nav.detect(capture(unknown)) is None
    unknown_checks = len(checks)
    assert nav.detect(capture(unknown.copy())) is None
    assert len(checks) == unknown_checks
    nav.scene(Scene.DARK_REALM, lambda tick: tick.state.get('new_scene_visible', False))
    assert nav.detect(capture(unknown.copy())) is None
    context.state['new_scene_visible'] = True
    assert nav.detect(capture(unknown.copy())) is Scene.DARK_REALM


def test_scene_membership_skips_unrelated_markers_and_preserves_dialog_priority():
    map_marker = locator('explore_map', '探索界面')
    prompt = locator('explore_exit_dialog', '探索退出战斗')
    nav = SceneNavigator().scene(Scene.EXPLORE_EXIT_CONFIRM, prompt).scene(Scene.EXPLORE_MAP, map_marker)
    device = FakeDevice([
        Frame('unknown'),
        Frame('covered_map', {id(map_marker): (15, 20, 30, 40), id(prompt): (200, 250, 100, 80)}),
        Frame('map', {id(map_marker): (15, 20, 30, 40)}),
    ], 'unknown')
    tick = Tick(device, device.screenshot())
    assert not nav.is_scene(Scene.EXPLORE_MAP, tick)
    assert device.matches == [(1, id(map_marker))]

    device.current = 'covered_map'
    tick = Tick(device, device.screenshot())
    assert not nav.is_scene(Scene.EXPLORE_MAP, tick)
    assert nav.detect(tick) is Scene.EXPLORE_EXIT_CONFIRM

    device.current = 'map'
    tick = Tick(device, device.screenshot())
    assert nav.is_scene(Scene.EXPLORE_MAP, tick)
    assert nav.detect(tick) is Scene.EXPLORE_MAP


def test_return_scene_scan_skips_other_pages_on_misses_without_caching_a_partial_result():
    map_page = evidence(('explore_map', '探索界面'), ('explore_map', '式神录'))
    exit_dialog = evidence(('explore_exit_dialog', '探索退出战斗'), ('explore_exit_dialog', '探索_退出确认'))
    device = FakeDevice([
        Frame('home', evidence(('庭院灯笼', '加成'))),
        Frame('covered-map', map_page | exit_dialog),
        Frame('map', map_page),
    ], 'home')
    nav = create_navigator(Settings())
    candidates = (Scene.EXPLORE_MAP, Scene.EXPLORE_CHAPTER, Scene.EXPLORE)

    home = Tick(device, device.screenshot())
    assert detect_scene_among(nav, home, candidates) is None
    assert {marker for _, marker in device.matches} == {
        id(locator('explore_map', '探索界面')), id(locator('explore_chapter', '探索按钮')),
        id(locator('加成管理', '探索主界面加成')),
    }
    assert nav.detect(home) is Scene.COURTYARD

    device.current = 'covered-map'
    covered = Tick(device, device.screenshot())
    assert detect_scene_among(nav, covered, candidates) is None
    assert nav.detect(covered) is Scene.EXPLORE_EXIT_CONFIRM

    device.current = 'map'
    assert detect_scene_among(nav, Tick(device, device.screenshot()), candidates) is Scene.EXPLORE_MAP


@pytest.mark.parametrize(('target', 'other', 'banner', 'other_banner', 'title', 'other_title'), [
    (Scene.LIUDAO, Scene.LIUDAO_JUE, '月之海', '孔雀国', ('liudao_entry', '月之海标题'), ('jue_entry', '孔雀国标题')),
    (Scene.LIUDAO_JUE, Scene.LIUDAO, '孔雀国', '月之海', ('jue_entry', '孔雀国标题'), ('liudao_entry', '月之海标题')),
])
def test_six_paths_switches_realms_and_enters_only_the_requested_lobby(
        fake_clock, target, other, banner, other_banner, title, other_title):
    hub = ('six_paths_selection', '六道标题')
    back = ('六道椒图', '左上角返回')
    selected = ('six_paths_selection', banner)
    change = ('six_paths_selection', '更替副本')
    choose = ('six_paths_picker', banner + '图标')
    rules = ('liudao_entry', '六道玩法详情')
    frames = [
        Frame('other-lobby', evidence(other_title, rules, back), 'hub-other'),
        Frame('hub-other', evidence(hub, ('six_paths_selection', other_banner), change), 'picker'),
        Frame('picker', evidence(hub, ('six_paths_picker', '更替标题'), change, choose), 'hub-target'),
        Frame('hub-target', evidence(hub, selected, change), 'target'),
        Frame('target', evidence(title, rules, back)),
    ]
    buttons = [(10, 20, 40, 30), (399, 237, 40, 30), (610, 150, 40, 30), (338, 167, 40, 30)]
    for frame, key, button in zip(frames, (back, change, choose, selected), buttons):
        frame.hits[id(locator(*key))] = button
    device = FakeDevice(frames, 'other-lobby', fake_clock)
    nav = create_navigator(Settings())
    context = ExecutionContext('六道切换')
    assert nav.detect(Tick(device, device.screenshot(), context)) is other
    for _ in range(20):
        if nav.ensure(target, Tick(device, device.screenshot(), context)) is NavigationState.READY:
            break
    assert device.current == 'target'
    assert device.actions == list(zip(('other-lobby', 'hub-other', 'picker', 'hub-target'), buttons))


def test_six_paths_realm_title_alone_does_not_route_out_of_a_paid_round():
    frame = Frame('active-islands', evidence(('liudao_entry', '月之海标题'), ('六道椒图', '唤息'),
                                            ('六道椒图', '左上角返回')))
    device = FakeDevice([frame], frame.name)
    nav = create_navigator(Settings())
    assert nav.ensure(Scene.EXPLORE, Tick(device, device.screenshot())) is NavigationState.WAITING
    assert not device.actions


@pytest.mark.parametrize('entry', [('explore', '六道快捷入口'), ('六道觉', '六道之门入口')])
def test_six_paths_connects_the_hub_and_explore_in_both_directions(fake_clock, entry):
    hub = ('six_paths_selection', '六道标题')
    back = ('六道椒图', '左上角返回')
    explore = ('加成管理', '探索主界面加成')
    device = FakeDevice([Frame('explore', evidence(explore, entry), 'hub'),
                         Frame('hub', evidence(hub, back), 'explore')], 'explore', fake_clock)
    nav = create_navigator(Settings())
    for scene in (Scene.SIX_PATHS, Scene.EXPLORE):
        context = ExecutionContext('六道接续')
        for _ in range(4):
            if nav.ensure(scene, Tick(device, device.screenshot(), context)) is NavigationState.READY:
                break
        assert nav.detect(Tick(device, device.screenshot(), context)) is scene
    assert [frame for frame, _ in device.actions] == ['explore', 'hub']


def test_six_paths_returns_from_each_page_on_its_first_ready_frame(fake_clock):
    back = ('六道椒图', '左上角返回')
    lobby = evidence(('liudao_entry', '月之海标题'), ('liudao_entry', '六道玩法详情'), back)
    hub = evidence(('six_paths_selection', '六道标题'), back)
    frames = [
        Frame('lobby', lobby, 'leaving-lobby'),
        Frame('leaving-lobby', lobby, after_captures=(1, 'loading-hub')),
        Frame('loading-hub', hub | evidence(('liudao_map', '场景加载')), after_captures=(1, 'hub')),
        Frame('hub', hub, 'explore'),
        Frame('explore', evidence(('加成管理', '探索主界面加成'))),
    ]
    device = FakeDevice(frames, 'lobby', fake_clock)
    nav = create_navigator(Settings())
    context = ExecutionContext('六道椒图')

    def advance():
        return nav.ensure(Scene.EXPLORE, Tick(device, device.screenshot(), context))

    assert advance() is NavigationState.WAITING
    assert [frame for frame, _ in device.actions] == ['lobby']
    for _ in range(2):
        assert advance() is NavigationState.WAITING
        assert [frame for frame, _ in device.actions] == ['lobby']
    assert advance() is NavigationState.WAITING
    assert [frame for frame, _ in device.actions] == ['lobby', 'hub']
    assert advance() is NavigationState.READY


def test_painting_return_closes_the_boss_detail_before_leaving_the_gallery(fake_clock):
    detail_close = ('gallery', '首领详情关闭')
    detail_scroll = ('gallery', '分享蓝票_式神绘卷')
    gallery_back = ('gallery', '分享蓝票_图鉴返回')
    frames = [
        Frame('painting', evidence(('boss_scroll', '分享蓝票_绘卷分享'),
                                   ('share', '分享蓝票_分享返回')), 'detail'),
        Frame('detail', evidence(detail_close, detail_scroll, gallery_back,
                                 ('gallery', 'gallery_boss_label')), 'gallery'),
        Frame('gallery', evidence(gallery_back, ('gallery', 'gallery_boss_label')), 'home'),
        Frame('home', evidence(('庭院灯笼', '加成'))),
    ]
    frames[1].hits[id(locator(*detail_close))] = (1119, 91, 53, 51)
    device = FakeDevice(frames, 'painting', fake_clock)
    nav = create_navigator(Settings())
    context = ExecutionContext('绘卷后接寄养')
    for _ in range(12):
        if nav.ensure(Scene.COURTYARD, Tick(device, device.screenshot(), context)) is NavigationState.READY:
            break
    assert [name for name, _ in device.actions] == ['painting', 'detail', 'gallery']
    assert device.actions[1][1] == (1119, 91, 53, 51)


def test_contract_settings_and_its_help_are_closed_before_starting_a_search(fake_clock):
    group = 'qiling_search_settings'
    map_markers = live('qiling_title', 'qiling_search')
    settings = evidence((group, '搜索设置标题'), (group, '搜索设置取消'))
    frames = [
        Frame('rules', map_markers | settings | evidence((group, '搜索规则标题')), 'settings'),
        Frame('settings', map_markers | settings, 'map'),
        Frame('map', map_markers),
    ]
    frames[1].hits[id(locator(group, '搜索设置取消'))] = (506, 446, 94, 40)
    device = FakeDevice(frames, 'rules', fake_clock)
    nav = create_navigator(Settings())
    context = ExecutionContext('契灵')
    assert [nav.ensure(Scene.CONTRACT_SELECT, Tick(device, device.screenshot(), context)) for _ in range(3)] == [
        NavigationState.WAITING, NavigationState.WAITING, NavigationState.READY,
    ]
    assert device.actions == [('rules', (628, 508, 26, 22)), ('settings', (506, 446, 94, 40))]


@pytest.mark.parametrize(('marker', 'dismiss'), [
    (('qiling_map', '说明关闭'), (1170, 56, 34, 35)),
    (('qiling_map', '强力探查符标题'), (940, 345, 80, 80)),
    (('reward_dialog', '每周商店_获得奖励'), (609, 480, 64, 40)),
])
def test_contract_map_popup_owns_inputs_until_it_closes(fake_clock, marker, dismiss):
    from yys.handlers.qiling import on_map

    markers = live('qiling_title', 'qiling_search')
    modal = {**markers, id(locator(*marker)): (1170, 56, 34, 35)}
    device = FakeDevice([Frame('modal', modal, 'map'), Frame('map', markers)], 'modal', fake_clock)
    nav = create_navigator(Settings())
    context = ExecutionContext('契灵')
    tick = Tick(device, device.screenshot(), context)
    assert nav.detect(tick) is Scene.CONTRACT_MAP_OVERLAY
    assert not on_map(tick)
    assert nav.ensure(Scene.CONTRACT_SELECT, tick) is NavigationState.WAITING
    assert nav.ensure(Scene.CONTRACT_SELECT, Tick(device, device.screenshot(), context)) is NavigationState.READY
    assert device.actions == [('modal', dismiss)]


@pytest.mark.parametrize('overlay,close_area', [
    ('preset', (208, 668, 230, 48)), ('picker', (942, 617, 30, 22)),
])
def test_modal_exit_returns_to_underlying_route_before_next_input(fake_clock, overlay, close_area):
    back = ('六道椒图', '左上角返回')
    hub = evidence(('six_paths_selection', '六道标题'), back)
    markers = (evidence(('preset', '阴界预设边框')) if overlay == 'preset'
               else hub | evidence(('six_paths_picker', '更替标题')))
    frames = [Frame('overlay', markers, 'hub'), Frame('hub', hub, 'explore'),
              Frame('explore', evidence(('加成管理', '探索主界面加成')))]
    device = FakeDevice(frames, 'overlay', fake_clock)
    nav = create_navigator(Settings())
    context = ExecutionContext('六道')
    for _ in range(12):
        if nav.ensure(Scene.EXPLORE, Tick(device, device.screenshot(), context)) is NavigationState.READY:
            break
    assert device.current == 'explore'
    assert device.actions[0] == ('overlay', close_area)
    assert [name for name, _ in device.actions] == ['overlay', 'hub']
