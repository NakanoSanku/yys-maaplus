"""Score complete soul observations and guard one +3 enhancement at a time."""
from dataclasses import asdict, dataclass
import json
from hashlib import sha256
from math import isfinite
from pathlib import Path
import re
import unicodedata


STATS = ('速度', '暴击', '暴击伤害', '攻击加成', '效果命中', '效果抵抗', '生命加成', '防御加成', '攻击', '生命', '防御')
WEIGHTS = {'速度': 2.0, '暴击': 1.5, '暴击伤害': 0.75, '攻击加成': 0.8, '效果命中': 0.6}
PERCENT = frozenset(('暴击', '暴击伤害', '攻击加成', '效果命中', '效果抵抗', '生命加成', '防御加成'))
MAIN_PROTECTION = {2: ('速度',), 4: ('效果命中', '效果抵抗'), 6: ('暴击', '暴击伤害')}
FIXED = {1: '攻击', 3: '防御', 5: '生命'}


def stat_label(label):
    label = unicodedata.normalize('NFKC', str(label)).strip()
    return {'爆伤': '暴击伤害', '暴伤': '暴击伤害', '暴击率': '暴击', '命中': '效果命中', '抵抗': '效果抵抗',
            '攻击%': '攻击加成', '生命%': '生命加成', '防御%': '防御加成'}.get(label, label)


def stat_row(text):
    """Parse one stat and its value; distinguish flat attack/defense/HP from percentages."""
    match = re.fullmatch(r'([^\d+.:\s]+)\s*[:：]?\s*\+?\s*(\d{1,6}(?:\.\d{1,2})?)(%)?',
                         unicodedata.normalize('NFKC', text).strip())
    if match:
        key = stat_label(match[1] + '%' if match[3] and match[1] in ('攻击', '防御', '生命') else match[1])
        value = float(match[2])
        if key in STATS and bool(match[3]) == (key in PERCENT) and 0 < value <= 99999:
            return key, value


def integer(value, lower, upper):
    return type(value) is int and lower <= value <= upper


@dataclass(frozen=True)
class SoulReading:
    key: str
    set_name: str
    stars: int
    slot: int
    level: int
    locked: bool
    discarded: bool
    main: str
    substats: tuple

    @classmethod
    def read(cls, data):
        if not isinstance(data, dict):
            raise ValueError('御魂观察须为对象')
        names = data.get('key'), data.get('set_name')
        if any(not isinstance(s, str) or not s.strip() or len(s) > 160 for s in names):
            raise ValueError('御魂缺少唯一标识或套装')
        if not all(integer(data.get(k), low, high) for k, low, high in
                   (('slot', 1, 6), ('stars', 1, 6), ('level', 0, 15))):
            raise ValueError('御魂星级、号位或等级无法确认')
        if any(type(data.get(key)) is not bool for key in ('locked', 'discarded')):
            raise ValueError('御魂锁定与弃置状态无法确认')
        main = stat_label(data.get('main'))
        raw = data.get('substats')
        if (main not in STATS or not isinstance(raw, list) or not 0 <= len(raw) <= 4
                or not integer(data.get('substat_count'), len(raw), len(raw))):
            raise ValueError('御魂主属性或副属性条数无法确认')
        if FIXED.get(data['slot'], main) != main:
            raise ValueError('固定号位与主属性不一致')
        values = [stat_row(row) if isinstance(row, str) else None for row in raw]
        if any(row is None for row in values) or len({row[0] for row in values}) != len(values):
            raise ValueError('御魂副属性名称、单位或数值不完整')
        return cls(*names, data['stars'], data['slot'], data['level'], data['locked'], data['discarded'],
                   main, tuple(sorted(values)))


@dataclass(frozen=True)
class Rules:
    weights: tuple
    targets: tuple
    trial_min: float

    @classmethod
    def read(cls, raw=None):
        raw = {} if raw is None else raw
        if not isinstance(raw, dict) or set(raw) - {'schema_version', 'weights', 'targets', 'trial_min'}:
            raise ValueError('御魂评分规则含无效字段')
        if not integer(raw.get('schema_version', 1), 1, 1):
            raise ValueError('御魂评分规则只支持整数 schema_version = 1')
        weights = raw.get('weights', WEIGHTS)
        targets = raw.get('targets', ('速度', '暴击'))
        minimum = raw.get('trial_min', 3)
        if not isinstance(weights, dict) or not weights or set(weights) - set(STATS) or not all(
                type(v) in (int, float) and isfinite(v) and 0 <= v <= 100 for v in weights.values()):
            raise ValueError('御魂属性权重应在 0～100 之间')
        if (not isinstance(targets, (tuple, list)) or not targets
                or any(t not in STATS for t in targets) or len(set(targets)) != len(targets)
                or type(minimum) not in (int, float) or not isfinite(minimum) or minimum < 0):
            raise ValueError('御魂强化目标属性或最低分无效')
        return cls(tuple(weights.items()), tuple(targets), float(minimum))


