from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from maaplus import App, Tick
from PIL import Image, ImageEnhance

from yys.handlers.courtyard_sweep import jade_receipt
from yys.handlers.guild_daily import slacking_overview, slacking_row
from yys.navigation import Scene, create_navigator
from yys.persistence import Journal, journal_scope
from yys.replay_device import ReplayDevice, Step, load_frame
from yys.settings import Settings
from yys.tasks import register_daily_tasks
from yys.ui.screens.daily.agency import AgencyUI as UI

from .fakes import FakeDevice, Frame, evidence


@pytest.mark.native
def test_real_slacking_zero_and_permanent_jade_reward():
    from yys.diagnostics import image_runtime

    root = Path('tests/fixtures/live')
    with image_runtime() as runtime:
        empty = Tick(runtime, load_frame(root / 'guild_slacking/capture-guild-slacking-empty.png'))
        assert slacking_row(empty) == (0, (200, 375, 26, 29))
        entry = Tick(runtime, load_frame(root / 'guild_slacking/capture-guild-slacking-entry.png'))
        assert slacking_row(entry) == (0, (200, 284, 26, 29))
        panel = Tick(runtime, load_frame(root / 'guild_slacking/capture-guild-slacking-panel.png'))
        assert slacking_overview(panel) == {'talismans': 14, 'talisman_capacity': 14, 'storage_empty': True}
        image = Image.new('RGB', (1280, 720))
        with Image.open(root / 'round3_courtyard_agency/permanent-jade-reward.png') as receipt:
            image.paste(receipt, (510, 205))
        assert jade_receipt(Tick(runtime, np.asarray(image)[:, :, ::-1].copy()))


@pytest.mark.native
def test_bright_guild_hall_cannot_match_the_legacy_daily_tab_scene():
    from yys.diagnostics import image_runtime

    folder = Path('tests/fixtures/live/guild_slacking')
    nav = create_navigator(Settings())
    with image_runtime(compact=True) as runtime:
        for name in ('capture-guild-slacking-entry.png', 'capture-guild-slacking-back.png'):
            with Image.open(folder / name) as source:
                bright = ImageEnhance.Brightness(source.convert('RGB')).enhance(1.05)
            pixels = np.asarray(bright)[:, :, ::-1].copy()
            runtime.observe_frame(pixels, 'guild collision regression')
            tick = Tick(runtime, pixels)
            assert nav.detect(tick) is Scene.GUILD
            assert not nav._has_scene_marker(Scene.COURTYARD_AGENCY, tick)


@pytest.mark.parametrize('exact_row', [True, False])
def test_free_jade_only_claims_on_the_verified_row_and_requires_receipt(tmp_path, fake_clock, exact_row):
    settings = replace(Settings(), courtyard_sweep=replace(Settings().courtyard_sweep,
        collect_permanent_jade=True, wait_timeout_ms=4800))
    region = (980, 296, 120, 48)
    row = {'text': '永久勾玉卡', 'box': (388, 300 if exact_row else 495, 122, 36)}
    items = evidence(('agency', '事务清单标题'), ('agency', '日常已点击'), ('agency', '一键完成'), ('agency', '返回'))
    listing = items | {
        id(UI.永久勾玉卡): {**row, 'results': [row]},
        id(UI.免费单项完成): {'box': region, 'results': [{'box': region}]},
    }
    receipt = evidence(('reward_dialog', '一键每日_获得奖励'), ('agency', '五勾玉回执'))
    device = FakeDevice([
        Frame('list', listing, 'receipt' if exact_row else 'court'),
        Frame('receipt', receipt, 'cleared'),
        Frame('cleared', items, 'court'),
        Frame('court', evidence(('庭院灯笼', '加成'))),
    ], 'list', fake_clock)
    with journal_scope(tmp_path), App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_daily_tasks(app, settings)['courtyard_sweep']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert (handler.result.details.get('jade') == 5) is exact_row
    assert (('list', region) in device.actions) is exact_row
    assert bool(Journal('courtyard_sweep', tmp_path).read().get('last_completed')) is exact_row


def test_free_jade_returns_home_if_daily_tab_cannot_be_confirmed(tmp_path, fake_clock, monkeypatch):
    def unavailable(self, s):
        yield from ()
        return False

    monkeypatch.setattr('yys.handlers.agency.AgencyHandler.daily_tab', unavailable)
    settings = replace(Settings(), courtyard_sweep=replace(Settings().courtyard_sweep, collect_permanent_jade=True))
    page = evidence(('agency', '事务清单标题'), ('agency', '日常已点击'), ('agency', '一键完成'), ('agency', '返回'))
    device = FakeDevice([Frame('agency', page, 'court'), Frame('court', evidence(('庭院灯笼', '加成')))],
                        'agency', fake_clock)
    with journal_scope(tmp_path), App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_daily_tasks(app, settings)['courtyard_sweep']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert device.current == 'court' and handler.result.status.value == 'skipped'
    assert not Journal('courtyard_sweep', tmp_path).read()


def test_free_jade_dry_run_previews_verified_row_without_writing(tmp_path, fake_clock):
    from yys.console.safety import active_safety_warnings

    settings = replace(Settings(), courtyard_sweep=replace(Settings().courtyard_sweep, collect_permanent_jade=True, dry_run=True))
    assert not any(row['key'].startswith('courtyard_sweep.') for row in active_safety_warnings(settings, 'courtyard_sweep'))
    listing = evidence(('agency', '事务清单标题'), ('agency', '日常已点击'), ('agency', '一键完成'), ('agency', '返回')) | {
        id(UI.永久勾玉卡): {'results': [{'text': '永久勾玉卡', 'box': (388, 300, 122, 36)}]},
        id(UI.免费单项完成): {'results': [{'box': (980, 296, 120, 48)}]},
    }
    frames = [Frame('list', listing, 'court'), Frame('court', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'list', fake_clock)
    with journal_scope(tmp_path), App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_daily_tasks(app, settings)['courtyard_sweep']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert handler.result.details == {'dry_run': True, 'reward': '永久勾玉卡'}
    assert device.current == 'court' and ('list', (980, 296, 120, 48)) not in device.actions
    assert not Journal('courtyard_sweep', tmp_path).read()


@pytest.mark.native
def test_guild_slacking_inspection_replays_without_tapping_storage(fake_clock):
    from yys.diagnostics import image_runtime

    root = Path('tests/fixtures/live')
    folder = root / 'guild_slacking'
    settings = replace(Settings(), guild_daily=replace(Settings().guild_daily, inspect_slacking_rewards=True))
    steps = [
        Step(folder / 'capture-guild-slacking-entry.png', click_in=(200, 284, 26, 29)),
        Step(folder / 'capture-guild-slacking-panel.png', click_in=(7, 6, 76, 66),
             forbid=((1054, 193, 176, 524),)),
        Step(folder / 'capture-guild-slacking-back.png', click_in=(3, 5, 91, 72)),
        Step(root / 'shikigami_return/capture-summon-courtyard.png', advance='hold'),
    ]
    with image_runtime() as recognition:
        device = ReplayDevice(recognition, steps, fake_clock, max_captures=60)
        with App.from_runtime(device, navigator=create_navigator(settings)) as app:
            handle, handler = register_daily_tasks(app, settings)['guild_daily']
            handle.submit()
            app.run(interval=0, raise_on_failure=True)
    assert device.finished
    assert handler.result.details['slacking'] == {
        'stored': 0, 'talismans': 14, 'talisman_capacity': 14, 'storage_empty': True,
    }
