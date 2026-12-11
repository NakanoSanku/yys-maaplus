"""Pure foster candidate selection and countdown parsing."""

import re
from dataclasses import dataclass

from yys.settings import FOSTER_STRATEGIES


PRIORITY = ('太鼓76', '太鼓67', '斗鱼151', '太鼓59', '斗鱼143', '斗鱼134',
            '太鼓50', '斗鱼126', '斗鱼118', '斗鱼109', '斗鱼101', '斗鱼84', '斗鱼67', '太鼓42')
CARDS = PRIORITY + ('斗鱼92',)
REWARDS_BY_TYPE = {prefix: tuple(reward for reward in CARDS if reward.startswith(prefix))
                   for prefix in ('太鼓', '斗鱼')}
PREFERRED_TYPES = {'taiko_only': '太鼓', 'douyu_only': '斗鱼'}
REQUIRED_TYPES = {'taiko_required': '太鼓', 'douyu_required': '斗鱼'}
TAB_TEXT = ('好友', '跨区好友')


@dataclass(frozen=True)
class Candidate:
    reward: str
    tab: int
    page: int
    slot: int


class CandidateUnavailable(RuntimeError):
    """The observed row cannot provide the scanned reward. No placement was submitted."""


def rank(candidates, strategy='all_cards'):
    if not isinstance(strategy, str) or strategy not in FOSTER_STRATEGIES:
        raise ValueError('Unknown foster strategy')
    candidates = [card for card in candidates if card.reward in CARDS]
    required = REQUIRED_TYPES.get(strategy)
    prefix = required or PREFERRED_TYPES.get(strategy)
    preferred = [card for card in candidates if card.reward.startswith(prefix)] if prefix else candidates
    # Old source falls back to the combined ranking; 斗鱼92 is recognized but
    # omitted from its priority table, so remains last (stable discovery order).
    selected = preferred if required else preferred or candidates
    return sorted(selected, key=lambda card: PRIORITY.index(card.reward) if card.reward in PRIORITY else 999)


def direct(card, strategy):
    card_type = REQUIRED_TYPES.get(strategy) or PREFERRED_TYPES.get(strategy)
    rewards = ('斗鱼151', '斗鱼143') if card_type == '斗鱼' else ('太鼓76', '太鼓67')
    return card.reward in rewards


def _remaining_parts(text):
    text = re.sub(r'\s+', '', text).replace('：', ':')
    text = re.sub(r'^剩余时间:?', '', text)
    match = re.fullmatch(r'(?:(\d{1,2})小时)?(?:(\d{1,2})分(?:钟)?)?(?:(\d{1,2})秒)?(?:9{3,}|[A-Za-z★☆]+)*', text)
    if match is None:
        match = re.fullmatch(r'(\d{1,2}):(\d{2})(?::(\d{2}))?(?:9{3,}|[A-Za-z★☆]+)*', text)
    if not match or not any(match.groups()):
        raise ValueError(f'Unreadable foster countdown: {text!r}')
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    if minutes > 59 or seconds > 59 or hours * 3600 + minutes * 60 + seconds > 21600:
        raise ValueError('Foster countdown outside 0..6 hours')
    return hours * 60 + minutes, seconds if match[3] is not None else None


def parse_remaining(text):
    return _remaining_parts(text)[0]


def delay_seconds(readings):
    if len(readings) != 2 or any(type(v) is not int or not 0 <= v <= 360 for v in readings):
        raise ValueError('Two valid countdown readings required')
    if abs(readings[0] - readings[1]) > 3:
        raise ValueError('Foster countdown readings disagree by more than three minutes')
    return min(360, min(readings) + 1) * 60


def where(card):
    return f'{TAB_TEXT[card.tab]}第 {card.page + 1} 页第 {card.slot + 1} 个'
