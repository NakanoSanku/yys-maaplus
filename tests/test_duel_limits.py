from dataclasses import replace
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageStat

from yys.console.safety import active_safety_warnings
from yys.settings import Settings
from yys.ui.screens.duel.duel_match import DuelLobbyUI, DuelMatchUI
from yys.ui.screens.duel.duel_result import DuelOutcomeUI
from .fakes import Frame, evidence
from .test_activities import drive, page, result


@pytest.mark.parametrize('marker,reading,config,reason', [
    (DuelLobbyUI.积分, '当前积分：2400', {'target_score': 2400}, '达到目标 2400'),
    (DuelLobbyUI.本周荣誉, '本周荣誉 2400 / 2400', {'stop_on_honor_full': True}, '本周荣誉已满'),
    (DuelLobbyUI.积分, '段位排名 2400', {'target_score': 2400}, '未能确认斗技积分'),
])
def test_lobby_limit_requires_two_labeled_readings_without_matching(fake_clock, marker, reading, config, reason):
    device, handler = drive('duel', lambda h: [Frame('lobby', page(h) | {id(marker): {'text': reading}})],
                            fake_clock, expect_skip=True, **config)
    assert reason in handler.result.reason
    assert device.actions == []


def test_captured_duel_lobby_with_weekly_wins_but_no_labeled_honor_never_starts_matching(fake_clock):
    # This source shows the challenge button, weekly wins and three progress counters.
    # None is labeled 本周荣誉. Reuse the observed lobby evidence for every sampled frame.
    source = Path('tests/fixtures/live/duel_match/capture-fac3678ca77e044c.png')
    observed = {}
    with Image.open(source) as frame:
        for marker,x,y,max_error in ((DuelLobbyUI.斗技标题,147,14,2.0), (DuelMatchUI.斗技挑战,1158,582,4.0)):
            with Image.open(Path('resource/image')/marker.template[0]) as fragment:
                template = fragment.convert('RGB')
            w,h = template.size
            actual = frame.crop((x,y,x+w,y+h)).convert('RGB')
            assert max(ImageStat.Stat(ImageChops.difference(actual,template)).mean) < max_error
            observed[id(marker)] = (x,y,w,h)
    device, handler = drive('duel', lambda h:[Frame('一段斗技',observed)], fake_clock,
                            expect_skip=True, stop_on_honor_full=True)
    assert '未能确认斗技积分或本周荣誉' in handler.result.reason
    assert handler.completed == 0 and device.actions == []


def test_loss_streak_resets_on_verified_win_and_stops_after_two_new_losses(fake_clock):
    def frames(handler):
        lobby = page(handler)
        steps = []
        for i, text in enumerate(('失败', '胜利', '败北', '失败'), 1):
            steps += [Frame(f'lobby{i}', lobby, f'result{i}'),
                      Frame(f'result{i}', result('斗技专用结算') | {id(DuelOutcomeUI.判定): {'text': text}},
                            f'lobby{i + 1}')]
        return steps + [Frame('lobby5', lobby)]
    _, handler = drive('duel', frames, fake_clock, times=12, max_loss_streak=2)
    assert handler.completed == handler.last_run.attacks == 4
    assert handler.result.details['loss_streak'] == 2
    assert '连续败北 2 场' in handler.result.reason


def test_quick_retreat_counts_only_after_confirmed_withdrawal_and_return(fake_clock):
    def frames(handler):
        lobby = page(handler)
        return [Frame('lobby', lobby, 'battle'),
                Frame('battle', evidence(('battle', '准备_检测在战斗场景'), ('返回', '默认返回')), 'confirm'),
                Frame('confirm', evidence(('battle_exit_dialog', '退出确认')), 'back'), Frame('back', lobby)]
    device, handler = drive('duel', frames, fake_clock, mode='quick_retreat', max_loss_streak=1)
    assert [scene for scene, _ in device.actions] == ['lobby', 'battle', 'confirm']
    assert handler.completed == handler.last_run.attacks == handler.result.details['loss_streak'] == 1
    settings = Settings()
    settings = replace(settings, duel=replace(settings.duel, mode='quick_retreat'))
    assert 'duel.mode' in {w['key'] for w in active_safety_warnings(settings, 'duel')}
