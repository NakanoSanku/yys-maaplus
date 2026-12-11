"""周六神社首领退治，按首领身份和结算回执推进。"""
from maaplus import CONTINUE

from ..navigation import Scene
from ..steps import Outcome, aligned_text_rows, ocr_rows, stable_reading, unique_text_row
from ..ui import locator
from ..ui.screens.guild.guild_activities import GuildActivitiesUI as UI
from .common import CountedHandler, Status, navigate
from .weekly_boss import challenge_boss, game_time


def boss_row(tick, name):
    if not tick.match(UI.首领标题):
        return None
    rows = ocr_rows(tick.match(UI.清单))
    box = unique_text_row(rows, name)
    if box:
        texts = {text for text, _ in aligned_text_rows(rows, box)}
        if texts & {'已击败', '已退治', '已挑战'}:
            return 'done', tuple(box)
        if texts & {'未开放', '已锁定'}:
            return 'locked', tuple(box)
        return 'available', tuple(box)


class GuildBossHandler(CountedHandler):
    def start(self, s, run):
        moment = game_time()
        if moment.weekday() != 5 or not 10 <= moment.hour < 23:
            return self.finish(Status.SKIPPED, '首领退治在周六 10:00–23:00 开放')
        cfg = self.settings
        if not cfg.targets and not cfg.claim_rewards:
            return self.finish(Status.SKIPPED, '未选择退治首领或奖励')
        yield from navigate(s, self.navigator, Scene.GUILD_BOSS, cfg.wait_timeout_ms)
        results = {}
        for boss in cfg.targets:
            row = yield from stable_reading(s, lambda tick: boss_row(tick, boss), cfg.wait_timeout_ms)
            if row is None:
                raise TimeoutError(f'未找到退治首领「{boss}」')
            status, box = row
            results[boss] = status
            if status != 'available':
                continue
            s.tick.click_area(box)
            yield CONTINUE
            def ready(tick):
                return tick.match(UI.首领名称).text == boss and bool(tick.match(UI.挑战))
            if not (yield from stable_reading(s, lambda t: True if ready(t) else None, cfg.wait_timeout_ms)):
                raise RuntimeError(f'未确认「{boss}」挑战页')
            outcome = yield from challenge_boss(s, cfg, 'guild_activities', '挑战', ready,
                                                lambda tick: bool(boss_row(tick, boss)), boss,
                                                cfg.preset if cfg.preset_enabled else '')
            results[boss] = 'won' if outcome is Outcome.SUCCESS else 'lost'
            if outcome is not Outcome.SUCCESS:
                yield from navigate(s, self.navigator, Scene.COURTYARD, cfg.wait_timeout_ms)
                wins = sum(status == 'won' for status in results.values())
                return self.finish(Status.FAILED, f'{boss}退治失败', bosses=results, wins=wins, losses=1, completed=wins)
        reward = 'disabled'
        if cfg.claim_rewards:
            def claim_state(tick):
                if tick.match(UI.首领标题):
                    if tick.match(UI.退治已领):
                        return 'claimed', ()
                    hit = tick.match(UI.退治奖励)
                    if hit and hit.box:
                        return 'available', tuple(hit.box)
                    labels = {text for text, _ in ocr_rows(tick.match(UI.清单))}
                    if labels & {'暂无奖励', '奖励未解锁'}:
                        return 'unavailable', ()
            offer = yield from stable_reading(s, claim_state, cfg.wait_timeout_ms)
            if not offer:
                raise TimeoutError('未能核对首领退治奖励状态')
            reward, box = offer
            if reward == 'available':
                s.tick.click_area(box)
                yield CONTINUE
                popup = locator('reward_dialog', '商店购买_获得奖励')
                def receipt(tick):
                    if tick.match(popup):
                        return 'reward'
                    if tick.match(UI.首领标题) and tick.match(UI.退治已领):
                        return 'stamp'
                receipt = yield from stable_reading(s, receipt, cfg.wait_timeout_ms)
                if not receipt:
                    raise TimeoutError('已提交退治奖励领取，未见领取回执')
                if receipt == 'reward':
                    s.tick.click_area(s.tick.match(popup).box)
                    yield CONTINUE
                reward = 'claimed'
        yield from navigate(s, self.navigator, Scene.COURTYARD, cfg.wait_timeout_ms)
        wins = sum(status == 'won' for status in results.values())
        return self.finish(reason='首领退治已核对', bosses=results, reward=reward, wins=wins, losses=0, completed=wins)
