"""Plans (组合方案): presets spelled out as visible queue items.

A plan is a preset with a round count. Applying it puts one round of ordinary tasks in the
queue as a group; when the round's last task ends, the next round is queued in its place.
"""
from __future__ import annotations

from datetime import datetime
import math
import random
from typing import Any

from ..decisions import GUILD_TZ, guild_day, rest_range, rest_rounds
from ..dungeon_choices import SOLO_SEA_AND_SUN_STAMINA
from ..tasks import INTERNAL_TASK_KEYS, find_task, task_option_keys, validate_task_options, validate_task_times

# A plan keeps each task's supported choices and the plan's own rest marker.
PLAN_OPTIONS = {'rest_s'}
GUILD_ALREADY_BEATEN = 'guild target already defeated'
BREAKING_STATUSES = ('failed', 'cancelled')
POINT_COST_TASKS = frozenset({'delegation', 'otherworld_demon'})
STAMINA_TASKS = frozenset({'solo', 'team', 'awakening', 'exploration', 'secret', 'monthly', 'event_tower',
                          'qiling', 'hero_experience', 'hero_skill', 'dark_domain', 'investigation',
                          'yokai_seal', 'true_orochi', 'liudao', 'liudao_jue', 'six_paths_realms', 'digui', 'bounty'}) | POINT_COST_TASKS
# These tasks count clears or challenge slots. Their retries can spend stamina before progress changes.
UNBOUNDED_STAMINA_TASKS = frozenset({'liudao', 'liudao_jue', 'six_paths_realms', 'digui'})
STAMINA_COST_OPTIONS = STAMINA_TASKS - POINT_COST_TASKS - UNBOUNDED_STAMINA_TASKS
# The labels on the captured chapter map, awakening and secret challenge show stamina per entry.
OBSERVED_BATTLE_COST = {'exploration': 3, 'awakening': 6, 'secret': 3}
BATTLE_COUNTED_SEPARATELY = frozenset({'exploration', 'event_tower'})


def battle_cost(entry):
    task = entry['task']
    observed = OBSERVED_BATTLE_COST.get(task, 0)
    if task == 'solo':
        stage = (entry.get('options') or {}).get('soul_stage')
        if isinstance(stage, str):
            observed = SOLO_SEA_AND_SUN_STAMINA.get(stage, observed)
    return max(entry.get('stamina_cost') or 0, observed)


CONDITIONS = ('tickets_full', 'previous_success', 'previous_failed')
STAMINA_POLICIES = ('stop', 'skip_stamina_tasks', 'refill_from_stamina_box')
TZ = GUILD_TZ


def validate_policy(on_no_stamina, on_task_failed, budget):
    if on_no_stamina is not None and on_no_stamina not in STAMINA_POLICIES:
        raise ValueError('未知的体力耗尽策略')
    if on_task_failed is not None and on_task_failed not in ('stop', 'continue'):
        raise ValueError('未知的任务失败策略')
    if budget is not None and (type(budget) is not int or not 0 <= budget <= 10**7):
        raise ValueError('体力预算须为非负整数')


def validate_preset_items(items: Any) -> list[dict[str, Any]]:
    if not isinstance(items, list) or not items:
        raise ValueError('请添加至少一项任务')
    normalized = []
    for entry in items:
        if not isinstance(entry, dict):
            raise ValueError('方案任务必须是对象')
        spec = find_task(str(entry.get('task') or ''))
        if spec.key in INTERNAL_TASK_KEYS:
            raise ValueError(f'「{spec.name}」请在设置中执行，不能加入组合方案')
        times = entry.get('times')
        validate_task_times(spec.key, times)
        options = entry.get('options')
        if isinstance(options, dict):
            options = {key: value for key, value in options.items() if key != 'rest_s'}
        row = {'task': spec.key, 'times': times, 'options': validate_task_options(spec.key, options)}
        if entry.get('account_id'):
            from ..accounts import account_id
            row['account_id'] = account_id(entry['account_id'])
        if condition := entry.get('only_if'):
            if condition not in CONDITIONS:
                raise ValueError('未知的方案执行条件')
            row['only_if'] = condition
        if (cost := entry.get('stamina_cost')) is not None:
            if type(cost) is not int or not 1 <= cost <= 999 or spec.key not in STAMINA_COST_OPTIONS:
                raise ValueError('单次体力用量须为耗体任务的正整数')
            row['stamina_cost'] = cost
        normalized.append(row)
    return normalized


