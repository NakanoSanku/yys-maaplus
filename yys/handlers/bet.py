"""Place at most one configured gold stake per verified event round and collect its reward."""
import re
from maaplus import CONTINUE

from ..navigation import Scene
from ..persistence import Journal
from ..steps import ocr_rows, region_box, stable, stable_reading, stable_row, unique_text_row, wait_for
from ..telemetry import game_day
from ..ui import GROUPS, locator
from ..ui.screens.activities.bet_selection import BetDialogUI as UI, BetSelectionUI
from ..ui.screens.activities.bet_success import BetSuccessUI
from .common import Handler, Status, navigate


def normalized(text):
    return ''.join(str(text).split()).replace(',', '').replace('，', '')


def amount(text):
    match = re.fullmatch(r'(?:金币)?([1-9][0-9]*)(万)?(?:金币)?', normalized(text))
    return int(match[1]) * (10_000 if match[2] else 1) if match else None


def button(tick, marker, names):
    rows = [(normalized(label), box) for label, box in ocr_rows(tick.match(marker))]
    hits = [box for label, box in rows if label in names]
    return hits[0] if len(hits) == 1 else None


def stake_action(tick, side, stake):
    """Read the tender, amount and chosen side on the same confirmation panel."""
    rows = [(normalized(text), box) for text, box in ocr_rows(tick.match(UI.确认内容))]
    text = ' '.join(label for label, _ in rows)
    if any(tender in text for tender in ('勾玉', '魂玉', '人民币', '元宝', '代币')):
        return None
    sides = set(re.findall(r'([左右红蓝])方', text))
    expected = {'左', '红'} if side == '左' else {'右', '蓝'}
    if not sides or not sides <= expected:
        return None
    values = re.findall(r'金币[×x:]?([1-9][0-9]*万?)|([1-9][0-9]*万?)金币', text)
    if not values or any(amount(a or b) != stake for a, b in values):
        return None
    final = unique_text_row(rows, '确认押注') or unique_text_row(rows, '确定') or unique_text_row(rows, '确认')
    if final:
        return 'submit', final
    review = unique_text_row(rows, '押注')
    return ('review', review) if review else None


class BetHandler(Handler):
    def start(self, s, run):
        outcome = yield from self.play(s)
        if self.settings.enabled:
            def leave(tick):
                if tick.match(BetSuccessUI.竞猜成功) or tick.match(BetSelectionUI.选边界面):
                    return tick.match(locator('team_selection', '返回')).click() if tick.match(locator('team_selection', '返回')) else False
            yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms, dismiss=leave)
        return outcome

    def play(self, s):
        if not self.settings.enabled:
            return self.finish(Status.SKIPPED, '对弈竞猜未开启')
        timeout = self.settings.wait_timeout_ms
        ledger = Journal('bet')
        prior = ledger.read()
        if prior.get('pending'):
            return self.finish(Status.SKIPPED, '上一笔竞猜尚待核对', manual_input_required=True)
        if not s.tick.match(BetSelectionUI.选边界面) and not s.tick.match(BetSuccessUI.竞猜成功):
            yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
            def entrance(tick):
                return next((tuple(hit.box) for i in range(1, 5)
                             if (hit := tick.match(locator('对弈竞猜', f'对弈竞猜入口_{i}'))) and hit.box), None)
            entry = yield from stable_reading(s, entrance, min(timeout, 3500))
            if not entry:
                return self.finish(Status.SKIPPED, '庭院未出现对弈竞猜入口')
            s.tick.click_area(entry)
            yield CONTINUE
        if prize := (yield from stable(s, UI.领取奖励, min(timeout, 1200))):
            s.tick.click_area(prize)
            yield CONTINUE
            if not (yield from wait_for(s, lambda t: not t.match(UI.领取奖励), timeout)):
                raise TimeoutError('竞猜领奖结果未确认')
        def round_number(tick):
            if tick.match(BetSelectionUI.选边界面):
                text = normalized(tick.match(UI.局号).text or '')
                if match := re.fullmatch(r'第([0-9]{1,6})[局场轮]', text):
                    return match[1]
        round_id = yield from stable_reading(s, round_number, timeout)
        if round_id is None:
            return self.finish(Status.SKIPPED, '未能确认竞猜场次')
        key = f'{game_day()}/{round_id}'
        if prior.get('round') == key or key in prior.get('rounds', {}):
            return self.finish(Status.SKIPPED, '本场竞猜已有记录')
        side = '左' if self.settings.side == 'left' else '右'
        def side_box(tick):
            if round_number(tick) == round_id:
                # The original two banners can be image-only. Their positions belong to this verified screen.
                return (button(tick, UI.选择文字, {f'押{side}', f'应援{side}方'})
                        or region_box(GROUPS['对弈竞猜'].DATA['clicks'][f'押{side}']))
        pick = yield from stable_row(s, side_box, timeout)
        if not pick or not s.tick.click_area(pick):
            raise TimeoutError('未确认配置的竞猜阵营')
        yield CONTINUE
        def denomination(tick):
            rows = [box for text, box in ocr_rows(tick.match(UI.选择文字)) if amount(text) == self.settings.stake]
            return rows[0] if len(rows) == 1 else None
        option = yield from stable_row(s, denomination, timeout)
        if not option or not s.tick.click_area(option):
            raise TimeoutError('未确认配置的竞猜金币档位')
        yield CONTINUE
        def review(tick):
            current = round_number(tick)
            if current is None or current == round_id:
                return stake_action(tick, side, self.settings.stake)
        action = yield from stable_reading(s, review, timeout)
        if not action:
            raise TimeoutError('竞猜确认页的阵营或金币金额不符')
        prior.update(pending=key, stake=self.settings.stake, side=side)
        ledger.write(prior)
        kind, box = action
        if not s.tick.click_area(box):
            raise RuntimeError('竞猜提交结果待核对')
        yield CONTINUE
        if kind == 'review':
            def final_button(tick):
                confirmed = review(tick)
                return confirmed[1] if confirmed and confirmed[0] == 'submit' else None
            final = yield from stable_row(s, final_button, timeout)
            if not final or not s.tick.click_area(final):
                raise RuntimeError('竞猜二次确认未完成，金额和阵营需核对')
            yield CONTINUE
        if not (yield from stable(s, BetSuccessUI.竞猜成功, timeout)):
            raise TimeoutError('竞猜结果待核对')
        prior.pop('pending')
        rounds = prior.setdefault('rounds', {})
        rounds[key] = {'stake': self.settings.stake, 'side': side}
        prior['rounds'] = dict(list(rounds.items())[-200:])
        ledger.write(prior)
        return self.finish(reason='本场竞猜已确认', stake=self.settings.stake, side=side)
