from threading import Event

import pytest
from maaplus import App

from tests.fakes import evidence
from tests.test_battle import solo_device
from yys import bootstrap
from yys.console.service import ConsoleService
from yys.guards import register_guards
from yys.navigation import create_navigator
from yys.ui import locator


def test_running_task_keeps_its_settings_and_following_item_reads_hot_config(tmp_path, monkeypatch, fake_clock):
    monkeypatch.setattr(bootstrap, 'lease_directory', lambda: tmp_path / 'leases')
    (tmp_path / 'config.toml').write_text(
        '[device]\nserial="offline"\ninterval_ms=0\n[guards]\nauto_login=false\nrestart_on_disconnect=false\n'
        '[solo]\nsoul_stage="悲鸣"\nbuffs=[]\npreset_enabled=false\nlock_team=false\n'
        '[foster]\nmin_reward=0\n', encoding='utf-8',
    )
    device = solo_device(1, fake_clock)
    stage = evidence(('soul_selection', '御魂页标题'), ('solo_challenge', '八岐大蛇已选')) | {
        id(locator('solo_challenge', '御魂层数列表')): {'box': (129, 318, 76, 34), 'text': '悲鸣'},
        id(locator('solo_challenge', '选中层数色带')): (193, 318, 25, 25),
    }
    for frame in device.frames.values():
        if frame.name.startswith('challenge') or frame.name == 'end':
            frame.hits.update(stage)
    first_active = Event()
    continue_first = Event()
    loaded = []

    def build(**kwargs):
        settings = kwargs['settings']
        loaded.append(settings)
        if len(loaded) > 1:
            raise ValueError('第二项已读取配置，结束离线观察')
        first_active.set()
        if not continue_first.wait(4):
            raise ValueError('超时等待配置测试')
        app = App.from_runtime(device, navigator=create_navigator(settings), trace=kwargs['trace'])
        register_guards(app, settings)
        return app

    service = ConsoleService(tmp_path, app_builder=build, discovery_runner=lambda *args, **kwargs: None,
                             start_scheduler=False)
    try:
        service.add_device({'id': 'hot', 'name': '原名称', 'serial': 'offline'})
        service.enqueue('hot', task='solo', times=1)
        service.enqueue('hot', task='foster')
        service.start_device('hot')
        assert first_active.wait(4)
        updated = service.update_device('hot', {'name': '新名称'})
        assert updated['name'] == '新名称' and updated['hot_reload']
        with pytest.raises(ValueError, match='先停止'):
            service.update_device('hot', {'serial': 'different'})
        with pytest.raises(ValueError, match='先停止'):
            service.update_device('hot', {'enabled': False})
        changed = service.save_config(device_id='hot', patch={'foster': {'min_reward': 33}}, confirmed=True)
        assert changed['saved'] and changed['hot_reload']
        with pytest.raises(ValueError, match='运行中的配置段落.*solo'):
            service.save_config(device_id='hot', patch={'solo': {'times': 2}}, confirmed=True)
        assert loaded[0].foster.min_reward == 0
        continue_first.set()
        service.pool.get('hot').join(5)
        assert len(loaded) == 2 and loaded[1].foster.min_reward == 33
        assert service.get_queue('hot')[0]['status'] == 'done'
    finally:
        continue_first.set()
        service.close()


def test_inactive_account_config_file_can_change_without_rebinding_queued_work(tmp_path, monkeypatch):
    service = ConsoleService(tmp_path, discovery_runner=lambda *args, **kwargs: None, start_scheduler=False)
    accounts = {key: {'name': key, 'login_id': key, 'role': key, 'channel': 'official', 'server': 'offline',
                      'config_file': key + '.toml'}
                for key in ('active', 'waiting')}
    try:
        for name in ('active', 'waiting', 'later'):
            (tmp_path / (name + '.toml')).write_text('schema_version = 1\n', encoding='utf-8')
        service.add_device({'id': 'hot', 'serial': 'offline', 'accounts': accounts, 'confirm_account_switch': True})
        service.enqueue('hot', task='mail', account_id='waiting')
        worker = service.pool.get('hot')
        original_status = worker.status_snapshot()
        monkeypatch.setattr(worker, 'status_snapshot', lambda: {
            **original_status, 'state': 'running', 'current_item': {'task': 'solo', 'account_id': 'active'},
        })
        accounts['waiting']['config_file'] = 'later.toml'
        record = service.update_device('hot', {'accounts': accounts, 'confirm_account_switch': True})
        assert record['accounts']['waiting']['config_file'] == 'later.toml'
        assert service.get_queue('hot')[0]['account_id'] == 'waiting'
        accounts['active']['config_file'] = 'later.toml'
        with pytest.raises(ValueError, match='当前账号'):
            service.update_device('hot', {'accounts': accounts, 'confirm_account_switch': True})
    finally:
        service.close()
