from dataclasses import replace
from itertools import product
import json
from pathlib import Path
from types import SimpleNamespace

from maaplus import App, DONE, TaskFailedError
from PIL import Image, ImageChops
import pytest
from yys.console.config_store import save_raw_toml
from yys.console.safety import active_safety_warnings
from yys.guards import ResourceExhausted
from yys.handlers.common import HandlerResult, Status
from yys.handlers.soul_cleanup import eligible, read_soul
from yys.navigation import create_navigator
from yys.persistence import journal_scope
from yys.settings import Settings
from yys.tasks import find_task, register_daily_tasks
from yys.ui import locator
from yys.ui.screens.inventory.soul_inventory import SoulAuditUI
from .fakes import FakeDevice, Frame, evidence
from .test_console_control_races import SAFE, build_service
from .test_console_plans import run


def test_cleanup_only_accepts_positive_eligible_stars_lock_and_discard_state():
    for stars, locked, discarded in product(range(1, 7), ('已锁定', '未锁定'), ('已弃置', '未弃置')):
        soul = read_soul(f'珍珠 {stars}星 {locked} {discarded} 方案外 主属性:防御 副属性:效果命中')
        assert eligible(soul, Settings().soul_cleanup) == (locked == '未锁定' and stars <= 5)
    for label in ('破势 5星 未弃置', '破势 4星 未锁定', '6星 未锁定 已弃置'):
        assert read_soul(label) is None
    cfg = replace(Settings().soul_cleanup, mode='discard', main_stats=('防御',), sub_stats=('效果命中',))
    assert not eligible(read_soul('珍珠 6星 未锁定 未弃置 主属性:防御 副属性:效果命中'), cfg)
    assert not eligible(read_soul('珍珠 5星 未锁定 未弃置 方案外 主属性:防御 副属性:速度'), cfg)
    assert not eligible(read_soul('珍珠 5星 未锁定 未弃置 主属性:防御 副属性:效果命中'), cfg)


@pytest.mark.parametrize('mode', ('offer', 'feed'))
def test_discarded_six_star_cap_and_normalized_stats(mode):
    config = replace(Settings().soul_cleanup, mode=mode, max_stars=5,
                     main_stats=('防御加成',), sub_stats=('暴击', '暴击伤害', '效果抵抗'))
    soul = read_soul('树妖 6星 未锁定 已弃置 方案外 主属性:防御＋11％ 副属性:暴击率+3%,爆伤+4%,抵抗+2%')
    assert not eligible(soul, config)
    assert eligible(replace(soul, stars=5), config)


def test_scoped_glutton_checks_same_single_item_twice_without_changing_realtime(fake_clock, tmp_path):
    settings = Settings()
    settings = replace(settings, soul_cleanup=replace(settings.soul_cleanup, dry_run=False))
    assert 'soul_cleanup.dry_run' in {w['key'] for w in active_safety_warnings(settings, 'soul_cleanup')}
    def hits(*keys): return evidence(*( ('清理御魂', key) for key in keys))
    preview = {id(SoulAuditUI.选中统计): {'text': '已选择 1 件御魂'},
               id(SoulAuditUI.已选详情): {'text': '珍珠 5星 未锁定 已弃置 方案外'}}
    frames = [
        Frame('parent', hits('进入奉纳', '贪吃鬼'), 'house'), Frame('house', hits('进食习惯'), 'preferences'),
        Frame('preferences', hits('小屋确定', '实时进食未选中', '立即进食') | preview, 'confirm'),
        Frame('confirm', hits('进食确定') | preview, 'saved'),
        Frame('saved', hits('小屋确定') | {id(SoulAuditUI.清理回执): {'text': '进食成功'}}, 'close'),
        Frame('close', hits('进食习惯', '红叉'), 'inventory'),
        Frame('inventory', hits('进入奉纳') | {id(SoulAuditUI.返回): {'text': '返回'}}, 'roster'),
        Frame('roster', evidence(('preset', '式神录标题'), ('preset', '式神录返回')), 'home'),
        Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'parent', fake_clock)
    with journal_scope(tmp_path), App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_daily_tasks(app, settings)['soul_cleanup']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert handler.result.details == {'count': 1, 'cleared': True}
    assert len([row for row in device.actions if row[0] == 'preferences']) == 1


