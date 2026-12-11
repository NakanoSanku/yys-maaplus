from dataclasses import replace
import random
import pytest
from maaplus import App, CONTINUE, ExecutionContext, TaskStatus, Tick, YIELD
from yys.guards import register_guards
from yys.handlers.awakening import AwakeningHandler
from yys.handlers.battle import BattleFailed, BattleHandler, BattleRun, Phase
from yys.handlers.common import Status
from yys.handlers.sougenbi import SougenbiHandler, TICKET_MARKERS
from yys.handlers.spirit import SpiritHandler
from yys.bootstrap import human_path
from yys.navigation import create_navigator
from yys.settings import Settings
from yys.steps import StableButton, prepare_step
from yys.tasks import REGISTRY, register_tasks
from yys.ui import namespace
from yys.ui.live import LiveUI
from yys.ui.screens.awakening.awakening_challenge import AwakeningChallengeUI, KIRIN_TABS
from yys.ui.screens.soul.sougenbi_challenge import SougenbiChallengeUI
from yys.ui.screens.spirit.spirit_challenge import SPIRIT_TABS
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
        setup_clicks = (2, 0)
    elif key=='spirit':
        base.update(evidence(('御灵', '选择御灵三层'), ('spirit_challenge', '暗白藏主已选')))
        base[id(LiveUI.spirit_title)] = (158, 23, 57, 30)
        setup_clicks = (2, 0)
    else:
        base.update(evidence(('觉醒副本', '觉醒挑战界面'), ('awakening_challenge', '火麒麟已选')))
        setup_clicks = (3, 0)  # scroll to the floor, then retry one missed selection
        floor = {id(AwakeningChallengeUI.层数列表): {'box': (127, 628, 75, 38), 'text': '拾层'}}
    ready = dict(base)
    if key == 'sougenbi':
        ready.update(evidence(('sougenbi_challenge', '痴之阵已选')))
    elif key == 'spirit':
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
        if key == 'sougenbi':
            formation_button = namespace('业原火').CLICK_AREAS['选择痴之阵']
            assert [frame for frame, area in device.actions if area == formation_button] == ['setup0_0', 'setup0_1']
        elif key == 'spirit':
            floor_button = namespace('御灵').CLICK_AREAS['选择御灵三层']
            assert [frame for frame, area in device.actions if area == floor_button] == ['setup0_0', 'setup0_1']
        elif key == 'awakening':
            assert [frame for frame, area in device.actions if area == (127, 628, 75, 38)] == ['setup0_1', 'setup0_2']


