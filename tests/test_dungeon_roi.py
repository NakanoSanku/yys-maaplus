from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from yys.console.api import create_app
from yys.console.history import append_queue_history
from yys.console.plans import battle_cost
from yys.console.roi import aggregate_roi, project
from yys.console.service import ConsoleService
from yys.persistence import Journal
from yys.telemetry import CHINA, ResourceObserver, RunBalance, track_run_balance


def test_roi_aggregates_settled_rounds_and_only_compares_matching_resource_measurements():
    today = datetime(2026, 12, 9, 20, tzinfo=CHINA)
    rows = [
        ('s1', 'solo', {'soul_stage': '悲鸣'}, {'wins': 3, 'defeats': 1, 'runtime_seconds': 240,
                                               'wallet_delta': {'体力': -32, '金币': 200}}),
        ('s2', 'team', {'dungeon': '魂土'}, {'wins': 2, 'runtime_seconds': 60,
                                            'wallet_delta': {'体力': -16, '勾玉': 6}}),
        ('s3', 'solo', {'soul_stage': '神罚'}, {'wins': 1, 'defeats': 1}),
        ('s4', 'exploration', {'chapter': 28}, {'wins': 5, 'runtime_seconds': 100, 'wallet_delta': {'金币': 90}}),
        ('s5', 'qiling', {}, {'completed': 10, 'previewed': True}),
        ('s6', 'team', {'dungeon': '永生之海4层'}, {'wins': 4, 'runtime_seconds': 100}),
    ]
    history = [{'run_id': run, 'task': task, 'device_id': 'offline', 'confirmed_challenge': options,
                'status': 'done', 'result': {'details': details},
                'finished_at': (today if run != 's2' else today - timedelta(days=1)).isoformat()}
               for run, task, options, details in rows]
    result = aggregate_roi([*history, history[0]], days=7, now=today)
    result = {row['id']: row for row in result['dungeons']}
    assert set(result) == {'soul-soil', 'soul-king', 'soul-sea', 'exploration-28'}
    soil = result['soul-soil']
    assert soil['rounds'] == 6 and soil['win_rate'] == 0.833
    assert soil['mean_seconds'] == 50 and soil['rounds_per_hour'] == 72 and soil['today_mean_seconds'] == 60
    assert [row['win_rate'] for row in soil['curve']] == [1, .75]
    coins = next(item for item in soil['resources'] if item['name'] == '金币')
    assert coins['per_100_stamina'] == 625 and coins['per_minute'] == 50
    assert result['soul-king']['rounds_per_hour'] is None and result['soul-king']['resources'] == []
    assert result['exploration-28']['stamina'] == 15


def test_new_solo_floors_use_the_stamina_seen_on_the_challenge_button():
    for stage, displayed_cost in (('永生之海1层', 18), ('永生之海4层', 30), ('日轮之陨1层', 6), ('日轮之陨3层', 12)):
        assert battle_cost({'task': 'solo', 'options': {'soul_stage': stage}, 'stamina_cost': 3}) == displayed_cost

    now = datetime(2026, 12, 9, 20, tzinfo=CHINA)
    day = {'task': 'solo', 'finished_at': now.isoformat(), 'run_id': 'sun',
           'run_parameters': {'options': {'soul_stage': '日轮之陨1层'}},
           'confirmed_challenge': {'soul_stage': '日轮之陨3层'},
           'result': {'details': {'wins': 2}}}
    sea = {'task': 'solo', 'finished_at': now.isoformat(), 'run_id': 'sea',
           'confirmed_challenge': {'soul_stage': '永生之海4层'},
           'result': {'details': {'wins': 3, 'wallet_delta': {'体力': -80}}}}
    report = aggregate_roi([day, sea], days=1, now=now)
    assert {row['id']: row['stamina'] for row in report['dungeons']} == {'sunwheel': 24, 'soul-sea': 80}


