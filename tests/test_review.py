"""Offline review regressions: no discovery, package selection, static UI references."""
import ast
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from maa.define import MaaAdbInputMethodEnum, MaaAdbScreencapMethodEnum

from yys import bootstrap
from yys.navigation import LANTERNS, SOLO_CHALLENGES
from yys.settings import DeviceSettings, Settings
from yys.steps import expand
from yys.tasks import ALL_TASKS
from yys.ui import GROUPS, SCREENS, locator, namespace


@pytest.mark.parametrize('cli_serial', [None, '127.0.0.1:16384'])
def test_explicit_serial_never_discovers(monkeypatch, cli_serial):
    arguments = {}

    def controller(**kwargs):
        arguments.update(kwargs)
        return SimpleNamespace(
            post_connection=lambda: SimpleNamespace(wait=lambda: SimpleNamespace(succeeded=True)),
            set_screenshot_target_long_side=lambda size: size == 1280,
        )

    monkeypatch.setattr(bootstrap, 'AdbController', controller)
    settings = Settings(device=DeviceSettings(serial='configured', adb_path='custom-adb'))
    bootstrap.connect_device(settings, serial=cli_serial)
    assert arguments['address'] == (cli_serial or 'configured')
    assert arguments['adb_path'] == 'custom-adb'
    assert arguments['screencap_methods'] == MaaAdbScreencapMethodEnum.Default
    assert arguments['input_methods'] == MaaAdbInputMethodEnum.Default


def test_discovery_alias_diagnostic(monkeypatch):
    monkeypatch.setattr(bootstrap.Toolkit, 'find_adb_devices', lambda: [
        SimpleNamespace(address='127.0.0.1:16384'), SimpleNamespace(address='emulator-5554')
    ])
    with pytest.raises(RuntimeError, match='同一个模拟器的别名'):
        bootstrap.connect_device(Settings())


@pytest.mark.parametrize('package', ['com.tencent.tmgp.yys.zqb', 'com.netease.onmyoji'])
def test_foreground_package(monkeypatch, package):
    monkeypatch.setattr(bootstrap.subprocess, 'run', lambda *args, **kwargs:
                        SimpleNamespace(stdout=f'mResumedActivity: ActivityRecord{{abc u0 {package}/.Main t1}}'))
    assert bootstrap.resolve_package(Settings(), 'serial', 'adb').device.package == package


def test_unknown_foreground_is_error(monkeypatch):
    monkeypatch.setattr(bootstrap.subprocess, 'run', lambda *args, **kwargs:
                        SimpleNamespace(stdout='mResumedActivity: com.android.launcher/.Main'))
    with pytest.raises(RuntimeError, match='device.package'):
        bootstrap.resolve_package(Settings(), 'serial', 'adb')