@pytest.mark.parametrize(('motion', 'frames_to_select'), [('steady', 2), ('moving', 3), ('late', 6), ('slow_capture', 2)])
def test_awakening_waits_for_a_settled_floor_after_scrolling(fake_clock, motion, frames_to_select):
    from maaplus import script

    class IntervalDevice(FakeDevice):
        def screenshot(self):
            previous = self.clock[0]
            image = super().screenshot()
            self.clock[0] = previous + (1.2 if motion == 'slow_capture' else 0.3)
            return image

    spec = next(spec for spec in REGISTRY if spec.key == 'awakening')
    handler = AwakeningHandler(spec, replace(Settings().awakening, difficulty=10))
    page = evidence(('觉醒副本', '觉醒挑战界面'), ('awakening_challenge', '火麒麟已选'))
    floor_key = id(AwakeningChallengeUI.层数列表)
    correct = (127, 628, 75, 38)
    stationary = page | {floor_key: {'box': correct, 'text': '拾层'}}
    moving = page | {floor_key: {'box': (127, 560, 75, 38), 'text': '拾层'}}
    device = IntervalDevice([
        Frame('top', page, 'floor' if motion in ('steady', 'slow_capture') else motion),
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


@pytest.mark.parametrize(('lock_marker', 'next_phase'), [('觉醒阵容上锁', Phase.STARTING), ('觉醒阵容解锁', Phase.LOCK)])
def test_awakening_checks_lock_on_the_confirmed_floor_frame(fake_clock, lock_marker, next_phase):
    spec = next(spec for spec in REGISTRY if spec.key == 'awakening')
    handler = AwakeningHandler(spec, Settings().awakening)
    challenge = evidence(('觉醒副本', '觉醒挑战界面'), ('觉醒副本', '觉醒挑战按钮'), ('觉醒副本', lock_marker))
    challenge.update(evidence(('awakening_challenge', '火麒麟已选')))
    challenge[id(AwakeningChallengeUI.层数列表)] = {'box': (127, 628, 75, 38), 'text': '拾层'}
    challenge[id(AwakeningChallengeUI.选中层数色带)] = (187, 630, 25, 25)
    device = FakeDevice([Frame('challenge', challenge)], 'challenge', fake_clock)
    tick = Tick(device, device.screenshot())

    assert handler(tick) is CONTINUE
    assert tick.state['battle'].phase is next_phase
    assert len(device.actions) == 1


def test_spirit_confirms_the_configured_boss_and_floor_before_fighting(fake_clock):
    defaults = Settings()
    settings = replace(defaults, spirit=replace(defaults.spirit, boss='暗黑豹', difficulty=2, times=1))
    base = evidence(('御灵', '御灵挑战按钮'), ('御灵', '御灵阵容上锁'), ('御灵', '选择御灵二层'))
    base[id(LiveUI.spirit_title)] = (158, 23, 57, 30)
    white = base | evidence(('spirit_challenge', '暗白藏主已选'), ('spirit_challenge', '二层选中底纹'))
    leopard = base | evidence(('spirit_challenge', '暗黑豹已选'), ('御灵', '御灵三层_已选择'))
    ready = base | evidence(('spirit_challenge', '暗黑豹已选'), ('spirit_challenge', '二层选中底纹'))
    device = FakeDevice([
        Frame('white', white, 'leopard'), Frame('leopard', leopard, 'ready'),
        Frame('ready', ready, 'battle'),
        Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'result')),
        Frame('result', evidence(('结算', 'settlements/御灵胜利结算')), 'end'),
        Frame('end', ready),
    ], 'white', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['spirit']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert handler.completed == 1
    assert handler.last_run.confirmed_challenge == {'boss': '暗黑豹', 'difficulty': 2}
    assert device.actions[:2] == [('white', SPIRIT_TABS['暗黑豹']),
                                  ('leopard', namespace('御灵').CLICK_AREAS['选择御灵二层'])]
    assert [frame for frame, _ in device.actions] == ['white', 'leopard', 'ready', 'result']


def test_spirit_recovers_a_changed_boss_and_floor_after_locking(fake_clock):
    spec = next(spec for spec in REGISTRY if spec.key == 'spirit')
    handler = SpiritHandler(spec, replace(Settings().spirit, boss='暗黑豹', difficulty=2, times=1), None)
    page = evidence(('御灵', '御灵挑战按钮'), ('御灵', '选择御灵二层'))
    page[id(LiveUI.spirit_title)] = (158, 23, 57, 30)
    locked = evidence(('御灵', '御灵阵容上锁'))
    leopard = evidence(('spirit_challenge', '暗黑豹已选'))
    second = evidence(('spirit_challenge', '二层选中底纹'))
    third = evidence(('御灵', '御灵三层_已选择'))
    ready = page | locked | leopard | second
    device = FakeDevice([
        Frame('unlocked', page | leopard | second | evidence(('御灵', '御灵阵容解锁')), 'drifted'),
        Frame('drifted', page | locked | third | evidence(('spirit_challenge', '暗白藏主已选')), 'leopard-three'),
        Frame('leopard-three', page | locked | leopard | third, 'recovered'),
        Frame('recovered', ready, 'battle'),
        Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'result')),
        Frame('result', evidence(('结算', 'settlements/御灵胜利结算')), 'end'),
        Frame('end', ready),
    ], 'unlocked', fake_clock)
    with App.from_runtime(device) as app:
        handle = app.task(spec.name, handler, retries=0)
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert handle.status is TaskStatus.DONE and handler.completed == 1
    assert [frame for frame, _ in device.actions] == ['unlocked', 'drifted', 'leopard-three', 'recovered', 'result']
    assert device.actions[1:3] == [('drifted', SPIRIT_TABS['暗黑豹']),
                                   ('leopard-three', namespace('御灵').CLICK_AREAS['选择御灵二层'])]


