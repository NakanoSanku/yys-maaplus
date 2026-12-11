"""Offline draft and battle decisions from positive, ordered observations."""
from dataclasses import asdict, dataclass
import json
from pathlib import Path


def score_ladder(values):
    from .settings import valid_preset_reference
    if not isinstance(values, (list, tuple)) or len(values) > 30:
        raise ValueError('斗技分段须为有序列表')
    ladder = []
    for entry in values:
        pieces = entry.split('|') if isinstance(entry, str) else []
        if (len(pieces) != 3 or not pieces[0].isascii() or not pieces[0].isdecimal()
                or not valid_preset_reference(pieces[1]) or pieces[2] not in ('auto_battle', 'quick_retreat')):
            raise ValueError('斗技分段格式为 最低积分|队伍预设|模式')
        threshold = int(pieces[0])
        if not 0 <= threshold <= 9999 or (threshold <= ladder[-1][0] if ladder else threshold != 0):
            raise ValueError('斗技首档从 0 开始，后续分数须严格递增且不超过 9999')
        ladder.append((threshold, pieces[1], pieces[2]))
    return tuple(ladder)


def tier_at(score, values):
    if type(score) is not int or not 0 <= score <= 9999:
        raise ValueError('斗技积分未确认')
    return next(((preset, mode) for minimum, preset, mode in reversed(score_ladder(values)) if score >= minimum), None)


def labels(values, name, *, minimum=0, maximum=100):
    if (not isinstance(values, (list, tuple)) or not minimum <= len(values) <= maximum
            or any(not isinstance(v, str) or not v.strip() or v != v.strip() or len(v) > 40 for v in values)
            or len(set(values)) != len(values)):
        raise ValueError(f'{name} 须为不重复的完整名称')
    return tuple(values)


@dataclass(frozen=True)
class DraftRules:
    core: tuple
    reserves: tuple
    ban_priority: tuple
    counters: tuple
    safe_ms: int
    input_ms: int

    @classmethod
    def read(cls, raw):
        if not isinstance(raw, dict):
            raise ValueError('请提供翻牌规则')
        core = labels(raw.get('core'), '前三手', minimum=3, maximum=3)
        reserves = labels(raw.get('reserves'), '候补', minimum=2)
        bans = labels(raw.get('ban_priority'), '禁用顺序', minimum=1)
        if set(core) & set(reserves):
            raise ValueError('候补须与前三手分开')
        rows = raw.get('counters', [])
        if not isinstance(rows, list) or len(rows) > 100:
            raise ValueError('克制规则数量无效')
        counters = []
        for row in rows:
            if not isinstance(row, dict) or type(row.get('hand')) is not int or row['hand'] not in (4, 5):
                raise ValueError('克制变阵仅适用于第 4 或第 5 手')
            opponents = labels(row.get('opponents'), '克制目标', minimum=1, maximum=5)
            choices = labels(row.get('picks'), '克制翻牌', minimum=1, maximum=30)
            counters.append((row['hand'], frozenset(opponents), choices))
        safe_ms, input_ms = raw.get('safe_ms', 2000), raw.get('input_ms', 250)
        if type(input_ms) is not int or type(safe_ms) is not int or not 0 <= input_ms < safe_ms <= 10000:
            raise ValueError('请设置有效的翻牌输入延迟与安全提交时间')
        return cls(core, reserves, bans, tuple(counters), safe_ms, input_ms)


@dataclass(frozen=True)
class DraftDecision:
    action: str
    name: str
    priority: str


