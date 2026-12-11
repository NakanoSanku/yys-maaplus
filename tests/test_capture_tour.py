from types import SimpleNamespace

import pytest

from yys.capture_tour import (
    CaptureTour,
    TourInterrupted,
    _whitelisted_routes,
    capture_tour,
    next_hop,
    scene_keys,
    write_report,
)
from yys.navigation import Scene
from yys.replay_device import load_frame
from yys.settings import Settings
from yys.ui import locator


def test_tour_graph_never_exposes_challenges_purchases_or_claim_routes():
    routes = _whitelisted_routes()
    assert next_hop(routes, Scene.COURTYARD, Scene.DELEGATION) is Scene.EXPLORE
    assert set(routes[Scene.SHOP]) == {Scene.COURTYARD}
    assert Scene.ROSTER in routes[Scene.SOUL_CLEANUP]
    for forbidden_scene in (Scene.TEAM_SELECT, Scene.EXPLORE_CHAPTER, Scene.SHOP_GIFT, Scene.SHOP_DIALOG):
        assert next_hop(routes, Scene.COURTYARD, forbidden_scene) is None
    with pytest.raises(ValueError, match='未知巡游场景'):
        scene_keys('courtyard,team')
    assert scene_keys('explore, courtyard,explore') == ('explore', 'courtyard')


def test_report_keeps_failed_pages_and_escapes_recognition_content(tmp_path):
    tour = CaptureTour(None, SimpleNamespace(_links={}))

    def visit(target, _deadline):
        assert target in (Scene.COURTYARD, Scene.BARRIER)
        if target is Scene.BARRIER:
            raise TimeoutError('<unexpected prompt>')

    tour.visit = visit
    report = tour.run(('barrier',), tmp_path)
    write_report(tmp_path, report)
    assert report['returned_to_courtyard']
    assert report['scenes'][0]['status'] == 'blocked'
    assert '&lt;unexpected prompt&gt;' in (tmp_path / 'tour-report.html').read_text(encoding='utf-8')
    assert 'unexpected prompt' in (tmp_path / 'tour-report.json').read_text(encoding='utf-8')


def test_loading_animation_cannot_trigger_two_presses_on_the_same_route():
    photo = load_frame('tests/fixtures/live/viewport_recovery/capture-viewport-night.png')
    pressed = []
    elapsed = [0.0]

    def move(tick):
        pressed.append(tick.image)
        return True

    runtime = SimpleNamespace(screenshot=photo.copy, observe_frame=lambda *_: None, match=lambda *_: False)
    navigator = SimpleNamespace(detect=lambda _: Scene.COURTYARD, _links={Scene.COURTYARD: [(Scene.TOWN, move)]})
    tour = CaptureTour(runtime, navigator, clock=lambda: elapsed[0], delay=lambda duration: elapsed.__setitem__(
        0, elapsed[0] + duration))
    tour.routes[Scene.COURTYARD][Scene.TOWN] = move
    with pytest.raises(TimeoutError, match='最后识别为庭院'):
        tour.visit(Scene.TOWN, 1)
    assert len(pressed) == 1
    tour.routes[Scene.COURTYARD][Scene.EXPLORE] = move
    with pytest.raises(TimeoutError, match='最后识别为庭院'):
        tour.visit(Scene.EXPLORE, 2)
    assert len(pressed) == 2


@pytest.mark.parametrize('group,key', [('bounty_invitation', '悬赏封印'), ('skin_promotion', 'skin_promotion'),
                                         ('shop_purchase_dialog', '限购弹窗分隔纹')])
def test_overlay_interrupts_before_scene_detection(group, key):
    photo = load_frame('tests/fixtures/live/viewport_recovery/capture-viewport-night.png')
    popup = locator(group, key)
    runtime = SimpleNamespace(screenshot=photo.copy, observe_frame=lambda *_: None,
                              match=lambda marker, *_: marker is popup)
    navigator = SimpleNamespace(detect=lambda _: pytest.fail('检测到弹窗后不能继续巡游'))
    tour = CaptureTour(runtime, navigator)
    with pytest.raises(TourInterrupted, match='挡住巡游'):
        tour.visit(Scene.TOWN, tour.clock() + 2)


def test_tour_does_not_request_game_start_or_create_an_empty_report_directory(monkeypatch, tmp_path):
    def disconnected(settings, **_options):
        assert not settings.guards.auto_login
        assert not settings.device.auto_start_emulator
        assert not settings.device.auto_repair_display
        raise RuntimeError('设备未连接')

    monkeypatch.setattr('yys.bootstrap.create_app', disconnected)
    output = tmp_path / 'tour'
    with pytest.raises(RuntimeError, match='设备未连接'):
        capture_tour(Settings(), serial='offline-fixture', scenes='courtyard', out=output)
    assert not output.exists()
