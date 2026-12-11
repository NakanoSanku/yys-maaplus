"""现世逢魔、密信、探索达摩和首领集结。"""
from dataclasses import replace
from pathlib import Path
import re

from maaplus import CONTINUE

from ..navigation import Scene
from ..demon_quiz import answers_for, load_bank, normalize
from ..steps import InputGate, Outcome, ocr_rows, stable_reading, wait_for
from ..ui import click, locator
from ..ui.screens.demon_encounter.demon_encounter import (EncounterUI as UI, boss_room_visible, demon_map_visible,
                                                         gathering_list_visible, paid_chest_visible)
from .common import Handler, Status, center, navigate
from .weekly_boss import challenge_boss, game_time


BOSSES = ('土蜘蛛', '胧车', '荒骷髅', '地震鲶', '蜃气楼', '鬼灵歌伎')
NORMAL_BOSS_BY_WEEKDAY = ('鬼灵歌伎', '蜃气楼', '土蜘蛛', '荒骷髅', '地震鲶', '胧车', '胧车')
RECEIPT = locator('reward_dialog', '一键每日_获得奖励')


def quiz_answer(tick, bank):
    if not tick.match(UI.密信):
        return None
    question = ''.join(text for text, _ in ocr_rows(tick.match(UI.题干)))
    found = answers_for(question, bank)
    options = ocr_rows(tick.match(UI.答案))
    if found and len(options) == 3:
        valid = [box for text, box in options if normalize(text) in found]
        if len(valid) == 1:
            return tuple(valid[0])


def explored(tick):
    text = (tick.match(UI.现世进度).text or '').replace(' ', '')
    match = re.fullmatch(r'(现世逢魔|逢魔探索|探索次数|剩余次数)[:：]?([0-4])[/／]4', text)
    if match:
        return 4 - int(match[2]) if match[1] == '剩余次数' else int(match[2])


def challenge_chances(tick):
    text = (tick.match(UI.挑战次数).text or '').replace(' ', '')
    match = re.fullmatch(r'今日挑战次数[:：]?([0-2])[/／]2', text)
    return int(match[1]) if match else None


def join_window(moment, settings):
    return 17 <= moment.hour < 23 and moment.strftime('%H:%M') < settings.boss_join_until


def confirmed_boss(tick):
    if not boss_room_visible(tick):
        return None
    title = (tick.match(UI.首领).text or '').lstrip('极·・')
    return title if title in BOSSES else None


def gathering(tick, minimum, expected_boss=None, excluded=()):
    if not tick.match(UI.模式标题):
        return None
    rows = ocr_rows(tick.match(UI.集结列表))
    for text, box in rows:
        count = re.fullmatch(r'(?:集结人数[:：]?)?\s*(\d{1,3})\s*[/／]\s*(\d{1,3})', text)
        if not count or not minimum <= int(count[1]) < int(count[2]):
            continue
        near = [(name, area) for name, area in rows if abs(center(area)[1] - center(box)[1]) <= 21]
        bosses = {name.lstrip('极·・') for name, _ in near if name.lstrip('极·・') in BOSSES}
        buttons = [area for name, area in near if name in ('加入', '集结') and center(area)[0] > center(box)[0]
                   and tuple(area) not in excluded]
        if len(bosses) == len(buttons) == 1:
            boss = bosses.pop()
            if expected_boss is None or boss == expected_boss:
                return boss, tuple(buttons[0])


