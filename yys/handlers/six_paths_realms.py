"""Three additional Six Paths realms, with realm-specific island, skill and boss recognition."""
from dataclasses import dataclass, field

from ..navigation import Scene, six_paths_hub
from ..settings import REALM_TRIAL_SHIKIGAMI
from ..steps import Outcome, Withdrawal, now, settlement, withdraw_stable
from ..ui import locator
from .advanced_battle import AdvancedHandler, AdvancedRun
from .common import Status
from . import liudao
from .liudao import island_hit, island_selection
from .six_paths_souls import equip_six_paths_souls


REALMS = {
    '香行域': ('持国天', '香之屿', ('香引魂归', '寻香之行', '寻香而行')),
    '净佛刹': ('魔罗王', '淬炼之屿', ('伏魔剑', '淬炼', '强化')),
    '错季森': ('野椎神', '四季之屿', ('夏之眷顾', '秋之眷顾', '冬灭')),
}


@dataclass
class RealmRun(AdvancedRun):
    boss: bool = False
    settled: bool = False
    trial_selected: bool = False
    souls_ready: bool = False
    soul_script: object = None
    round: liudao.Round = field(default_factory=liudao.Round)
    low_rating_limit: int = 1
    low_streak: int = 0
    give_ups: int = 0
    stop_pending: bool = False
    abandoning: bool = False