@dataclass(frozen=True)
class Verdict:
    score: float
    protected: bool
    action: str
    trial: bool
    reason: str


def strong_six_star(stars, slot, main, stats):
    names = set(stats)
    mains = MAIN_PROTECTION.get(slot, ()) if slot else {s for group in MAIN_PROTECTION.values() for s in group}
    return stars == 6 and (len(names) == 4 or '速度' in names or {'暴击', '暴击伤害'} <= names or main in mains)


def evaluate(soul, rules):
    values = dict(soul.substats)
    score = round(sum(values.get(k, 0) * weight for k, weight in rules.weights), 3)
    rare_main = soul.main in MAIN_PROTECTION.get(soul.slot, ())
    six_star_keep = strong_six_star(soul.stars, soul.slot, soul.main, values)
    trial = (soul.stars == 6 and not soul.locked and not soul.discarded and soul.level in (0, 3, 6, 9, 12)
             and score >= rules.trial_min and bool(values.keys() & set(rules.targets)))
    if soul.locked:
        return Verdict(score, True, 'keep', False, '已有锁定')
    if six_star_keep:
        valuable = rare_main or '速度' in values or {'暴击', '暴击伤害'} <= values.keys() or bool(values.keys() & WEIGHTS.keys())
        return Verdict(score, True, 'lock' if valuable else 'keep', trial, '六星满副属性、带速、双暴或关键主属性')
    if trial:
        return Verdict(score, False, 'trial', True, '达到试强分数')
    if soul.slot in FIXED and len(values) <= 2 and '速度' not in values and not values.keys() & set(rules.targets):
        return Verdict(score, False, 'discard', False, '固定主属性且未命中目标副属性')
    return Verdict(score, False, 'keep', False, '保留')


def compare_stage(before, after, rules):
    identity = lambda s: (s.key, s.set_name, s.slot, s.stars, s.main, s.locked, s.discarded)
    if (identity(before) != identity(after) or before.level not in (0, 3, 6, 9, 12)
            or after.level != before.level + 3):
        raise ValueError('强化回执不属于同一御魂或本次 +3 档位')
    old, new = dict(before.substats), dict(after.substats)
    if not old.keys() <= new.keys() or any(new[key] < value for key, value in old.items()):
        raise ValueError('强化后副属性回读不一致')
    changed = [key for key, value in new.items() if value != old.get(key, 0)]
    if len(changed) != 1:
        raise ValueError('强化回执未能确认唯一的一档副属性提升')
    hit = any(new.get(key, 0) > old.get(key, 0) for key in rules.targets)
    if hit:
        return 'complete' if after.level == 15 else 'continue'
    return 'stop_keep' if evaluate(after, rules).protected else 'stop_discard'


