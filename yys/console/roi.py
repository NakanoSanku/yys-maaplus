"""Dungeon efficiency from settled rounds and observed, matched resource changes."""

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from math import ceil, isfinite

from ..dungeon_choices import SOLO_SEA_AND_SUN_STAGES, SOLO_SEA_AND_SUN_STAMINA, TEAM_SOUL_DUNGEONS
from ..persistence import Journal
from ..tasks import find_task
from ..telemetry import CHINA, LIMITS, ROI_TASKS, game_day, _time
from .history_stats import HISTORY_STATS_DAYS
from .plans import OBSERVED_BATTLE_COST


SOUL_GROUPS = {'悲鸣': ('soul-soil', '魂土'), '神罚': ('soul-king', '魂王')}
ACTIVITIES = {'scroll': 'soul-soil', 'tower': 'event_tower', 'ultra': 'ultra'}


@dataclass
class Totals:
    name: str
    task: str
    runs: int = 0
    battles: int = 0
    wins: int = 0
    defeats: int = 0
    timed_rounds: int = 0
    seconds: float = 0
    stamina: int = 0
    net: Counter = field(default_factory=Counter)
    per_stamina_delta: Counter = field(default_factory=Counter)
    per_stamina_paid: Counter = field(default_factory=Counter)
    per_minute_delta: Counter = field(default_factory=Counter)
    per_minute_seconds: Counter = field(default_factory=Counter)
    daily: dict = field(default_factory=dict)
    drops: Counter = field(default_factory=Counter)


def _number(value):
    return value if type(value) is int and 0 <= value <= 10**9 else 0


def _ratio(numerator, denominator):
    return round(numerator / denominator, 3) if denominator > 0 else None


def _mapping(value):
    return value if isinstance(value, dict) else {}


def _dungeon(row):
    task = row['task']
    selection = _mapping(row.get('confirmed_challenge'))
    requested = _mapping(_mapping(row.get('run_parameters')).get('options')) or _mapping(row.get('options'))
    if task in ('solo', 'team'):
        stage = selection.get('soul_stage', requested.get('soul_stage', ''))
        dungeon = selection.get('dungeon', requested.get('dungeon', ''))
        if isinstance(dungeon, str):
            if dungeon.startswith('永生之海'):
                return 'soul-sea', '永生之海'
            if dungeon.startswith('日轮之陨'):
                return 'sunwheel', '日轮之陨'
            stage = TEAM_SOUL_DUNGEONS.get(dungeon, stage)
        if isinstance(stage, str) and stage in SOUL_GROUPS:
            return SOUL_GROUPS[stage]
        if isinstance(stage, str) and stage in SOLO_SEA_AND_SUN_STAGES:
            name, _ = SOLO_SEA_AND_SUN_STAGES[stage]
            return ('soul-sea' if name == '永生之海' else 'sunwheel'), name
    if task == 'exploration':
        chapter = selection.get('chapter', requested.get('chapter'))
        if type(chapter) is int and 1 <= chapter <= 28:
            return 'exploration-' + str(chapter), f'探索第 {chapter} 章'
    if task in ('liudao', 'liudao_jue', 'six_paths_realms'):
        return 'six-paths', '六道'
    if task in ('soul_sea', 'sunwheel'):
        return ('soul-sea', '永生之海') if task == 'soul_sea' else ('sunwheel', '日轮之陨')
    spec = find_task(task)
    return task, spec.name if spec else task


def _seconds(row, details, finished):
    recorded = details.get('runtime_seconds')
    if type(recorded) in (int, float) and isfinite(recorded) and 0 < recorded <= 24 * 60 * 60:
        return recorded
    if row.get('resume_checkpoint') or not (started := _time(row.get('started_at'))):
        return 0
    seconds = (finished - started).total_seconds()
    return seconds if 0 < seconds <= 24 * 60 * 60 else 0


