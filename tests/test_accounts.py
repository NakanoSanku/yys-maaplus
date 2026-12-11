from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from maaplus import App, DONE, ExecutionContext, Tick
from yys.accounts import account_id
from yys.console.models import QueueItem
from yys.handlers.account_switch import AccountSwitchHandler
from yys.handlers.common import HandlerResult, Status
from yys.navigation import create_navigator
from yys.persistence import Journal, device_state_root
from yys.settings import Settings
from yys.tasks import find_task
from yys.ui.screens.common.login import AccountSwitchUI as UI
from .fakes import FakeDevice, Frame, evidence
from .test_console_control_races import SAFE, build_service
from .test_console_plans import run


def account(key):
    return dict(id=key, name=key, channel='已登录游戏中心', login_id='user-' + key,
                role='role-' + key, server='server-' + key, config_file=f'{key}.toml')


def labels(values):
    return {'results': [{'text': value, 'box': (140, 120 + i*68, 160, 30)} for i, value in enumerate(values)]}


class AccountDevice(FakeDevice):
    def __init__(self, clock):
        frames = []
        for key in ('a', 'b'):
            data = account(key)
            home = evidence(('庭院灯笼', '加成')) | {id(UI.庭院角色名): {'text': data['role']}}
            profile = {id(UI.面板标题): {'text': '个人信息'}, id(UI.账号行): labels([data['role'], data['server'], '用户中心']),
                       id(UI.面板返回): {'text': '关闭', 'box': (1120, 45, 45, 42)}}
            center = {id(UI.面板标题): {'text': '切换账号'}, id(UI.账号行): labels(['user-a', 'user-b'])}
            login = evidence(('login', '监听游戏异常_游戏登录界面')) | {id(UI.登录页区服): labels([data['server']])}
            frames.extend([Frame(key+'home', home, key+'profile'), Frame(key+'profile', profile),
                           Frame(key+'center', center), Frame(key+'login', login, key+'home')])
        super().__init__(frames, 'ahome', clock)
        self.trace = None

    def click_area(self, area, **kwargs):
        key, page = self.current[0], self.current[1:]
        if page == 'profile':
            self.frames[self.current].next_click = key + ('home' if area[0] == 1120 else 'center')
        elif page == 'center':
            self.frames[self.current].next_click = ('a' if area[1] == 120 else 'b') + 'login'
        return super().click_area(area, **kwargs)


def test_account_b_starts_from_account_a_exploration_and_verifies_b_before_finish(fake_clock):
    device = AccountDevice(fake_clock)
    device.frames['aexplore'] = Frame('aexplore', evidence(('加成管理', '探索主界面加成'), ('进入突破界面', '返回庭院')), 'ahome')
    device.current = 'aexplore'
    base = Settings()
    profile = account('b')
    settings = replace(base, account_switch=replace(base.account_switch, **{k:profile[k] for k in ('login_id','server','role','channel')}))
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        switch = AccountSwitchHandler(settings.account_switch, app.navigator)
        app.task('切换账号', switch, retries=0).submit()
        app.run(interval=0, raise_on_failure=True)
    assert switch.result.status is Status.COMPLETED and device.current == 'bhome'
    assert [name for name, _ in device.actions][:3] == ['aexplore','ahome','aprofile']


def test_two_accounts_switch_verify_and_keep_all_journals_separate(tmp_path, monkeypatch, fake_clock):
    from yys.console.config_store import save_raw_toml
    device = AccountDevice(fake_clock)
    def build(**kw):
        return App.from_runtime(device, navigator=create_navigator(kw['settings']), trace=kw['trace'])
    def register(app, settings, overrides=None):
        switch = AccountSwitchHandler(settings.account_switch, app.navigator)
        def mail(tick):
            assert device.current == settings.account_switch.role[-1] + 'home'
            for name in ('foster', 'barrier_card', 'purchases', 'roster_catalog'):
                Journal(name).write({'owner': settings.account_switch.role})
            return DONE
        handle = app.task('切换账号', switch, retries=0)
        receipt = HandlerResult(Status.COMPLETED, '', {})
        return {'account_switch': (handle, switch),
                'mail': (app.task(find_task('mail').name, mail, retries=0), SimpleNamespace(completed=1, result=receipt))}
    service = build_service(tmp_path, monkeypatch, builder=build, register=register)
    try:
        profiles = {key: account(key) for key in ('a', 'b')}
        for key in profiles:
            save_raw_toml(tmp_path / (key+'.toml'), SAFE, confirmed=True)
        with pytest.raises(ValueError, match='明确确认'):
            service.update_device('d1', {'accounts': profiles})
        service.update_device('d1', {'accounts': profiles, 'confirm_account_switch': True})
        with pytest.raises(ValueError, match='选择'):
            service.enqueue('d1', task='mail')
        for key in ('a', 'b', 'a'):
            service.enqueue('d1', task='mail', account_id=key)
        run(service)
        assert [item['status'] for item in service.get_queue('d1')] == ['done']*3
        identity = service._ensure_device('d1').identity
        for key in profiles:
            root = device_state_root(tmp_path, identity, key)
            for name in ('foster','barrier_card','purchases','roster_catalog'):
                assert Journal(name, root).read() == {'owner': 'role-' + key}
        assert Journal('active_account', device_state_root(tmp_path, identity)).read() == {'id': 'a'}
        assert not Journal('purchases', device_state_root(tmp_path, identity)).path.exists()
        changed = {**profiles, 'a': {**profiles['a'], 'role': '另一个角色'}}
        with pytest.raises(ValueError, match='已有其他角色的记录'):
            service.update_device('d1', {'accounts': changed, 'confirm_account_switch': True})
    finally:
        service.close()


