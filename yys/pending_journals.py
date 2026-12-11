"""Inspect and reconcile an interrupted spending intent while the caller holds its device lease."""
from hashlib import sha256
import json
from pathlib import Path

from .paths import within_project
from .persistence import Journal


FILES = {'barrier_synth': 'barrier_synth', 'bet': 'bet', 'guild_daily': 'guild-daily',
         'weekly_shop': 'purchases', 'soul_cleanup': 'soul_cleanup', 'courtyard_sweep': 'courtyard_sweep',
         'otherworld_demon': 'otherworld_demon', 'delegation': 'delegation', 'dojo': 'dojo'}


def _journal(root, task):
    journal = Journal(FILES[task], root=Path(root))
    within_project(journal.path, Path(root))
    return journal


def _entries(task, data):
    if task == 'barrier_synth' and data.get('pending'):
        yield data.get('day') or 'pending', {'materials': data['pending'], 'completed_batches': data.get('count')}
    if task == 'bet' and data.get('pending'):
        yield data['pending'], {'side': data.get('side'), 'stake': data.get('stake')}
    if task == 'guild_daily':
        for key, value in data.items():
            if isinstance(value, dict) and value.get('status') == 'pending':
                yield key, value
    if task == 'weekly_shop':
        for key, value in data.items():
            if value == 'intent: outcome unknown':
                yield key, {'product': key}
    if task in ('soul_cleanup', 'courtyard_sweep') and isinstance(data.get('pending'), dict):
        pending = data['pending']
        mode = {'feed': '喂食', 'offer': '奉纳', 'discard': '弃置'}.get(pending.get('mode'), '御魂整理')
        yield pending.get('reward') or mode, pending
    if task == 'otherworld_demon' and data.get('pending'):
        yield data.get('day') or 'pending', {key: data.get(key) for key in ('difficulty', 'stamina_cost', 'attempted')}
    if task == 'delegation' and isinstance(pending := data.get('pending'), dict):
        yield pending.get('name') or 'pending', pending
    if task == 'dojo' and isinstance(pending := data.get('pending'), dict):
        yield pending.get('day') or '馆主', pending


def _revision(data, path):
    stat = path.stat()
    payload = (stat.st_ino, stat.st_mtime_ns, data)
    return sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def list_pending(state_root):
    records = []
    for task in FILES:
        ledger = _journal(state_root, task)
        data = ledger.read()
        for key, detail in _entries(task, data):
            records.append({'journal': task, 'entry': key, 'revision': _revision(data, ledger.path), 'details': detail})
    return records


def resolve_pending(state_root, journal, entry, revision, outcome, *, confirm=False):
    if confirm is not True or journal not in FILES or outcome not in ('confirmed', 'cleared'):
        raise ValueError('请在游戏内核对结果，明确选择 confirmed 或 cleared 并确认')
    ledger = _journal(state_root, journal)
    data = ledger.read()
    entries = dict(_entries(journal, data))
    if entry not in entries or _revision(data, ledger.path) != revision:
        raise ValueError('待核对记录已经变化，请重新读取')
    detail = entries[entry]
    if journal == 'barrier_synth':
        data.pop('pending')
        if outcome == 'confirmed':
            if not data.get('day') or type(data.get('count')) is not int or data['count'] < 0:
                raise ValueError('原账本缺少日期或合成次数，无法归属本次合成')
            data['count'] += 1
    elif journal == 'bet':
        data.pop('pending')
        if outcome == 'confirmed':
            data.setdefault('rounds', {})[entry] = detail
    elif journal == 'otherworld_demon':
        data.pop('pending')
        if outcome == 'confirmed':
            if not data.get('day') or type(data.get('attempted')) is not int or data['attempted'] < 0:
                raise ValueError('原账本缺少日期或挑战次数，无法归属本次挑战')
            data['attempted'] += 1
        data['last_checked'] = {**detail, 'outcome': outcome}
    elif journal in ('soul_cleanup', 'courtyard_sweep', 'delegation', 'dojo'):
        data.pop('pending')
        data['last_checked'] = {**detail, 'outcome': outcome}
        if journal == 'courtyard_sweep' and outcome == 'confirmed':
            data['day'] = detail['day']
    elif outcome == 'cleared':
        del data[entry]
    elif journal == 'guild_daily':
        data[entry] = {**detail, 'status': 'confirmed'}
    else:
        data[entry] = 'refreshed' if entry.endswith('/免费刷新') else 'purchased'
    ledger.write(data)
    return {'journal': journal, 'entry': entry, 'outcome': outcome, 'details': detail}