@pytest.mark.parametrize('has_title', [False, True])
def test_spirit_requires_its_challenge_title_and_a_unique_floor_before_starting(fake_clock, has_title):
    spec = next(spec for spec in REGISTRY if spec.key == 'spirit')
    handler = SpiritHandler(spec, replace(Settings().spirit, boss='暗黑豹', difficulty=2), None)
    page = evidence(('御灵', '御灵挑战按钮'), ('spirit_challenge', '暗黑豹已选'),
                    ('spirit_challenge', '二层选中底纹'))
    if has_title:
        page[id(LiveUI.spirit_title)] = (158, 23, 57, 30)
        page.update(evidence(('御灵', '御灵三层_已选择')))
    device = FakeDevice([Frame('unsafe-to-start', page)], 'unsafe-to-start', fake_clock)
    context = ExecutionContext(spec.name, started_monotonic=fake_clock[0])
    context.state['battle'] = run = BattleRun(phase=Phase.START, retried_selection=True)
    assert handler(Tick(device, device.screenshot(), context)) is CONTINUE
    assert run.phase is (Phase.CLEANUP if has_title else Phase.START)
    assert not device.actions


def test_awakening_confirms_kirin_before_challenge_even_if_the_floor_already_matches(fake_clock):
    spec = next(spec for spec in REGISTRY if spec.key == 'awakening')
    settings = replace(Settings().awakening, kirin='水麒麟', difficulty=9, times=1)
    base = evidence(('觉醒副本', '觉醒挑战界面'), ('觉醒副本', '觉醒阵容上锁'), ('觉醒副本', '觉醒挑战按钮'))
    base[id(AwakeningChallengeUI.层数列表)] = {'box': (127, 526, 75, 38), 'text': '玖层'}
    base[id(AwakeningChallengeUI.选中层数色带)] = (187, 527, 25, 25)
    fire = base | evidence(('awakening_challenge', '火麒麟已选'))
    water = base | evidence(('awakening_challenge', '水麒麟已选'))
    device = FakeDevice([Frame('fire', fire, 'ignored'), Frame('ignored', fire, 'water'), Frame('water', water)],
                        'fire', fake_clock)
    handler = AwakeningHandler(spec, settings)
    context = ExecutionContext(spec.name, started_monotonic=fake_clock[0])
    for _ in range(15):
        tick = Tick(device, device.screenshot(), context)
        assert handler(tick) is CONTINUE
        if tick.state['battle'].phase is Phase.STARTING:
            break
    assert device.actions[:2] == [('fire', KIRIN_TABS['水麒麟']), ('ignored', KIRIN_TABS['水麒麟'])]
    assert [frame for frame, _ in device.actions] == ['fire', 'ignored', 'water']


@pytest.mark.parametrize('changed', ['kirin', 'floor'])
@pytest.mark.parametrize('difficulty', [0, 9], ids=['current', 'fixed'])
def test_awakening_reconfirms_selection_after_the_preset_changes_the_page(fake_clock, monkeypatch, changed, difficulty):
    from yys.ui import locator

    monkeypatch.setattr('yys.handlers.battle.optional_step', lambda *_args, **_kwargs: True)
    spec = next(spec for spec in REGISTRY if spec.key == 'awakening')
    settings = replace(Settings().awakening, kirin='雷麒麟', difficulty=difficulty, preset_enabled=True, times=1)
    handler = AwakeningHandler(spec, settings)
    row, drum = (127, 526, 75, 38), (1148, 606, 74, 50)
    floor_key = id(AwakeningChallengeUI.层数列表)
    band = id(AwakeningChallengeUI.选中层数色带)
    page = evidence(('觉醒副本', '觉醒挑战界面'), ('觉醒副本', '觉醒阵容上锁')) | {
        id(locator('觉醒副本', '觉醒挑战按钮')): drum, floor_key: {'box': row, 'text': '玖层'},
    }
    correct = page | evidence(('awakening_challenge', '雷麒麟已选')) | {band: (187, 531, 25, 25)}
    wrong = (page | evidence(('awakening_challenge', '风麒麟已选')) | {band: correct[band]} if changed == 'kirin'
             else correct | {band: (187, 632, 25, 25)})
    setup_frames = 3 if difficulty == 0 else 2
    device = FakeDevice([
        Frame('ready', correct, after_captures=(setup_frames, 'changed')),
        Frame('changed', wrong, 'corrected'), Frame('corrected', correct, 'battle'),
        Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'reward')),
        Frame('reward', evidence(('结算', 'settlements/觉醒副本结算')), 'end'), Frame('end', correct),
    ], 'ready', fake_clock)

    with App.from_runtime(device) as app:
        handle = app.task(spec.name, handler, retries=0)
        handle.submit()
        app.run(interval=0, raise_on_failure=True)

    expected_repair = KIRIN_TABS['雷麒麟'] if changed == 'kirin' else row
    assert device.actions[:2] == [('changed', expected_repair), ('corrected', drum)]
    assert handle.status is TaskStatus.DONE and handler.completed == 1
    assert handler.last_run.current_floor == (9 if difficulty == 0 else None)
    assert handler.last_run.confirmed_challenge == {'kirin': '雷麒麟', 'difficulty': 9, 'team_preset': settings.preset}


