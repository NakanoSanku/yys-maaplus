from dataclasses import dataclass, field
from types import SimpleNamespace
from maaplus import MatchResult
from yys.ui import locator


def evidence(*pairs):
    return {id(locator(*pair)): (10, 20, 30, 40) for pair in pairs}


def chapter_preview(title='第二十八章'):
    return evidence(('探索', '探索按钮'), ('探索', '探索退出按钮')) | {
        id(locator('explore_chapter', '章节标题')): {'box': (150, 10, 173, 43), 'text': title},
    }


def chapter_list(title='第二十八章', box=(1066, 454, 109, 32)):
    return evidence(('加成管理', '探索主界面加成')) | {
        id(locator('explore', '主线章节列表')): {'box': box, 'text': title},
    }


def guild_card_row():
    return {id(locator('guild_board', '左列亮卡')): (418, 135, 20, 13),
            id(locator('guild_board', '右列亮卡')): (755, 135, 20, 13)}


@dataclass
class Frame:
    name: str
    hits: dict = field(default_factory=dict)
    next_click: str | None = None
    after_captures: tuple[int, str] | None = None


class FakeDevice:
    """Action-driven finite device script, with immutable observations and input audit."""
    def __init__(self, frames, initial, clock=None, *, max_captures=500):
        self.frames = {frame.name: frame for frame in frames}
        self.current = initial
        self.clock = clock
        self.captures = 0
        self.max_captures = max_captures
        self.scene_captures = 0
        self.actions = []
        self.matches = []
        self.acted = set()
        self.controller = SimpleNamespace(post_stop_app=lambda package: self.job('stop_app', package),
                                          post_start_app=lambda package: self.job('start_app', package))

    def job(self, name, package):
        self.actions.append((name, package))
        return SimpleNamespace(wait=lambda: SimpleNamespace(succeeded=True))

    def screenshot(self):
        self.captures += 1
        assert self.captures <= self.max_captures, 'fake exhausted: task did not terminate'
        if self.clock:
            self.clock[0] += .5
        self.scene_captures += 1
        frame = self.frames[self.current]
        if frame.after_captures and self.scene_captures > frame.after_captures[0]:
            self.current = frame.after_captures[1]
            self.scene_captures = 1
            frame = self.frames[self.current]
        return {'hits': dict(frame.hits), 'frame': self.current, 'capture': self.captures}

    def match(self, locator, image, **kwargs):
        assert image['capture'] not in self.acted, 'recognition after input on stale screenshot'
        self.matches.append((image['capture'], id(locator)))
        box = image['hits'].get(id(locator))
        text = None
        results = []
        if isinstance(box, dict):
            # OCR evidence: {'box': ..., 'text': ...}
            results = [SimpleNamespace(**result) for result in box.get('results', ())]
            text = box.get('text')
            box = box.get('box', (10, 20, 30, 40))
        best = SimpleNamespace(text=text, box=box) if text is not None else None
        detail = SimpleNamespace(hit=box is not None, box=box, best_result=best, filtered_results=results)
        return MatchResult(detail, self.click_area)

    def click_area(self, area, **kwargs):
        assert self.captures not in self.acted, 'multiple inputs on one tick'
        self.acted.add(self.captures)
        self.actions.append((self.current, tuple(area)))
        frame = self.frames[self.current]
        if frame.next_click:
            self.current = frame.next_click
            self.scene_captures = 0
        return True

    def click(self, point, *args, **kwargs):
        return self.click_area(point)

    def swipe(self, points, *args, **kwargs):
        return self.click_area(tuple(points))

    def stop(self):
        pass


def live(*names):
    """Evidence for reviewed LiveUI markers, which are not part of the generated groups."""
    from yys.ui.live import LiveUI
    return {id(getattr(LiveUI, name)): (10, 20, 30, 40) for name in names}


HERO_LABELS = {'hero_experience': 'hero_experience_label', 'hero_skill': 'hero_skill_label'}


def page_label(key):
    """Page-specific LiveUI label a hero challenge page needs besides its lock marker."""
    if key == 'hero_experience':
        return live(HERO_LABELS[key]) | evidence(('hero_experience_challenge', '五倍未选'))
    return live(HERO_LABELS[key]) if key in HERO_LABELS else {}
