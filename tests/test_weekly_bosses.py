from dataclasses import replace
from datetime import datetime
import json
from pathlib import Path

import pytest
from maaplus import App

from yys.handlers.common import Status
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import register_tasks
from yys.ui.screens.guild.kirin_challenge import KirinUI
from .fakes import FakeDevice, Frame, evidence
from .test_activities import result


def rows(*elements):
    return {'results': [{'text': name, 'box': box} for name, box in elements]}


def run_task(name, settings, frames, clock):
    device = FakeDevice(frames, frames[0].name, clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)[name]
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    return device, handler.result


@pytest.mark.parametrize('day,boss,hour,minute', [
    (7, '火麒麟', 6, 0), (8, '风麒麟', 10, 30), (8, '风麒麟', 21, 30), (9, '水麒麟', 19, 12), (10, '雷麒麟', 22, 59),
])
def test_kirin_matches_weekday_goes_through_battle_and_returns(day, boss, hour, minute, monkeypatch, fake_clock):
    monkeypatch.setattr('yys.handlers.kirin.game_time', lambda: datetime(2026, 12, day, hour, minute))
    presets = ('狩猎/火', '狩猎/风', '狩猎/水', '狩猎/雷')
    applied = []
    def apply(s, preset, *, entry):
        applied.append((preset, entry))
        yield from ()
    monkeypatch.setattr('yys.handlers.weekly_boss.apply', apply)
    page = evidence(('kirin_challenge', '鬼王专属题头'), ('kirin_challenge', '挑战'), ('kirin_challenge', '返回')) | {id(KirinUI.首领标题): {'text': boss}}
    hunt = evidence(('kirin_challenge', '狩猎战标题'), ('yinjie_map', '返回'))
    guild = evidence(('寄养', '进入结界'), ('庭院事务', '阴阳寮返回'))
    home = evidence(('庭院灯笼', '加成'))
    frames = [Frame('challenge', page, 'battle'),
              Frame('battle', evidence(('battle', '准备_检测在战斗场景')), after_captures=(2, 'won')),
              Frame('won', result('通用达摩奖励'), 'map'), Frame('map', hunt, 'guild'),
              Frame('guild', guild, 'home'), Frame('home', home)]
    settings = Settings()
    settings = replace(settings, kirin=replace(settings.kirin, weekday_presets=presets))
    _, receipt = run_task('kirin', settings, frames, fake_clock)
    assert receipt.status is Status.COMPLETED and receipt.details['boss'] == boss
    assert applied == [(presets[day - 7], ('kirin_challenge', '阵容预设'))]


@pytest.mark.parametrize('day,hour,minute', [(8, 5, 59), (8, 23, 0), (11, 10, 30)])
def test_kirin_skips_outside_the_hunt_window(day, hour, minute, monkeypatch, fake_clock):
    monkeypatch.setattr('yys.handlers.kirin.game_time', lambda: datetime(2026, 12, day, hour, minute))
    device, receipt = run_task('kirin', Settings(), [Frame('idle')], fake_clock)
    assert receipt.status is Status.SKIPPED and not device.actions


@pytest.mark.native
def test_real_kirin_hunt_controls_distinguish_the_challenge_from_the_map():
    import numpy as np
    from PIL import Image
    from maaplus import Tick
    from yys.diagnostics import image_runtime
    from yys.navigation import Scene

    folder = Path('tests/fixtures/live/kirin_challenge')
    manifest = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))
    canvas = Image.new('RGB', (1280, 720))
    navigator = create_navigator(Settings())
    with image_runtime() as runtime:
        for filename, record in manifest.items():
            with Image.open(folder / filename) as crop:
                canvas.paste(crop, tuple(record['crop'][:2]))
            if filename == 'hunt-header.png':
                assert navigator.detect(Tick(runtime, np.asarray(canvas)[:, :, ::-1].copy())) is Scene.YINJIE_MAP
        tick = Tick(runtime, np.asarray(canvas)[:, :, ::-1].copy())
        assert navigator.detect(tick) is Scene.KIRIN
        assert not navigator._has_scene_marker(Scene.YINJIE_MAP, tick)
        assert tick.match(KirinUI.首领竖牌).text == '雷麒麟'
        assert tick.match(KirinUI.挑战).text == '挑战'
        assert tick.match(KirinUI.狩猎队伍预设).text == '队伍预设'


