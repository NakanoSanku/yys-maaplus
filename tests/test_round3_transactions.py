from dataclasses import replace
from types import SimpleNamespace
from datetime import datetime
import pytest
from maaplus import App, TaskStatus
from yys.flows.common import FlowResult, Status
from yys.flows.shop import WeeklyShopFlow
from yys.flows.foster import schedule
from yys.persistence import Journal, FosterDeadline
from yys.navigation import create_navigator
from yys.settings import Settings
from .fakes import FakeDevice, Frame, evidence


def purchase_frames():
    return [Frame('page', evidence(('每周商店', '特殊')), 'product'),
            Frame('product', evidence(('每周商店', '特殊'), ('每周商店', '御灵门票')), 'all'),
            Frame('all', evidence(('每周商店', '全买'), ('每周商店', '金币购买')), 'buy'),
            Frame('buy', evidence(('每周商店', '全买'), ('每周商店', '金币购买')), 'reward'),
            Frame('reward', evidence(('每周商店', '获得奖励')), 'grocery'),
            Frame('grocery', evidence(('每周商店', '特殊'), ('每周商店', '一键返回')), 'shop'),
            Frame('shop', evidence(('商店购买', '礼包屋'), ('商店购买', '返回')), 'home'),
            Frame('home', evidence(('庭院灯笼', '加成')))]


def test_purchase_commits_only_after_reward_and_journals_before_buy(fake_clock, tmp_path):
    settings = Settings()
    config = replace(settings.weekly_shop, read_only=False, pages=('特殊',))
    journal = Journal('shop', tmp_path)
    frames = purchase_frames()
    device = FakeDevice(frames, 'page', fake_clock)
    original = device.click_area

    def checked(area, **kwargs):
        if device.current == 'buy':
            assert list(journal.read().values()) == ['intent: outcome unknown']
        return original(area, **kwargs)

    device.click_area = checked
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handler = WeeklyShopFlow(config, app.navigator, journal)
        app.task('shop', handler).submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.details['products'][0]['status'] == 'purchased'
    assert list(journal.read().values()) == ['purchased']
    assert len([action for action in device.actions if action[0] == 'buy']) == 1


