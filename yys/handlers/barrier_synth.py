"""Combine three verified barrier cards and retain uncertain submissions across restarts."""
import re
from maaplus import CONTINUE
from ..navigation import Scene
from ..persistence import Journal
from ..steps import ocr_rows, stable, stable_reading, wait_for
from ..telemetry import game_day
from ..ui.screens.guild.barrier_cards import BarrierSynthesisUI as UI
from ..ui import locator
from .common import Handler, Status, navigate


NAMES = r'太阴(?:符咒)?|太鼓|斗鱼|伞室内'
RANK = r'[1-6一二三四五六]星|[★]{1,6}'


def parse_card(label):
    text = ''.join(label.split())
    match = re.fullmatch(rf'({NAMES})[·・-]?({RANK})', text)
    if match:
        name, stars = match.groups()
    elif match := re.fullmatch(rf'({RANK})[·・-]?({NAMES})', text):
        stars, name = match.groups()
    else:
        return None
    if stars.endswith('星'):
        value = stars[0]
        rank = int(value) if value.isdigit() else '一二三四五六'.index(value) + 1
    else:
        rank = len(stars)
    return ('太阴' if name.startswith('太阴') else name, rank)


def material_rows(tick, marker):
    rows = ocr_rows(tick.match(marker))
    selected = []
    for label, box in rows:
        identity = parse_card(label)
        if not identity and re.fullmatch(NAMES, label.strip()):
            x, y, w, h = box
            nearby = [stars for stars, (sx, sy, sw, sh) in rows
                      if re.fullmatch(RANK, stars.strip()) and abs((sy + sh/2) - (y + h/2)) <= max(8, h/2)
                      and -110 <= sx-x-w <= 110]
            if len(nearby) == 1:
                identity = parse_card(label + nearby[0])
        if identity:
            selected.append((identity, tuple(box)))
    return selected


def fits(strategy, index, card):
    name, rank = card
    if strategy == 'three_low_mutants':
        return name in ('太鼓', '斗鱼', '伞室内') and 1 <= rank <= 3
    return name == '太阴' and (rank >= 4 if index == 0 else rank <= 3)


class BarrierSynthHandler(Handler):
    def start(self, s, run):
        result = yield from self.combine(s)
        if self.settings.enabled:
            def close_panel(tick):
                marker = tick.match(locator('barrier_cards', '关闭'))
                return bool(tick.match(UI.合成标题) and marker and marker.click())
            yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms, dismiss=close_panel)
        return result

    def combine(self, s):
        if not self.settings.enabled:
            return self.finish(Status.SKIPPED, '结界卡合成未开启')
        ledger = Journal('barrier_synth')
        data = ledger.read()
        if data.get('pending'):
            return self.finish(Status.SKIPPED, '上次合成结果待核对', manual_input_required=True)
        day = game_day().isoformat()
        done = data.get('count', 0) if data.get('day') == day else 0
        if type(done) is not int or done < 0:
            raise ValueError('合成账本无效')
        timeout = self.settings.wait_timeout_ms
        if done >= self.settings.max_batches:
            return self.finish(Status.SKIPPED, '已达每日合成上限')
        if not s.tick.match(UI.合成标题):
            yield from navigate(s, self.navigator, Scene.BARRIER_CARDS, timeout)
            tab = yield from stable(s, UI.合成页签, timeout)
            if not tab or not s.tick.click_area(tab):
                raise TimeoutError('未找到结界卡合成页签')
            yield CONTINUE
        batches = 0
        while done < self.settings.max_batches:
            chosen = []
            selected_slots = set()
            for index in range(4):
                def snapshot(tick):
                    if not tick.match(UI.合成标题):
                        return None
                    counter = re.fullmatch(r'已选(?:材料)?[:：]?\s*([0-3])\s*/\s*3',
                                           (tick.match(UI.合成数量).text or '').strip())
                    if not counter or int(counter[1]) != index:
                        return None
                    selected = sorted(card for card, _ in material_rows(tick, UI.已选材料))
                    if selected != sorted(chosen):
                        return None
                    if index == 3:
                        button = tick.match(UI.提交合成)
                        return ('submit', tuple(button.box)) if button and button.box else None
                    inventory = material_rows(tick, UI.材料列表)
                    if not inventory:
                        return None
                    return next(((card, box) for card, box in inventory if fits(self.settings.strategy, index, card)
                                 and (card, box) not in selected_slots),
                                ('unavailable', ()))
                seen = yield from stable_reading(s, snapshot, timeout)
                if seen is None:
                    return self.finish(Status.SKIPPED, '未核实三个材料位或库存星级',
                                       batches=batches, reset_selection=bool(chosen))
                card, box = seen
                if card == 'unavailable':
                    return self.finish(Status.COMPLETED if batches else Status.SKIPPED, '没有符合策略的材料',
                                       batches=batches, reset_selection=bool(chosen))
                if card == 'submit':
                    ledger.write({'day': day, 'count': done, 'pending': chosen})
                if not s.tick.click_area(box):
                    raise RuntimeError('结界卡合成操作结果待核对')
                if card != 'submit':
                    chosen.append(card)
                    selected_slots.add((card, box))
                yield CONTINUE
            if not (yield from stable(s, UI.合成成功, timeout)):
                raise TimeoutError('已提交合成，结果未确认')
            done += 1
            batches += 1
            ledger.write({'day': day, 'count': done})
            collect = s.tick.match(UI.领取合成结果)
            if not collect or not collect.click():
                raise RuntimeError('合成已成功，未确认可领取结果')
            yield CONTINUE
            if not (yield from wait_for(s, lambda t: not t.match(UI.合成成功), timeout)):
                raise TimeoutError('合成回执未关闭')
        return self.finish(reason='已按已核实的材料完成合成', batches=batches)