class SixRealmHandler(AdvancedHandler):
    exit_titles = (*REALMS,'六道之门','更替副本','试炼失败','试炼结算')
    screen = 'six_paths_realm'
    run_type = RealmRun

    def after_reconnect(self, run, tick):
        restarted = super().after_reconnect(run, tick)
        restarted.low_streak = run.low_streak
        restarted.give_ups = run.give_ups
        if run.stop_pending:
            restarted.finish('连续未达「极」评分，已停止试炼', Status.SKIPPED)
        return restarted

    def advance(self, board, run):
        tick, realm = board.tick, self.settings.realm
        boss, island, rewards = REALMS[realm]
        lobby = bool(board.find('标题', realm))
        hub = bool(board.find('标题', '六道之门', '更替副本') or six_paths_hub(tick))
        run.low_rating_limit = self.settings.low_rating_limit
        pending_shop = run.round.shop_purchase in (liudao.ShopPurchase.WAIT_DIALOG, liudao.ShopPurchase.WAIT_RESULT)
        if liudao.hit(tick, '购买万相赐福') or (not pending_shop and liudao.hit(tick, '是否购买')):
            run.gate.click(tick, '六道椒图', '取消')
            return
        if equip_six_paths_souls(tick, run, self.settings, self.navigator, '六道椒图'):
            return
        if self.settings.preset_enabled and not run.souls_ready:
            self.route(tick, Scene.COURTYARD)
            return
        if run.settled and (lobby or hub):
            rating = liudao.settle(run.round.rating_ji and not run.round.abandoned, run.low_streak,
                                   already_low=run.round.low_recorded, limit=run.low_rating_limit)
            run.completed += int(rating.counted)
            run.low_streak = rating.low_streak
            if rating.stop:
                return run.finish(f'连续 {run.low_streak} 局未达「极」评分', Status.SKIPPED)
            if run.completed >= self.settings.times:
                return run.finish(realm + '试炼已结算')
            run.active = run.boss = run.settled = run.trial_selected = False
            run.abandoning = False
            run.round = liudao.Round()
            run.change('ENTRY', tick)
            return
        if not run.active:
            if lobby:
                for key in ('继续试炼', '继续', '开启挑战', '开启'):
                    if board.find('操作', key):
                        if board.press(run, '操作', key):
                            run.active = True
                            run.change('TRIAL', tick)
                        return
            if hub:
                if board.find('副本', realm):
                    board.press(run, '副本', realm)
                elif not board.press(run, '操作', '更替', '更替副本'):
                    if tick.match(locator('six_paths_selection', '更替副本')):
                        run.gate.click(tick, 'six_paths_selection', '更替副本')
                return
            self.route(tick, Scene.SIX_PATHS)
            return
        if board.find('标题', '试炼失败'):
            return run.finish(realm + '试炼失败', Status.FAILED)
        if liudao.chest(tick, run, self.settings, liudao.hit, liudao.press):
            return
        if liudao.rest_island(tick, run) or liudao.mystic_island(tick, run):
            return
        run.round.rating_ji |= bool(tick.match(locator('六道椒图', '六道评分极')) or board.find('标题', '极', '评分极', '通关评分极'))
        if run.round.boss_started is not None and now(tick) - run.round.boss_started >= self.settings.boss_timeout_ms:
            run.abandoning = True
        if run.abandoning and not run.settled:
            if liudao.abandon_trial(tick, run) or liudao.abandon_battle(tick, run):
                if run.round.abandoned:
                    run.settled = True
                return
            if tick.match(locator('battle', '准备_检测在战斗场景')) or tick.match(locator('battle_exit_dialog', '退出确认')):
                run.round.withdrawal = withdraw_stable(tick, run.round.withdrawal, run.gate)
                return
        if board.find('标题', '通关评分', '通关评分极', '试炼结算', '通关奖励'):
            if board.press(run, '操作', '领取奖励', '领取', '返回'):
                run.settled = True
                run.change('RETURN', tick)
            return
        if tick.match(locator('六道椒图', '六道评分极')) or run.boss:
            result = settlement(tick, run.gate, success=('六道通关结算',), intermediate=('胜利结算', '通用达摩奖励'))
            if result is Outcome.FAILURE:
                return run.finish(realm + '试炼失败', Status.FAILED)
            if result is Outcome.SUCCESS:
                run.settled = True
                run.change('RETURN', tick)
                return
            if result is not Outcome.NONE:
                return
        if self.preparing(tick, run) or tick.match(locator('battle', '准备_检测在战斗场景')):
            run.change('BATTLE', tick)
            return
        if board.find('标题', '技能选择', '获得战利品', '选择秘宝', '法器秘宝', '战利品'):
            for choice in (*self.settings.skills, *rewards):
                if board.find('操作', choice):
                    board.press(run, '操作', choice)
                    return
            if board.find('操作', '确定', '确认选择'):
                board.press(run, '操作', '确定', '确认选择')
                return
            board.press(run, '操作', '继续前行', '离开')
            return
        if board.find('标题', '战斗胜利', '获得奖励') and board.find('操作', '继续前行', '领取'):
            if board.press(run, '操作', '继续前行', '领取'):
                run.change('MAP', tick)
            return
        if board.find('标题', '试炼式神', '选择试炼式神') and not run.trial_selected:
            trial = self.settings.trial_shikigami or REALM_TRIAL_SHIKIGAMI[realm][0]
            if board.press(run, '岛屿', trial):
                run.trial_selected = True
            return
        if board.find('标题', '试炼准备', '编队', '试炼式神', '开启试炼') and board.find('操作', '出战', '开始试炼'):
            if board.press(run, '操作', '出战', '开始试炼'):
                run.change('MAP', tick)
            return
        if board.find('标题', boss, '鏖战之屿', '混沌之屿', island):
            boss_page = bool(board.find('标题', boss))
            if board.press(run, '操作', '挑战', '开始战斗'):
                run.boss |= boss_page
                if run.boss:
                    run.round.boss_started = now(tick)
                run.change('BATTLE', tick)
            return
        if lobby or board.find('标题', '试炼地图', '探索路线') or island_selection(tick):
            for choice in (boss, island, '鏖战之屿', '混沌之屿', '神秘之屿', '宁息之屿'):
                if board.find('岛屿', choice):
                    if board.press(run, '岛屿', choice):
                        run.boss |= choice == boss
                        run.change('BOSS' if run.boss else 'ISLAND', tick)
                    return
            if island_selection(tick):
                for name in ('鏖战', '混沌', '神秘', '宁息'):
                    match = island_hit(tick, name)
                    if match and match.box:
                        if run.gate.target(tick, ('六道岛屿', name), match.box):
                            run.change('ISLAND', tick)
                        return
