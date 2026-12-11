"""Claim the verified free errand and optionally inspect the pet scenes."""
from dataclasses import replace

from maaplus import CONTINUE

from ..navigation import Scene
from ..persistence import Journal
from ..steps import boxes, stable_reading, wait_for
from ..telemetry import game_day
from ..ui import click, locator
from ..ui.screens.courtyard.pet_backyard import PetBackyardUI
from ..ui.screens.courtyard.pet_backyard import visible as pet_backyard_visible
from ..ui.screens.courtyard.pet_house import PetHouseUI
from ..ui.screens.courtyard.pet_house import visible as pet_house_visible
from ..ui.screens.daily.agency import AgencyUI as UI
from .agency import AgencyHandler
from .common import Handler, Status, navigate


def permanent_jade_claim(tick):
    if not (tick.match(UI.事务清单标题) and tick.match(UI.日常已点击)):
        return None
    rows = tick.match(UI.永久勾玉卡).boxes
    if len(rows) != 1:
        return None
    row = rows[0]
    middle = row[1] + row[3] / 2
    buttons = [box for box in tick.match(UI.免费单项完成).boxes if abs(box[1] + box[3] / 2 - middle) <= 21]
    if len(buttons) == 1:
        return buttons[0]
    return None


def jade_receipt(tick):
    return bool(tick.match(locator('reward_dialog', '一键每日_获得奖励')) and tick.match(UI.五勾玉回执))


def gift_bubble_overlaps(gift, card):
    x, y, _, _ = gift
    card_x, card_y, width, height = card
    return card_x < x + 186 and card_x + width > x - 18 and card_y < y + 64 and card_y + height > y - 24


def pet_house_status(tick):
    if not pet_house_visible(tick):
        return None
    gifts = boxes(tick.match(PetHouseUI.蓝色礼物))
    portions = boxes(tick.match(PetHouseUI.礼物露出))
    if not gifts and not portions:
        return {'gift': 'unconfirmed'}
    cards = boxes(tick.match(PetHouseUI.宠物操作牌))
    texts = boxes(tick.match(PetHouseUI.赠礼文字)) if gifts else ()
    for gift in gifts:
        if any(gift_bubble_overlaps(gift, card) for card in cards):
            continue
        x, y, _, _ = gift
        if any(45 <= text_x - x <= 85 and -10 <= text_y - y <= 21 for text_x, text_y, _, _ in texts):
            return {'gift': 'visible'}
    occluded = any(gift_bubble_overlaps(gift, card) for gift in gifts + portions for card in cards)
    return {'gift': 'occluded' if occluded else 'unconfirmed'}


def pet_backyard_status(tick):
    if not pet_backyard_visible(tick):
        return None
    currency = tick.match(PetBackyardUI.后院货币数量).text
    prompts = PetBackyardUI.左侧选择食物, PetBackyardUI.右侧选择食物
    return {
        'food_placement_prompts': sum(bool(tick.match(prompt)) for prompt in prompts),
        'pet_currency': int(currency) if currency and currency.isdecimal() else None,
        'food_stock_verified': False,
    }


class CourtyardSweepHandler(Handler):
    def __init__(self, settings, navigator):
        super().__init__(settings, navigator)
        self.journal = Journal('courtyard_sweep')

    def start(self, s, run):
        cfg = self.settings
        pets = {}
        if cfg.inspect_pet_house or cfg.inspect_pet_backyard:
            pets = yield from self.inspect_pets(s)
        if not cfg.collect_permanent_jade:
            if pets:
                if any(report is None for report in pets.values()):
                    return self.finish(Status.SKIPPED, '部分宠物画面未能连续核对，已返回庭院', pets=pets)
                return self.finish(reason='已核对宠物状态并返回庭院', pets=pets)
            return self.finish(Status.SKIPPED, '尚未启用已校准的庭院免费勾玉领取')
        result = yield from self.collect_jade(s)
        return replace(result, details={**result.details, 'pets': pets}) if pets else result

    def inspect_pets(self, s):
        cfg = self.settings
        timeout = cfg.wait_timeout_ms
        pets = {}
        if cfg.inspect_pet_house:
            yield from navigate(s, self.navigator, Scene.PET_HOUSE, timeout)
            pets['house'] = yield from stable_reading(s, pet_house_status, min(timeout, 2600))
        if cfg.inspect_pet_backyard:
            yield from navigate(s, self.navigator, Scene.PET_BACKYARD, timeout)
            pets['backyard'] = yield from stable_reading(s, pet_backyard_status, min(timeout, 2600))
        yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
        return pets

    def collect_jade(self, s):
        cfg = self.settings
        record = self.journal.read()
        if record.get('pending') and not cfg.dry_run:
            return self.finish(Status.SKIPPED, '上次庭院免费奖励待核对，保留原记录')
        day = game_day().isoformat()
        if record.get('day') == day:
            return self.finish(Status.SKIPPED, '今日永久勾玉卡事务已核对')
        timeout = cfg.wait_timeout_ms
        yield from navigate(s, self.navigator, Scene.COURTYARD_AGENCY, timeout)
        if not (yield from AgencyHandler(cfg, self.navigator).daily_tab(s)):
            yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
            return self.finish(Status.SKIPPED, '未确认庭院日常事务页')
        action = yield from stable_reading(s, permanent_jade_claim, min(2600, timeout))
        if action is None:
            yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
            return self.finish(Status.SKIPPED, '当前清单未确认到可完成的永久勾玉卡事务')
        if cfg.dry_run:
            yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
            return self.finish(Status.SKIPPED, '已核对可领取的永久勾玉卡事务', dry_run=True, reward='永久勾玉卡')
        if permanent_jade_claim(s.tick) != action or game_day().isoformat() != day:
            yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
            return self.finish(Status.SKIPPED, '免费勾玉卡事务或游戏日已变化，需重新核对')
        self.journal.write({**record, 'pending': {'day': day, 'reward': '永久勾玉卡', 'amount': 5}})
        if not s.tick.click_area(action):
            raise RuntimeError('未确认永久勾玉卡事务点击，保留待核对账本')
        yield CONTINUE
        if not (yield from stable_reading(s, lambda tick: True if jade_receipt(tick) else None, timeout)):
            raise RuntimeError('未核对到本次 5 勾玉回执，请检查待核对账本')
        self.journal.write({'day': day, 'last_completed': {'reward': '永久勾玉卡', 'amount': 5}})
        click(s.tick, 'reward_dialog', '一键每日_获得奖励')
        yield CONTINUE
        if not (yield from wait_for(s, lambda tick: not jade_receipt(tick), timeout)):
            raise RuntimeError('永久勾玉卡回执尚未关闭')
        yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
        return self.finish(reason='已核对免费永久勾玉卡事务', jade=5)
