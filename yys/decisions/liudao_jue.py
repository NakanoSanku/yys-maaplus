"""六道觉.js:371-505, 580-871, 1221-1288, 1377-1408. No device state."""
from .liudao import BossAction
import re


def parse_coins(text):
    """Labelled balance only: reject prices, arbitrary digits and oversized OCR garbage."""
    match = re.search(r'(?:当前金币|金币)\s*[:：]\s*([0-9]{1,6})(?![0-9.万亿])', text)
    return int(match.group(1)) if match else None


def island_priority(power, thunder):
    if power <= 4:
        return ('神秘', '鏖战', '绽放', '宁息', '混沌')
    if not thunder:
        return ('宁息', '神秘', '绽放', '鏖战', '混沌')
    return ('神秘', '宁息', '绽放', '鏖战', '混沌')


def summon_shop(power, thunder, coins):
    return power > 4 and coins >= (400 if thunder else 800)


def shop_action(thunder, offered, coins, refreshes):
    if thunder:
        return 'leave'
    if offered:
        return 'buy' if coins >= 200 else 'leave'
    return 'refresh' if coins >= 300 and refreshes < 3 else 'leave'


def reward_key(thunder, visible):
    if not thunder:
        for key in ('六道轰雷一', '六道轰雷二', '六道轰雷三'):
            if key in visible:
                return key
    for key in ('力量强化', '魅力强化', '舞技强化'):
        if key in visible:
            return key
    return None


def boss_action(thunder, retries):
    # Source <=2: first attempt plus TWO retries, unlike 椒图's <2 condition.
    return BossAction.CHALLENGE if thunder and retries <= 2 else BossAction.GIVE_UP