def clean_options(task: str, options: Any) -> dict[str, Any]:
    retained = task_option_keys(task) | PLAN_OPTIONS
    return {key: value for key, value in dict(options or {}).items() if key in retained}


def next_rest_gap(rng: random.Random) -> int:
    return rest_rounds(rng.randint(5, 10), rng.randint(5, 10))


def new_run(*, name: str, items: list[dict[str, Any]], rounds: int, rest: bool, device_id: str,
            schedule_id: str, rng: random.Random) -> dict[str, Any]:
    return {
        'name': name, 'device_id': device_id, 'schedule_id': schedule_id,
        'items': [{**i, 'task': i['task'], 'times': i.get('times'), 'options': clean_options(i['task'], i.get('options'))}
                  for i in items],
        'round': 1, 'rounds': max(1, int(rounds or 1)), 'rest': bool(rest),
        'rest_at': next_rest_gap(rng) if rest else 0, 'guild_day': '', 'broken': '',
    }


def is_valid_run(run: Any) -> bool:
    """Whether a saved plan run has the fields every later step reads."""
    if not (isinstance(run, dict) and isinstance(run.get('name'), str)
            and type(run.get('round')) is int and type(run.get('rounds')) is int
            and isinstance(run.get('items'), list)):
        return False
    rest_at = run.get('rest_at', 0)
    if type(rest_at) is not int:
        return False
    retry_at = run.get('guild_retry_at', 0)
    if type(retry_at) not in (int, float) or not math.isfinite(retry_at):
        return False
    try:
        validate_policy(run.get('on_no_stamina'), run.get('on_task_failed'), run.get('max_stamina_budget'))
    except ValueError:
        return False
    reserved = run.get('budget_reserved', 0)
    budget = run.get('max_stamina_budget')
    if type(reserved) is not int or reserved < 0 or budget is not None and reserved > budget:
        return False
    if any(not isinstance(run.get(key, []), list) or any(not isinstance(a, str) for a in run[key])
           for key in ('stamina_empty_accounts', 'refilled_accounts') if key in run):
        return False
    if not isinstance(run.get('account_tickets', {}), dict) or not isinstance(run.get('guild_accounts', {}), dict):
        return False
    resumes = run.get('ticket_resumes', {})
    if not isinstance(resumes, dict) or any(
        not isinstance(entries, list) or any(
            not isinstance(entry, dict) or type(entry.get('times')) is not int or entry['times'] <= 0
            or type(entry.get('plan_index')) is not int or not isinstance(entry.get('options'), dict)
            for entry in entries) for entries in resumes.values()
    ):
        return False
    return all(
        isinstance(item, dict) and isinstance(item.get('task'), str)
        and (item.get('only_if') is None or item['only_if'] in CONDITIONS)
        and (item.get('stamina_cost') is None or type(item['stamina_cost']) is int and 1 <= item['stamina_cost'] <= 999)
        and (item.get('options') is None or isinstance(item.get('options'), dict))
        for item in run['items']
    )


def round_entries(run: dict[str, Any], *, now: datetime, rng: random.Random) -> list[dict[str, Any]]:
    """The tasks of the run's current round, as queue entries."""
    today = guild_day(now.astimezone(TZ)).isoformat()
    guild_waiting = run.get('guild_day') == today or now.timestamp() < run.get('guild_retry_at', 0)
    entries = []
    for index, item in enumerate(run['items']):
        try:
            spec = find_task(item['task'])
        except ValueError:
            # An older saved plan can still contain a retired task.
            continue
        if spec.key == 'guild':
            account = item.get('account_id', '')
            if account:
                status = run.get('guild_accounts', {}).get(account, {})
                if status.get('day') == today or now.timestamp() < status.get('retry_at', 0):
                    continue
            elif guild_waiting:
                continue
        if (item.get('account_id', '') in run.get('stamina_empty_accounts', ())
                and spec.key in STAMINA_TASKS and spec.key != 'delegation'):
            continue
        if (run.get('max_stamina_budget') is not None and spec.key in STAMINA_TASKS
                and run['round'] > 1 and spec.key not in POINT_COST_TASKS | {'event_tower'} and (not battle_cost(item) or
                run['max_stamina_budget'] - run.get('budget_reserved', 0) < battle_cost(item))):
            continue
        entries.append(dict(item, task=spec.key, options=dict(item.get('options') or {}), plan_index=index))
    # The break comes after `rest_at` completed rounds, i.e. before round rest_at + 1.
    if entries and run.get('rest') and run['round'] > run.get('rest_at', 0) > 0:
        entries[0]['options']['rest_s'] = rng.randint(*rest_range(rng.random()))
        run['rest_at'] = run['round'] - 1 + next_rest_gap(rng)
    return entries