class DemonEncounterHandler(Handler):
    workspace = None

    def start(self, s, run):
        moment = game_time()
        if not 17 <= moment.hour < 23:
            return self.finish(Status.SKIPPED, '现世逢魔每日 17:00–23:00 开放')
        cfg = self.settings
        timeout = cfg.wait_timeout_ms
        yield from self.present_map(s)
        count = yield from stable_reading(s, explored, timeout)
        if count is None:
            raise RuntimeError('未确认当前现世逢魔次数')
        while count < 4:
            yield from s.wait(UI.探索, timeout=timeout)
            s.tick.match(UI.探索).click()
            yield CONTINUE
            hold = yield from self.resolve_event(s, count)
            if hold:
                return hold
            count = yield from stable_reading(s, explored, timeout)
            if count is None:
                raise RuntimeError('未确认现世逢魔后的次数')
        if not s.tick.match(UI.已领取):
            yield from s.wait(UI.达摩奖励, timeout=timeout)
            s.tick.match(UI.达摩奖励).click()
            yield CONTINUE
            if not (yield from wait_for(s, lambda tick: tick.match(RECEIPT) or tick.match(UI.已领取), timeout)):
                raise RuntimeError('逢魔达摩奖励未见回执')
            if s.tick.match(RECEIPT):
                s.tick.match(RECEIPT).click()
                yield CONTINUE
        if not cfg.join_boss or not join_window(game_time(), cfg):
            yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
            return self.finish(reason='已完成四次现世逢魔并核对达摩奖励', explorations=count)
        yield from self.present_map(s)
        chances = yield from stable_reading(s, challenge_chances, min(4500, timeout))
        if not chances:
            yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
            return self.finish(reason='现世逢魔已完成，未确认有剩余首领挑战次数', explorations=count, joined=False)
        modes = ('extreme', 'normal') if cfg.mode == 'both' else (cfg.mode,)
        battles = []
        for index, mode in enumerate(modes):
            if index:
                yield from self.present_map(s)
                remaining = yield from stable_reading(s, challenge_chances, min(4500, timeout))
                expected = chances - len(battles)
                if not remaining or remaining != expected:
                    break
            if not join_window(game_time(), cfg):
                break
            car = yield from self.join_assembly(s, mode, moment.weekday())
            if car is None:
                continue
            boss, automatic = car
            by_weekday = (cfg.extreme_weekday_presets if mode == 'extreme' else cfg.normal_weekday_presets) or cfg.weekday_presets
            preset = cfg.preset if cfg.preset_enabled else by_weekday[moment.weekday()]
            try:
                outcome = yield from challenge_boss(s, cfg, 'demon_encounter', '挑战',
                    lambda tick: confirmed_boss(tick) == boss,
                    lambda tick: demon_map_visible(tick) or gathering_list_visible(tick) or confirmed_boss(tick) == boss,
                    boss, preset, automatic=automatic)
            except TimeoutError:
                outcome = Outcome.FAILURE
            won = outcome is Outcome.SUCCESS
            battles.append({'boss': boss, 'mode': mode, 'preset': preset, 'won': won})
            if not won:
                break
        yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
        if not battles:
            return self.finish(reason='已完成现世逢魔，没有达到人数下限的集结队伍', explorations=count, joined=False)
        latest = battles[-1]
        details = {'battles': battles} if len(modes) > 1 else {}
        return self.finish(Status.COMPLETED if latest['won'] else Status.FAILED, '逢魔首领挑战已结束',
                           explorations=count, boss=latest['boss'], joined=True,
                           completed=sum(battle['won'] for battle in battles), preset=latest['preset'], **details)

    def present_map(self, s):
        timeout = self.settings.wait_timeout_ms
        gate = InputGate()

        def left_list(tick):
            if not tick.match(UI.模式标题):
                return True
            gate.click(tick, 'demon_encounter', '返回')
            return False

        yield from navigate(s, self.navigator, Scene.DEMON_ENCOUNTER, timeout)
        if not demon_map_visible(s.tick) and s.tick.match(UI.模式标题):
            if not (yield from wait_for(s, left_list, timeout)):
                raise TimeoutError('未能离开逢魔集结列表')
            yield from navigate(s, self.navigator, Scene.DEMON_ENCOUNTER, timeout)
        if not (yield from wait_for(s, demon_map_visible, timeout)):
            raise TimeoutError('未能确认返回现世逢魔地图')

    def join_assembly(self, s, mode, weekday):
        cfg = self.settings
        timeout = cfg.wait_timeout_ms
        if s.tick.match(UI.集结):
            if not click(s.tick, 'demon_encounter', '集结'):
                raise RuntimeError('未能打开逢魔首领集结')
            yield CONTINUE
        want_extreme = mode == 'extreme'

        def correct_mode(tick):
            text = tick.match(UI.模式标题).text or ''
            return text.startswith('极') if want_extreme else text == '普通逢魔'
        if not correct_mode(s.tick):
            key = '极' if want_extreme else '普通'
            yield from s.wait(getattr(UI, key), timeout=timeout)
            if not click(s.tick, 'demon_encounter', key):
                raise RuntimeError('未能切换逢魔模式')
            yield CONTINUE
            if not (yield from wait_for(s, correct_mode, timeout)):
                raise RuntimeError('未确认所选逢魔模式')
        excluded = set()

        def car_for_today(tick):
            if not tick.match(UI.集结已满) and correct_mode(tick):
                expected = None if want_extreme else NORMAL_BOSS_BY_WEEKDAY[weekday]
                return gathering(tick, cfg.min_participants, expected, excluded)

        for _ in range(4):
            car = yield from stable_reading(s, car_for_today, timeout)
            if car is None or not join_window(game_time(), cfg):
                return None
            boss, button = car
            if not s.tick.click_area(button):
                raise RuntimeError('未确认逢魔集结加入操作')
            yield CONTINUE

            def room_mode(tick):
                if confirmed_boss(tick) == boss:
                    if tick.match(UI.集结读秒):
                        return 'automatic'
                    if tick.match(UI.挑战):
                        return 'manual'

            previous = None
            joined = None

            def respond(tick):
                nonlocal previous, joined
                if tick.match(UI.集结已满):
                    joined = 'full'
                    return True
                current = room_mode(tick)
                if current is not None and current == previous:
                    joined = current
                    return True
                previous = current
                return False

            yield from wait_for(s, respond, timeout)
            if joined == 'full':
                excluded.add(button)
                continue
            if joined is None:
                raise TimeoutError('集结后未确认所选逢魔首领与出战方式')
            return boss, joined == 'automatic'
        return None

    def resolve_event(self, s, previous):
        timeout = self.settings.wait_timeout_ms
        def event(tick):
            if paid_chest_visible(tick):
                return 'paid'
            for key, marker in (('quiz', UI.密信), ('chest', UI.免费宝箱),
                                ('boss', UI.发现鬼王), ('mob', UI.遇怪), ('reward', RECEIPT)):
                if tick.match(marker):
                    return key
            return 'finished' if explored(tick) == previous + 1 else None
        seen = set()
        while True:
            current = yield from stable_reading(s, event, timeout)
            if current == 'finished':
                return
            if current is None or current in seen:
                raise RuntimeError('现世逢魔事件未结束或次数未更新')
            seen.add(current)
            if current == 'quiz':
                bank = load_bank(self.workspace or Path.cwd())
                answer = yield from stable_reading(s, lambda tick: quiz_answer(tick, bank), min(timeout, 4500))
                if answer:
                    s.tick.click_area(answer)
                elif self.settings.on_unknown_quiz == 'manual_hold':
                    return self.finish(Status.SKIPPED, '密信未找到唯一答案，请手动答题', manual_input_required=True)
                else:
                    skip = yield from stable_reading(s, lambda t: t.match(UI.取消事件).box if t.match(UI.密信) else None, timeout)
                    if not skip:
                        return self.finish(Status.SKIPPED, '未知密信未见安全退出键，请手动处理', manual_input_required=True)
                    s.tick.click_area(skip)
            elif current == 'mob' or current == 'boss' and self.settings.challenge_discovered:
                marker = UI.遇怪 if current == 'mob' else UI.发现鬼王
                boss = confirmed_boss(s.tick) or ('妖怪' if current == 'mob' else '发现鬼王')
                result = yield from challenge_boss(s, replace(self.settings, buffs=()), 'demon_encounter', '挑战',
                    lambda tick: tick.match(marker) and tick.match(UI.挑战), lambda tick: explored(tick) is not None, boss)
                if result is not Outcome.SUCCESS:
                    raise RuntimeError('发现鬼王挑战失败')
                continue
            else:
                if current == 'chest':
                    if not (yield from wait_for(s, lambda tick: paid_chest_visible(tick)
                                                or tick.match(UI.免费宝箱), timeout)):
                        raise RuntimeError('未确认宝箱当前可免费开启')
                    if paid_chest_visible(s.tick):
                        current = 'paid'
                if current == 'reward':
                    yield from s.wait(RECEIPT, timeout=timeout)
                    if not s.tick.match(RECEIPT).click():
                        raise RuntimeError('未能关闭逢魔奖励回执')
                else:
                    action = {'chest': '免费宝箱', 'boss': '忽略', 'paid': '取消事件'}[current]
                    if current != 'chest':
                        yield from s.wait(getattr(UI, action), timeout=timeout)
                    if event(s.tick) != current or not click(s.tick, 'demon_encounter', action):
                        raise RuntimeError('未能确认逢魔事件的操作')
            yield CONTINUE
            if not (yield from wait_for(s, lambda tick: event(tick) != current, timeout)):
                raise RuntimeError('现世逢魔事件提交后未确认返回')
