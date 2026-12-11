from dataclasses import replace

from maaplus import App, TaskFailedError, Tick
import pytest

from yys.console.models import write_json
from yys.console.safety import active_safety_warnings
from yys.console.service import ConsoleService
from yys.handlers.common import Status
from yys.navigation import create_navigator
from yys.handlers.delegation import live_missions
from yys.pending_journals import list_pending, resolve_pending
from yys.persistence import Journal, journal_scope
from yys.profiles import DAILY_COLLECTION_PLAN
from yys.settings import Settings
from yys.tasks import register_tasks
from yys.ui.screens.exploration.delegation import DelegationUI as UI
from .fakes import FakeDevice, Frame, evidence


def rows(*elements):
    return {'results': [{'text': text, 'box': box} for text, box in elements]}


def missions(*items):
    names, states, rewards = [], [], []
    for i, (name, reward, state) in enumerate(items):
        y = 170 + i * 109
        names.append((name, (164, y, 112, 30)))
        rewards.append((reward, (534, y, 60, 28)))
        if state == '领取':
            states.append(('已完成', (697, y, 65, 27)))
        states.append((state, (920, y, 96, 32)))
    return evidence(('delegation', '标题'), ('delegation', '列表标识'), ('delegation', '返回'),
                    ('delegation', '末页')) | {
        id(UI.任务名称): rows(*names), id(UI.任务状态): rows(*states), id(UI.奖励类型): rows(*rewards)}


def roster(name, cost, selected=()):
    selected_names = [(label, (273 + 238 * i, 201, 88, 34)) for i, label in enumerate(selected)]
    return evidence(('delegation', '开始'), ('delegation', '返回')) | {
        id(UI.详情任务名): {'text': name}, id(UI.队伍进度): {'text': f'已选 {len(selected)}/2'},
        id(UI.体力消耗): {'text': f'消耗体力：{cost}'}, id(UI.已选式神): rows(*selected_names),
        id(UI.候选式神): rows(('不合格', (180, 399, 115, 34)), ('雪女 推荐', (350, 399, 115, 34)),
                             ('大天狗 6星', (690, 399, 115, 34)), ('大天狗2', (830, 399, 115, 34)))}


class DelegationDevice(FakeDevice):
    def swipe(self, points, *args, **kwargs):
        # The recorded list fits on one page. An end-of-list swipe leaves it in place.
        self.acted.add(self.captures)
        self.actions.append((self.current, tuple(points)))
        return True


def task(settings, frames, clock, key='delegation'):
    device = DelegationDevice(frames, frames[0].name, clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)[key]
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    return handler.result, device.actions


BACK = [Frame('explore', evidence(('加成管理', '探索主界面加成'), ('进入突破界面', '返回庭院')), 'home'),
        Frame('home', evidence(('庭院灯笼', '加成')))]


def test_delegation_picks_configured_reward_and_verifies_each_member_cost_and_receipt(fake_clock, tmp_path):
    defaults = Settings()
    settings = replace(defaults, delegation=replace(defaults.delegation, dispatch_missions=True,
                       max_missions=1, max_stamina_per_mission=48, priorities=('金币', '鸟之羽')))
    assert 'delegation.dispatch_missions' in {w['key'] for w in active_safety_warnings(settings, 'delegation')}
    first = ('虫之印', '经验', '领取')
    second = ('鸟之羽', '体力', '可委派')
    third = ('找猫', '金币', '可委派')
    page = missions(second, third)
    after = missions(second, ('找猫', '金币', '进行中'))
    frames = [Frame('explore-start', evidence(('加成管理', '探索主界面加成'), ('delegation', '探索入口')), 'list'),
              Frame('list', missions(first, second, third), 'received'),
              Frame('received', evidence(('reward_dialog', '一键每日_获得奖励')), 'available'),
              Frame('available', page, 'empty'), Frame('empty', roster('找猫', 48), 'one'),
              Frame('one', roster('找猫', 48, ('雪女',)), 'two'),
              Frame('two', roster('找猫', 48, ('雪女', '大天狗')), 'confirm'),
              Frame('confirm', evidence(('delegation', '最终确认')) | {
                    id(UI.详情任务名): {'text': '找猫'}, id(UI.体力消耗): {'text': '消耗体力：48'}}, 'active'),
              Frame('active', after, 'explore'), *BACK]
    with journal_scope(tmp_path):
        receipt, actions = task(settings, frames, fake_clock)
    assert receipt.status is Status.COMPLETED
    assert receipt.details == {'claimed': ['虫之印'], 'dispatched': ['找猫'], 'skipped': [], 'stamina_spent': 48}
    assert ('available', (920, 279, 96, 32)) in actions
    assert ('empty', (350, 399, 115, 34)) in actions and ('one', (690, 399, 115, 34)) in actions


