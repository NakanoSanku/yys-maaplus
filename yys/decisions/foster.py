"""Auto.js card priority and countdown validation, independent of OCR/UI."""
from dataclasses import dataclass
import re


PRIORITY = ('太鼓76', '太鼓67', '斗鱼151', '太鼓59', '斗鱼143', '斗鱼134',
            '太鼓50', '斗鱼126', '斗鱼118', '斗鱼109', '斗鱼101', '斗鱼84', '斗鱼67', '太鼓42')
CARDS = PRIORITY + ('斗鱼92',)


@dataclass(frozen=True)
class Candidate:
    reward: str
    tab: int
    page: int
    slot: int


def rank(candidates, strategy='all_cards'):
    if strategy not in ('all_cards', 'taiko_only', 'douyu_only'):
        raise ValueError('Unknown foster strategy')
    candidates = [card for card in candidates if card.reward in CARDS]
    prefix = {'taiko_only': '太鼓', 'douyu_only': '斗鱼'}.get(strategy)
    preferred = [card for card in candidates if card.reward.startswith(prefix)] if prefix else candidates
    # Old source falls back to the combined ranking; 斗鱼92 is recognized but
    # omitted from its priority table, so remains last (stable discovery order).
    selected = preferred or candidates
    return sorted(selected, key=lambda card: PRIORITY.index(card.reward) if card.reward in PRIORITY else 999)


def direct(card, strategy):
    rewards = ('斗鱼151', '斗鱼143') if strategy == 'douyu_only' else ('太鼓76', '太鼓67')
    return card.reward in rewards


def parse_remaining(text):
    text = re.sub(r'\s+', '', text).replace('：', ':')
    # Live 2026-11-14 OCR: '剩余时间:5小时54分钟28秒999999' — seconds, then the shikigami card's
    # 999999 star label inside the OCR region. Take the first 小时/分 group and ignore the rest.
    match = re.match(r'(?:剩余时间:?)?(\d{1,2})小时(\d{1,2})分(?:钟)?(?:\d{1,2}秒)?', text)
    if match is None:
        match = re.fullmatch(r'(?:剩余时间[:：]?)?(\d{1,2}):(\d{2})(?::[0-5]\d)?', text)
    if match is None:
        raise ValueError(f'Unreadable foster countdown: {text!r}')
    hours, minutes = map(int, match.groups())
    if hours > 6 or minutes > 59 or hours * 60 + minutes > 360:
        raise ValueError('Foster countdown outside 0..6 hours')
    return hours * 60 + minutes


def delay_seconds(readings):
    if len(readings) != 2 or any(type(v) is not int or not 0 <= v <= 360 for v in readings):
        raise ValueError('Two valid countdown readings required')
    if abs(readings[0] - readings[1]) > 3:
        raise ValueError('Foster countdown readings disagree by more than three minutes')
    return min(360, min(readings) + 1) * 60
