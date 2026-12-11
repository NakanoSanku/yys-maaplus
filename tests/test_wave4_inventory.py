from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from maaplus import DONE, App, Tick

from yys.console.config_store import save_raw_toml
from yys.console.safety import LIVE_CHECK_FORBIDDEN, active_safety_warnings
from yys.handlers.common import HandlerResult, Status
from yys.handlers.shrine_return import (
    ShikigamiCandidate,
    matching_r_preview,
    return_eligible,
    visible_r_candidate,
)
from yys.handlers.soul_cleanup import eligible, read_soul
from yys.handlers.soul_native import filter_state, named_scheme, native_grid, same_grid
from yys.navigation import Scene, create_navigator
from yys.persistence import Journal, device_state_root, journal_scope
from yys.replay_device import ReplayDevice, Step, load_frame
from yys.settings import Settings
from yys.soul_capacity import (
    Capacity,
    CapacityLedger,
    CapacityObserver,
    parse_capacity,
    read_capacity,
)
from yys.tasks import find_task, register_daily_tasks
from yys.ui.screens.inventory.soul_inventory import SoulNativeUI

from .pbt import booleans, forall, integers, sampled_from
from .fakes import FakeDevice, Frame, evidence
from .test_console_control_races import SAFE, build_service
from .test_console_plans import run


@forall(stars=integers(1, 6), max_stars=integers(1, 5), discarded=booleans(),
        mode=sampled_from(('discard', 'feed', 'offer')), plan=sampled_from(('方案中', '方案外', '')),
        lock=sampled_from(('已锁定', '未锁定')), examples=100)
def test_locked_and_scheme_souls_are_rejected_for_every_mode(stars, max_stars, discarded, mode, plan, lock):
    config = replace(Settings().soul_cleanup, max_stars=max_stars, mode=mode, main_stats=('防御',))
    state = '已弃置' if discarded else '未弃置'
    soul = read_soul(f'珍珠 {stars}星 {lock} {state} {plan} 主属性:防御 副属性:效果命中')
    if lock == '已锁定' or plan != '方案外' or (stars == 6 and not discarded):
        assert not eligible(soul, config)


@forall(rarity=sampled_from(('N', 'R', 'SR', 'UR', 'SP', 'SSR', '', '素材')),
        level=sampled_from((None, 0, 1, 2, 40, True)), lock=sampled_from((None, True, False)),
        allow=booleans(), examples=100)
def test_shrine_never_accepts_protected_or_unverified_cards(rarity, level, lock, allow):
    candidate = ShikigamiCandidate(rarity, level, lock, '样例')
    expected = rarity in (('N', 'R', 'SR') if allow else ('N', 'R')) and type(level) is int and level == 1 and lock is False
    assert return_eligible(candidate, (candidate.name,) if allow else ()) is expected


def test_capacity_requires_a_valid_fraction_and_stays_scoped(tmp_path):
    assert parse_capacity(' 3615 / 7000 ') == Capacity(3615, 7000)
    assert parse_capacity('０/7000') is None
    for value in ('体力6000/7000', '6500', '6500/0', '7001/7000', '6353万/7000', '3615/7000 3/30'):
        assert parse_capacity(value) is None
    when = datetime.now(timezone.utc)
    first, second = CapacityLedger(tmp_path / 'one'), CapacityLedger(tmp_path / 'two')
    first.observe(Capacity(6400, 7000), when)
    first.record_wins('solo', 5, when=when)
    assert first.forecast(.92, when=when)['estimated'] == 6440
    assert first.forecast(.92, when=when)['warning'] == '御魂即将爆仓'
    assert first.forecast(.92, when=when+timedelta(days=2)) is None
    assert second.forecast(.92, when=when) is None


@pytest.mark.parametrize('allowed,cleared,expected', [
    (False, False, ['solo']), (True, False, ['soul_cleanup']), (True, True, ['soul_cleanup', 'solo']),
])
def test_capacity_warning_or_preflight_before_queue_battle(tmp_path, monkeypatch, allowed, cleared, expected):
    calls = []
    config = SAFE
    if allowed:
        config += ('auto_preemptive_soul_cleanup=true\n[soul_cleanup]\nmode="offer"\ndry_run=false\n'
                   'batch_mode="native"\nnative_filters=["1星","0-2"]\n')

    def register(app, settings, overrides=None):
        def task(key):
            handler = SimpleNamespace(settings=getattr(settings, key), completed=0, last_run=None, result=None)
            def execute(tick):
                calls.append(key)
                details = {}
                if key == 'soul_cleanup':
                    assert handler.preemptive == (.92, 1, 'solo')
                    if cleared:
                        CapacityLedger().observe(Capacity(6410, 7000))
                    details = {'capacity_checked': cleared, 'cleared': cleared}
                handler.completed = 1
                handler.result = HandlerResult(Status.COMPLETED, '完成', details)
                return DONE
            return app.task(find_task(key).name, execute, retries=0), handler
        return {key: task(key) for key in ('solo', 'soul_cleanup')}

    svc = build_service(tmp_path, monkeypatch, config=config, register=register)
    try:
        saved = save_raw_toml(tmp_path / 'config.toml', config, confirmed=True)
        assert saved['saved']
        CapacityLedger(device_state_root(tmp_path, 'fake')).observe(Capacity(6500, 7000))
        preset = svc.save_preset('魂土前核对库容', [{'task': 'solo', 'times': 1}])
        svc.apply_preset('d1', preset['id'])
        run(svc)
        assert calls == expected
        digest = svc.resource_digest('d1')
        assert bool(digest['soul_capacity']['warning']) == (not cleared)
        risky = 'guards.auto_preemptive_soul_cleanup'
        if allowed:
            from yys.settings import load
            assert risky in {row['key'] for row in active_safety_warnings(load(tmp_path / 'config.toml'), 'solo')}
            assert risky in LIVE_CHECK_FORBIDDEN
    finally:
        svc.close()


