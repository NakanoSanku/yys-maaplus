import math
import random
import statistics
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest
from yys import humanization
from yys.humanization import Humanizer, safe_box, schedule_delay
from yys.settings import Settings
from yys.settings.loader import parse_toml


@pytest.fixture(autouse=True)
def fresh_sessions():
    humanization._sessions.clear()
    yield
    humanization._sessions.clear()


@pytest.mark.parametrize('level', ['subtle', 'standard'])
def test_ten_thousand_taps_stay_in_the_safe_box_and_are_not_uniform(level):
    rect = (100, 200, 180, 60)
    left, top, right, bottom = safe_box(rect)
    humanizer = Humanizer(level, seed=7)
    points = [humanizer.resolve(rect) for _ in range(10_000)]
    assert all(left <= x <= right and top <= y <= bottom for x, y in points)
    xs = [x for x, _ in points]
    # A uniform spread over the box has stdev width/sqrt(12); the truncated Gaussian is clearly tighter.
    assert statistics.pstdev(xs) < (right - left + 1) / math.sqrt(12) * .85
    centre = sum(1 for x, _ in points if abs(x - (left + right) / 2) <= (right - left) / 6)
    assert centre / len(points) > .45  # uniform would put a third of the taps in the middle third


@pytest.mark.parametrize('seed', range(200))
def test_any_rect_and_seed_resolves_inside_its_safe_box(seed):
    rng = random.Random(seed)
    rect = (rng.randint(0, 1200), rng.randint(0, 650), rng.randint(1, 400), rng.randint(1, 300))
    left, top, right, bottom = safe_box(rect)
    humanizer = Humanizer(rng.choice(('subtle', 'standard')), seed=seed + 1)
    for _ in range(20):
        px, py = humanizer.resolve(rect)
        assert left <= px <= right and top <= py <= bottom


def test_seed_reproduces_the_same_input_sequence():
    first, second = Humanizer('subtle', seed=42), Humanizer('subtle', seed=42)
    rect = (10, 10, 200, 80)
    assert [first.resolve(rect) for _ in range(50)] == [second.resolve(rect) for _ in range(50)]


def test_fitts_delay_grows_with_distance_and_is_consumed_once():
    humanizer = Humanizer('standard', seed=1)
    humanizer.last_point = (100, 100)
    near, far = humanizer.fitts_ms((110, 100), 40), humanizer.fitts_ms((1100, 600), 40)
    assert far > near > humanizer.profile.fitts_a
    humanizer.resolve((1000, 500, 100, 100))
    assert humanizer.pending_move_ms is not None
    humanizer.click_pre_delay()
    assert humanizer.pending_move_ms is None


@pytest.mark.parametrize('seed', range(20))
def test_swipe_path_is_smooth_and_keeps_its_endpoints(seed):
    humanizer = Humanizer('standard', seed=seed)
    start, end = (200, 400), (1000, 380)
    path = humanizer.interpolate((start, end))
    assert path[0] == start and path[-1] == end
    assert all(0 <= x < 1280 and 0 <= y < 720 for x, y in path)
    steps = [math.dist(a, b) for a, b in zip(path, path[1:])]
    assert max(steps) < math.dist(start, end) / 4  # no jumps: every step is a small slice of the stroke


def test_swipe_duration_follows_path_length_within_bounds():
    humanizer = Humanizer('standard', seed=3)
    short = humanizer.swipe_duration(((600, 300), (640, 300)))
    long = humanizer.swipe_duration(((100, 300), (1200, 300)))
    assert 400 <= short < long <= 900


def test_fatigue_stretches_rhythm_and_only_pauses_between_items():
    now = [0.0]
    humanizer = Humanizer('standard', seed=5, session_key='dev', fatigue_after_minutes=1, clock=lambda: now[0])
    assert humanizer.fatigue() == 0 and humanizer.boundary_pause_s() == 0
    fresh = [humanizer.action_interval() for _ in range(300)]
    while now[0] < 120:  # keep the session active past twice the fatigue threshold
        now[0] += 60
        humanizer.fatigue()
    assert humanizer.fatigue() == 1
    tired = [humanizer.action_interval() for _ in range(300)]
    assert statistics.mean(tired) > statistics.mean(fresh)
    pauses = [humanizer.boundary_pause_s() for _ in range(500)]
    assert any(pauses) and all(p == 0 or 3 <= p <= 12 for p in pauses)


def test_idle_gap_starts_a_new_session():
    now = [0.0]
    humanizer = Humanizer('subtle', seed=1, session_key='dev', fatigue_after_minutes=1, clock=lambda: now[0])
    for _ in range(5):
        now[0] += 60
        humanizer.fatigue()
    assert humanizer.fatigue() > 0
    now[0] += humanization.SESSION_IDLE_RESET_S + 1
    assert humanizer.fatigue() == 0