@pytest.mark.parametrize('mode', ['transient', 'offscreen', 'bottom_edge', 'top_edge', 'moving_edge', 'ambiguous'])
def test_awakening_reads_current_floor_before_the_first_challenge(fake_clock, mode):
    from yys.ui import locator

    spec = next(spec for spec in REGISTRY if spec.key == 'awakening')
    handler = AwakeningHandler(spec, replace(Settings().awakening, kirin='水麒麟', difficulty=0, times=1))
    page = evidence(('觉醒副本', '觉醒挑战界面'), ('觉醒副本', '觉醒阵容上锁'), ('awakening_challenge', '水麒麟已选'))
    drum = (1148, 606, 74, 50)
    page[id(locator('觉醒副本', '觉醒挑战按钮'))] = drum
    floor_key = id(AwakeningChallengeUI.层数列表)
    band = id(AwakeningChallengeUI.选中层数色带)
    first = {'text': '壹层', 'box': (127, 110, 75, 38)}
    target = 9 if mode == 'top_edge' else 3
    displayed = {'text': '玖层' if target == 9 else '叁层', 'box': (127, 530 if target == 9 else 320, 75, 38)}
    moving = page | {floor_key: first, band: (187, 117, 25, 25)}
    stable = page | {floor_key: displayed, band: (187, displayed['box'][1] + 7, 25, 25)}
    # Both labels appear within the highlight during an ambiguous transition.
    ambiguity = page | {floor_key: {'results': [displayed, {'text': '贰层', 'box': (127, 315, 75, 38)}]},
                        band: stable[band]}
    offscreen = page | {floor_key: {'text': '拾层', 'box': (127, 620, 75, 38)}}

    def edge(first_label, second_label, y):
        return page | {floor_key: {'results': [
            {'text': first_label, 'box': (127, y, 75, 38)},
            {'text': second_label, 'box': (127, y + 105, 75, 38)},
        ]}}

    device = FakeDevice([
        Frame('transient', moving, after_captures=(1, 'steady')), Frame('offscreen', offscreen, 'steady'),
        Frame('bottom_edge', edge('玖层', '拾层', 515), 'steady'), Frame('top_edge', edge('壹层', '贰层', 110), 'steady'),
        Frame('moving_edge', edge('玖层', '拾层', 515), after_captures=(1, 'shifted_edge')),
        Frame('shifted_edge', edge('玖层', '拾层', 541), after_captures=(1, 'steady')),
        Frame('steady', stable, 'battle'), Frame('ambiguous', ambiguity),
        Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(1, 'reward')),
        Frame('reward', evidence(('结算', 'settlements/觉醒副本结算')), 'end'), Frame('end', stable),
    ], mode, fake_clock)

    with App.from_runtime(device) as app:
        handle = app.task(spec.name, handler, retries=0)
        handle.submit()
        app.run(interval=0, raise_on_failure=mode != 'ambiguous')
        if mode != 'ambiguous':
            assert handle.status is TaskStatus.DONE and handler.completed == 1
            assert handler.last_run.current_floor == target
            assert handler.last_run.confirmed_challenge == {'kirin': '水麒麟', 'difficulty': target}
            if mode in ('offscreen', 'top_edge', 'bottom_edge'):
                swipe = ((160, 650), (160, 185)) if mode == 'top_edge' else ((160, 185), (160, 650))
                assert device.actions[:2] == [(mode, swipe), ('steady', drum)]
                assert min(device.acted) >= 9 if mode == 'offscreen' else min(device.acted) == 2
            else:
                assert device.actions[0] == ('steady', drum)
                assert min(device.acted) == (4 if mode == 'moving_edge' else 3)
        else:
            assert '未确认「水麒麟」当前选中的层数' in str(handle.failure.error)
            assert not device.actions
            assert handler.last_run.confirmed_challenge is None


