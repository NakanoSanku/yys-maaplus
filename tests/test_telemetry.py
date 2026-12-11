from datetime import datetime, timedelta

from yys.persistence import Journal
from yys import telemetry
from yys.telemetry import CHINA, ResourceObserver, daily_digest, format_digest, game_day, parse_amount


def test_two_frames_must_agree_and_keep_game_day_and_device_separate(tmp_path, monkeypatch):
    root = tmp_path / 'device-a'
    journal = Journal('daily_metrics', root)
    observer = ResourceObserver()
    values = iter([{'勾玉': (100, 1)}, {'勾玉': (101, 1)}, {'勾玉': (108, 1)}, {'勾玉': (108, 1)}])
    clocks = iter([1., 2., 6., 7.])
    monkeypatch.setattr(telemetry, 'sample', lambda tick: next(values))
    monkeypatch.setattr(telemetry, 'monotonic', lambda: next(clocks))
    monkeypatch.setattr(telemetry, 'Journal', lambda key: journal)
    for _ in range(3):
        observer(None)
        assert not journal.read()
    observer(None)
    first_day, = journal.read()['days'].values()
    assert first_day['勾玉']['first']['value'] == 108
    assert Journal('daily_metrics', tmp_path / 'device-b').read() == {}

    midnight = datetime(2026, 12, 7, 6, tzinfo=CHINA)
    assert game_day(midnight - timedelta(seconds=1)) < game_day(midnight)
    assert parse_amount('突破券', '31/30') is None
    assert parse_amount('金币', '5179万') == (51790000, 10000)
    assert parse_amount('勾玉', '221.+') == (221, 1)
    assert parse_amount('勾玉', '221.') is None


def test_digest_uses_confirmed_receipts_and_unions_overlapping_device_time(tmp_path):
    day = datetime(2026, 12, 7, 10, tzinfo=CHINA)
    journal = Journal('daily_metrics', tmp_path)
    ResourceObserver.record(journal, {'勾玉': (100, 1)}, day)
    ResourceObserver.record(journal, {'勾玉': (107, 1)}, day + timedelta(hours=1))
    def row(task, completed, details, *, reason='', device='a', offset=0, age=0):
        start = day + timedelta(minutes=offset, days=age)
        return {'task': task, 'device_id': device, 'status': 'done', 'completed': completed,
                'started_at': start.isoformat(), 'finished_at': (start + timedelta(minutes=5)).isoformat(),
                'result': {'reason': reason, 'details': details}}
    entries = [row('solo', 4, {}), row('weekly_shop', 1, {'receipts': [
        {'product': '符咒', 'status': 'purchased', 'quantity': 2, 'total_price': 35, 'currency': '勋章购买'},
        {'product': '御魂', 'status': 'sold_out'}]}, offset=2),
        row('foster', 1, {'candidate': {'reward': '太鼓76'}}, reason='placement confirmed', offset=10),
        row('mail', 1, {}), row('exploration', 5, {}, device='b'), row('solo', 5, {}, age=-1)]
    digest = daily_digest(journal, entries, day, 'a')
    assert digest['wins'] == 4 and digest['battles'] == {'solo': {'wins': 4, 'losses': 0}}
    assert digest['resources']['勾玉']['delta'] == 7 and digest['seconds'] == 12 * 60
    assert digest['foster_cards'] == {'太鼓': 1} and digest['estimated_yields'] == {'勾玉': 76}
    assert digest['purchases'] == {'符咒': 2} and digest['spent'] == {'勋章': 35}
    assert '寄养预计 勾玉 +76' in format_digest(digest)


def test_daily_digest_at_2200_or_after_midnight_is_sent_once_per_device_day(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from yys.console.service import ConsoleService
    stamp = [datetime(2026, 12, 7, 21, 59, tzinfo=CHINA)]
    service = ConsoleService(tmp_path, start_scheduler=False, clock=lambda: stamp[0],
                             discovery_runner=lambda *a, **kw: SimpleNamespace(returncode=1, stdout='', stderr=''))
    try:
        for serial in ('dev-a', 'dev-b'):
            service.add_device({'id': serial, 'serial': serial})
        service.notifications.save({'enabled': True, 'provider': 'pushplus', 'token': 'test', 'daily_digest_at': '22:00'})
        captured = []
        def publish(notice, *args, on_settled, **kwargs):
            captured.append(notice)
            on_settled('sent')
            return True
        monkeypatch.setattr(service.notifications, 'publish', publish)
        service._send_daily_digests()
        assert not captured
        stamp[0] += timedelta(hours=3)
        service._send_daily_digests()
        service._send_daily_digests()
        assert {n.device_id for n in captured} == {'dev-a', 'dev-b'} and len(captured) == 2
    finally:
        service.close()