def test_device_lease_rejects_second_owner_and_releases(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    with bootstrap.device_lease():
        with pytest.raises(RuntimeError, match='另一个 live'):
            with bootstrap.device_lease():
                pytest.fail('second owner entered')
    with bootstrap.device_lease():
        pass


def test_connection_failure_names_address(monkeypatch):
    monkeypatch.setattr(bootstrap, 'AdbController', lambda **kwargs: SimpleNamespace(
        post_connection=lambda: SimpleNamespace(wait=lambda: SimpleNamespace(succeeded=False))))
    with pytest.raises(RuntimeError, match='连接失败: explicit'):
        bootstrap.connect_device(Settings(), serial='explicit')


def test_queue_connection_opens_fresh_after_capture_failure_or_endpoint_change(monkeypatch):
    settings = Settings(device=DeviceSettings(serial='first', adb_path='fake-adb'))
    opened = []

    def connect(settings, *, serial):
        probe = SimpleNamespace(succeeded=True)
        controller = SimpleNamespace(connected=True, probe=probe,
                                     post_screencap=lambda: SimpleNamespace(wait=lambda: probe))
        opened.append(controller)
        return controller, serial or settings.device.serial, settings.device.adb_path

    monkeypatch.setattr(bootstrap.shutil, 'which', lambda _: None)
    monkeypatch.setattr(bootstrap, 'connect_device', connect)
    cache = bootstrap.QueueConnectionCache()
    first = cache(settings)
    assert cache(settings) is first
    first[0].probe.succeeded = False
    replacement = cache(settings)
    assert replacement[0] is not first[0]
    assert cache(settings) is replacement
    assert cache(settings, serial='second')[1] == 'second'
    assert len(opened) == 3


def static_references(source):
    tree = ast.parse(source)
    constants = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            try:
                value = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                continue
            for target in node.targets:
                if isinstance(target, ast.Name):
                    constants[target.id] = value

    def literal(node):
        if isinstance(node, ast.Name):
            return constants.get(node.id)
        try:
            return ast.literal_eval(node)
        except (ValueError, TypeError):
            return None

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, 'attr', '')
            offset = {'locator': 0, 'click': 1, 'any_hit': 1, 'click_any': 1,
                      'link': 2, 'click_config': 1, 'step': 1}.get(name)
            if offset is None:
                continue
            keywords = {argument.arg: argument.value for argument in node.keywords}
            group_node = node.args[offset] if len(node.args) > offset else keywords.get('group')
            key_node = node.args[offset + 1] if len(node.args) > offset + 1 else keywords.get('key', keywords.get('keys'))
            group = literal(group_node)
            keys = literal(key_node)
            if isinstance(key_node, ast.IfExp):
                keys = [literal(key_node.body), literal(key_node.orelse)]
            if isinstance(group, str) and isinstance(keys, (str, tuple, list)):
                for key in (keys,) if isinstance(keys, str) else keys:
                    if isinstance(key, str):
                        yield group, key
        # Navigation scene definitions and literal (group, key) guard tables.
        if isinstance(node, ast.Tuple) and len(node.elts) in (2, 3):
            group, key = (literal(argument) for argument in node.elts[-2:])
            scene_definition = (
                len(node.elts) == 3 and isinstance(node.elts[0], ast.Attribute)
                and isinstance(node.elts[0].value, ast.Name)
                and node.elts[0].value.id == 'Scene'
            )
            if isinstance(group, str) and (group in GROUPS or scene_definition) and isinstance(key, str):
                yield group, key


def test_all_literal_ui_references_exist():
    references = []
    for path in Path('yys').rglob('*.py'):
        if path.is_relative_to(Path('yys/ui/screens')):
            continue  # Declarations/legacy alias tables, verified by test_ui_screens.
        references.extend((path, group, key) for group, key in static_references(path.read_text(encoding='utf-8')))
    assert len(references) > 40
    for path, group, key in references:
        assert group in GROUPS or group in SCREENS, (path, group)
        assert key in namespace(group).LOCATORS, (path, group, key)
    for group, keys in [('庭院灯笼', LANTERNS), ('单人挑战', SOLO_CHALLENGES)]:
        for key in keys:
            locator(group, key)
    # BattleSpec key tuples are positional data, not locator calls.
    for spec in ALL_TASKS:
        for key in spec.challenges + spec.unlocked + spec.locked:
            locator(spec.group, key)
        for name in spec.success + spec.failure:
            for key in expand(name):
                locator('结算', 'settlements/' + key)


def test_static_scanner_catches_literal_and_tuple_typos():
    assert list(static_references("locator('typo', 'missing')")) == [('typo', 'missing')]
    assert list(static_references("keys = ('bad',); click_any(tick, '准备', keys)")) == [('准备', 'bad')]
    assert list(static_references("locator(group='typo', key='missing')")) == [('typo', 'missing')]
    assert list(static_references("click(tick, '准备', 'yes' if flag else 'no')")) == [('准备', 'yes'), ('准备', 'no')]
    assert list(static_references("definitions = ((Scene.EXPLORE, 'typo', 'bad'),)")) == [('typo', 'bad')]


def test_auto_discovery_locks_identity_before_constructing_controller(tmp_path, monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(bootstrap, 'ROOT', tmp_path)
    device = SimpleNamespace(address='emulator-5554', adb_path='adb')
    monkeypatch.setattr(bootstrap, 'discover_device', lambda: device)
    monkeypatch.setattr(bootstrap, 'resolve_device_identity', lambda *_: 'physical-id')
    monkeypatch.setattr(bootstrap, '_build_app', lambda *_a, **_kw: pytest.fail('built a leased controller'))
    with bootstrap.device_lease('physical-id'):
        with pytest.raises(bootstrap.DeviceLeaseBusy), bootstrap.create_app(Settings(), workspace_dir=tmp_path):
            pass