def test_purchase_missing_reward_retains_intent_and_does_not_repeat(fake_clock, tmp_path):
    settings = Settings()
    config = replace(settings.weekly_shop, read_only=False, pages=('特殊',), wait_timeout_ms=4000)
    journal = Journal('shop', tmp_path)
    frames = purchase_frames()
    frames[3].next_click = None
    device = FakeDevice(frames, 'page', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        app.task('shop', WeeklyShopFlow(config, app.navigator, journal)).submit()
        with pytest.raises(RuntimeError, match='Purchase outcome unknown'):
            app.run(interval=0, raise_on_failure=True)
    assert list(journal.read().values()) == ['intent: outcome unknown']
    assert len([name for name, _ in device.actions if name == 'buy']) == 1


def test_foster_scheduler_uses_persisted_at_then_immediate_after(tmp_path, monkeypatch):
    import time
    deadline = FosterDeadline(tmp_path)
    calls = []
    handle = SimpleNamespace(
        at=lambda when: calls.append(('at', when)),
        after=lambda delay: calls.append(('after', delay)),
        cancel=lambda: calls.append(('cancel', None)), status=TaskStatus.DONE)
    handler = SimpleNamespace(deadline=deadline, result=FlowResult(Status.READ_ONLY, 'candidate selected; placement cancelled'))
    app = SimpleNamespace(run=lambda **kwargs: calls.append(('run', kwargs)))
    deadline.save(time.time() + 3600, 'already fostering')
    schedule(app, handle, handler)
    assert calls[0][0] == 'at' and isinstance(calls[0][1], datetime)
    assert calls[0][1].tzinfo is not None
    calls.clear()
    deadline.save(time.time() - 10, 'already fostering')
    schedule(app, handle, handler)
    assert calls[0] == ('after', 0)


@pytest.mark.parametrize('read_only', [True, False])
def test_foster_confirmation_cancel_or_persist_before_placement(fake_clock, tmp_path, monkeypatch, read_only):
    from yys.flows.foster import FosterFlow
    from yys.decisions.foster import Candidate
    from yys.navigation import Scene
    from yys.ui import locator
    from yys.ui.ocr import OCR
    from maaplus import CONTINUE, NavigationState
    settings = Settings()
    chosen = Candidate('太鼓76', 0, 0, 0)
    deadline = FosterDeadline(tmp_path)

    def scan(self, s):
        yield CONTINUE
        return [chosen]

    def select(self, s, card):
        assert card == chosen
        yield CONTINUE

    class Navigator:
        def detect(self, tick):
            return Scene.COURTYARD if tick.runtime.current == 'home' else Scene.FOSTER_FRIEND

        def ensure(self, target, tick):
            if self.detect(tick) == target:
                return NavigationState.READY
            tick.click_area((10, 20, 30, 40))
            return NavigationState.WAITING

    monkeypatch.setattr(FosterFlow, 'scan', scan)
    monkeypatch.setattr(FosterFlow, 'select', select)
    confirm = evidence(('寄养', '结界卡确认'))
    confirm[id(OCR.cancel)] = (350, 500, 80, 30)
    confirm[id(locator('寄养', '结界卡确认'))] = (800, 500, 80, 30)
    frames = [Frame('foster', evidence(('寄养', '寄养界面')), 'list'),
              Frame('list', evidence(('寄养', '进入结界2'), ('寄养', '结界好友位')), 'confirm'),
              Frame('confirm', confirm, 'home' if read_only else 'success'),
              Frame('success', evidence(('寄养', '寄养成功_友')), 'home'),
              Frame('home')]
    device = FakeDevice(frames, 'foster', fake_clock)
    original = device.click_area

    def checked(area, **kwargs):
        if device.current == 'confirm':
            if read_only:
                assert tuple(area) == (350, 500, 80, 30)
                assert not deadline.path.exists()
            else:
                assert deadline.read()['reason'] == 'placement intent: outcome unknown'
        return original(area, **kwargs)

    device.click_area = checked
    with App.from_runtime(device) as app:
        handler = FosterFlow(replace(settings.foster, read_only=read_only), Navigator(), deadline, clock=lambda: 1000)
        app.task('foster', handler).submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.status is (Status.READ_ONLY if read_only else Status.COMPLETED)
    assert device.current == 'home'
    assert sum(name == 'confirm' for name, _ in device.actions) == 1
    if not read_only:
        assert FosterDeadline(tmp_path).due() == 1000 + 6 * 3600
        assert deadline.read()['reason'] == 'placement confirmed'


def test_bounty_one_battle_duplicate_rewards_count_once(fake_clock, monkeypatch):
    from yys.decisions.bounty import BountyCard
    from yys.flows.bounty import BountyFlow
    settings = Settings()
    config = replace(settings.bounty, times=1, max_battles=1)
    monkeypatch.setattr('yys.bounty.discovery.cards', lambda tick: [BountyCard(300, (200, 200, 80, 120))])
    monkeypatch.setattr('yys.bounty.discovery.destination', lambda tick: ('fragment', (10, 20, 30, 40)))
    frames = [Frame('panel', evidence(('悬赏封印', '悬赏封印界面')), 'location'),
              Frame('location', evidence(('悬赏封印', '发现地点'), ('悬赏封印', '前往')), 'challenge'),
              Frame('challenge', evidence(('悬赏封印', '式神碎片挑战')), 'battle'),
              Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'reward')),
              Frame('reward', evidence(('结算', 'settlements/通用达摩奖励')), 'duplicate'),
              Frame('duplicate', evidence(('结算', 'settlements/通用达摩奖励')), 'return'),
              Frame('return', evidence(('悬赏封印', '式神碎片挑战'), ('悬赏封印', '发现地点关闭')), 'explore'),
              Frame('explore', evidence(('加成管理', '探索主界面加成'), ('进入突破界面', '返回庭院')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'panel', fake_clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        from yys.guards import register_guards
        register_guards(app, settings)
        handler = BountyFlow(config, app.navigator)
        app.task('bounty', handler).submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.last_run.attacks == handler.last_run.completed == 1
        assert handler.result.details['victories'] == 1
    assert device.current == 'home'
