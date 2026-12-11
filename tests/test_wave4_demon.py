from datetime import datetime
from pathlib import Path

from maaplus import Tick
import pytest

from tests.fakes import FakeDevice, Frame, evidence
from yys.diagnostics import image_runtime
from yys.handlers.demon_encounter import DemonEncounterHandler, challenge_chances, explored, join_window
from yys.handlers.common import Status
from yys.navigation import NavigationApp, Scene, create_navigator
from yys.replay_device import load_frame
from yys.settings import Settings
from yys.settings.daily import DemonEncounterSettings
from yys.telemetry import CHINA
from yys.ui.screens.demon_encounter.demon_encounter import EncounterUI as UI


@pytest.mark.native
def test_current_encounter_hub_map_and_prologue_are_distinct():
    fixture = Path('tests/fixtures/live/demon_encounter')
    cases = {'intro': Scene.DEMON_PROLOGUE, 'himiko': Scene.DEMON_PROLOGUE, 'hub': Scene.DEMON_HUB,
             'extreme-unlocked': Scene.DEMON_UNLOCK_OVERLAY, 'present-map': Scene.DEMON_ENCOUNTER}
    with image_runtime() as runtime:
        navigator = create_navigator(Settings())
        for name, scene in cases.items():
            frame = load_frame(fixture / f'capture-demon-{name}.png')
            tick = Tick(runtime, frame)
            assert navigator.detect(tick) is scene
            assert not any(tick.match(marker) for marker in (UI.题干, UI.答案, UI.集结列表))
        assert explored(tick) == 0 and challenge_chances(tick) == 2


def test_2230_can_finish_present_encounters_and_the_daruma_receipt(monkeypatch, fake_clock):
    moment = datetime(2026, 12, 9, 22, 30, tzinfo=CHINA)
    monkeypatch.setattr('yys.handlers.demon_encounter.game_time', lambda: moment)
    assert not join_window(moment, DemonEncounterSettings())
    assert join_window(moment, DemonEncounterSettings(boss_join_until='23:00'))
    assert not join_window(moment.replace(hour=23), DemonEncounterSettings(boss_join_until='23:00'))

    base = evidence(('demon_encounter', '标题'), ('demon_encounter', '探索'), ('demon_encounter', '返回'))
    mark = evidence(('demon_encounter', '已领取'))
    frames = [Frame(f'count{i}', {**base, id(UI.现世进度): {'text': f'现世逢魔{i}/4'}}, f'count{i + 1}')
              for i in range(4)]
    four = {**base, id(UI.现世进度): {'text': '现世逢魔4/4'}}
    frames += [Frame('count4', {**four, **evidence(('demon_encounter', '达摩奖励'))}, 'reward'),
               Frame('reward', evidence(('reward_dialog', '一键每日_获得奖励')), 'claimed'),
               Frame('claimed', {**four, **mark}, 'home'),
               Frame('home', evidence(('courtyard', '庭院灯笼_加成')))]
    runtime = FakeDevice(frames, 'count0', fake_clock)
    navigator = create_navigator(Settings())
    app = NavigationApp.from_runtime(runtime, navigator=navigator)
    handler = DemonEncounterHandler(DemonEncounterSettings(join_boss=True), navigator)
    app.task('逢魔之时', handler, timeout=60_000, retries=0).submit()
    app.run(interval=0, raise_on_failure=True)
    assert handler.result.status is Status.COMPLETED and handler.result.details['explorations'] == 4
    assert [frame for frame, _ in runtime.actions] == ['count0', 'count1', 'count2', 'count3', 'count4', 'reward', 'claimed']


def test_stable_frames_handles_transient_missing_capture_and_cancelled_wait():
    from yys.frame_stability import wait_for_stable_frame

    fixture = Path('tests/fixtures/live/demon_encounter/capture-demon-present-map.png')
    frame = load_frame(fixture)
    captures = iter((frame, None, frame.copy()))
    assert wait_for_stable_frame(lambda: next(captures), delay=lambda _duration: None) is not None

    sleeps = []
    with pytest.raises(TimeoutError, match='已停止等待画面稳定'):
        wait_for_stable_frame(lambda: pytest.fail('capture after cancellation'), settle_seconds=2,
                              delay=sleeps.append, stopping=lambda: bool(sleeps))
    assert sleeps == [.1]