def choose(rules, frame):
    if not isinstance(frame, dict):
        raise ValueError('翻牌观察无效')
    phase = frame.get('phase')
    if phase not in ('ban', 'pick'):
        raise ValueError('翻牌阶段须为 ban 或 pick')
    left, age = frame.get('remaining_ms'), frame.get('age_ms', 0)
    if (type(left) is not int or type(age) is not int or not 0 <= left <= 120000 or age < 0 or
            frame.get('our_turn') is not True or left - age <= rules.input_ms):
        return DraftDecision('hold', '', '等待本方可提交的有效倒计时')
    remaining = left - age
    available = labels(frame.get('available'), '可选式神', minimum=0, maximum=500)
    ours = labels(frame.get('our_picks', ()), '已选阵容', maximum=5)
    enemies = labels(frame.get('opponents', ()), '已确认对手', maximum=5)
    banned = labels(frame.get('banned', ()), '已禁用')
    choices = set(available) - set(ours) - set(banned)
    if phase == 'ban':
        priorities = rules.ban_priority
    elif len(ours) >= 5:
        return DraftDecision('hold', '', '五手阵容已确认')
    elif len(ours) < 3:
        priorities = (rules.core[len(ours)], *rules.core, *rules.reserves)
    else:
        hand = len(ours) + 1
        counters = [name for target_hand, targets, candidates in rules.counters
                    if target_hand == hand and targets <= set(enemies) for name in candidates]
        # Avoid using stale/undetected opponent portraits to trigger counters. Near the deadline,
        # the first available preconfigured reserve remains immediately eligible.
        priorities = (*counters, *rules.reserves)
    selected = next((name for name in priorities if name in choices), None)
    if not selected:
        return DraftDecision('hold', '', '当前名单没有已授权的可选目标')
    return DraftDecision(phase, selected, '立即提交' if remaining <= rules.safe_ms else '按优先级提交')


def tactics(config, previous, current):
    """Compute suggestions only after the same marked formation and statuses were seen twice."""
    core = labels(config.get('core'), '局内核心', minimum=1, maximum=5)
    threats = labels(config.get('enemy_threats', []), '敌方威胁', maximum=20)
    skills = config.get('skills', {})
    if not isinstance(skills, dict) or any(name not in core or mode not in ('普攻', '妖术') for name, mode in skills.items()):
        raise ValueError('局内技能指令无效')
    if (not isinstance(previous, dict) or not isinstance(current, dict)
            or current.get('battle') is not True or previous.get('battle') is not True):
        return []
    def verified(side):
        rows = current.get(side, {})
        old = previous.get(side, {})
        if not isinstance(old, dict) or not isinstance(rows, dict):
            return {}
        return {name: state for name, state in rows.items() if name in old and state == old[name] and state in ('alive','dead')}
    allies, enemies = verified('allies'), verified('enemies')
    if config.get('surrender_if_core_dead') is True and all(allies.get(name) == 'dead' for name in core):
        return [{'action':'retreat'}]
    friendly = next((name for name in core if allies.get(name) == 'alive'), None)
    threat = next((name for name in threats if enemies.get(name) == 'alive'), None)
    actions = []
    if friendly:
        actions.append({'action':'green_mark', 'target':friendly})
    if threat:
        actions.append({'action':'red_mark', 'target':threat})
    actions.extend({'action':'skill', 'target':name, 'mode':mode} for name, mode in skills.items() if allies.get(name) == 'alive')
    return actions


def replay(path):
    source = Path(path)
    if source.stat().st_size > 4 * 1024 * 1024:
        raise ValueError('翻牌回放超过 4 MiB')
    data = json.loads(source.read_text(encoding='utf-8-sig'))
    if not isinstance(data, dict) or not isinstance(data.get('frames'), list) or len(data['frames']) > 10000:
        raise ValueError('请提供翻牌规则与 frames 数组')
    rules = DraftRules.read(data.get('rules'))
    result = {'dry_run': True, 'decisions':[asdict(choose(rules, frame)) for frame in data['frames']]}
    if 'combat' in data:
        frames = data['combat']
        config = data.get('tactics')
        if not isinstance(frames, list) or len(frames) > 10000 or not isinstance(config, dict):
            raise ValueError('请提供局内规则及连续的战斗观察')
        result['combat'] = [tactics(config, a, b) for a, b in zip([None, *frames], frames)]
    return result
