"""Real App + graph + guards, scripted semantic frames, no device connections."""
from dataclasses import replace
import pytest
from maaplus import App, TaskStatus
from yys.settings import Settings
from yys.navigation import create_navigator
from yys.guards import register_guards
from yys.tasks import register_tasks, find_task
from yys.flows.common import Status
from .fakes import FakeDevice, Frame, evidence, live, page_label


def run_task(key, frames, clock, *, settings=None, initial=None):
    settings = settings or Settings()
    config = replace(getattr(settings, key), times=1, max_attacks=3, prepare_stable_ms=0)
    settings = replace(settings, **{key: config})
    device = FakeDevice(frames, initial or frames[0].name, clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        register_guards(app, settings)
        handle, handler = register_tasks(app, settings)[key]
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handle.status is TaskStatus.DONE
        assert handler.result.status is Status.COMPLETED, handler.result
    return device, handler


def explore(**kwargs):
    return Frame('explore', evidence(('加成管理', '探索主界面加成'), **kwargs))


@pytest.mark.parametrize('key', ['secret', 'hero_experience', 'hero_skill'])
def test_dungeon_graph_battle_duplicate_reward_and_return(key, fake_clock):
    spec = find_task(key)
    page = {**evidence((spec.group, spec.challenges[0]), (spec.group, spec.locked[0])), **page_label(key)}
    back = '秘闻界面关闭' if key == 'secret' else '退出'
    frames = [Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/' + spec.success[0])), 'duplicate'),
              Frame('duplicate', evidence(('结算', 'settlements/' + spec.success[0])), 'return'),
              Frame('return', {**page, **evidence((spec.group, back))}, 'selection'),
              Frame('selection', evidence((spec.group, '进入秘闻' if key == 'secret' else '鬼兵演武副本'),
                    (spec.group, '返回二' if key == 'secret' else '退出')), 'explore'), explore()]
    device, handler = run_task(key, frames, fake_clock)
    assert handler.completed == 1
    assert device.current == 'explore'
    assert [name for name, _ in device.actions].count('page') == 1


def test_secret_missed_start_retries_instead_of_hard_stop(fake_clock):
    spec = find_task('secret')
    page = evidence(('秘闻副本', '秘闻挑战'), ('秘闻副本', '秘闻上锁'))
    frames = [Frame('miss', page, 'page'), Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/竞速结算')), 'return'),
              Frame('return', {**page, **evidence(('秘闻副本', '秘闻界面关闭'))}, 'selection'),
              Frame('selection', evidence(('秘闻副本', '进入秘闻'), ('秘闻副本', '返回二')), 'explore'), explore()]
    device, handler = run_task('secret', frames, fake_clock)
    assert handler.completed == 1
    assert [name for name, _ in device.actions][:2] == ['miss', 'page']
    assert handler.result.details['attacks'] == 1
    assert handler.result.details['challenge_clicks'] == 2



def test_secret_first_clear_victory_screen_then_page_counts_once(fake_clock):
    # Live 2026-11-13: first clear shows only 通用胜利结算, then the challenge page; no 竞速结算.
    page = evidence(('秘闻副本', '秘闻挑战'), ('秘闻副本', '秘闻上锁'))
    frames = [Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'victory')),
              Frame('victory', evidence(('结算', 'settlements/通用胜利结算')), 'return'),
              Frame('return', {**page, **evidence(('秘闻副本', '秘闻界面关闭'))}, 'selection'),
              Frame('selection', evidence(('秘闻副本', '进入秘闻'), ('秘闻副本', '返回二')), 'explore'), explore()]
    device, handler = run_task('secret', frames, fake_clock)
    assert handler.completed == 1
    assert handler.result.details['attacks'] == 1


@pytest.mark.parametrize('role,size', [('leader', 2), ('leader', 3), ('member', 2), ('member', 3)])
def test_team_leader_waits_member_never_challenges(role, size, fake_clock):
    settings = Settings()
    settings = replace(settings, team=replace(settings.team, role=role, size=size))
    room = evidence(('副本组队', '组队界面'), ('副本组队', '组队上锁'), ('副本组队', '组队挑战'))
    waiting = {**room, **evidence(('副本组队', '第二队友空位'))}
    frames = [Frame('wait', waiting, after_captures=(4, 'room')),
              Frame('room', room, 'battle', after_captures=(4, 'battle') if role == 'member' else None),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/组队专用结算')), 'return'),
              Frame('return', {**room, **evidence(('副本组队', '返回'))}, 'exit'),
              Frame('exit', evidence(('副本组队', '确认退出'), ('副本组队', '退出组队确定')), 'explore'), explore()]
    device, handler = run_task('team', frames, fake_clock, settings=settings)
    assert handler.completed == 1
    names = [name for name, _ in device.actions]
    if role == 'member':
        assert 'room' not in names and 'wait' not in names
    if role == 'leader' and size == 3:
        assert 'wait' not in names


def test_digui_select_one_daily_slot_and_settle(fake_clock, monkeypatch):
    monkeypatch.setattr('yys.flows.digui.challenge_hour', lambda: True)
    from yys.ui.digui import marker
    home = evidence(('地域鬼王', '筛选'), ('地域鬼王', '今日挑战'))
    hot = {**home, **evidence(('地域鬼王', '热门'), ('地域鬼王', '未选择')),
           id(marker('challenge', 0, 0)): (900, 240, 50, 40)}
    page = evidence(('地域鬼王', '地鬼挑战按钮'), ('地域鬼王', '地鬼上锁'), ('地域鬼王', '极'), ('地域鬼王', '一级'))
    frames = [Frame('home', home, 'hot'), Frame('hot', hot, 'page'), Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/通用达摩奖励')), 'return'),
              Frame('return', {**page, **evidence(('地域鬼王', '地鬼红叉'))}, 'home_return'),
              Frame('home_return', {**home, **evidence(('地域鬼王', '返回庭院'))}, 'courtyard'),
              Frame('courtyard', evidence(('庭院灯笼', '加成')))]
    device, handler = run_task('digui', frames, fake_clock)
    assert handler.completed == 1
    assert device.current == 'courtyard'


