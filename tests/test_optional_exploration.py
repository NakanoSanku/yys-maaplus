from itertools import product
from types import SimpleNamespace

from maaplus import App, ExecutionContext, TaskStatus, Tick
from yys.handlers.exploration import FodderReplacement, GluttonFeed, GluttonStage, Result, Stage, decide
from yys.ui import locator
from .fakes import FakeDevice, Frame, evidence


def test_glutton_all_states_observations_never_confirms_out_of_context():
    keys = GluttonFeed.keys
    for stage, flags in product(GluttonStage, product((False, True), repeat=len(keys))):
        visible = {key for key, present in zip(keys, flags) if present}
        decision = decide(stage, visible)
        if decision.button:
            assert decision.button in visible
        if decision.button == '弃置确定':
            assert stage is GluttonStage.CONFIRM
        assert decision.button != '进入奉纳'
        if decision.stage is GluttonStage.DONE and stage is not GluttonStage.DONE:
            assert '进入奉纳' in visible
            assert not {'进食习惯', '红叉'} & visible


def test_glutton_fake_feed_and_overlay_disappearance(fake_clock):
    def hits(*keys):
        return evidence(*(('清理御魂', key) for key in keys))
    frames = [
        Frame('parent', hits('进入奉纳', '贪吃鬼'), 'house'),
        Frame('house', hits('进入奉纳', '进食习惯', '红叉'), 'preferences'),
        Frame('preferences', hits('小屋确定', '实时进食未选中'), 'selected'),
        Frame('selected', hits('小屋确定', '实时进食已选中', '立即进食'), 'confirm'),
        Frame('confirm', hits('弃置确定'), 'save'),
        Frame('save', hits('小屋确定'), 'close'),
        Frame('close', hits('进入奉纳', '进食习惯', '红叉'), 'closing'),
        Frame('closing', hits('进入奉纳', '红叉'), after_captures=(2, 'end')),
        Frame('end', hits('进入奉纳')),
    ]
    device = FakeDevice(frames, 'parent', fake_clock)
    with App.from_runtime(device) as app:
        handler = GluttonFeed()
        task = app.task('offline glutton helper', handler)
        task.submit()
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
        assert task.status is TaskStatus.DONE
        assert handler.stage is GluttonStage.DONE
        assert len(device.actions) == 7


def editor(count, *keys):
    return evidence(*(('explore_fodder', key) for key in ('标题', '关闭', *keys))) | {
        id(locator('explore_fodder', '候补人数')): {'text': f'{count}/50'},
    }


def rotation(*keys):
    return evidence(*(('explore_rotation', key) for key in ('轮换设置', *keys)))


def test_fodder_adds_one_candidate_and_verifies_saved_count_before_enabling(fake_clock):
    ready = editor(22, '候补已选', 'N已选', '狗粮确定') | {
        id(locator('explore_fodder', '狗粮未选择图色')): (185, 669, 80, 12),
    }
    frames = [
        Frame('map', rotation('未开启自动轮换'), 'editor'),
        Frame('editor', editor(22, '全部'), 'focused'),
        Frame('focused', editor(22, '候补已选', '全部'), 'filter'),
        Frame('filter', editor(22, 'N卡'), 'choose'),
        Frame('choose', ready, 'unconfirmed'),
        Frame('unconfirmed', ready, after_captures=(2, 'added')),
        Frame('added', editor(23, '候补已选', 'N已选', '狗粮确定'), 'closed'),
        Frame('closed', rotation('未开启自动轮换'), 'saved'),
        Frame('saved', editor(23), 'off'),
        Frame('off', rotation('未开启自动轮换'), 'on'),
        Frame('on', rotation('已开启自动轮换')),
    ]
    device = FakeDevice(frames, 'map', fake_clock)
    with App.from_runtime(device) as app:
        handler = FodderReplacement('n', 23)
        task = app.task('补充探索候补', handler, timeout=30000)
        task.submit()
        app.run(interval=0, raise_on_failure=True)
        assert task.status is TaskStatus.DONE
        assert handler.result is Result.COMPLETE
        assert (handler.original, handler.count) == (22, 23)
    assert [name for name, _ in device.actions] == [
        'map', 'editor', 'focused', 'filter', 'choose', 'added', 'closed', 'saved', 'off',
    ]
    assert device.actions[1][1] == (705, 376, 28, 17)


def test_fodder_fake_exhaustion_has_ten_swipes_then_closes(fake_clock):
    empty = editor(0, '候补已选', '素材已选', '狗粮确定')
    frames = [
        Frame('map', rotation('未开启自动轮换'), 'editor'),
        Frame('editor', editor(0, '全部', '候补已选'), 'filter'),
        Frame('filter', editor(0, '素材'), 'empty0'),
    ]
    frames.extend(Frame(f'empty{i}', empty, f'empty{i + 1}') for i in range(10))
    frames.extend([Frame('empty10', empty, 'return'), Frame('return', rotation('未开启自动轮换'))])
    device = FakeDevice(frames, 'map', fake_clock)
    with App.from_runtime(device) as app:
        handler = FodderReplacement('material')
        task = app.task('offline fodder exhaustion', handler, timeout=30000)
        task.submit()
        app.run(interval=0, raise_on_failure=True)
        assert task.status is TaskStatus.DONE
        assert handler.result is Result.EXHAUSTED
        assert handler.slides == 10
        assert device.actions[-1][0] == 'empty10'


def test_fodder_uses_native_multi_results_and_900ms_card_press(fake_clock):
    class CandidateDevice(FakeDevice):
        def match(self, marker, image, **kwargs):
            result = super().match(marker, image, **kwargs)
            if marker is locator('探索', '狗粮未选择图色'):
                result.detail.filtered_results = [SimpleNamespace(box=(200, 650, 25, 25))]
            return result

        def click(self, point, duration=None, **kwargs):
            self.press_duration = duration
            return super().click(point, duration, **kwargs)

    eligible = editor(22, '候补已选', 'N已选', '狗粮未选择图色')
    device = CandidateDevice([Frame('candidate', eligible, 'partial'),
                              Frame('partial', editor(25), after_captures=(1, 'added')),
                              Frame('added', editor(26))], 'candidate', fake_clock)
    handler = FodderReplacement('n')
    handler.stage = Stage.FILL
    handler.count = handler.original = 22
    context = ExecutionContext('press')
    for _ in range(3):
        handler(Tick(device, device.screenshot(), context))
        assert handler.stage is Stage.ADD and handler.count == 22
    handler(Tick(device, device.screenshot(), context))
    assert device.actions == [('candidate', (240, 591))]
    assert device.press_duration == 900
    assert handler.stage is Stage.FILL and handler.count == 26


def test_exploration_keeps_rotation_enabled_after_settlement(fake_clock):
    from dataclasses import replace
    from yys.handlers.exploration import ExplorationHandler, ExploreRun, Phase
    from yys.navigation import Scene
    from yys.settings import Settings

    unlocked = evidence(('探索', '阵容未上锁')) | rotation('已开启自动轮换')
    device = FakeDevice([Frame('map', unlocked)], 'map', fake_clock)
    handler = ExplorationHandler(None, replace(Settings().exploration, fodder='saved'),
                                 SimpleNamespace(detect=lambda tick: Scene.EXPLORE_MAP))
    run = ExploreRun(phase=Phase.LOCK, fodder=FodderReplacement('saved'))
    run.fodder.result = Result.COMPLETE
    context = ExecutionContext('after battle')
    context.state['battle'] = run
    handler(Tick(device, device.screenshot(), context))
    assert run.phase is Phase.SEARCH and not device.actions
