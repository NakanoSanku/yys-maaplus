from dataclasses import replace
from pathlib import Path

from maaplus import App, DONE, TaskFailedError, script
from PIL import Image, ImageChops, ImageStat
import pytest

from yys.dungeon_choices import SECRET_CURRENT_BAIZHAN, SECRET_CURRENT_RACE
from yys.handlers import secret
from yys.handlers.dungeon import DungeonHandler
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import find_task, register_tasks
from yys.ui import locator
from yys.ui.screens.secret.secret_challenge import SecretChallengeUI
from .fakes import FakeDevice, Frame


def test_weekly_race_refuses_the_visible_locked_second_floor_before_spending_stamina(fake_clock):
    """Replay the reviewed 伞剑竞速 frame. OCR values below are transcribed from that capture."""
    source = Path('tests/fixtures/live/secret/secret_challenge_20261113.png')
    corners = SecretChallengeUI.竞速层边角
    y_positions = (148, 283, 418, 553)
    with Image.open(source) as original:
        image = original.convert('RGB')
    # Check the production templates against the actual full frame at each annotated position.
    def captured_box(marker, variant, x, y):
        with Image.open(Path('resource/image') / marker.template[variant]) as template:
            rgb = template.convert('RGB')
        width, height = rgb.size
        actual = image.crop((x, y, x + width, y + height))
        assert max(ImageStat.Stat(ImageChops.difference(actual, rgb)).mean) < 3.0
        return x, y, width, height
    corners_seen = [captured_box(corners, 1 if i == 0 else 2, 525, y) for i, y in enumerate(y_positions)]
    hits = {id(SecretChallengeUI.竞速页标记): captured_box(SecretChallengeUI.竞速页标记, 0, 1023, 153),
            id(corners): {'results':[{'box':b} for b in corners_seen]},
            id(SecretChallengeUI.竞速层未解锁): {'results':[{'text':'未解锁','box':(442,y,76,32)} for y in (329,464)]},
            id(locator('秘闻副本', '秘闻挑战')): (1114,558,90,88),
            id(locator('秘闻副本', '秘闻解锁')): (1126,687,13,22)}
    for floor, y in enumerate(y_positions[:3], 1):
        hits[id(secret.race_reward_at(y))] = {'text':str(7*floor)}
    device = FakeDevice([Frame('伞剑竞速',hits)], '伞剑竞速', fake_clock)
    defaults = Settings()
    settings = replace(defaults, secret=replace(defaults.secret, dungeon=SECRET_CURRENT_RACE, floor=2, times=1))
    with App.from_runtime(device,navigator=create_navigator(settings)) as app:
        handle, _ = register_tasks(app,settings)['secret']
        handle.submit()
        with pytest.raises(TaskFailedError,match='第 2 层尚未解锁'):
            app.run(interval=0,raise_on_failure=True)
    assert not device.actions


@pytest.mark.parametrize('weekly,bonus', [(SECRET_CURRENT_RACE, False), (SECRET_CURRENT_BAIZHAN, True)])
def test_weekly_target_and_boss_preset_are_verified_before_each_attack(weekly, bonus, fake_clock, monkeypatch):
    defaults = Settings()
    config = replace(defaults.secret, dungeon=weekly, times=100, floor=0, stop_after_floor_10=not bonus,
                     boss_floor_preset='机制/自动')
    handler = secret.SecretHandler(config, create_navigator(defaults), find_task('secret'))
    run = secret.SecretRun(dungeon_title=weekly)
    seen, presets = [], []
    def choose(s, target, timeout, *, race):
        seen.append((target, race))
        yield from ()
    def equip(s, name, timeout):
        presets.append((name, run.requested_floor))
        yield from ()
        return object()
    def victorious(self, s, state):
        state.completed += 1
        yield from ()
        return self.battle
    monkeypatch.setattr(secret, 'select_floor', choose)
    monkeypatch.setattr(secret, 'equip_roster_preset', equip)
    monkeypatch.setattr(DungeonHandler, 'battle', victorious)
    marker = SecretChallengeUI.竞速页标记 if weekly == SECRET_CURRENT_RACE else SecretChallengeUI.百战页标记
    device = FakeDevice([Frame('weekly', {id(marker): (540, 90, 100, 35)})], 'weekly', fake_clock)
    @script
    def play(s):
        while (yield from handler.battle(s, run)) != handler.cleanup:
            pass
        return DONE
    with App.from_runtime(device) as app:
        app.task('周常秘闻', play).submit()
        app.run(interval=0, raise_on_failure=True)
    last = 11 if bonus else 10
    assert seen == [(i, weekly == SECRET_CURRENT_RACE and i <= 10) for i in range(1, last + 1)]
    assert presets == [('机制/自动', 10)] and run.completed == last
