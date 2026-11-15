from dataclasses import replace
import random
import pytest
from maaplus import App, CONTINUE, ExecutionContext, TaskStatus, Tick, YIELD
from yys.guards import register_guards
from yys.handlers.battle import BattleHandler, BattleRun, Phase
from yys.interaction import human_path
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.steps.common import StableButton, prepare_step
from yys.tasks import REGISTRY, register_tasks
from yys.ui.live import LiveUI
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
        clicks=1
    elif key=='spirit':
        base.update(evidence(('御灵','选择御灵三层'),('御灵','御灵三层_已选择')))
        base[id(LiveUI.spirit_title)] = (158, 23, 57, 30)
        clicks=2
    else:
        base.update(evidence(('觉醒副本','觉醒挑战界面')))
        clicks=3  # two swipes and one level-area click
    frames=[]
    for i in range(2):
        for j in range(clicks):
            frames.append(Frame(f'setup{i}_{j}',dict(base), f'setup{i}_{j+1}' if j<clicks-1 else f'ready{i}'))
        frames.append(Frame(f'ready{i}',dict(base),f'prepare{i}'))
        frames.append(Frame(f'prepare{i}',evidence(('准备','准备')),f'battle{i}'))
        frames.append(Frame(f'battle{i}',evidence(('准备','检测在战斗场景')),after_captures=(2,f'result{i}')))
        frames.append(Frame(f'result{i}',evidence(('结算','settlements/'+spec.success[0])), 'setup1_0' if i==0 else 'end'))
    frames.append(Frame('end',dict(base)))
    device=FakeDevice(frames,'setup0_0',fake_clock)
    with App.from_runtime(device,navigator=create_navigator(settings)) as app:
        register_guards(app,settings)
        handle,handler=register_tasks(app,settings)[key]
        handle.submit()
        app.run(interval=0,max_duration=5000,raise_on_failure=True)
        assert handle.status is TaskStatus.DONE
        assert handler.completed==2
        assert device.current=='end'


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
