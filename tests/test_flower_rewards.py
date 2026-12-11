from dataclasses import replace
import json
from pathlib import Path

import numpy as np
from PIL import Image
import pytest
from maaplus import App, Tick

from yys.handlers.flower import PERIODS, FlowerRewardUI, FlowerUI
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import register_tasks
from yys.ui.screens.common.reward_dialog import CLICK_AREAS
from .fakes import FakeDevice, Frame, evidence
from .fixture_support import cropped_expectation


@pytest.mark.native
def test_original_flower_tab_and_progress_crops_are_recognized_offline():
    from yys.diagnostics import image_runtime
    from yys.ui import locator
    folder = Path('tests/fixtures/live/flower_task_tab')
    with image_runtime() as native:
        for name, entry in json.loads((folder / 'expected.json').read_text(encoding='utf-8')).items():
            frame = np.asarray(Image.open(folder / name).convert('RGB'))[:, :, ::-1].copy()
            tick = Tick(native, frame)
            for key, expected in entry['locators'].items():
                marker, _ = cropped_expectation(locator(*key.split('/')), expected, entry['crop'])
                assert bool(tick.match(marker)) == expected['hit'], name


def test_registered_flower_claims_periods_levels_and_selected_gift(fake_clock):
    settings = Settings()
    settings = replace(settings, flower=replace(settings.flower, gift_choice='货币'))
    tabs = {'results': [{'text': name, 'box': [536 + 112 * i, 174, 84, 25]} for i, name in enumerate(PERIODS)]}
    base = evidence(('flower', '花合战问号'), ('flower', '任务页签已选')) | {id(FlowerUI.任务周期页签): tabs}
    today = base | evidence(('flower', '今日任务进度栏'))
    week = base | {id(FlowerRewardUI.当前周期): {'text': '本周任务'}}
    month = base | {id(FlowerRewardUI.当前周期): {'text': '本月任务'}}
    claim = evidence(('flower', '全部领取'))
    reward = evidence(('reward_dialog', '一键每日_获得奖励'))
    levels = evidence(('flower', '奖励页签已选'), ('flower', '等级奖励档位'), ('flower', '花合战问号'))
    gift = evidence(('flower', '花札礼盒标题')) | {id(FlowerUI.待选礼盒数量): {'text': '还剩 1 个可领取'},
        id(FlowerUI.中间礼盒选项): {'text': '货币', 'box': (562, 372, 65, 41)}}
    selected = gift | {id(FlowerRewardUI.礼盒已选): {'text': '已选', 'box': (558, 286, 66, 40)},
                       id(FlowerRewardUI.礼盒领取): {'text': '领取', 'box': (605, 592, 66, 40)}}
    frames = [Frame('today', today | claim, 'receipt'), Frame('receipt', reward, 'today-done'),
              Frame('today-done', today, 'week'), Frame('week', week | claim, 'week-done'),
              Frame('week-done', week, 'month'), Frame('month', month, 'levels'),
              Frame('levels', levels | claim, 'gift'), Frame('gift', gift, 'selected'),
              Frame('selected', selected, 'levels-done'),
              Frame('levels-done', levels, 'home'), Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'today', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['flower']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert handler.result.details == {'claimed': ['今日', '本周', '等级奖励'], 'gifts': 1, 'checked_periods': list(PERIODS)}
    assert ('gift', (562, 372, 65, 41)) in device.actions
    assert ('receipt', CLICK_AREAS['一键每日_获得奖励']) in device.actions


@pytest.mark.native
def test_live_flower_task_receipt_uses_the_generic_reward_banner():
    from yys.diagnostics import image_runtime
    from yys.handlers.flower import RECEIPT

    folder = Path('tests/fixtures/live/flower_rewards')
    name = 'large-task-receipt.png'
    record = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))[name]
    frame = Image.new('RGB', (1280, 720))
    with Image.open(folder / name) as crop:
        frame.paste(crop, tuple(record['crop'][:2]))
    with image_runtime() as native:
        pixels = np.asarray(frame)[:, :, ::-1].copy()
        tick = Tick(native, pixels)
        assert tick.match(RECEIPT)
        assert not tick.match(FlowerUI.任务页签已选)
