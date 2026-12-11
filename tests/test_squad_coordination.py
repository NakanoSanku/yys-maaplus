from fastapi.testclient import TestClient
import pytest

from yys.console.api import create_app
from yys.console.safety import approve_config
from yys.console.service import ConsoleService
from yys.console.squad import SquadCoordinator, SquadMember, round_boundary, scope


@pytest.mark.parametrize('size', [2, 3])
def test_cut_in_holds_only_at_round_boundary_and_peer_failure_cleans_up(size):
    now = 0
    coordinator = SquadCoordinator(clock=lambda: now)
    members = [SquadMember(str(i), 'default', f'角色{i}') for i in range(size)]
    group = coordinator.create(members)
    for member in members:
        coordinator.state(group, member.device_id, arrive=True)
    assert coordinator.state(group, '0')[0] == 'ready'
    coordinator.hold(group, '1', 'cut_in', enabled=True)
    if size == 3:
        coordinator.hold(group, '2', 'network', enabled=True)
    timeline = ['队长结算当前回合']

    def disable():
        timeline.append('关闭加成')
        yield 'off'

    def enable():
        timeline.append('恢复加成')
        yield 'on'

    with scope(coordinator, group, '0'):
        boundary = round_boundary(suspend=disable, resume=enable)
        next(boundary)
        now += 15
        assert next(boundary) == 'off'
        next(boundary)
        coordinator.hold(group, '1', 'cut_in', enabled=False)
        if size == 3:
            next(boundary)
            assert timeline == ['队长结算当前回合', '关闭加成']
            coordinator.hold(group, '2', 'network', enabled=False)
        assert next(boundary) == 'on'
        with pytest.raises(StopIteration) as result:
            next(boundary)
        assert result.value.value == ('ready', 1)
        coordinator.finish(group, '1', successful=False)
        with pytest.raises(StopIteration) as failed:
            next(round_boundary(suspend=disable, resume=enable))
        assert failed.value.value[0] == 'aborted'


@pytest.mark.parametrize('size', [2, 3])
def test_squad_launch_checks_all_accounts_before_committing(tmp_path, monkeypatch, size):
    service = ConsoleService(tmp_path, start_scheduler=False)
    monkeypatch.setattr('yys.console.service.resolve_device_identity', lambda serial, *a, **kw: serial)
    started = []
    monkeypatch.setattr(service, 'start_device', lambda device_id: started.append(device_id))
    bound = []
    try:
        for i in range(size):
            names = ['角色%d' % j for j in (range(1, size) if i == 0 else (0,))]
            options = {'create_room': True, 'auto_invite': True} if i == 0 else {'accept_invites': 'auto_trusted'}
            raw = (f'[team]\nrole = "{"leader" if i == 0 else "member"}"\nsize = {size}\n'
                   f'dungeon = "魂土"\ntrusted_friends = {names!r}\n')
            raw += ''.join(f'{k} = {str(v).lower() if isinstance(v, bool) else repr(v)}\n' for k, v in options.items())
            path = tmp_path / f'profile{i}.toml'
            path.write_text(raw, encoding='utf-8')
            approve_config(path, raw)
            account = {'channel': '网易', 'login_id': f'测试账号{i}', 'server': '测试服务器', 'role': f'角色{i}',
                       'config_file': path.name}
            device = service.add_device({'name': f'离线设备{i}', 'serial': f'127.0.0.1:{15600+i}',
                                         'accounts': {'main': account}, 'confirm_account_switch': True})
            bound.append(SquadMember(device['id'], 'main', account['role']))
        payload = {'task': 'team', 'times': 3, 'members': [
            {'device_id': member.device_id, 'account_id': member.account_id, 'character_name': member.character_name}
            for member in bound]}
        with TestClient(create_app(service)) as client:
            members = [{**row} for row in payload['members']]
            members[-1]['character_name'] = '其他角色'
            assert client.post('/api/squads/launch', json={**payload, 'members': members}).status_code == 400
            assert not started and all(not service.get_queue(m.device_id) for m in bound)
            response = client.post('/api/squads/launch', json=payload)
            assert response.status_code == 200, response.text
            group_id = response.json()['id']
        assert started == [m.device_id for m in bound]
        for member in bound:
            item, = service.get_queue(member.device_id)
            assert (item['account_id'], item['squad_id'], item['times']) == ('main', group_id, 3)
    finally:
        service.close()
    restarted = ConsoleService(tmp_path, start_scheduler=False)
    try:
        for member in bound:
            assert restarted.get_queue(member.device_id)[0]['status'] == 'cancelled'
    finally:
        restarted.close()