def _gather(bucket, row, details, finished, day):
    wins = _number(details.get('wins', details.get('victories')))
    defeats = _number(details.get('defeats', details.get('losses')))
    if row['task'] == 'demon_encounter':
        if details.get('joined') is not True:
            return
        wins = _number(details.get('completed'))
        results = details.get('battles')
        defeats = sum(isinstance(result, dict) and result.get('won') is False for result in results) if isinstance(results, list) else int(not wins)
    elif 'wins' not in details and 'victories' not in details and row['task'] != 'exploration':
        wins = _number(details.get('completed', row.get('completed') if row.get('status') == 'done' else None))
    battles = wins + defeats or _number(details.get('stamina_battles'))
    if not battles:
        return
    seconds = _seconds(row, details, finished)
    wallet = _mapping(details.get('wallet_delta'))
    stamina = _number(details.get('stamina_spent')) or _number(-wallet['体力'] if type(wallet.get('体力')) is int else None)
    cost = OBSERVED_BATTLE_COST.get(row['task'], 0)
    if row['task'] == 'solo':
        stage = _mapping(row.get('confirmed_challenge')).get('soul_stage')
        if isinstance(stage, str):
            cost = SOLO_SEA_AND_SUN_STAMINA.get(stage, cost)
    if not stamina and cost:
        paid_battles = _number(details.get('stamina_battles')) or wins + defeats
        stamina = paid_battles * cost
    bucket.runs += 1
    bucket.battles += battles
    bucket.wins += wins
    bucket.defeats += defeats
    bucket.stamina += stamina
    if seconds:
        bucket.seconds += seconds
        bucket.timed_rounds += battles
    by_day = bucket.daily.setdefault(day, Counter())
    by_day.update(wins=wins, defeats=defeats, rounds=battles if seconds else 0, seconds=seconds)
    for name, delta in wallet.items():
        if name not in LIMITS or type(delta) is not int or abs(delta) > LIMITS[name]:
            continue
        bucket.net[name] += delta
        if stamina and name != '体力':
            bucket.per_stamina_delta[name] += delta
            bucket.per_stamina_paid[name] += stamina
        if seconds:
            bucket.per_minute_delta[name] += delta
            bucket.per_minute_seconds[name] += seconds
    drops = _mapping(details.get('observed_drops'))
    observed_rounds = drops.get('rounds')
    if type(observed_rounds) is int and 0 < observed_rounds <= battles:
        total, six = drops.get('souls'), drops.get('six_star_souls')
        if type(total) is int and type(six) is int and 0 <= six <= total <= 10**9:
            bucket.drops.update(souls=total, six_star_souls=six, soul_observed_rounds=observed_rounds)
        fragments = drops.get('scroll_fragments')
        if type(fragments) is int and 0 <= fragments <= 10**9:
            bucket.drops.update(scroll_fragments=fragments, scroll_observed_rounds=observed_rounds)


def _report(key, bucket, today):
    current = bucket.daily.get(today, Counter())
    return {'id': key, 'name': bucket.name, 'task': bucket.task,
            'runs': bucket.runs, 'rounds': bucket.battles, 'wins': bucket.wins, 'defeats': bucket.defeats,
            'stamina': bucket.stamina, 'mean_seconds': _ratio(bucket.seconds, bucket.timed_rounds),
            'rounds_per_hour': _ratio(bucket.timed_rounds * 3600, bucket.seconds),
            'today_mean_seconds': _ratio(current['seconds'], current['rounds']),
            'win_rate': _ratio(bucket.wins, bucket.wins + bucket.defeats),
            'drops': {**bucket.drops, 'six_star_rate': _ratio(bucket.drops['six_star_souls'], bucket.drops['souls'])}
            if bucket.drops else None,
            'curve': [{'date': day.isoformat(), 'wins': value['wins'], 'defeats': value['defeats'],
                       'win_rate': _ratio(value['wins'], value['wins'] + value['defeats'])}
                      for day, value in sorted(bucket.daily.items())],
            'resources': [{'name': name, 'net': amount,
                           'per_100_stamina': _ratio(bucket.per_stamina_delta[name] * 100, bucket.per_stamina_paid[name]),
                           'per_minute': _ratio(bucket.per_minute_delta[name] * 60, bucket.per_minute_seconds[name])}
                          for name, amount in sorted(bucket.net.items())]}


def aggregate_roi(records, *, days, now, account_id=''):
    if type(days) is not int or days not in HISTORY_STATS_DAYS:
        raise ValueError('统计范围须为 1、7 或 30 天')
    today = game_day(now)
    earliest = today - timedelta(days=days - 1)
    if now.tzinfo is None:
        now = now.replace(tzinfo=CHINA)
    buckets, seen = {}, set()
    for row in records:
        task = row.get('task')
        finished = _time(row.get('finished_at'))
        if task not in ROI_TASKS or not finished or finished > now or not earliest <= (day := game_day(finished)) <= today:
            continue
        if account_id and row.get('account_id') != account_id:
            continue
        if run := row.get('run_id'):
            idempotent = row.get('device_id'), run, row.get('queue_item_id', task)
            if idempotent in seen:
                continue
            seen.add(idempotent)
        details = _mapping(_mapping(row.get('result')).get('details'))
        if details.get('previewed') is True:
            continue
        key, name = _dungeon(row)
        bucket = buckets.setdefault(key, Totals(name, task))
        _gather(bucket, row, details, finished, day)
    return {'days': days, 'day': today.isoformat(),
            'dungeons': [_report(key, bucket, today) for key, bucket in sorted(buckets.items()) if bucket.runs]}