@pytest.mark.native
def test_reviewed_2026_inventory_and_r_preview(tmp_path):
    from yys.diagnostics import image_runtime

    root = Path('tests/fixtures/live')
    with image_runtime() as runtime:
        def frame(folder, name):
            return Tick(runtime, load_frame(root / folder / name))
        nav = create_navigator(Settings())
        home = frame('soul_inventory', 'capture-inventory-2026.png')
        organize = frame('soul_inventory', 'capture-organizer-2026.png')
        assert nav.detect(home) is Scene.SOUL_INVENTORY
        assert nav.detect(organize) is Scene.SOUL_CLEANUP
        assert not nav._has_scene_marker(Scene.SOUL_CLEANUP, home)
        offering = frame('soul_inventory', 'capture-offer-single-preview.png')
        assert nav.detect(offering) is Scene.SOUL_OFFER
        assert not nav._has_scene_marker(Scene.SOUL_CLEANUP, offering)
        assert read_capacity(home) == read_capacity(organize) == Capacity(3615, 7000)
        with journal_scope(tmp_path):
            observer = CapacityObserver()
            observer(home)
            observer(organize)
            assert CapacityLedger().estimate()['current'] == 3615
        assert len(organize.match(SoulNativeUI.格内锁定).boxes) == 6
        assert len(organize.match(SoulNativeUI.格内方案中).boxes) == 2
        assert len(organize.match(SoulNativeUI.格内方案中红框).boxes) == 1
        candidate = visible_r_candidate(frame('shikigami_return', 'capture-shrine-expanded.png'))
        assert candidate and candidate[0] == (298, 531, 66, 83)
        preview = frame('shikigami_return', 'capture-shrine-preview-full.png')
        assert matching_r_preview(preview, candidate[1])
        assert not matching_r_preview(preview, bytes(len(candidate[1])))
        assert not visible_r_candidate(frame('shikigami_return', 'capture-shrine-filters.png'))


@pytest.mark.native
def test_reviewed_filters_scheme_count_and_complete_grid():
    from yys.diagnostics import image_runtime

    root = Path('tests/fixtures/live/soul_inventory')
    with image_runtime() as runtime:
        def frame(name):
            return Tick(runtime, load_frame(root / f'capture-{name}.png'))
        assert filter_state(frame('filter-star-and-level')) == {'1星', '0-2'}
        assert filter_state(frame('slot-and-low')) == {'壹', '0-2'}
        assert native_grid(frame('slot-and-low'), checked=False) is None
        assert native_grid(frame('organizer-2026'), checked=False) is None
        cards = native_grid(frame('small-filter'), checked=False)
        assert [soul.stars for soul in cards] == [6] * 4
        assert same_grid(cards, native_grid(frame('four-preview'), checked=True))
        assert same_grid(cards, native_grid(frame('preview-cleared'), checked=False))
        assert named_scheme(frame('plans'), '无差别弃置') == 3262
        assert named_scheme(frame('plans'), '弃置') is None


def test_native_offer_selects_discarded_tab_before_checking_candidates(fake_clock, tmp_path):
    settings = Settings()
    options = replace(settings.soul_cleanup, mode='offer', batch_mode='native',
                      native_filters=('5星',), wait_timeout_ms=3000)
    settings = replace(settings, soul_cleanup=options)
    tab = (47, 121, 74, 29)
    page = evidence(('soul_inventory', '御魂标题'), ('soul_inventory', '奉纳已选'), ('soul_inventory', '主页返回'))
    frames = [Frame('all', page | {id(SoulNativeUI.奉纳弃置页签): tab}, 'discarded'),
              Frame('discarded', page | evidence(('soul_inventory', '奉纳弃置已选')), 'roster'),
              Frame('roster', evidence(('preset', '式神录标题'), ('preset', '式神录返回')), 'court'),
              Frame('court', evidence(('庭院灯笼', '加成')))]
    device = FakeDevice(frames, 'all', fake_clock)
    with journal_scope(tmp_path), App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_daily_tasks(app, settings)['soul_cleanup']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    assert handler.result.status is Status.SKIPPED and device.current == 'court'
    assert device.actions[0] == ('all', tab)
    assert not Journal('soul_cleanup', tmp_path).read()