def test_countdowns_for_two_accounts_on_one_device_are_distinct(tmp_path, monkeypatch):
    service = build_service(tmp_path, monkeypatch)
    try:
        now = service.scheduler._now()
        for i, key in enumerate(('a', 'b')):
            item = QueueItem(id=key, task='foster', account_id=key)
            assert service.scheduler.reschedule_from_countdown('d1', item, (now + timedelta(hours=i+1)).timestamp())
        rules = service.scheduler.list_state()['rules']
        assert {rule['account_id'] for rule in rules} == {'a','b'} and len({r['id'] for r in rules}) == 2
        for invalid in ('../x','COM1','nul','a/b'):
            with pytest.raises(ValueError):
                account_id(invalid)
    finally:
        service.close()

def test_shared_masked_login_requires_same_row_channel():
    from yys.handlers.account_switch import account_row
    first, second = (180, 130, 260, 40), (180, 230, 260, 40)
    rows = [('13****76', first), ('渠道甲', (501, 131, 90, 36)),
            ('13****76', second), ('渠道乙', (501, 234, 90, 34))]
    assert account_row(rows, '13****76', '渠道乙') == second
    assert account_row(rows, '13****76', '渠道丙') is None


@pytest.mark.native
def test_native_courtyard_role_read():
    from pathlib import Path
    from PIL import Image
    import numpy as np
    from yys.diagnostics import image_runtime

    path = Path('tests/fixtures/live/courtyard/20261112T151027_589417.png')
    with image_runtime() as native, Image.open(path) as photo:
        tick = Tick(native, np.asarray(photo.convert('RGB'))[..., ::-1].copy())
        assert tick.match(UI.庭院角色名).text == '梦野重樱'


def test_plan_default_account_applies_to_unbound_items_and_survives_edits(tmp_path, monkeypatch):
    service = build_service(tmp_path, monkeypatch)
    try:
        profiles = {key: account(key) for key in ('a', 'b')}
        service.update_device('d1', {'accounts': profiles, 'confirm_account_switch': True})
        preset = service.save_preset('跨账号', [{'task': 'exploration', 'account_id': 'b', 'stamina_cost': 5},
                                               {'task': 'personal', 'only_if': 'tickets_full'}], rounds=2)
        items = service.apply_preset('d1', preset['id'], account_id='a')
        assert [item['account_id'] for item in items] == ['b', 'a']
        service.update_queue_item('d1', items[0]['id'], {'account_id': 'a'})
        run_data = service._plan_runs[items[0]['group_id']]['items']
        assert [row['account_id'] for row in run_data] == ['a', 'a']
        assert run_data[0]['stamina_cost'] == 5 and run_data[1]['only_if'] == 'tickets_full'
    finally:
        service.close()

def test_scheduled_plan_and_form_defaults_use_the_selected_account(tmp_path, monkeypatch):
    service = build_service(tmp_path, monkeypatch)
    try:
        profiles = {key: account(key) for key in ('a', 'b')}
        for key, chapter in (('a', 2), ('b', 3)):
            (tmp_path / profiles[key]['config_file']).write_text(SAFE + f'\n[exploration]\nchapter={chapter}\n', encoding='utf8')
        service.update_device('d1', {'accounts': profiles, 'confirm_account_switch': True})
        assert service.get_task_defaults('d1', 'a')['exploration']['chapter'] == 2
        assert service.get_task_defaults('d1', 'b')['exploration']['chapter'] == 3
        preset = service.save_preset('分账号任务', [{'task': 'mail'}, {'task': 'foster', 'account_id': 'b'}])
        rule = service.upsert_schedule({'device_id': 'd1', 'name': '每日任务', 'kind': 'daily',
                                        'time_hhmm': '08:00', 'target_type': 'preset', 'target_key': preset['id'],
                                        'account_id': 'a', 'enabled': False, 'auto_start': False})
        service._handle_schedule_trigger(service.scheduler.get_rule(rule['id']), 'test-once')
        assert [item['account_id'] for item in service.get_queue('d1')] == ['a', 'b']
    finally:
        service.close()

def test_cli_switch_requires_profile_approval_but_anonymous_tasks_do_not(tmp_path):
    from yys.console.safety import approve_config, require_config_approval
    settings = Settings()
    settings = replace(settings, guards=replace(settings.guards, auto_login=False, restart_on_disconnect=False),
                       account_switch=replace(settings.account_switch, server='测试服', role='测试角色', login_id='local-test'))
    path = tmp_path / 'accounts.toml'
    raw = '[account_switch]\nlogin_id="local-test"\n'
    with pytest.raises(ValueError, match='account_switch.login_id'):
        require_config_approval(path, raw, settings, 'account_switch')
    approve_config(path, raw)
    require_config_approval(path, raw, settings, 'account_switch')
