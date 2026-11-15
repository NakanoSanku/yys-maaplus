from itertools import product
from maaplus import App, TaskStatus
from yys.exploration.glutton import GluttonFeed, Stage as GluttonStage, decide
from yys.exploration.fodder import FodderReplacement, Result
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


def test_fodder_fake_full_candidate_list_workflow(fake_clock):
    def hits(*keys):
        return evidence(*(('探索', key) for key in keys))
    frames = [
        Frame('map', hits('式神录'), 'settings'),
        Frame('settings', hits('一键清空'), 'filter'),
        Frame('filter', hits('全部'), 'materials'),
        Frame('materials', hits('素材'), 'full'),
        Frame('full', hits('数量满', '狗粮确定'), 'return'),
        Frame('return', hits('式神录'), 'end'), Frame('end'),
    ]
    device = FakeDevice(frames, 'map', fake_clock)
    with App.from_runtime(device) as app:
        handler = FodderReplacement('material')
        task = app.task('offline fodder helper', handler, timeout=30000)
        task.submit()
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
        assert task.status is TaskStatus.DONE
        assert handler.result is Result.COMPLETE
        assert device.actions[-1][1] == (102, 645, 52, 49)


def test_fodder_fake_exhaustion_has_ten_swipes_then_closes(fake_clock):
    def hits(*keys):
        return evidence(*(('探索', key) for key in keys))
    frames = [
        Frame('map', hits('式神录'), 'settings'),
        Frame('settings', hits('一键清空'), 'filter'),
        Frame('filter', hits('全部'), 'materials'),
        Frame('materials', hits('N卡'), 'empty0'),
    ]
    frames.extend(Frame(f'empty{i}', {}, f'empty{i + 1}') for i in range(10))
    frames.extend([Frame('empty10', hits('狗粮确定'), 'return'),
                   Frame('return', hits('式神录'), 'end'), Frame('end')])
    device = FakeDevice(frames, 'map', fake_clock)
    with App.from_runtime(device) as app:
        handler = FodderReplacement('n')
        task = app.task('offline fodder exhaustion', handler, timeout=30000)
        task.submit()
        app.run(interval=0, max_duration=5000, raise_on_failure=True)
        assert task.status is TaskStatus.DONE
        assert handler.result is Result.EXHAUSTED
        assert handler.slides == 10
        assert device.actions[-1][1] == (1158, 61, 30, 28)


def test_fodder_uses_native_multi_results_and_900ms_card_press(fake_clock):
    from types import SimpleNamespace
    from maaplus import Tick, ExecutionContext
    from yys.ui import locator
    from yys.exploration.fodder import Stage

    class CandidateDevice(FakeDevice):
        def match(self, marker, image, **kwargs):
            result = super().match(marker, image, **kwargs)
            if marker is locator('探索', '狗粮未选择图色'):
                result.detail.filtered_results = [SimpleNamespace(box=(200, 650, 25, 25))]
            return result

        def click(self, point, duration=None, **kwargs):
            self.press_duration = duration
            return super().click(point, duration, **kwargs)

    device = CandidateDevice([Frame('candidate', evidence(('探索', '狗粮未选择图色')))], 'candidate', fake_clock)
    handler = FodderReplacement('n')
    handler.stage = Stage.FILL
    handler(Tick(device, device.screenshot(), ExecutionContext('press')))
    assert device.actions == [('candidate', (240, 591))]
    assert device.press_duration == 900