def test_awakening_stops_when_the_challenge_page_still_has_an_ambiguous_kirin_after_repair(fake_clock):
    spec = next(spec for spec in REGISTRY if spec.key == 'awakening')
    handler = AwakeningHandler(spec, Settings().awakening)
    page = evidence(('觉醒副本', '觉醒挑战界面'), ('觉醒副本', '觉醒挑战按钮'),
                    ('awakening_challenge', '火麒麟已选'), ('awakening_challenge', '水麒麟已选'))
    device = FakeDevice([Frame('ambiguous', page)], 'ambiguous', fake_clock)
    context = ExecutionContext(spec.name, started_monotonic=fake_clock[0])
    context.state['battle'] = run = BattleRun(phase=Phase.START, retried_selection=True)
    assert handler(Tick(device, device.screenshot(), context)) is CONTINUE
    assert run.phase is Phase.CLEANUP
    with pytest.raises(BattleFailed, match='开打前未确认「火麒麟 · 10 层」'):
        handler(Tick(device, device.screenshot(), context))
    assert not device.actions and handler.completed == 0


def test_sougenbi_skips_on_the_ticket_notice_without_retrying_the_challenge(fake_clock):
    spec = next(spec for spec in REGISTRY if spec.key == 'sougenbi')
    settings = replace(Settings().sougenbi, formation='贪之阵')
    handler = SougenbiHandler(spec, settings)
    challenge = evidence(('业原火', '业原火挑战'), ('sougenbi_challenge', '贪之阵已选'))
    notice = challenge | evidence(('sougenbi_challenge', '挑战券不足'))
    device = FakeDevice([Frame('ready', challenge, 'notice'), Frame('notice', notice)], 'ready', fake_clock)
    with App.from_runtime(device) as app:
        def battle(tick):
            tick.state.setdefault('battle', BattleRun(phase=Phase.START, since=0))
            return handler(tick)

        handle = app.task(spec.name, battle, retries=0)
        handle.submit()
        app.run(interval=0)
        assert handle.status is TaskStatus.DONE and handler.result.status is Status.SKIPPED
        assert handler.result.reason == '业原火「贪之阵」挑战券不足'
    assert device.actions == [('ready', namespace('业原火').CLICK_AREAS['业原火挑战'])]
    assert handler.last_run.confirmed_challenge is None


def test_sougenbi_prechecks_the_requested_ticket_before_preset_or_buffs(fake_clock):
    markers = evidence(('业原火', '业原火挑战'), ('业原火', '业原火式神录'), ('sougenbi_challenge', '痴之阵已选'))
    markers[id(TICKET_MARKERS['贪之阵'])] = {'text': '0'}
    markers[id(TICKET_MARKERS['痴之阵'])] = {'text': '63'}
    device = FakeDevice([Frame('chi', markers)], 'chi', fake_clock)
    defaults = Settings()
    config = replace(defaults.sougenbi, formation='贪之阵', preset_enabled=True, buffs=('御魂加成',), times=3)
    settings = replace(defaults, sougenbi=config)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['sougenbi']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert handle.status is TaskStatus.DONE and handler.completed == 0
    assert handler.result.status is Status.SKIPPED
    assert handler.result.details == {'completed': 0, 'target': 3, 'ticket_stock': {'贪之阵': 0}}
    assert device.captures == 2 and device.actions == []


def test_sougenbi_does_not_confirm_a_single_zero_and_keeps_wins_on_depletion(fake_clock):
    base = evidence(('业原火', '业原火挑战'), ('业原火', '业原火式神录'), ('业原火', '业原火上锁'),
                    ('sougenbi_challenge', '痴之阵已选'))
    count = id(TICKET_MARKERS['痴之阵'])
    zero = {**base, count: {'text': '0'}}
    device = FakeDevice([
        Frame('transient-zero', zero, after_captures=(1, 'ready')),
        Frame('ready', {**base, count: {'text': '1'}}, 'battle'),
        Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(1, 'reward')),
        Frame('reward', evidence(('结算', 'settlements/业原火胜利结算')), 'depleted'),
        Frame('depleted', zero),
    ], 'transient-zero', fake_clock)
    defaults = Settings()
    settings = replace(defaults, sougenbi=replace(defaults.sougenbi, times=2))
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_tasks(app, settings)['sougenbi']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert handle.status is TaskStatus.DONE and handler.completed == 1
    assert handler.result.status is Status.COMPLETED
    assert handler.result.details['completed'] == 1 and handler.result.details['target'] == 2
    assert [name for name, _ in device.actions] == ['ready', 'reward']