@pytest.mark.parametrize('automatic', [False,True])
def test_encounter_registered_task_four_search_events_quiz_car_and_settlement(monkeypatch, fake_clock, automatic):
    from yys.handlers.demon_encounter import UI
    monkeypatch.setattr('yys.handlers.demon_encounter.game_time', lambda: datetime(2026, 12, 9, 17, 5))
    applied = []
    def apply(s, preset, *, entry):
        applied.append((preset, entry))
        yield from ()
    monkeypatch.setattr('yys.handlers.weekly_boss.apply', apply)
    def page(n):
        return evidence(('demon_encounter', '标题'), ('demon_encounter', '探索'), ('demon_encounter', '返回')) | {
            id(UI.现世进度): {'text': f'现世逢魔 {n}/4'},
            id(UI.挑战次数): {'text': '今日挑战次数:2/2'}}
    quiz = evidence(('demon_encounter', '密信')) | {
        id(UI.题干): {'text': '茨木童子失去的是哪只手？'},
        id(UI.答案): rows(('左手', (400, 300, 85, 33)), ('右手', (400, 390, 85, 33)), ('双手', (400, 462, 85, 33)))}
    car = evidence(('demon_encounter', '模式标题')) | {
        id(UI.模式标题): {'text': '普通逢魔'},
        id(UI.集结列表): rows(('蜃气楼', (250, 205, 75, 25)), ('20/50', (650, 200, 65, 30)), ('加入', (880, 205, 65, 25)),
                            ('土蜘蛛', (250, 260, 75, 25)), ('2/50', (650, 259, 65, 30)), ('加入', (880, 260, 65, 25)),
                            ('土蜘蛛', (250, 307, 75, 25)), ('12/50', (650, 302, 65, 30)), ('加入', (880, 307, 65, 25)))}
    boss = evidence(('demon_encounter', '集结读秒' if automatic else '挑战')) | {id(UI.首领): {'text': '土蜘蛛'}}
    town = evidence(('town', '町中返回'), ('town', '百鬼夜行招牌'))
    frames = [Frame('map0', page(0), 'quiz'), Frame('quiz', quiz, 'map1'),
              Frame('map1', page(1), 'chest'), Frame('chest', evidence(('demon_encounter', '免费宝箱')), 'map2'),
              Frame('map2', page(2), 'discovered'), Frame('discovered', evidence(('demon_encounter', '发现鬼王'), ('demon_encounter', '忽略')), 'map3'),
              Frame('map3', page(3), 'finished'), Frame('finished', page(4) | evidence(('demon_encounter', '达摩奖励')), 'collected'),
              Frame('collected', page(4) | evidence(('demon_encounter', '已领取'), ('demon_encounter', '集结')), 'car'),
              Frame('car', car, 'boss'), Frame('boss', boss, None if automatic else 'battle', after_captures=(360,'battle') if automatic else None),
              Frame('battle', evidence(('battle', '准备_检测在战斗场景')), after_captures=(2, 'won')),
              Frame('won', result('通用达摩奖励'), 'back'), Frame('back', page(4), 'town'),
              Frame('town', town, 'home'), Frame('home', evidence(('庭院灯笼', '加成')))]
    settings = Settings()
    settings = replace(settings, demon_encounter=replace(settings.demon_encounter, join_boss=True,
                       weekday_presets=('', '', '逢魔/周三', '', '', '', '')))
    device, receipt = run_task('demon_encounter', settings, frames, fake_clock)
    assert receipt.status is Status.COMPLETED and receipt.details['boss'] == '土蜘蛛'
    assert applied == [('逢魔/周三', ('demon_encounter', '队伍预设'))]
    assert receipt.details['explorations'] == 4
    assert ('quiz', (400, 390, 85, 33)) in device.actions and ('car', (880, 307, 65, 25)) in device.actions
    assert any(scene == 'boss' for scene,_ in device.actions) is (not automatic)


