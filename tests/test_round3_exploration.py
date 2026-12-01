from dataclasses import replace
import pytest
from maaplus import App
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.tasks import register_tasks
from .fakes import FakeDevice, Frame, chapter_preview, evidence


def test_missed_monster_clicks_resume_search_until_miss_limit(fake_clock):
    from yys.handlers.exploration import MAX_CONSECUTIVE_MISSES
    settings = Settings()
    settings = replace(settings, exploration=replace(settings.exploration, wait_timeout_ms=60000))
    markers = evidence(('探索', '探索界面'), ('探索', '式神录'), ('探索', '探索阵容上锁'),
                       ('探索', '探索退出按钮'), ('探索', '小怪'))
    maps = [f'map{i}' for i in range(MAX_CONSECUTIVE_MISSES + 1)]
    frames = [Frame('initial-preview', chapter_preview(), maps[0])]
    frames.extend(Frame(name, markers, following) for name, following in zip(maps, maps[1:] + ['confirm']))
    frames += [Frame('confirm', evidence(('探索', '探索退出战斗'), ('探索', '探索_退出确认')), 'chapter'),
               Frame('chapter', evidence(('探索', '探索按钮'), ('探索', '探索退出按钮')), 'list'),
               Frame('list', evidence(('加成管理', '探索主界面加成')))]
    device = FakeDevice(frames, 'initial-preview', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['exploration']
        assert handler.navigator is app.navigator
        handle.submit()
        with pytest.raises(RuntimeError, match='attack did not start'):
            app.run(interval=0, raise_on_failure=True)
        # Misses do not count as battles; repeated misses still stop with an error.
        assert handler.last_run.misses == MAX_CONSECUTIVE_MISSES
        assert handler.last_run.attacks == 1
        assert handler.last_run.victories == handler.completed == 0
    assert device.current == 'list'
    clicks = [name for name, _ in device.actions]
    # Five monster clicks on an unchanged map, then the exit button, confirm and list return.
    assert clicks == ['initial-preview', *maps, 'confirm', 'chapter']


def test_steady_box_requires_an_icon_that_did_not_move():
    from yys.decisions import steady_box
    assert steady_box((), ((880, 365, 45, 48),)) is None
    assert steady_box(((880, 365, 45, 48),), ((1080, 380, 45, 48),)) is None
    moving_and_still = ((1080, 380, 45, 48), (1162, 270, 45, 48))
    assert steady_box(((880, 365, 45, 48), (1160, 268, 45, 48)), moving_and_still) == (1162, 270, 45, 48)
    assert steady_box(((100, 100, 45, 48),), ((108, 92, 45, 48),)) == (108, 92, 45, 48)
    assert steady_box(((100, 100, 45, 48),), ((109, 100, 45, 48),)) is None