def test_delegation_skips_unapproved_cost_and_default_never_enters_dispatch(fake_clock):
    defaults = Settings()
    page = missions(('虫之印', '经验', '可委派'))
    receipt, actions = task(defaults, [Frame('available', page, 'explore'), *BACK], fake_clock)
    assert receipt.status is Status.SKIPPED and ('available', (920, 170, 96, 32)) not in actions
    settings = replace(defaults, delegation=replace(defaults.delegation, dispatch_missions=True, max_stamina_per_mission=40))
    receipt, actions = task(settings, [Frame('available', page, 'expensive'), Frame('expensive', roster('虫之印', 41), 'returned'),
                                      Frame('returned', page, 'explore'), *BACK], fake_clock)
    assert receipt.details == {'claimed': [], 'dispatched': [], 'skipped': ['虫之印'], 'stamina_spent': 0}
    assert all(bound != (350, 399, 115, 34) for _, bound in actions)


def test_delegation_skips_top_edge_partial_card_and_retains_complete_rows(fake_clock):
    fields = {id(UI.任务名称): rows(('虫之印', (1120, 266, 98, 28))),
              id(UI.任务状态): rows(('进行中', (1120, 314, 98, 28)))}
    device = FakeDevice([Frame('list', fields)], 'list', fake_clock)
    missions = live_missions(Tick(device, device.screenshot()), ((1232, 150, 22, 18), (1232, 352, 22, 18)))
    row, = missions
    assert row.name == '虫之印' and row.state == 'active'


def test_delegation_records_dispatch_until_explicit_reconciliation(fake_clock, tmp_path):
    defaults = Settings()
    config = replace(defaults, delegation=replace(defaults.delegation, dispatch_missions=True, wait_timeout_ms=3000,
                     max_stamina_per_mission=48, priorities=('金币',)))
    page = missions(('找猫', '金币', '可委派'))
    goal = [Frame('available', page, 'empty'), Frame('empty', roster('找猫', 48), 'one'),
            Frame('one', roster('找猫', 48, ('雪女',)), 'two'),
            Frame('two', roster('找猫', 48, ('雪女', '大天狗')), 'no-receipt'), Frame('no-receipt', {})]
    with journal_scope(tmp_path):
        with pytest.raises(TaskFailedError, match='未见委派成功回执'):
            task(config, goal, fake_clock)
        intent, = list_pending(tmp_path)
        result, actions = task(config, [Frame('home', evidence(('庭院灯笼', '加成')))], fake_clock)
        assert result.status is Status.FAILED and not actions
        assert intent['entry'] == '找猫' and intent['details']['quantity'] == 48
        resolve_pending(tmp_path, 'delegation', intent['entry'], intent['revision'], 'confirmed', confirm=True)
        assert 'pending' not in Journal('delegation').read()


def test_daily_collection_migrates_once_and_respects_removal(tmp_path):
    folder = tmp_path / '.maaplus/console'
    write_json(folder / 'queues.json', {'queues': {}, 'presets': [{'id': 'mine', 'name': '自定', 'items': [{'task': 'mail'}]}]})
    def service():
        return ConsoleService(tmp_path, start_scheduler=False, discovery_runner=lambda *args, **kwargs: None)
    original = service()
    try:
        plans = {p['id']: p for p in original.list_presets()}
        assert [i['task'] for i in plans['daily-collection']['items']] == ['mail', 'flower', 'stamina_box', 'experience_box', 'delegation']
        assert plans['mine']['name'] == '自定'
        original.delete_preset(DAILY_COLLECTION_PLAN['id'])
    finally:
        original.close()
    reloaded = service()
    try:
        assert [p['id'] for p in reloaded.list_presets()] == ['mine']
    finally:
        reloaded.close()


def test_registered_experience_box_collects_and_confirms_the_scoped_empty_page(fake_clock):
    base = evidence(('寄养', '结界换肤'), ('寄养', '一键返回'))
    popup = evidence(('stamina_box', '酒壶标题'), ('stamina_box', '关闭'))
    frames = [Frame('barrier', base | evidence(('barrier', '经验酒壶')), 'wine'),
              Frame('wine', popup | evidence(('stamina_box', '酒壶领取')), 'empty'),
              Frame('empty', popup, 'back'), Frame('back', base, 'guild'),
              Frame('guild', evidence(('寄养', '进入结界'), ('庭院事务', '阴阳寮返回')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    receipt, actions = task(Settings(), frames, fake_clock, 'experience_box')
    assert receipt.status is Status.COMPLETED and receipt.details == {'collected': True}
    assert [page for page, _ in actions] == ['barrier', 'wine', 'empty', 'back', 'guild']