@pytest.mark.parametrize('event,mode', [('paid', 'skip'), ('jade_icon', 'skip'), ('quiz', 'skip'), ('quiz', 'manual_hold')])
def test_encounter_paid_chest_and_unknown_quiz_go_through_registered_task(event, mode, fake_clock, monkeypatch):
    from yys.handlers.demon_encounter import UI
    monkeypatch.setattr('yys.handlers.demon_encounter.game_time', lambda: datetime(2026, 12, 9, 21, 5))
    base = evidence(('demon_encounter', '标题'), ('demon_encounter', '探索'), ('demon_encounter', '返回'))
    start = base | {id(UI.现世进度): {'text': '现世逢魔 3/4'}}
    end = base | evidence(('demon_encounter', '已领取'), ('demon_encounter', '集结')) | {
        id(UI.现世进度): {'text': '现世逢魔 4/4'}}
    cancel = (450, 541, 87, 31)
    event_hits = {id(UI.取消事件): cancel}
    if event in ('paid', 'jade_icon'):
        event_hits[id(UI.免费宝箱)] = (820, 541, 91, 33)
        if event == 'paid':
            import re
            text = '消耗75魂玉开启宝箱'
            assert re.search(UI.付费宝箱.expected[0], text)
            event_hits[id(UI.付费宝箱)] = {'text': text}
        else:
            event_hits[id(UI.付费宝箱勾玉)] = (786, 538, 21, 28)
    else:
        event_hits |= evidence(('demon_encounter', '密信')) | {
            id(UI.题干): {'text': '用于离线测试的未知问题'}, id(UI.答案): rows(
                ('选项甲', (550, 310, 80, 30)), ('选项乙', (550, 400, 80, 30)), ('选项丙', (550, 470, 80, 30)))}
    frames = [Frame('map', start, 'event'), Frame('event', event_hits, 'end'), Frame('end', end, 'town'),
              Frame('town', evidence(('town', '町中返回'), ('town', '百鬼夜行招牌')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    settings = Settings()
    settings = replace(settings, demon_encounter=replace(settings.demon_encounter, join_boss=True, on_unknown_quiz=mode))
    device, receipt = run_task('demon_encounter', settings, frames, fake_clock)
    event_actions = [area for scene, area in device.actions if scene == 'event']
    if mode == 'manual_hold':
        assert receipt.details['manual_input_required'] and not event_actions
    else:
        assert receipt.status is Status.COMPLETED and receipt.details['explorations'] == 4
        assert event_actions == [cancel] and device.current == 'home'


def test_weekly_marking_identifies_only_separate_enemy_bar_and_confirmed_preparation_name():
    from yys.battle_targets import enemy_bar_region, prepared_ally_slot
    allies = [(x, 310, 102, 6) for x in (180, 370, 590, 780, 990)]
    assert enemy_bar_region(allies) is None
    assert enemy_bar_region(allies + [(590, 143, 102, 6)]) == (621, 171, 40, 35)
    assert enemy_bar_region(allies + [(390, 145, 102, 6), (590, 143, 102, 6)]) is None
    names = ('白狼', '雪女', '姑获鸟', '山兔', '椒图')
    rows_ = [(name, (x, 470, 80, 25)) for name, (x, *_rest) in zip(names, allies)]
    assert prepared_ally_slot(rows_, '姑获鸟') == 2
    assert prepared_ally_slot(rows_[:-1], '姑获鸟') is None
    assert prepared_ally_slot([*rows_, rows_[2]], '姑获鸟') is None


@pytest.mark.parametrize('remaining,completed', [(1, 2), (2, 1)])
def test_two_encounter_bosses_use_independent_presets_and_wait_for_chance_change(remaining, completed, fake_clock, monkeypatch):
    from yys.handlers.demon_encounter import UI

    monkeypatch.setattr('yys.handlers.demon_encounter.game_time', lambda: datetime(2026, 12, 9, 18, 0))
    preset_log = []

    def apply(s, preset, *, entry):
        preset_log.append(preset)
        yield from ()

    monkeypatch.setattr('yys.handlers.weekly_boss.apply', apply)
    map_markers = evidence(('demon_encounter', '标题'), ('demon_encounter', '探索'), ('demon_encounter', '返回'),
                           ('demon_encounter', '已领取'), ('demon_encounter', '极'), ('demon_encounter', '普通'))

    def map_page(chances):
        return map_markers | {id(UI.现世进度): {'text': '现世逢魔4/4'},
                              id(UI.挑战次数): {'text': f'今日挑战次数:{chances}/2'}}

    first, second = (880, 207, 65, 25), (880, 300, 65, 25)

    def assembly(mode, boss, buttons):
        entries = []
        for box in buttons:
            y = box[1]
            entries.extend(((boss, (230, y, 75, 25)), ('12/50', (640, y, 65, 25)), ('加入', box)))
        return {id(UI.模式标题): {'text': mode}, id(UI.集结列表): rows(*entries)}

    def room(name):
        return {id(UI.首领): {'text': name}, id(UI.挑战): (900, 560, 88, 30)}

    extreme = assembly('极·逢魔', '极·荒骷髅', (first, second))
    frames = [Frame('map', map_page(2), 'extreme'),
              Frame('extreme', extreme, 'full'),
              Frame('full', {id(UI.集结已满): {'text': '集结队伍已满'}}, after_captures=(2, 'extreme-retry')),
              Frame('extreme-retry', extreme, 'extreme-loading'),
              Frame('extreme-loading', {id(UI.首领): {'text': '极·荒骷髅'}}, after_captures=(4, 'extreme-room')),
              Frame('extreme-room', room('极·荒骷髅'), 'extreme-result'),
              Frame('extreme-result', result('通用达摩奖励'), 'back'),
              Frame('back', map_page(remaining), 'normal' if remaining == 1 else 'town'),
              Frame('normal', assembly('普通逢魔', '土蜘蛛', (first,)), 'normal-room'),
              Frame('normal-room', room('土蜘蛛'), 'normal-result'),
              Frame('normal-result', result('通用达摩奖励'), 'won'),
              Frame('won', map_page(0), 'town'),
              Frame('town', evidence(('town', '町中返回'), ('town', '百鬼夜行招牌')), 'home'),
              Frame('home', evidence(('courtyard', '庭院灯笼_加成')))]
    settings = Settings()
    settings = replace(settings, demon_encounter=replace(settings.demon_encounter, join_boss=True, mode='both',
        normal_weekday_presets=('', '', '逢魔/普通', '', '', '', ''),
        extreme_weekday_presets=('', '', '逢魔/极', '', '', '', '')))
    device, receipt = run_task('demon_encounter', settings, frames, fake_clock)
    assert receipt.status is Status.COMPLETED and receipt.details['completed'] == completed
    assert preset_log == ['逢魔/极', '逢魔/普通'][:completed]
    assert [battle['mode'] for battle in receipt.details['battles']] == ['extreme', 'normal'][:completed]
    assert ('extreme', first) in device.actions and ('extreme-retry', second) in device.actions
    assert device.current == 'home'


@pytest.mark.parametrize('marker,challenge,enters', [('遇怪',False,True),('发现鬼王',False,False),('发现鬼王',True,True)])
def test_encounter_ordinary_enemy_and_optional_unlisted_boss(marker, challenge, enters, fake_clock, monkeypatch):
    from yys.handlers.demon_encounter import UI
    monkeypatch.setattr('yys.handlers.demon_encounter.game_time', lambda: datetime(2026,12,9,17,35))
    base = evidence(('demon_encounter','标题'), ('demon_encounter','探索'), ('demon_encounter','返回'))
    start = base | {id(UI.现世进度):{'text':'现世逢魔 3/4'}}
    end = base | evidence(('demon_encounter','已领取')) | {id(UI.现世进度):{'text':'现世逢魔 4/4'}}
    attack, skip = (908,553,83,30), (550,544,65,25)
    event = evidence(('demon_encounter',marker)) | {id(UI.首领):{'text':'未列入六大首领的鬼王'},
                                                    id(UI.挑战):attack, id(UI.忽略):skip}
    frames = [Frame('start',start,'enemy'), Frame('enemy',event,'battle' if enters else 'end'),
              Frame('battle',evidence(('battle','准备_检测在战斗场景')),after_captures=(2,'award')),
              Frame('award',result('通用达摩奖励'),'end'),Frame('end',end,'town'),
              Frame('town',evidence(('town','町中返回'),('town','百鬼夜行招牌')),'home'),
              Frame('home',evidence(('庭院灯笼','加成')))]
    base_settings = Settings()
    settings = replace(base_settings,demon_encounter=replace(base_settings.demon_encounter,challenge_discovered=challenge,
                                                             buffs=('御魂加成',)))
    def reject_buffs(*args, **kwargs):
        pytest.fail('event battle attempted to enable boss buffs')
    monkeypatch.setattr('yys.handlers.weekly_boss.switch_buffs', reject_buffs)
    device, receipt = run_task('demon_encounter',settings,frames,fake_clock)
    assert receipt.status is Status.COMPLETED
    assert [box for scene,box in device.actions if scene == 'enemy'] == [attack if enters else skip]