@pytest.mark.parametrize('drifts_again', [False, True])
def test_sougenbi_rechecks_formation_after_locking_before_spending_a_ticket(fake_clock, drifts_again):
    spec = next(spec for spec in REGISTRY if spec.key == 'sougenbi')
    handler = SougenbiHandler(spec, replace(Settings().sougenbi, formation='嗔之阵', times=1))
    challenge = evidence(('业原火', '业原火挑战'), ('业原火', '业原火式神录'), ('业原火', '选择嗔之阵'))
    locked = evidence(('业原火', '业原火上锁'))
    unlocked = evidence(('业原火', '业原火解锁'))
    expected = evidence(('sougenbi_challenge', '嗔之阵已选'))
    wrong = evidence(('sougenbi_challenge', '痴之阵已选'))
    controls = unlocked if drifts_again else locked
    device = FakeDevice([
        Frame('before-lock', challenge | expected | unlocked, 'other-formation'),
        Frame('other-formation', challenge | wrong | locked, 'reselected'),
        Frame('reselected', challenge | expected | controls, 'ambiguous' if drifts_again else 'battle'),
        Frame('ambiguous', challenge | wrong | expected | locked),
        Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'win')),
        Frame('win', evidence(('结算', 'settlements/业原火胜利结算')), 'end'),
        Frame('end', challenge | expected | locked),
    ], 'before-lock', fake_clock)

    with App.from_runtime(device) as app:
        handle = app.task(spec.name, handler, retries=0)
        handle.submit()
        app.run(interval=0)

    areas = namespace('业原火').CLICK_AREAS
    assert device.actions[:2] == [('before-lock', (10, 20, 30, 40)), ('other-formation', areas['选择嗔之阵'])]
    starts = [frame for frame, area in device.actions if area == areas['业原火挑战']]
    if drifts_again:
        assert isinstance(handle.failure.error, BattleFailed)
        assert str(handle.failure.error) == '开打前未确认「嗔之阵」'
        assert starts == [] and handler.completed == 0
        assert handler.last_run.confirmed_challenge is None
    else:
        assert starts == ['reselected']
        assert handle.status is TaskStatus.DONE and handler.completed == 1
        assert handler.last_run.confirmed_challenge == {'formation': '嗔之阵'}


def test_sougenbi_reenters_once_when_formation_lock_controls_are_missing(fake_clock):
    from maaplus import script

    settings = Settings()
    spec = next(spec for spec in REGISTRY if spec.key == 'sougenbi')
    navigator = create_navigator(settings)
    handler = SougenbiHandler(spec, settings.sougenbi, navigator)
    title = evidence(('业原火', '业原火式神录'))
    device = FakeDevice([
        Frame('missing', title | evidence(('业原火', '业原火返回')), 'explore'),
        Frame('explore', evidence(('加成管理', '探索主界面加成'), ('业原火', '御魂入口')), 'soul'),
        Frame('soul', evidence(('业原火', '御魂选择界面')), 'restored'),
        Frame('restored', title | evidence(('业原火', '业原火上锁'), ('sougenbi_challenge', '痴之阵已选'))),
    ], 'missing', fake_clock)

    @script
    def setup(session):
        run = session.tick.state['battle'] = BattleRun(preset_applied=True)
        session.tick.state['preset_application'] = {'done': True}
        yield from handler.configure_challenge(session)
        assert session.tick.image['frame'] == 'restored'
        assert not run.preset_applied and 'preset_application' not in session.tick.state

    with App.from_runtime(device, navigator=navigator) as app:
        handle = app.task('检查业原火阵容', setup)
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handle.status is TaskStatus.DONE

    assert [frame for frame, _ in device.actions] == ['missing', 'explore', 'soul']


@pytest.mark.parametrize('spec', REGISTRY)
def test_yield_on_the_frame_confirming_return_to_the_challenge_page(spec):
    settings = replace(getattr(Settings(), spec.key), times=2)
    handler = BattleHandler(spec, settings)
    page = evidence(*[(spec.group,key) for key in spec.challenges])
    if spec.key == 'spirit':
        page[id(LiveUI.spirit_title)] = (158, 23, 57, 30)
    device = FakeDevice([Frame('transition'), Frame('page', page)], 'transition')
    context = ExecutionContext(spec.name)
    context.state['battle'] = run = BattleRun(phase=Phase.SETTLEMENT, preset_applied=True)
    assert handler(Tick(device, device.screenshot(), context)) is CONTINUE
    assert run.phase is Phase.SETTLEMENT and run.completed == 0
    device.current = 'page'
    tick = Tick(device, device.screenshot(), context)
    assert handler(tick) is (YIELD if spec.preemptible else CONTINUE)
    assert run.phase is Phase.CONFIGURE and run.completed == 1 and run.preset_applied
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
