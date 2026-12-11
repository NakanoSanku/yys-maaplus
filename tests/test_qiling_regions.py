from dataclasses import replace

from maaplus import App, DONE, script
import pytest

from yys.handlers.qiling import MapEntry, TARGET_REGIONS
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.steps import region_box
from yys.ui.screens.qiling.qiling_map import QilingMapUI
from .fakes import FakeDevice, Frame, evidence, live
from .test_dungeon_flows import explore, qiling_count, qiling_page, run_task
from yys.handlers.common import Status


@pytest.mark.parametrize('index,name', tuple(enumerate(('针女', '薙魂', '月魔兔', '狐火'))))
def test_choose_visible_region_card_then_verify_exact_contract(index, name, fake_clock):
    defaults = Settings()
    config = replace(defaults.qiling, target=name, target_policy='existing_only')
    region = (910, 300, 120, 41)
    location = (58, 653, 50, 28)
    frames = [
        Frame('map', live('qiling_title') | {id(QilingMapUI.地域入口): location}, 'regions'),
        Frame('regions', {id(QilingMapUI.地域页标题): (130, 20, 75, 35),
                          id(QilingMapUI.地域列表): {'text': '逢魔之原', 'box': region}}, 'other'),
        Frame('other', live('qiling_title') | qiling_count(index, '×2') | {id(QilingMapUI.当前地域): {'text':'逢魔之原'}}, 'detail'),
        Frame('detail', qiling_page(name)),
    ]
    device = FakeDevice(frames, 'map', fake_clock)
    entry = MapEntry(config, create_navigator(defaults))
    @script
    def check(s):
        assert (yield from entry.run(s)) is None
        return DONE
    with App.from_runtime(device) as app:
        app.task('契灵选择', check).submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.actions == [('map', location), ('regions', region), ('other', region_box(TARGET_REGIONS[index]))]


def test_multi_target_uses_lower_priority_before_spending_on_search(fake_clock):
    config = replace(Settings().qiling, targets=('火灵', '茨球'))
    map_hits = live('qiling_title', 'qiling_search') | evidence(('qiling_map', 'qiling_empty_1')) | qiling_count(2, '×1')
    device = FakeDevice([Frame('map', map_hits, 'detail'), Frame('detail', qiling_page('茨球'))], 'map', fake_clock)
    entry = MapEntry(config, create_navigator(Settings()))
    @script
    def check(s):
        assert (yield from entry.run(s)) is None
        return DONE
    with App.from_runtime(device) as app:
        app.task('按优先级选择契灵', check).submit()
        app.run(interval=0, raise_on_failure=True)
    assert entry.target == '茨球' and entry.searches == 0
    assert device.actions == [('map', region_box(TARGET_REGIONS[2]))]


@pytest.mark.parametrize('stop', [True, False])
def test_confirmed_capture_failure_can_stop_or_continue_to_one_remaining_attempt(stop, fake_clock):
    defaults = Settings()
    settings = replace(defaults, qiling=replace(defaults.qiling, times=2, auto_summon=False, stop_on_capture_fail=stop))
    selection = live('qiling_title') | qiling_count(0, '×2') | evidence(('契灵', '契灵返回'))
    page = qiling_page() | evidence(('契灵', '契灵返回'))
    reward = evidence(('结算', 'settlements/契灵达摩结算'))
    frames = [Frame('map', selection, 'page'), Frame('page', page, 'fight'),
              Frame('fight', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'failed-capture')),
              Frame('failed-capture', evidence(('qiling_challenge', '放弃结契')), 'reward'),
              Frame('reward', reward, 'return'), Frame('return', page, 'map-end' if stop else 'second'),
              Frame('second', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'captured')),
              Frame('captured', evidence(('契灵', '捕获成功_图色')), 'second-reward'),
              Frame('second-reward', reward, 'end-page'), Frame('end-page', page, 'map-end'),
              Frame('map-end', selection, 'explore'), explore()]
    device, handler = run_task('qiling', frames, fake_clock, settings=settings, times=2,
                               status=Status.SKIPPED if stop else Status.COMPLETED)
    assert handler.result.details['capture_failures'] == 1
    assert handler.result.details['attacks'] == (1 if stop else 2)
    assert handler.completed == (0 if stop else 1) and device.current == 'explore'
