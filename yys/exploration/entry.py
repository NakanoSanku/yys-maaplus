"""One navigation action per tick, based on Auto.js chapter-list navigation."""
from ..ui import click


class ChapterEntry:
    def __init__(self, chapter):
        self.chapter = chapter
        self.swipes = 0

    def __call__(self, tick):
        if click(tick, '探索', '玩法界面'):
            return True
        key = '第一章' if self.chapter == 1 else '第二十八章'
        if click(tick, '探索', key):
            self.swipes = 0
            return True
        if click(tick, '探索', '探索章节展开'):
            return True
        if self.swipes >= 12:
            raise RuntimeError('Chapter not found after twelve list swipes')
        points = [(1168, 227), (1181, 624)] if self.chapter == 1 else [(1157, 458), (1176, 215)]
        self.swipes += 1
        return tick.swipe(points, duration=300)