def project(*, now, activity, goal, progress, points_per_round, stamina, stamina_per_round,
            tickets, tickets_per_round, deadline, seconds_per_round):
    if (activity not in ACTIVITIES or any(type(n) is not int or not 0 <= n <= 10**9 for n in
            (goal, progress, points_per_round, stamina, stamina_per_round, tickets, tickets_per_round))
            or goal == 0 or points_per_round == 0):
        raise ValueError('请输入有效的目标、单局收益和资源数量')
    if seconds_per_round is not None and (type(seconds_per_round) not in (float, int)
            or not isfinite(seconds_per_round) or not 0 < seconds_per_round <= 24 * 60 * 60):
        raise ValueError('请输入有效的单局用时')
    ends = _time(deadline)
    if ends is None:
        raise ValueError('请选择活动截止时间')
    rounds = (max(0, goal - progress) + points_per_round - 1) // points_per_round
    remaining_seconds = max(0, (ends - now).total_seconds())
    seconds = 0 if not rounds else ceil(rounds * seconds_per_round) if seconds_per_round is not None else None
    stamina_required = rounds * stamina_per_round
    tickets_required = rounds * tickets_per_round
    constraints = []
    if stamina_required > stamina:
        constraints.append('stamina')
    if tickets_required > tickets:
        constraints.append('tickets')
    if remaining_seconds == 0 and rounds or seconds is not None and seconds > remaining_seconds:
        constraints.append('time')
    return {'activity': activity, 'rounds': rounds, 'seconds_required': seconds, 'seconds_remaining': remaining_seconds,
            'stamina_required': stamina_required, 'tickets_required': tickets_required, 'constraints': constraints,
            'can_finish': False if constraints else None if seconds is None else True}


def register_roi(app, service, call):
    def roi(days, device_id, account_id):
        if days not in HISTORY_STATS_DAYS:
            raise ValueError('统计范围须为 1、7 或 30 天')
        if device_id:
            service._ensure_device(device_id)
            if account_id:
                account_id = service._account_for(device_id, account_id)
        elif account_id:
            raise ValueError('按账号查询时请选择模拟器')
        now = service._clock()
        start = datetime.combine(game_day(now) - timedelta(days=days - 1), time(6), CHINA)
        return aggregate_roi(service._queue_history_entries(device_id, since=start.timestamp()),
                             days=days, now=now, account_id=account_id)

    @app.get('/api/stats/roi')
    def dungeon_roi(days: int = 7, device_id: str = '', account_id: str = ''):
        report = call(roi, days, device_id, account_id)
        if device_id and (root := service._device_state_root(device_id, account_id)) is not None:
            stocks = call(Journal('daily_metrics', root).read)
            last = stocks.get('days', {}).get(report['day'], {}).get('体力', {}).get('last')
            if isinstance(last, dict) and type(last.get('value')) is int and _time(last.get('at')):
                report['last_stamina'] = {'value': last['value'], 'at': last['at']}
        return report

    @app.get('/api/stats/roi/projection')
    def activity_projection(activity: str, goal: int, progress: int, points_per_round: int,
                            stamina: int, stamina_per_round: int, tickets: int, tickets_per_round: int,
                            deadline: str, seconds_per_round: float | None = None, dungeon: str = '',
                            device_id: str = '', account_id: str = ''):
        now = service._clock()
        if now.tzinfo is None:
            now = now.replace(tzinfo=CHINA)
        from_history = False
        if seconds_per_round is None and activity in ACTIVITIES:
            current = call(roi, 1, device_id, account_id)
            name = dungeon or ACTIVITIES[activity]
            seconds_per_round = next((row['today_mean_seconds'] for row in current['dungeons'] if row['id'] == name), None)
            from_history = seconds_per_round is not None
        result = call(project, now=now, activity=activity, goal=goal, progress=progress, points_per_round=points_per_round,
                      stamina=stamina, stamina_per_round=stamina_per_round, tickets=tickets, tickets_per_round=tickets_per_round,
                      deadline=deadline, seconds_per_round=seconds_per_round)
        return {**result, 'seconds_per_round': seconds_per_round, 'from_history': from_history}