def test_account_roi_counts_only_observed_drops_and_excludes_browsing():
    now = datetime(2026, 12, 9, 20, tzinfo=CHINA)
    base = {'finished_at': now.isoformat(), 'device_id': 'target', 'status': 'done'}

    def row(run, task, account, details):
        return {**base, 'run_id': run, 'task': task, 'account_id': account, 'result': {'details': details}}

    history = [row('survey', 'demon_encounter', 'one', {'joined': False, 'explorations': 4, 'completed': 4}),
               row('wins', 'secret', 'one', {'wins': 4, 'wallet_delta': {'体力': -12, '勾玉': 6},
                    'observed_drops': {'rounds': 2, 'souls': 8, 'six_star_souls': 2, 'scroll_fragments': 3}}),
               row('unseen', 'secret', 'one', {'wins': 2}),
               row('other', 'secret', 'two', {'wins': 7}),
               row('stage', 'hero_experience', 'one', {'wins': 1, 'observed_drops': {'rounds': 2, 'souls': 99}})]
    dungeons = aggregate_roi(history, days=1, now=now, account_id='one')['dungeons']
    assert {report['id'] for report in dungeons} == {'secret', 'hero_experience'}
    report = next(report for report in dungeons if report['id'] == 'secret')
    assert report['rounds'] == 6 and report['drops'] == {'souls': 8, 'six_star_souls': 2, 'six_star_rate': .25,
            'soul_observed_rounds': 2, 'scroll_observed_rounds': 2, 'scroll_fragments': 3}
    assert {(item['name'], item['net']) for item in report['resources']} == {('体力', -12), ('勾玉', 6)}
    assert next(report for report in dungeons if report['id'] == 'hero_experience')['drops'] is None


def test_wallet_capture_uses_two_confirmed_points_and_rejects_interleaving(tmp_path):
    now = datetime(2026, 12, 9, 9, tzinfo=CHINA)
    journal = Journal('daily_metrics', tmp_path)
    bucket = RunBalance()
    with track_run_balance(bucket):
        ResourceObserver.record(journal, {'金币': (100, 1), '体力': (45, 1), '勾玉': (8, 1)}, now)
        assert bucket.deltas() == {}
        ResourceObserver.record(journal, {'金币': (111, 1), '体力': (41, 1)}, now + timedelta(minutes=1))
        assert bucket.deltas() == {'金币': 11, '体力': -4}
        bucket.mixed = True
        assert not bucket.deltas()


def test_projection_uses_current_day_speed_and_highlights_each_constraint(tmp_path):
    now = datetime(2026, 12, 9, 21, tzinfo=CHINA)
    service = ConsoleService(tmp_path, start_scheduler=False, clock=lambda: now, discovery_runner=lambda *a, **kw: None)
    service.add_device({'id': 'demo', 'serial': 'offline-roi'})
    append_queue_history(tmp_path, {'id': 'practice', 'task': 'event_tower', 'device_id': 'demo', 'status': 'done',
                                   'result': {'details': {'completed': 4, 'runtime_seconds': 120}},
                                   'finished_at': now.isoformat()})
    with TestClient(create_app(service, owns_service=True)) as client:
        params = dict(activity='tower', device_id='demo', goal=100, progress=50, points_per_round=10,
                      stamina=15, stamina_per_round=5, tickets=0, tickets_per_round=1,
                      deadline=(now + timedelta(seconds=140)).isoformat())
        response = client.get('/api/stats/roi/projection', params=params)
        assert response.is_success, response.text
        value = response.json()
        assert value['from_history'] and value['seconds_per_round'] == 30
        assert value['rounds'] == 5 and value['seconds_required'] == 150
        assert value['constraints'] == ['stamina', 'tickets', 'time'] and not value['can_finish']
        assert client.get('/api/stats/roi/projection', params={**params, 'points_per_round': 0}).status_code == 400
    done = project(now=now, activity='ultra', goal=10, progress=10, points_per_round=1, stamina=0,
                   stamina_per_round=0, tickets=0, tickets_per_round=0, deadline=now.isoformat(), seconds_per_round=None)
    assert done['can_finish'] and done['rounds'] == done['seconds_required'] == 0
