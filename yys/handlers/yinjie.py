"""Run one Yin Realm challenge and release the screen after settlement."""
from maaplus import CONTINUE

from ..navigation import Scene, navigation_overlay_suffix
from ..steps import InputGate, Outcome, StableButton, auto_battle_step, now, prepare_step, settlement, settlement_blocked, wait_for
from ..presets import YINJIE_PRESET_ENTRY, YINJIE_PRESET_PANEL, apply
from ..ui import click, locator
from ..ui.screens.guild.guild import GuildTodoUI
from ..ui.screens.guild.yinjie_challenge import YinjieChallengeUI, challenge_open, confirmation_round, selected_round
from ..ui.screens.guild.yinjie_result import YinjieResultUI
from ..ui.screens.team.team_room import TeamRoomLiveUI
from .common import Handler, REWARD_OVERLAY, Status, navigate


RETURN_SCENES = (Scene.COURTYARD, Scene.TOWN, Scene.GUILD, Scene.YINJIE_MAP, Scene.YINJIE_CHALLENGE)
START_ROUND = 36


def yinjie_room_open(tick):
    return bool(tick.match(TeamRoomLiveUI.协战队伍) and tick.match(TeamRoomLiveUI.阴界目标))


def verified_round(s, read, timeout):
    previous = None
    deadline = now(s.tick) + timeout
    while now(s.tick) < deadline:
        value = read(s.tick)
        if value == START_ROUND or (value is not None and value == previous):
            return value
        previous = value
        yield CONTINUE
    raise TimeoutError('未识别到稳定的阴界之门开始轮数')