def note_finished(run: dict[str, Any], item, *, now: datetime, guild_due: float | None = None) -> None:
    """Keep failures, the beaten guild day and the guild cooldown across plan rounds."""
    details = (item.result or {}).get('details') or {}
    settle_budget(run, item, details)
    if not details.get('policy_skip'):
        run['previous_status'] = item.status
    account = getattr(item, 'account_id', '')
    if item.task == 'exploration':
        run.setdefault('account_tickets', {})[account] = details.get('tickets_full') is True
    elif item.task == 'personal' and item.completed:
        run.setdefault('account_tickets', {})[account] = False
    exhausted = details.get('resource_stop') == 'stamina'
    handled = (exhausted and details.get('resource_policy') != 'stop') or details.get('policy_skip')
    if details.get('resource_stop') == 'soul_storage' and details.get('resource_policy') == 'cleanup_once' and not item.cleanup_attempted:
        handled = True
    if item.status == 'failed' and run.get('on_task_failed') == 'continue':
        handled = True
    if item.status in BREAKING_STATUSES and not handled and not run.get('broken'):
        run['broken'] = f'「{item.task_name or item.task}」{"失败" if item.status == "failed" else "被停止"}'
    result = item.result or {}
    renewal = (result.get('details') or {}).get('guild_renewal')
    if item.task != 'guild':
        return
    if result.get('reason') == GUILD_ALREADY_BEATEN or renewal == 'no_targets':
        day = guild_day(now.astimezone(TZ)).isoformat()
        if account:
            run.setdefault('guild_accounts', {}).setdefault(account, {})['day'] = day
        else:
            run['guild_day'] = day
    elif guild_due is not None and renewal in ('cooldown', 'cooldown_unread'):
        if account:
            run.setdefault('guild_accounts', {}).setdefault(account, {})['retry_at'] = guild_due
        else:
            run['guild_retry_at'] = guild_due


def admission(run, item):
    """Reserve a finite number of battles before the persisted claim. A restart retains the reservation."""
    if (item.result or {}).get('details', {}).get('policy_skip'):
        return item.result.get('reason', '方案已跳过此任务'), item.times, None
    if not run or item.plan_index < 0 or item.plan_index >= len(run['items']):
        return '', item.times, None
    entry = run['items'][item.plan_index]
    if run.get('broken') and run.get('on_task_failed') == 'stop':
        return '方案已按失败策略停止', item.times, None
    condition = entry.get('only_if')
    matches = {'tickets_full': run.get('account_tickets', {}).get(item.account_id) is True, 'previous_success': run.get('previous_status') == 'done',
               'previous_failed': run.get('previous_status') == 'failed'}
    if condition and not matches.get(condition):
        return f'未满足方案条件 {condition}', item.times, None
    budget = run.get('max_stamina_budget')
    if budget is None or item.task not in STAMINA_TASKS:
        return '', item.times, None
    if item.task in POINT_COST_TASKS:
        # These tasks verify their costs against the balance on the game screen.
        if item.account_id not in run.get('stamina_empty_accounts', ()) and item.budget_stamina_limit != 0:
            run['budget_reserved'] = budget
        return '', item.times, None
    if item.task in UNBOUNDED_STAMINA_TASKS:
        return '预算模式下无法限制此任务的实际扣费次数', item.times, None
    cost = battle_cost(entry)
    available = max(0, budget - run.get('budget_reserved', 0)) // cost if cost else 0
    # Tower ticket runs can proceed with zero stamina allowance. Chapter targets count bosses,
    # while the budget is charged for every monster fought inside each chapter.
    if item.task in BATTLE_COUNTED_SEPARATELY and (available or item.task == 'event_tower'):
        run['budget_reserved'] = run.get('budget_reserved', 0) + available * cost
        return '', item.times, available
    if not cost:
        return '预算模式下未确认此任务的单场体力用量', item.times, None
    times = min(item.times or 1, available)
    if not times:
        return '剩余体力预算不足一场', item.times, None
    try:
        validate_task_times(item.task, times)
    except ValueError:
        return '任务没有可按场数限制的预算执行方式', item.times, None
    run['budget_reserved'] = run.get('budget_reserved', 0) + times * cost
    return '', times, times


