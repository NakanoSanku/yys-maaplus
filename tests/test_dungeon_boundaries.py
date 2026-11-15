from dataclasses import replace
from maaplus import App, DONE, script
from yys.settings import Settings
from yys.steps.observed import transition
from yys.steps.dungeon_battle import fight
from yys.steps.dungeon_setup import challenge
from yys.steps.settlement import Outcome
from yys.ui import locator, any_hit
from yys.guards import register_guards
from .fakes import Frame, FakeDevice, evidence


def test_moving_list_target_requires_two_stable_observations(fake_clock):
    target = locator('副本组队','魂十')
    frames = [Frame('first',{id(target):(100,100,30,40)},after_captures=(1,'moving')),
              Frame('moving',{id(target):(100,200,30,40)},after_captures=(1,'still')),
              Frame('still',{id(target):(100,300,30,40)},'done'),
              Frame('done',evidence(('副本组队','魂十层')))]
    device = FakeDevice(frames,'first',fake_clock)
    @script
    def run(s):
        assert (yield from transition(s,'副本组队','魂十',lambda tick:any_hit(tick,'副本组队',('魂十层',))))
        return DONE
    with App.from_runtime(device) as app:
        app.task('stable',run).submit()
        app.run(interval=0,raise_on_failure=True)
    assert device.actions == [('still',(100,300,30,40))]


def test_unchanged_challenge_is_retried_exactly_six_times(fake_clock):
    device = FakeDevice([Frame('page',evidence(('秘闻副本','秘闻挑战')))],'page',fake_clock)
    results = []
    @script
    def run(s):
        results.append((yield from fight(s,Settings().secret,
            page=lambda tick:any_hit(tick,'秘闻副本',('秘闻挑战',)),
            start=lambda session:challenge(session,'秘闻副本',('秘闻挑战',)),success=('竞速结算',))))
        return DONE
    with App.from_runtime(device) as app:
        app.task('retry',run).submit()
        app.run(interval=0,raise_on_failure=True)
    assert len(device.actions) == 6
    assert results[0].outcome is Outcome.NONE
    assert results[0].attempts == 6
    assert 'unchanged' in results[0].reason


def test_default_invite_after_battle_is_owned_by_global_guard(fake_clock):
    base = Settings()
    settings = replace(base,team=replace(base.team,role='leader',auto_invite=True))
    frames = [Frame('battle',after_captures=(1,'prompt')),
              Frame('prompt',evidence(('结算','guards/默认邀请'), ('副本组队','默认邀请'),
                    ('副本组队','组队确认'), ('副本组队','不再提醒')),'checked'),
              Frame('checked',evidence(('副本组队','组队确认')),'done'),Frame('done')]
    device = FakeDevice(frames,'battle',fake_clock)
    def handler(tick):
        tick.state['battle_phase'] = 'BATTLE'
        return DONE if device.current == 'done' else None
    # Native handlers require an explicit result, unlike scripts.
    from maaplus import CONTINUE
    def run(tick):
        result = handler(tick)
        return result or CONTINUE
    with App.from_runtime(device) as app:
        register_guards(app,settings)
        app.task('组队战斗',run).submit()
        app.run(interval=0,raise_on_failure=True)
    assert [name for name,_ in device.actions] == ['prompt','checked']
