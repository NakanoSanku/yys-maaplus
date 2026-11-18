from dataclasses import replace
from maaplus import App, DONE
from yys.settings import Settings, ScrollSettings, DailySettings
from yys.navigation import create_navigator
from yys.tasks import register_tasks
from yys.guards import register_guards
from yys.handlers.scroll import ScrollQueue
from yys.handlers.daily import DailyQueue
from yys.persistence import Journal
from yys.persistence import RefreshCooldown
from .fakes import Frame, FakeDevice, evidence


def test_scroll_real_tasks_explore_personal_guild_order(fake_clock, monkeypatch):
    monkeypatch.setattr(RefreshCooldown, 'read', lambda self: 0)
    settings = Settings()
    settings = replace(settings, exploration=replace(settings.exploration, times=1),
                       scroll=ScrollSettings(times=1, exploration_times=1, personal_times=1, guild=True))
    map_hits = evidence(('探索','探索界面'), ('探索','式神录'), ('探索','探索阵容上锁'), ('探索','探索退出按钮'))
    chapter = evidence(('探索','探索按钮'), ('探索','探索退出按钮'))
    frames = [Frame('map', {**map_hits, **evidence(('探索','大怪'))}, 'battle'),
              Frame('battle', evidence(('准备','检测在战斗场景')), after_captures=(2,'reward')),
              Frame('reward', evidence(('结算','settlements/探索结算')), 'return'),
              Frame('return', map_hits, 'confirm'),
              Frame('confirm', evidence(('探索','探索退出战斗'), ('探索','探索_退出确认')), 'chapter'),
              Frame('chapter', chapter, 'explore'),
              Frame('explore', evidence(('加成管理','探索主界面加成'), ('进入突破界面','结界突破')), 'personal'),
              Frame('personal', evidence(('个人突破','达摩'), ('进入突破界面','个人突破'),
                    ('个人突破','突破无票'), ('进入突破界面','寮突')), 'guild'),
              Frame('guild', evidence(('进入突破界面','寮突一'), ('寮突','寮突一'), ('寮突','击败无次数')))]
    device = FakeDevice(frames,'map',fake_clock)
    with App.from_runtime(device,navigator=create_navigator(settings)) as app:
        register_guards(app,settings)
        tasks = register_tasks(app,settings)
        result = ScrollQueue(settings.scroll).run(app,tasks,interval=0)
    assert result['completed_rounds'] == 1
    assert [item['task'] for item in result['results']] == ['exploration','personal','guild']
    assert [item['completed'] for item in result['results']] == [1,0,0]
    assert device.current == 'guild'


def test_scroll_random_rest_runs_as_guarded_app_script(fake_clock):
    from types import SimpleNamespace
    class Random:
        def randint(self, low, high):
            return low
        def random(self):
            return .2
    device = FakeDevice([Frame('idle')], 'idle', fake_clock)
    with App.from_runtime(device) as app:
        tasks = {}
        for key in ('exploration','personal'):
            handler = SimpleNamespace(completed=1)
            tasks[key] = (app.task(key,lambda tick: DONE),handler)
        result = ScrollQueue(ScrollSettings(times=5),rng=Random()).run(app,tasks,interval=0)
    assert result['completed_rounds'] == 5
    assert device.captures >= 240  # 120 seconds through fake script clock, no wall sleep
    assert not device.actions


def test_daily_digui_no_slots_is_real_flow_and_journal_resume(fake_clock, monkeypatch, tmp_path):
    monkeypatch.setattr('yys.handlers.digui.challenge_hour',lambda: True)
    home = evidence(('地域鬼王', '筛选'), ('地域鬼王', '今日挑战'))
    full = home | evidence(('digui_filter', '今日挑战栏已展开'), ('digui_filter', '第三位需一万声望'),
                           ('地域鬼王', '返回庭院'))
    frames = [Frame('home', home, 'full'), Frame('full', full, 'courtyard'),
              Frame('courtyard', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames,'home',fake_clock)
    settings = Settings()
    queue = DailyQueue(DailySettings(order=('digui',)),Journal('daily',tmp_path))
    with App.from_runtime(device,navigator=create_navigator(settings)) as app:
        tasks = register_tasks(app,settings)
        state = queue.run(app,tasks,interval=0,day='2026-11-13')
        outcome = state['results']['digui']
        assert outcome['status'] == 'skipped'
        assert outcome['reason'] == '今日可用挑战位已用完，第三个挑战位需 10000 声望'
        assert outcome['details'] == {'completed': 0, 'target': 0, 'remaining': 0, 'attacks': 0}
        before = device.actions.copy()
        queue.run(app,tasks,interval=0,day='2026-11-13')
        assert device.actions == before