def qiling_count(index, text):
    from yys.ui.ocr import OCR
    return {id(getattr(OCR, f'qiling_count_{index}')): {'box': (10, 20, 30, 40), 'text': text}}


def test_qiling_found_target_opens_contract_and_battles(fake_clock):
    # Default target 镇墓兽 (平安京 index 0) already found: ×1 on the new map.
    settings = Settings()
    settings = replace(settings, qiling=replace(settings.qiling, auto_summon=False, times=1))
    selection = {**live('qiling_title'), **qiling_count(0, '×1')}
    page = evidence(('契灵', '契灵上锁'), ('契灵', '挑战'))
    frames = [Frame('selection', selection, 'page'), Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(3, 'capture')),
              Frame('capture', evidence(('契灵', '捕获成功_图色')), 'reward'),
              Frame('reward', evidence(('结算', 'settlements/契灵达摩结算')), 'return'),
              Frame('return', {**page, **evidence(('契灵', '契灵返回'))}, 'selection_return'),
              Frame('selection_return', {**selection, **evidence(('契灵', '契灵返回'))}, 'explore'), explore()]
    device, handler = run_task('qiling', frames, fake_clock, settings=settings)
    assert handler.completed == 1
    assert handler.result.details['searches'] == 0
    assert [name for name, _ in device.actions].count('capture') == 1


def test_qiling_unfound_target_searches_then_contracts(fake_clock):
    settings = Settings()
    settings = replace(settings, qiling=replace(settings.qiling, auto_summon=False, times=1, max_searches=2))
    empty = {**live('qiling_title', 'qiling_search'), **qiling_count(0, '+')}
    found = {**live('qiling_title', 'qiling_search'), **qiling_count(0, 'x1')}
    page = evidence(('契灵', '契灵上锁'), ('契灵', '挑战'))
    frames = [Frame('empty', empty, 'search_battle', after_captures=(6, 'search_battle')),
              Frame('search_battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'search_win')),
              Frame('search_win', evidence(('结算', 'settlements/通用胜利结算')), 'found'),
              Frame('found', found, 'page'), Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/契灵达摩结算')), 'return'),
              Frame('return', {**page, **evidence(('契灵', '契灵返回'))}, 'back'),
              Frame('back', {**found, **evidence(('契灵', '契灵返回'))}, 'explore'), explore()]
    device, handler = run_task('qiling', frames, fake_clock, settings=settings)
    assert handler.completed == 1
    assert handler.result.details['searches'] == 1
    assert handler.result.details['attacks'] == 2


def test_qiling_stops_when_search_budget_is_zero(fake_clock):
    settings = Settings()
    settings = replace(settings, qiling=replace(settings.qiling, auto_summon=False, times=1, max_searches=0))
    empty = {**live('qiling_title', 'qiling_search'), **qiling_count(0, '+'), **evidence(('契灵', '契灵返回'))}
    frames = [Frame('empty', empty, 'explore'), explore()]
    device, handler = run_task('qiling', frames, fake_clock, settings=settings)
    assert handler.completed == 0
    assert 'not found after 0 searches' in handler.result.reason
    assert [name for name, _ in device.actions] == ['empty']


def test_parse_qiling_count_and_map_action():
    from yys.decisions.dungeons import QilingMapAction, parse_qiling_count, qiling_map_action
    assert [parse_qiling_count(text) for text in ('x1', '×1', 'X12', ' x 3 ')] == [1, 1, 12, 3]
    assert [parse_qiling_count(text) for text in ('+', 'X', '十', 'Tk', 'f', '', None)] == [0] * 7
    assert qiling_map_action(1, 5, 5) is QilingMapAction.CONTRACT
    assert qiling_map_action(0, 0, 1) is QilingMapAction.SEARCH
    assert qiling_map_action(0, 1, 1) is QilingMapAction.STOP


@pytest.mark.parametrize('key,group,entry', [('secret', '秘闻副本', '秘闻副本入口'),
                                          ('hero_experience', '英杰经验本', '英杰试炼入口'),
                                          ('hero_skill', '英杰技能本', '英杰试炼入口')])
def test_entry_routes_from_explore(key, group, entry, fake_clock):
    spec = find_task(key)
    page = {**evidence((group, spec.locked[0]), (group, spec.challenges[0])), **page_label(key)}
    middle = '进入秘闻' if key == 'secret' else '鬼兵演武副本'
    frames = [Frame('explore', evidence(('加成管理', '探索主界面加成'), (group, entry)), 'select'),
              Frame('select', evidence((group, middle), (group, '选择秘闻' if key == 'secret' else middle)), 'selected'),
              Frame('selected', evidence((group, middle)), 'page') if key == 'secret' else Frame('selected', page, 'battle'),
              Frame('page', page, 'battle'),
              Frame('battle', evidence(('副本组队', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/' + spec.success[0])), 'return'),
              Frame('return', {**page, **evidence((group, '秘闻界面关闭' if key == 'secret' else '退出'))}, 'back'),
              Frame('back', evidence((group, middle), (group, '返回二' if key == 'secret' else '退出')), 'done'),
              Frame('done', evidence(('加成管理', '探索主界面加成')))]
    device, _ = run_task(key, frames, fake_clock)
    assert device.current == 'done'
