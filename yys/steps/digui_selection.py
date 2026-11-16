from maaplus import CONTINUE
from ..ui import any_hit, click, locator
from ..ui.digui import CARDS, marker
from ..decisions.dungeons import choose_digui
from .observed import boxes, stable, wait_for


def available(s):
    for _ in range(3):
        click(s.tick, 'digui_filter', '今日挑战')
        yield from s.sleep(800)
        count = min(3, len(boxes(s.tick.match(locator('digui_filter', '未选择')))))
        if count:
            return count
        yield from s.sleep(600)
    return 0


def hot_list(s):
    for _ in range(5):
        if any_hit(s.tick, 'digui_filter', ('热门',)):
            return
        if not click(s.tick, 'digui_filter', '热门一'):
            click(s.tick, 'digui_filter', '筛选')
        yield from s.sleep(800)
    raise TimeoutError('Digui hot list not visible')


def scroll(s, lower):
    points = [(1000, 648), (1000, 211)]
    s.tick.swipe(points if lower else points[::-1], duration=600)
    yield from s.sleep(1000)


class Selection:
    def __init__(self, extreme):
        self.extreme = extreme
        self.bounty_checked = not extreme
        self.selected = set()
        self.rejected = set()
        self.bounties = set()
        self.lower = False

    def visible(self, tick, page, bounty_only):
        cards = []
        for card in CARDS[page]:
            index = card['index']
            bounty = bool(tick.match(marker('bounty', page, index)))
            challenge = bool(tick.match(marker('challenge', page, index)))
            if bounty_only and bounty:
                self.bounties.add(index)
            cards.append((index, challenge, bounty))
        return choose_digui(cards, self.selected, self.rejected, self.bounties, bounty_only=bounty_only)

    def find(self, s):
        yield from hot_list(s)
        if self.lower:
            yield from scroll(s, False)
            self.lower = False
        if not self.bounty_checked:
            for page in (0, 1):
                if page:
                    yield from scroll(s, True)
                    self.lower = True
                index = self.visible(s.tick, page, True)
                if index is not None:
                    return page, index
            yield from scroll(s, False)
            self.lower = False
            self.bounty_checked = True
        index = self.visible(s.tick, 0, False)
        if index is not None:
            return 0, index
        pending = {0, 1, 2} - self.selected - self.rejected - self.bounties
        if pending:
            yield from scroll(s, False)
            return None
        yield from scroll(s, True)
        self.lower = True
        index = self.visible(s.tick, 1, False)
        return (1, index) if index is not None else None


def difficulty(s, extreme):
    if extreme:
        if not any_hit(s.tick, 'digui_challenge', ('普',)):
            click(s.tick, 'digui_challenge', '极')
            yield from s.sleep(800)
        return
    if not any_hit(s.tick, 'digui_challenge', ('极',)) and click(s.tick, 'digui_challenge', '普'):
        yield from s.sleep(800)
    for _ in range(8):
        if any_hit(s.tick, 'digui_challenge', ('一级',)):
            return
        hit = s.tick.match(locator('digui_challenge', '滑块'))
        if not hit:
            return  # source also tolerates a missing slider
        box = yield from stable(s, locator('digui_challenge', '滑块'))
        if box is None:
            return
        s.tick.swipe([(box[0] + box[2] // 2, box[1] + box[3] // 2), (83, 289)], duration=300)
        yield from s.sleep(800)
