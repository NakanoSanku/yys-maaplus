from dataclasses import dataclass
from enum import Enum, auto
from maaplus import CONTINUE
from .common import Flow, Status, navigate, press
from ..bounty import discovery
from ..bounty.battle import fight
from ..decisions.bounty import attempt_limit
from ..navigation import Scene
from ..steps.settlement import Outcome
from ..ui import locator


class Phase(Enum):
    DISCOVER = auto()
    LOCATION = auto()
    BATTLE = auto()
    RETURN = auto()


@dataclass
class BountyRun:
    phase: Phase = Phase.DISCOVER
    attacks: int = 0
    completed: int = 0


class BountyFlow(Flow):
    def run(self, s):
        run = BountyRun()
        self.last_run = run
        s.state['battle'] = run
        attempts = {}
        limits = {}
        skipped = set()
        panel_reopened = False
        for viewport in range(2):
            while run.attacks < min(self.settings.max_battles, self.settings.times):
                run.phase = Phase.DISCOVER
                yield from navigate(s, self.navigator, Scene.BOUNTY)
                if viewport == 1 and panel_reopened:
                    s.tick.swipe([(980, 280), (260, 280)], duration=900)
                    yield CONTINUE
                panel_reopened = False
                yield from s.sleep(1500)
                if s.tick.match(locator('悬赏封印', '悬赏领取')):
                    yield from press(s, '悬赏封印', '悬赏领取')
                    yield from press(s, '悬赏封印', '获得奖励')
                    continue
                owned = discovery.cards(s.tick)
                card = next((card for card in owned if (viewport, card.identity) not in skipped
                             and attempts.get((viewport, card.identity), 0) < limits.get((viewport, card.identity), 6)), None)
                if card is None:
                    break
                identity = (viewport, card.identity)
                s.tick.click_area(card.area)
                yield CONTINUE
                run.phase = Phase.LOCATION
                yield from s.wait_any(locator('悬赏封印', '发现地点'), locator('悬赏封印', '现世'), locator('悬赏封印', '线索'))
                if s.tick.match(locator('悬赏封印', '现世')) or s.tick.match(locator('悬赏封印', '线索')):
                    # Unsupported panels are not dismissed with a guessed cross.
                    raise RuntimeError('Present-world/locked-clue bounty: no verified exit; stopped')
                selected = discovery.destination(s.tick)
                for _ in range(self.settings.max_scrolls):
                    if selected:
                        break
                    s.tick.swipe([(730, 505), (730, 250)], duration=1200)
                    yield CONTINUE
                    yield from s.sleep(1000)
                    selected = discovery.destination(s.tick)
                if selected is None:
                    skipped.add(identity)
                    yield from navigate(s, self.navigator, Scene.BOUNTY)
                    continue
                kind, box = selected
                limits[identity] = attempt_limit(kind)
                if attempts.get(identity, 0) >= limits[identity]:
                    skipped.add(identity)
                    yield from navigate(s, self.navigator, Scene.BOUNTY)
                    continue
                s.state['bounty_forward'] = box
                target = Scene.BOUNTY_FRAGMENT if kind == 'fragment' else Scene.SECRET
                yield from navigate(s, self.navigator, target)
                run.phase = Phase.BATTLE
                run.attacks += 1
                attempts[identity] = attempts.get(identity, 0) + 1
                outcome = yield from fight(s, kind, self.settings, self.navigator)
                run.phase = Phase.RETURN
                yield from navigate(s, self.navigator, Scene.COURTYARD)
                panel_reopened = True
                if outcome is Outcome.FAILURE:
                    self.finish(Status.FAILED, 'bounty battle lost', attacks=run.attacks, victories=run.completed)
                    return
                run.completed += 1
            if run.attacks >= min(self.settings.max_battles, self.settings.times):
                break
            if viewport == 0:
                yield from navigate(s, self.navigator, Scene.BOUNTY)
                s.tick.swipe([(980, 280), (260, 280)], duration=900)
                yield CONTINUE
                yield from s.sleep(1000)
        yield from navigate(s, self.navigator, Scene.COURTYARD)
        self.finish(reason='owned jade-reward bounties inspected', attacks=run.attacks, victories=run.completed)
