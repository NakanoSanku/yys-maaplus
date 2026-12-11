"""按配置的料理奖励优先级参加寮宴会，逐次核对享用结果。"""
from maaplus import CONTINUE

from ..navigation import Scene
from ..steps import aligned_text_rows, now, ocr_rows, stable_reading, unique_text_row
from ..ui.screens.guild.guild_activities import GuildActivitiesUI as UI
from .common import CountedHandler, Status, navigate


FOODS = {'黑蛋': ('黑蛋', '御行达摩', '御行达摩碎片'), '蓝蛋': ('蓝蛋', '大吉达摩', '大吉达摩碎片'),
         '体力': ('体力',), '经验': ('经验', '式神经验')}


def feast_state(tick, priority):
    if not tick.match(UI.宴会标题):
        return None
    if tick.match(UI.宴会结束):
        return 'ended', '', ()
    rows = ocr_rows(tick.match(UI.清单))
    for kind in priority:
        for text, box in rows:
            if text in FOODS[kind]:
                row = aligned_text_rows(rows, box)
                for action in ('享用', '食用'):
                    button = unique_text_row(row, action)
                    if button and not any(t in ('已享用', '已食用', '已售罄') for t, _ in row):
                        return 'available', text, tuple(button)
    if rows:
        return 'waiting', '', ()


class GuildFeastHandler(CountedHandler):
    def start(self, s, run):
        cfg = self.settings
        if not cfg.priority:
            return self.finish(Status.SKIPPED, '未启用宴会料理')
        yield from navigate(s, self.navigator, Scene.GUILD_FEAST, cfg.wait_timeout_ms)
        started = now(s.tick)
        eaten = []
        ending = '本轮料理已核对'
        while now(s.tick) - started < cfg.max_stay_ms:
            state = yield from stable_reading(s, lambda t: feast_state(t, cfg.priority), cfg.wait_timeout_ms)
            if not state:
                raise TimeoutError('无法核对宴会状态')
            mode, name, box = state
            if mode == 'ended':
                ending = '宴会已结束或尚未开启'
                break
            if mode == 'waiting':
                if not cfg.stay_until_end:
                    break
                yield from s.sleep(min(2500, max(1, cfg.max_stay_ms - (now(s.tick) - started))))
                continue
            s.tick.click_area(box)
            yield CONTINUE
            def receipt(tick):
                if tick.match(UI.享用回执):
                    return True
                row = ocr_rows(tick.match(UI.清单))
                dish = unique_text_row(row, name)
                if tick.match(UI.宴会标题) and dish and any(t in ('已享用', '已食用') for t, _ in aligned_text_rows(row, dish)):
                    return True
            if not (yield from stable_reading(s, receipt, cfg.wait_timeout_ms)):
                raise TimeoutError(f'已提交「{name}」，未能确认享用回执')
            eaten.append(name)
            # A toast may overlay an unchanged offer. Wait for the old control to disappear.
            if not (yield from stable_reading(s, lambda t: True if feast_state(t, cfg.priority) not in (None, state) else None,
                                                  cfg.wait_timeout_ms)):
                raise TimeoutError('已享用料理，宴会列表未更新')
        else:
            ending = '到达配置的宴会停留时限'
        yield from navigate(s, self.navigator, Scene.COURTYARD, cfg.wait_timeout_ms)
        return self.finish(reason=ending, foods=eaten, completed=len(eaten))