class YinjieHandler(Handler):
    def start(self, s, run):
        if not self.settings.preset_enabled:
            return self.finish(Status.SKIPPED, '请先为阴界之门选择队伍预设')

        if (pending_round := confirmation_round(s.tick)) is not None:
            if pending_round != START_ROUND:
                pending_round = yield from verified_round(s, confirmation_round, self.settings.wait_timeout_ms)
                if pending_round != START_ROUND:
                    return self.finish(Status.SKIPPED, f'待确认的挑战从第 {pending_round} 轮开始，要求第 {START_ROUND} 轮')
            self.explain(s, '接续已提交的阴界之门挑战')
            return (yield from self._complete_challenge(s))
        if yinjie_room_open(s.tick):
            return self.finish(Status.SKIPPED, '已在协战队伍，当前画面无法核对起始轮次')

        self.explain(s, '从阴阳寮进入阴界之门')
        try:
            yield from navigate(s, self.navigator, Scene.YINJIE_CHALLENGE, self.settings.wait_timeout_ms)
        except TimeoutError as exc:
            tick = s.tick
            if overlay := navigation_overlay_suffix(tick):
                raise TimeoutError(f'未能核对阴阳寮左上活动列表{overlay}') from exc
            if self.navigator.detect(tick) is Scene.GUILD:
                if not tick.match(GuildTodoUI.活动列表已展开):
                    raise TimeoutError('未确认阴阳寮左上活动列表已展开') from exc
                if not tick.match(GuildTodoUI.阴界之门入口):
                    return self.finish(Status.SKIPPED, '阴阳寮左上未找到可进入的阴界之门')
            raise TimeoutError('未能打开阴界之门挑战窗口') from exc
        offered_round = yield from verified_round(s, selected_round, self.settings.wait_timeout_ms)
        if offered_round != START_ROUND:
            return self.finish(Status.SKIPPED, f'游戏显示从第 {offered_round} 轮开始，要求第 {START_ROUND} 轮')

        preset = self.settings.preset
        self.explain(s, f'核对阴界之门队伍预设 · {preset}')
        yield from apply(s, preset, entry=YINJIE_PRESET_ENTRY)

        panel = locator('preset', YINJIE_PRESET_PANEL)

        def ready(tick):
            return (challenge_open(tick) and not tick.match(panel)
                    and tick.match(YinjieChallengeUI.挑战) and selected_round(tick) == START_ROUND)

        if not (yield from wait_for(s, ready, self.settings.wait_timeout_ms)):
            raise TimeoutError(f'队伍已出战，未识别到可点击的阴界之门挑战按钮及第 {START_ROUND} 轮起始轮次')
        if now(s.tick) >= self.settings.timeout_ms:
            raise TimeoutError('阴界之门开战前等待超时')

        self.explain(s, '队伍已出战，点击阴界之门挑战')
        if not click(s.tick, 'yinjie_challenge', '挑战'):
            raise RuntimeError('未能提交阴界之门挑战')
        yield CONTINUE
        return (yield from self._complete_challenge(s, preset=preset))

    def _complete_challenge(self, s, **details):
        self.explain(s, '等待阴界之门开战、结算并返回')
        yield from self._wait_for_return(s)
        return self.finish(reason='阴界之门挑战已结束并返回', challenge_clicked=True,
                           battle_returned=True, start_round=START_ROUND, **details)

    def _wait_for_return(self, s):
        timeout = self.settings.wait_timeout_ms
        deadline = min(self.settings.timeout_ms, now(s.tick) + timeout)
        round_confirmed = False
        room_seen = False
        solo_submitted = False
        battle_seen = False
        previous_page = None
        prepare = StableButton()
        automatic = StableButton()
        results = InputGate()
        while True:
            tick = s.tick
            if battle_seen and now(tick) >= deadline:
                raise TimeoutError('阴界之门开战后未在时限内结算并返回')
            if not battle_seen:
                in_room = yinjie_room_open(tick)
                if in_room and not room_seen:
                    room_seen = True
                    deadline = min(self.settings.timeout_ms, now(tick) + timeout)
                if now(tick) >= deadline:
                    if in_room and not solo_submitted:
                        raise TimeoutError('未能从阴界之门协战队伍确认单人挑战')
                    raise TimeoutError('已提交挑战，未确认阴界之门开战')
                if in_room:
                    if (not solo_submitted and tick.match(TeamRoomLiveUI.第一队友空位)
                            and tick.match(locator('team_room', '第二队友空位'))
                            and click(tick, 'team_room', '组队挑战新版')):
                        self.explain(s, f'队伍只有自己，直接从第 {START_ROUND} 轮单人开战', start_round=START_ROUND)
                        solo_submitted = True
                        deadline = min(self.settings.timeout_ms, now(tick) + timeout)
                    previous_page = None
                    yield CONTINUE
                    continue
                if (offered_round := confirmation_round(tick)) is not None:
                    if offered_round != START_ROUND:
                        raise RuntimeError(f'挑战确认框显示第 {offered_round} 轮，要求第 {START_ROUND} 轮')
                    if not round_confirmed and click(tick, 'yinjie_challenge', '起始轮次确定'):
                        self.explain(s, f'已确认阴界之门从第 {START_ROUND} 轮开始', start_round=START_ROUND)
                        round_confirmed = True
                        deadline = min(self.settings.timeout_ms, now(tick) + timeout)
                    previous_page = None
                    yield CONTINUE
                    continue

            was_in_battle = battle_seen
            page = None
            if self._settle_battle(tick, results):
                battle_seen = True
            elif not click(tick, *REWARD_OVERLAY):
                if (prepare_step(tick, prepare) or auto_battle_step(tick, automatic)
                        or tick.match(locator('battle', '准备_检测在战斗场景'))
                        or tick.match(locator('battle_prepare', '准备_配置队伍'))):
                    battle_seen = True
                else:
                    page = self.navigator.detect(tick)
            if battle_seen and not was_in_battle:
                deadline = now(tick) + self.settings.battle_timeout_ms
            if battle_seen and page in RETURN_SCENES and page is previous_page:
                return
            previous_page = page
            yield CONTINUE

    @staticmethod
    def _settle_battle(tick, gate):
        if tick.match(YinjieResultUI.邮件发送提示):
            if not settlement_blocked(tick):
                gate.click(tick, 'yinjie_result', '邮件发送提示')
            return True
        return settlement(tick, gate, success=('通用胜利结算', '通用达摩奖励')) is not Outcome.NONE