def settle_budget(run, item, details):
    if item.task in POINT_COST_TASKS and (points := getattr(item, 'budget_stamina_limit', None)) is not None:
        spent = details.get('stamina_spent', 0 if item.status in ('failed', 'cancelled', 'skipped') else None)
        uncertain = details.get('stamina_unconfirmed', 0)
        if type(spent) is int and type(uncertain) is int and uncertain >= 0:
            spent += uncertain
        if type(spent) is int and 0 <= spent <= points:
            run['budget_reserved'] = max(0, run.get('budget_reserved', 0) - (points - spent))
        return
    limit = getattr(item, 'budget_battle_limit', None)
    if limit is None or not 0 <= item.plan_index < len(run['items']):
        return
    used = details.get('stamina_battles')
    if used is None and item.task not in BATTLE_COUNTED_SEPARATELY:
        # A confirmed resource shortage rejects the next entry. Completed fights still cost stamina.
        if details.get('resource_stop') == 'stamina' or item.status == 'done':
            used = item.completed + (details.get('defeats') or 0)
    if type(used) is int and 0 <= used < limit:
        refund = (limit - used) * battle_cost(run['items'][item.plan_index])
        run['budget_reserved'] = max(0, run.get('budget_reserved', 0) - refund)


def remaining_count(item) -> int | None:
    details = (item.result or {}).get('details') or {}
    target = details.get('target', item.progress_target or item.times)
    completed = details.get('completed', item.completed)
    if type(target) is int and type(completed) is int and 0 <= completed < target:
        return target - completed
    return None


def ticket_followups(run, item, queue, *, due, make):
    """Insert same-round continuations before the next pending item, preserving explicit task options."""
    if run.get('broken') or item.error or item.status not in ('done', 'skipped'):
        return
    details = (item.result or {}).get('details') or {}
    insertion = next((i for i, other in enumerate(queue) if other.status == 'pending'), len(queue))
    remaining = remaining_count(item)
    if item.task == 'exploration' and details.get('tickets_full') is True and remaining:
        personal_index = next((i for i, entry in enumerate(run['items']) if entry['task'] == 'personal'
                               and entry.get('account_id', '') == getattr(item, 'account_id', '')), None)
        if personal_index is None:
            return
        pending = next((q for q in queue if q.group_id == item.group_id and q.round == item.round
                        and q.task == 'personal' and q.status == 'pending' and q.account_id == item.account_id), None)
        if pending is None:
            template = run['items'][personal_index]
            pending = make('personal', template.get('times'), template.get('options'), personal_index)
        else:
            queue.remove(pending)
        queue.insert(insertion, pending)
        run.setdefault('ticket_resumes', {}).setdefault(pending.id, []).append({
            'times': remaining, 'options': clean_options('exploration', item.options), 'plan_index': item.plan_index,
        })
    elif item.task == 'personal':
        resumes = run.get('ticket_resumes', {}).pop(item.id, [])
        if due is not None and remaining:
            retry = make('personal', remaining, item.options, item.plan_index)
            retry.not_before = due
            queue.insert(insertion, retry)
            if resumes:
                run['ticket_resumes'][retry.id] = resumes
        elif resumes:
            if not item.completed and details.get('personal_renewal') != 'no_tickets':
                run['broken'] = '个人突破未确认消耗突破券，已停止满券续刷'
                return
            queue[insertion:insertion] = [make('exploration', e['times'], e['options'], e['plan_index']) for e in resumes]