def test_off_level_keeps_the_plain_interaction_and_never_pauses():
    settings = Settings()
    assert settings.humanization.level == 'off'
    assert humanization.create_humanizer(settings) is None
    assert humanization.boundary_pause(replace(settings, device=replace(settings.device, serial='127.0.0.1:16384'))) == 0


def test_settings_validate_level_seed_and_fatigue():
    parsed = parse_toml('[humanization]\nlevel = "subtle"\nseed = 9\nfatigue_after_minutes = 30\n', source='t')
    assert (parsed.humanization.level, parsed.humanization.seed) == ('subtle', 9)
    for bad in ('level = "max"', 'seed = -1', 'fatigue_after_minutes = 721', 'seed = true'):
        with pytest.raises(ValueError):
            parse_toml(f'[humanization]\n{bad}\n', source='t')


def test_humanized_interaction_wires_resolvers():
    humanizer = Humanizer('subtle', seed=2)
    interaction = humanization.interaction_for(humanizer)
    assert interaction.click.resolver == humanizer.resolve
    point = interaction.click.resolver((0, 0, 100, 100))
    assert safe_box((0, 0, 100, 100))[0] <= point[0]
    assert 40 <= interaction.click.duration() <= 110


UTC = timezone.utc


@pytest.mark.parametrize('seed', range(200))
def test_schedule_delay_is_stable_bounded_and_never_early(seed):
    rng = random.Random(seed)
    minutes, rule_id, offset = rng.randint(1, 60), f'sched-{rng.random()}', rng.randint(0, 10_000)
    nominal = datetime(2026, 12, 10, 8, 0, tzinfo=UTC) + timedelta(minutes=offset)
    delayed = schedule_delay(rule_id, nominal, minutes)
    assert delayed == schedule_delay(rule_id, nominal, minutes)
    assert nominal <= delayed <= nominal + timedelta(minutes=minutes)


@pytest.mark.parametrize('seed', range(200))
def test_schedule_delay_never_reaches_the_window_end(seed):
    rng = random.Random(seed)
    minutes, room, rule_id = rng.randint(1, 60), rng.randint(0, 120), f'sched-{seed}'
    nominal = datetime(2026, 12, 10, 22, 0, tzinfo=UTC)
    limit = nominal + timedelta(minutes=room)
    delayed = schedule_delay(rule_id, nominal, minutes, limit=limit)
    assert delayed == nominal or delayed <= limit - timedelta(minutes=1)


def _rule(**values):
    from yys.console.models import ScheduleRule
    return ScheduleRule(id='r1', name='r', device_id='d', **values)


def test_daily_jitter_respects_window_end_and_does_not_refire():
    from yys.console.scheduler import compute_next_run
    rule = _rule(kind='daily', time_hhmm='22:50', jitter_minutes=30, window_end_hhmm='23:00',
                 timezone='Asia/Shanghai')
    after = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
    first = compute_next_run(rule, after)
    nominal = datetime(2026, 12, 10, 22, 50, tzinfo=first.tzinfo)
    assert nominal <= first <= nominal + timedelta(minutes=9)
    second = compute_next_run(rule, first)
    assert second.date() > first.date()


def test_interval_jitter_is_capped_at_half_the_interval():
    from yys.console.scheduler import compute_next_run
    rule = _rule(kind='interval', interval_minutes=10, jitter_minutes=60)
    after = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
    for minute in range(0, 600, 7):
        start = after + timedelta(minutes=minute)
        nxt = compute_next_run(rule, start, tz=UTC)
        assert start + timedelta(minutes=10) <= nxt <= start + timedelta(minutes=15)


def test_jitter_round_trips_and_rejects_bad_values():
    from yys.console.models import ScheduleRule
    rule = _rule(kind='daily', jitter_minutes=12)
    assert ScheduleRule.from_dict(rule.to_dict(persisted=True)).jitter_minutes == 12
    assert ScheduleRule.from_dict({**rule.to_dict(persisted=True), 'jitter_minutes': 999}).jitter_minutes == 0


def test_live_runtime_gives_swipes_a_fitts_duration_only_when_humanized(monkeypatch):
    from maaplus import Runtime
    from yys.task_runtime import LiveRuntime
    calls = []
    monkeypatch.setattr(Runtime, 'swipe', lambda self, points, duration=None, **options: calls.append((points, duration)))
    runtime = object.__new__(LiveRuntime)
    runtime.swipe([(100, 300), (1200, 300)])
    runtime.humanizer = Humanizer('standard', seed=4)
    runtime.swipe([(100, 300), (1200, 300)])
    runtime.swipe([(100, 300), (1200, 300)], 777)
    assert calls[0][1] is None
    assert 400 <= calls[1][1] <= 900 and calls[1][0] == ((100, 300), (1200, 300))
    assert calls[2][1] == 777