@pytest.mark.native
@pytest.mark.parametrize('apply', [False, True])
def test_native_offer_replays_real_preview_with_exact_capacity_receipt(apply, tmp_path, fake_clock):
    from PIL import Image, ImageDraw, ImageFont

    from yys.diagnostics import image_runtime

    soul = Path('tests/fixtures/live/soul_inventory')
    shrine = Path('tests/fixtures/live/shikigami_return')
    config = replace(Settings().soul_cleanup, mode='offer', batch_mode='native', dry_run=not apply,
                     native_filters=('5星', '0-2', '叁'), max_items=1, wait_timeout_ms=6000)
    settings = replace(Settings(), soul_cleanup=config)
    forbidden_offer = (795, 609, 163, 108)
    first = soul / 'capture-before-offer-select.png'
    settled = soul / 'capture-offer-single-clear.png'
    if apply:
        def copy_with_capacity(path, used, filename):
            with Image.open(path) as image:
                draw = ImageDraw.Draw(image)
                draw.rectangle((462, 23, 624, 57), fill=(29, 20, 20))
                draw.text((466, 24), f'{used}/7000', font=ImageFont.load_default(size=27), fill=(246, 235, 218))
                target = tmp_path / filename
                image.save(target)
                return target
        main = copy_with_capacity(soul / 'capture-inventory-2026.png', 6500, 'synthetic-full-main.png')
        first = copy_with_capacity(first, 6500, 'synthetic-full-offer.png')
        settled = copy_with_capacity(settled, 6499, 'synthetic-offer-receipt.png')
    steps = [
        Step(first, click_in=(105, 204, 67, 65), forbid=(forbidden_offer,)),
        Step(soul / 'capture-offer-single-preview.png', click_in=forbidden_offer if apply else (105, 204, 67, 65),
             forbid=() if apply else (forbidden_offer,)),
        Step(settled, click_in=(13, 8, 79, 66), forbid=(forbidden_offer,)),
        Step(shrine / 'capture-roster-2026-rarities.png', click_in=(7, 2, 80, 70)),
        Step(shrine / 'capture-summon-courtyard.png', advance='hold'),
    ]
    if apply:
        steps.insert(0, Step(main, click_in=(1148, 186, 97, 127), forbid=(forbidden_offer,)))
    with image_runtime() as recognition:
        replay = ReplayDevice(recognition, steps, fake_clock, max_captures=100)
        with journal_scope(tmp_path), App.from_runtime(replay, navigator=create_navigator(settings)) as app:
            handle, handler = register_daily_tasks(app, settings)['soul_cleanup']
            if apply:
                handler.preemptive = (.92, 1, 'solo')
            handle.submit()
            app.run(interval=0, raise_on_failure=True)
    assert replay.finished
    if apply:
        assert handler.result.details == {'count': 1, 'cleared': True, 'capacity_checked': True}
        assert CapacityLedger(tmp_path).estimate()['current'] == 6499
        assert Journal('soul_cleanup', tmp_path).read()['last_completed']['receipt'] == 'capacity'
    else:
        assert handler.result.details['candidates'] == ['树妖']
        assert not Journal('soul_cleanup', tmp_path).path.exists()


@pytest.mark.native
def test_shrine_preview_replays_route_with_return_and_summon_forbidden(fake_clock):
    from yys.diagnostics import image_runtime

    root = Path('tests/fixtures/live/shikigami_return')
    settings = Settings()
    steps = [
        Step(root / 'capture-summon-courtyard.png', click_in=(1025, 156, 102, 113)),
        Step(root / 'capture-summon-room.png', click_in=(1219, 233, 58, 92), forbid=((382, 554, 492, 166),)),
        Step(root / 'capture-shrine-exchange.png', click_in=(1170, 371, 75, 101)),
        Step(root / 'capture-shrine-stacked.png', click_in=(18, 612, 99, 86)),
        Step(root / 'capture-shrine-filters.png', click_in=(14, 378, 101, 100), forbid=((232, 599, 113, 102),)),
        Step(root / 'capture-shrine-expanded.png', click_in=(298, 531, 66, 83)),
        Step(root / 'capture-shrine-preview-full.png', click_in=(402, 404, 150, 79), forbid=((712, 407, 141, 75),)),
        Step(root / 'capture-shrine-cleared-full.png', click_in=(12, 4, 82, 76)),
        Step(root / 'capture-summon-room.png', click_in=(12, 0, 80, 69), forbid=((382, 554, 492, 166),)),
        Step(root / 'capture-summon-courtyard.png', advance='hold'),
    ]
    with image_runtime() as recognition:
        replay = ReplayDevice(recognition, steps, fake_clock, max_captures=100)
        with App.from_runtime(replay, navigator=create_navigator(settings)) as app:
            handle, handler = register_daily_tasks(app, settings)['shrine_return']
            handle.submit()
            app.run(interval=0, raise_on_failure=True)
    assert replay.finished
    assert handler.result.details == {'previewed': True, 'candidate_count': 1}
    assert len(replay.actions) == len(steps) - 1