@pytest.mark.parametrize('mode,correct_receipt,gift', [
    ('offer',True,False), ('discard',True,False), ('offer',False,False),
    ('offer',True,True), ('discard',False,True),
])
def test_registered_inventory_submits_only_the_same_safe_item_and_recognizes_its_own_receipt(
        mode, correct_receipt, gift, fake_clock, tmp_path):
    defaults = Settings()
    cfg = replace(defaults.soul_cleanup, dry_run=False, mode=mode, max_items=1, main_stats=('防御',), wait_timeout_ms=2500)
    settings = replace(defaults, soul_cleanup=cfg)
    text = '珍珠 5星 未锁定 未弃置 方案外 主属性:防御'
    listing = evidence(('soul_inventory', '已弃置界面')) | {id(SoulAuditUI.选中统计): {'text': '已选中 0 件御魂'},
        id(SoulAuditUI.列表): {'results': [{'text': '破势 6星 未锁定 未弃置 方案外 主属性:防御', 'box': (76, 185, 395, 38)},
                                          {'text': text, 'box': (76, 242, 395, 38)}]}}
    preview = {id(SoulAuditUI.选中统计): {'text': '已选中 1 件御魂'}, id(SoulAuditUI.已选详情): {'text': text}}
    action = ('soul_inventory', '奉纳') if mode == 'offer' else ('soul_inventory', '弃置按钮')
    confirm = ('soul_offer_confirm', '确定') if mode == 'offer' else ('soul_discard_confirm', '弃置确定')
    receipt = evidence(('reward_dialog', '奉纳奖励')) if correct_receipt and mode == 'offer' else {
        id(SoulAuditUI.清理回执): {'text': '弃置成功'}, id(SoulAuditUI.回执关闭): {'text': '点击空白处关闭'}}
    if gift:
        # This reviewed full frame is an offering receipt. Its dimmed inventory is not material evidence.
        root = Path('tests/fixtures/live/soul_inventory')
        filename = 'capture-274a7d5bc6a069df.png'
        observed = json.loads((root/'expected.json').read_text(encoding='utf-8'))[filename]
        box = observed['locators']['soul_inventory/奉纳神赐']['box']
        marker = locator('soul_inventory', '奉纳神赐')
        x,y,w,h = box
        with Image.open(root/filename) as source, Image.open(Path('resource/image')/marker.template[0]) as template:
            actual = source.crop((x,y,x+w,y+h)).convert('RGB')
            assert ImageChops.difference(actual,template.convert('RGB')).getbbox() is None
        receipt = {id(marker):tuple(box)}
    frames = [Frame('list', listing, 'selected'), Frame('selected', evidence(action) | preview, 'confirm'),
              Frame('confirm', evidence(confirm) | preview, 'receipt'), Frame('receipt', receipt, 'inventory'),
              Frame('inventory', evidence(('soul_inventory', '进入奉纳'), ('soul_inventory', '返回')), 'roster'),
              Frame('roster', evidence(('preset', '式神录标题'), ('preset', '式神录返回')), 'home'),
              Frame('home', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'list', fake_clock)
    with journal_scope(tmp_path), App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_daily_tasks(app, settings)['soul_cleanup']
        handle.submit()
        if correct_receipt:
            app.run(interval=0, raise_on_failure=True)
            assert handler.result.details == {'processed': ['珍珠'], 'cleared': mode == 'offer'}
        else:
            with pytest.raises(TaskFailedError, match='未见成功回执'):
                app.run(interval=0, raise_on_failure=True)
            assert device.current == 'receipt'
    assert device.actions[0] == ('list', (76, 242, 395, 38))


@pytest.mark.parametrize('cleared,sequence', [(True, ['solo', 'soul_cleanup', 'solo', 'mail']),
                                             (False, ['solo', 'soul_cleanup', 'mail'])])
def test_full_inventory_inserts_one_cleanup_and_resumes_only_after_receipt(tmp_path, monkeypatch, cleared, sequence):
    calls = []
    def register(app, settings, overrides=None):
        def task(key):
            handler = SimpleNamespace(settings=getattr(settings, key), completed=0, last_run=None, result=None)
            def execute(tick):
                calls.append(key)
                if key == 'solo' and calls.count(key) == 1:
                    raise ResourceExhausted('soul_storage', 'cleanup_once')
                details = {'cleared': cleared} if key == 'soul_cleanup' else {}
                handler.completed = 1
                handler.result = HandlerResult(Status.COMPLETED, '完成', details)
                return DONE
            return app.task(find_task(key).name, execute, retries=0), handler
        return {key: task(key) for key in ('solo', 'soul_cleanup', 'mail')}
    svc = build_service(tmp_path, monkeypatch, register=register)
    try:
        save_raw_toml(tmp_path / 'config.toml', SAFE, confirmed=True)
        preset = svc.save_preset('御魂容量恢复', [{'task': 'solo', 'times': 2}, {'task': 'mail'}])
        svc.apply_preset('d1', preset['id'])
        run(svc)
        assert calls == sequence
    finally:
        svc.close()
