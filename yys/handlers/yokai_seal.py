"""Target-confirmed matching and list joining for shards, EXP, gold, Nian and Kraken."""
from dataclasses import dataclass

from ..navigation import Scene
from ..steps import Outcome, now, settlement
from ..ui import locator
from ..ui.screens.team.yokai_seal import (
    CARD_ALIASES,
    CARD_STATUS_FIELDS,
    lobby_open,
    read_card,
)
from .advanced_battle import AdvancedHandler, AdvancedRun
from .common import Status


@dataclass
class YokaiRun(AdvancedRun):
    selected: bool = False
    submitted: bool = False
    settled: bool = False
    next_lookup: float = 0
    category_swipes: int = 0


class YokaiSealHandler(AdvancedHandler):
    exit_titles = ('组队','组队大厅','妖气封印','经验妖怪','金币妖怪','年兽','石距','战斗失败')
    screen = 'yokai_seal'
    run_type = YokaiRun

    def returned(self, tick, run):
        run.completed += 1
        if run.completed >= self.settings.times:
            return run.finish('已确认目标副本结算')
        run.selected = run.submitted = run.settled = False
        run.change('SELECT', tick)

    def advance_lobby(self, tick, run, target):
        if run.settled:
            return self.returned(tick, run)
        if run.selected or run.submitted:
            return
        if target not in CARD_STATUS_FIELDS:
            return run.finish('妖气探索大厅未提供该副本', Status.SKIPPED)
        card = read_card(tick, target)
        if card is None:
            return
        if card.unavailable or card.remaining == 0:
            return run.finish(f'「{target}」当前无法挑战或剩余次数为 0',
                              Status.COMPLETED if run.completed else Status.SKIPPED)
        if card.remaining is None:
            return
        if run.gate.target(tick, ('妖气探索', target, card.remaining), card.box, limit=1):
            run.selected = True
            run.change('CARD_SELECTED', tick)

    def advance(self, board, run):
        tick, target = board.tick, self.settings.target
        card_target = CARD_ALIASES.get(target, target)
        if lobby_open(tick):
            return self.advance_lobby(tick, run, card_target)
        wanted = self.settings.shikigami or target
        wanted_labels = (wanted,) if self.settings.shikigami or wanted == card_target else (wanted, card_target)
        at_list = bool(board.find('标题', '组队', '组队大厅', '妖气封印', target, card_target)
                       or tick.match(locator('team_selection', '组队选择界面')))
        team_scene = self.navigator.detect(tick) if self.navigator and run.submitted and run.settled else None
        header = bool(board.find('标题', *wanted_labels)
                      or board.find('房间目标', *wanted_labels, *('目标' + name for name in wanted_labels)))
        if (at_list or header or run.submitted) and (board.find('操作', '冷却中', '次数已用完')
                or board.find('标题', '次数已用完')):
            return run.finish('目标副本冷却或次数用完', Status.SKIPPED)
        if run.submitted and board.find('标题', '战斗失败'):
            return run.finish('妖气挑战失败', Status.FAILED)
        if run.submitted and board.find('标题', '战斗胜利', '获得奖励'):
            if board.press(run, '操作', '领取', '继续'):
                run.settled = True
                run.change('RETURN', tick)
            return
        if run.submitted and run.settled and (at_list or team_scene in (Scene.TEAM_ROOM, Scene.TEAM_EXIT)):
            return self.returned(tick, run)
        if run.submitted:
            outcome = settlement(tick, run.gate, success=('组队专用结算', '通用达摩奖励'))
            if outcome is Outcome.FAILURE:
                return run.finish('妖气挑战失败', Status.FAILED)
            if outcome is Outcome.SUCCESS:
                run.settled = True
                run.change('RETURN', tick)
                return
            if outcome is not Outcome.NONE or self.preparing(tick, run):
                return
            if tick.match(locator('battle', '准备_检测在战斗场景')):
                run.change('BATTLE', tick)
                return
            if header:
                board.press(run, '操作', '准备', '接受匹配')
                return
            if board.find('标题', '队伍已满', '队伍不存在') and board.press(run, '操作', '返回列表'):
                run.submitted = False
                run.change('SELECT', tick)
            return
        if not at_list and not header:
            if not run.selected:
                self.route(tick, Scene.TEAM_SELECT if target == '年兽' else Scene.YOKAI_SEAL)
            return
        if not header and not run.selected:
            if board.press(run, '类别', target, card_target):
                run.selected = True
                run.change('SELECT', tick)
            elif not board.find('类别', target, card_target) and now(tick) >= run.next_lookup and run.category_swipes < 10:
                direction = [(240, 530), (240, 210)]
                tick.swipe(direction if run.category_swipes < 5 else direction[::-1], duration=450)
                run.category_swipes += 1
                run.next_lookup = now(tick) + 1500
            return
        rows = board.rows('队伍列表')
        targets = [box for text, box in rows if text in wanted_labels]
        if self.settings.match_mode == 'join':
            # Anchor each join to the same visible target row, including its actual vertical bounds.
            pairs = [(target_box, button) for target_box in targets for text, button in rows if text == '加入'
                     and button[0] > target_box[0] and abs((button[1]+button[3]/2)-(target_box[1]+target_box[3]/2)) <= 18]
            if pairs:
                target_box, button = min(pairs, key=lambda pair: pair[0][1])
                if run.gate.target(tick, (wanted, target_box), button):
                    run.submitted = True
                    run.change('MATCHING', tick)
            elif board.find('操作', '刷新', '刷新列表'):
                board.press(run, '操作', '刷新', '刷新列表')
            elif rows and now(tick) >= run.next_lookup:
                tick.swipe([(775, 485), (775, 212)], duration=450)
                run.next_lookup = now(tick) + 2400
            return
        if not header:
            if len(targets) == 1:
                run.gate.target(tick, ('target', wanted), targets[0])
            return
        if board.press(run, '操作', '自动匹配', '开始匹配', '匹配'):
            run.submitted = True
            run.change('MATCHING', tick)