class EnhancementBudget:
    """One outstanding receipt at a time inside the device/account execution lease."""
    def __init__(self, journal, gold_limit, fodder_limit):
        if not all(integer(v, 0, 10**12) for v in (gold_limit, fodder_limit)):
            raise ValueError('金币和狗粮预算必须是非负整数')
        self.journal, self.limits = journal, (gold_limit, fodder_limit)

    def reserve(self, soul, gold, fodder, rules):
        if not evaluate(soul, rules).trial or not all(integer(v, 1, 10**12) for v in (gold, fodder)):
            raise ValueError('试强候选或本次实际花费未确认')
        state = self.journal.read()
        if state.get('pending'):
            raise ValueError('上次试强结果尚未核对')
        progress = state.get('progress', {})
        if not isinstance(progress, dict):
            raise ValueError('御魂强化账本无效')
        if soul.key in progress and progress[soul.key] != {'level':soul.level, 'decision':'continue'}:
            raise ValueError('御魂已止损、完成或当前等级与上档回执不符')
        used = state.get('gold', 0), state.get('fodder', 0)
        if not all(integer(n, 0, 10**12) for n in used):
            raise ValueError('御魂强化账本无效')
        if any(n + cost > limit for n, cost, limit in zip(used, (gold, fodder), self.limits)):
            raise ValueError('本档试强超出剩余金币或狗粮预算')
        payload = {'baseline':self.baseline(soul, rules), 'key':soul.key, 'level':soul.level, 'gold':gold, 'fodder':fodder}
        self.journal.write({'gold':used[0], 'fodder':used[1], 'progress':progress, 'pending':payload})

    @staticmethod
    def baseline(soul, rules):
        reading = json.dumps([asdict(soul), asdict(rules)], ensure_ascii=False, sort_keys=True).encode()
        return sha256(reading).hexdigest()

    def confirm(self, before, after, rules):
        state = self.journal.read()
        pending = state.get('pending')
        if not isinstance(pending, dict) or pending.get('baseline') != self.baseline(before, rules):
            raise ValueError('不存在匹配的试强预留')
        result = compare_stage(before, after, rules)
        if not all(integer(pending.get(k), 1, 10**12) and integer(state.get(k), 0, 10**12)
                   for k in ('gold', 'fodder')):
            raise ValueError('御魂强化账本无效')
        progress = state.get('progress', {})
        if not isinstance(progress, dict):
            raise ValueError('御魂强化账本无效')
        progress[after.key] = {'level':after.level, 'decision':result}
        self.journal.write({'gold':state['gold']+pending['gold'], 'fodder':state['fodder']+pending['fodder'],
                            'progress':progress})
        return result


def installed_rules(workspace, identity=None):
    from .pack_format import PackStore

    store = PackStore(workspace)
    if identity is None:
        try:
            available = (record.pack for record in store.records(kind='souls') if record.pack is not None)
            pack = next(available, None)
            if pack is None or next(available, None) is not None:
                return Rules.read(), None
        except (OSError, ValueError, RuntimeError):
            return Rules.read(), None
    else:
        if not isinstance(identity, str) or not (pack := store.active(identity, kind='souls')):
            raise ValueError('指定的御魂评分包未安装或归档不可读')
    return Rules.read(json.loads(pack.assets['rules.json'])), pack.manifest['id']


def dry_report(source, *, workspace=None, pack_id=None):
    if Path(source).stat().st_size > 4 * 1024 * 1024:
        raise ValueError('御魂观察文件超过 4 MiB')
    data = json.loads(Path(source).read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict) or not isinstance(data.get('souls'), list) or len(data['souls']) > 10000:
        raise ValueError('请提供含 souls 数组的御魂观察文件')
    if pack_id is None and data.get('rules') is not None:
        rules, source_pack = Rules.read(data['rules']), None
    else:
        rules, source_pack = installed_rules(workspace or Path.cwd(), pack_id)
    souls = [SoulReading.read(item) for item in data['souls']]
    if len({s.key for s in souls}) != len(souls):
        raise ValueError('御魂唯一标识重复')
    report = {'dry_run':True, 'items':[{'key':s.key, **asdict(evaluate(s, rules))} for s in souls]}
    if source_pack:
        report['rules_pack'] = source_pack
    if 'enhancements' in data:
        from tempfile import TemporaryDirectory
        from .persistence import Journal
        stages, limits = data['enhancements'], data.get('budget')
        if not isinstance(stages, list) or len(stages) > 10000 or not isinstance(limits, dict):
            raise ValueError('强化回放须提供预算和逐档观察数组')
        with TemporaryDirectory() as directory:
            journal = Journal('trial', Path(directory))
            budget = EnhancementBudget(journal, limits.get('gold'), limits.get('fodder'))
            readings = {s.key:s for s in souls}
            trials = []
            for stage in stages:
                if not isinstance(stage, dict) or not isinstance(stage.get('key'), str) or stage['key'] not in readings:
                    raise ValueError('强化回放引用了未知的御魂')
                before = readings[stage['key']]
                after = SoulReading.read(stage.get('after'))
                budget.reserve(before, stage.get('gold'), stage.get('fodder'), rules)
                decision = budget.confirm(before, after, rules)
                readings[before.key] = after
                trials.append({'key':before.key, 'level':after.level, 'decision':decision})
            report.update(stages=trials, spent={key:journal.read().get(key, 0) for key in ('gold','fodder')})
    return report
