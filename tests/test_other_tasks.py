from dataclasses import replace
import random
import pytest
from maaplus import App, CONTINUE, ExecutionContext, TaskStatus, Tick, YIELD
from yys.guards import register_guards
from yys.handlers.battle import BattleHandler, BattleRun, Phase
from yys.bootstrap import human_path
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.steps import StableButton, prepare_step
from yys.tasks import REGISTRY, register_tasks
from yys.ui import namespace
from yys.ui.live import LiveUI
from yys.ui.screens.awakening.awakening_challenge import AwakeningChallengeUI
from .fakes import FakeDevice, Frame, evidence


@pytest.mark.parametrize('key', ['sougenbi','spirit','awakening'])
def test_other_modes_setup_and_two_battles_offline(key,fake_clock):
    settings=Settings()
    cfg=replace(getattr(settings,key), times=2)
    settings=replace(settings,**{key:cfg})
    spec=next(s for s in REGISTRY if s.key==key)
    base=evidence(*[(spec.group,k) for k in (*spec.challenges,*spec.locked)])
    if key=='sougenbi':
        base.update(evidence(('业原火','业原火式神录'),('业原火','选择痴之阵')))
        setup_clicks = (1, 1)
    elif key=='spirit':
        base.update(evidence(('御灵','选择御灵三层')))
        base[id(LiveUI.spirit_title)] = (158, 23, 57, 30)
        setup_clicks = (2, 0)
    else:
        base.update(evidence(('觉醒副本','觉醒挑战界面')))
        setup_clicks = (3, 0)  # scroll to the floor, then retry one missed selection
        floor = {id(AwakeningChallengeUI.层数列表): {'box': (127, 628, 75, 38), 'text': '拾层'}}
    ready = dict(base)
    if key == 'spirit':
        ready.update(evidence(('御灵', '御灵三层_已选择')))
    elif key == 'awakening':
        ready.update(floor | {id(AwakeningChallengeUI.选中层数色带): (187, 630, 25, 25)})
    frames=[]
    for i, clicks in enumerate(setup_clicks):
        for j in range(clicks):
            hits = base | floor if key == 'awakening' and j else base
            frames.append(Frame(f'setup{i}_{j}', dict(hits), f'setup{i}_{j+1}' if j<clicks-1 else f'ready{i}'))
        frames.append(Frame(f'ready{i}',ready,f'prepare{i}'))
        frames.append(Frame(f'prepare{i}',evidence(('准备','准备')),f'battle{i}'))
        frames.append(Frame(f'battle{i}',evidence(('准备','检测在战斗场景')),after_captures=(2,f'result{i}')))
        next_page = 'end' if i else ('setup1_0' if setup_clicks[1] else 'ready1')
        frames.append(Frame(f'result{i}',evidence(('结算','settlements/'+spec.success[0])), next_page))
    frames.append(Frame('end',ready))
    device=FakeDevice(frames,'setup0_0',fake_clock)
    with App.from_runtime(device,navigator=create_navigator(settings)) as app:
        register_guards(app,settings)
        handle,handler=register_tasks(app,settings)[key]
        handle.submit()
        app.run(interval=0,max_duration=5000,raise_on_failure=True)
        assert handle.status is TaskStatus.DONE
        assert handler.completed==2
        assert device.current=='end'
        if key == 'spirit':
            floor_button = namespace('御灵').CLICK_AREAS['选择御灵三层']
            assert [frame for frame, area in device.actions if area == floor_button] == ['setup0_0', 'setup0_1']
        elif key == 'awakening':
            assert [frame for frame, area in device.actions if area == (127, 628, 75, 38)] == ['setup0_1', 'setup0_2']


@pytest.mark.parametrize(('motion', 'frames_to_select'), [('steady', 2), ('moving', 3), ('late', 6)])
def test_awakening_waits_for_a_settled_floor_after_scrolling(fake_clock, motion, frames_to_select):
    from maaplus import script
    from yys.handlers.awakening import AwakeningHandler

    class IntervalDevice(FakeDevice):
        def screenshot(self):
            previous = self.clock[0]
            image = super().screenshot()
            self.clock[0] = previous + 0.3
            return image

    spec = next(spec for spec in REGISTRY if spec.key == 'awakening')
    handler = AwakeningHandler(spec, replace(Settings().awakening, difficulty=10))
    page = evidence(('觉醒副本', '觉醒挑战界面'))
    floor_key = id(AwakeningChallengeUI.层数列表)
    correct = (127, 628, 75, 38)
    stationary = page | {floor_key: {'box': correct, 'text': '拾层'}}
    moving = page | {floor_key: {'box': (127, 560, 75, 38), 'text': '拾层'}}
    device = IntervalDevice([
        Frame('top', page, 'floor' if motion == 'steady' else motion),
        Frame('moving', moving, after_captures=(1, 'floor')),
        Frame('late', page, after_captures=(4, 'floor')),
        Frame('floor', stationary, 'selected'),
        Frame('selected', stationary | {id(AwakeningChallengeUI.选中层数色带): (187, 630, 25, 25)}),
    ], 'top', fake_clock)

    @script
    def setup(session):
        yield from handler.configure_challenge(session)
        assert session.tick.image['frame'] == 'selected'

    with App.from_runtime(device) as app:
        app.task('觉醒选层', setup).submit()
        app.run(interval=0, raise_on_failure=True)

    assert [frame for frame, _ in device.actions] == ['top', 'floor']
    assert device.actions[-1][1] == correct
    swiped, clicked = sorted(device.acted)
    assert clicked - swiped == frames_to_select


@pytest.mark.parametrize('spec',REGISTRY)
def test_yield_only_on_recoverable_challenge_page(spec):
    settings=getattr(Settings(),spec.key)
    handler=BattleHandler(spec,settings)
    device=FakeDevice([Frame('page',evidence(*[(spec.group,key) for key in spec.challenges]))],'page')
    context=ExecutionContext('safe')
    context.state['battle']=BattleRun(phase=Phase.SAFE)
    tick=Tick(device,device.screenshot(),context)
    assert handler(tick) is (YIELD if spec.preemptible else CONTINUE)
    assert not device.actions


def test_prepare_must_remain_visible(fake_clock):
    device=FakeDevice([Frame('visible',evidence(('准备','准备'))),Frame('gone')],'visible',fake_clock)
    context=ExecutionContext('prepare')
    state=StableButton()
    assert prepare_step(Tick(device,device.screenshot(),context),state,1200)
    device.current='gone'
    assert not prepare_step(Tick(device,device.screenshot(),context),state,1200)
    device.current='visible'
    assert prepare_step(Tick(device,device.screenshot(),context),state,1200)
    assert not device.actions
    for _ in range(3):
        prepare_step(Tick(device,device.screenshot(),context),state,1200)
    assert len(device.actions)==1


def test_swipe_preserves_endpoints_and_screen_bounds():
    interpolate=human_path(random.Random(7))
    points=interpolate([(160,650),(160,185)])
    assert points[0]==(160,650) and points[-1]==(160,185)
    assert all(0<=x<1280 and 0<=y<720 for x,y in points)
    assert len({x for x,y in points})>1
