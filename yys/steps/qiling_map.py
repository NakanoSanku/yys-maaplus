"""New 契灵之境 map (live 2026-11-13): read the target's found-count, open it or 探查.

The map no longer has the legacy 逢魔之原/平安京 switch buttons; areas are chosen in the
地域 panel and only 平安京 was unlocked on the verified account. Each portrait shows "×N"
once that 契灵 has been found. 探查 costs 6 体力 per battle and may reveal one.
"""
from maaplus import CONTINUE
from ..navigation import Scene
from ..decisions.dungeons import QilingMapAction, parse_qiling_count, qiling_map, qiling_map_action
from ..ui.live import LiveUI
from ..ui.ocr import OCR
from .common import now
from .dungeon_battle import fight
from .observed import region_box, stable, wait_for
from .qiling import operation, summon_page
from .settlement import Outcome

# 平安京 portraits, left to right: 镇墓兽, 火灵, 茨球, 小黑 (legacy click regions).
TARGET_REGIONS = ((220, 474, 272, 541), (429, 500, 474, 562), (677, 488, 717, 525), (939, 470, 982, 520))
MAX_OPEN_ATTEMPTS = 3


def on_map(tick):
    return bool(tick.match(LiveUI.qiling_title)) and not operation(tick)


def target_count(tick, index):
    hit = tick.match(getattr(OCR, f'qiling_count_{index}'))
    return parse_qiling_count(hit.text if hit else '')


def start_search(s):
    target = yield from stable(s, LiveUI.qiling_search, 3000)
    if target is None:
        return False
    return bool(s.tick.click_area(target))


class MapEntry:
    """Bring the flow to the target's 结契 page, using 探查 while it has not been found."""

    def __init__(self, config, navigator):
        self.config = config
        self.navigator = navigator
        self.searches = 0
        self.search_attacks = 0
        self.stop_reason = ''

    def run(self, s):
        in_heian, index = qiling_map(self.config.target)
        if not in_heian:
            self.stop_reason = '逢魔之原 targets need the new 地域 panel, which is not ported'
            return False
        started = now(s.tick)
        previous_count = None
        open_attempts = 0
        while now(s.tick) - started < self.config.wait_timeout_ms:
            if operation(s.tick):
                return True
            if summon_page(s.tick):
                self.stop_reason = 'unexpected 召唤 page on the new map'
                return False
            if not on_map(s.tick):
                self.navigator.ensure(Scene.CONTRACT_SELECT, s.tick)
                previous_count = None
                yield CONTINUE
                continue
            count = target_count(s.tick, index)
            # Act on a count read the same way twice: the label can be mid-animation.
            if count != previous_count:
                previous_count = count
                yield CONTINUE
                continue
            action = qiling_map_action(count, self.searches, self.config.max_searches)
            if action is QilingMapAction.STOP:
                self.stop_reason = f'target not found after {self.searches} searches'
                return False
            if action is QilingMapAction.CONTRACT:
                if open_attempts >= MAX_OPEN_ATTEMPTS:
                    raise RuntimeError('Qiling target did not open its 结契 page')
                s.tick.click_area(region_box(TARGET_REGIONS[index]))
                open_attempts += 1
                yield CONTINUE
                yield from wait_for(s, operation, 5000)
                continue
            result = yield from fight(s, self.config, page=on_map, start=start_search,
                                      success=('契灵达摩结算',), intermediate=('通用胜利结算',), max_misses=4)
            self.search_attacks += int(result.entered)
            self.searches += 1
            if result.outcome is not Outcome.SUCCESS:
                self.stop_reason = result.reason or 'search battle failed'
                return False
            previous_count = None
            started = now(s.tick)
        raise TimeoutError('Qiling map did not reach the target 结契 page')
