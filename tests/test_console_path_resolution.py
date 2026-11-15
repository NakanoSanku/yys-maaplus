"""Windows resolution can retain an extended prefix as ancestors appear."""
from pathlib import PureWindowsPath
from types import SimpleNamespace

import pytest

from yys.console.paths import within_project


@pytest.mark.parametrize('root_prefix,path_prefix', [('', '\\\\?\\'), ('\\\\?\\', ''), ('\\\\?\\', '\\\\?\\')])
@pytest.mark.parametrize('root_name', ['D:\\workspace', '\\\\server\\share\\workspace'])
def test_equivalent_windows_resolved_names_remain_contained(root_prefix, path_prefix, root_name):
    def extended(value, prefix):
        if prefix and value.startswith('\\\\'):
            return prefix + 'UNC\\' + value[2:]
        return prefix + value

    root = PureWindowsPath(extended(root_name, root_prefix))
    child = PureWindowsPath(extended(root_name + '\\.maaplus\\state\\devices\\new', path_prefix))
    # Inject the actual pair of resolve() results seen in the failing worker,
    # without relying on filesystem timing or a Windows test runner.
    resolved = within_project(SimpleNamespace(resolve=lambda: child), SimpleNamespace(resolve=lambda: root))
    assert resolved == child  # Keep the actual resolved IO target.


@pytest.mark.parametrize('outside', [r'\\?\D:\other\config.toml', r'\\?\D:\workspace-other\config.toml',
                                     r'\\?\UNC\server\other\config.toml', r'\\.\PhysicalDrive0'])
def test_extended_paths_do_not_bypass_containment(outside):
    with pytest.raises(ValueError, match='Path escapes'):
        within_project(SimpleNamespace(resolve=lambda: PureWindowsPath(outside)),
                       SimpleNamespace(resolve=lambda: PureWindowsPath('D:/workspace')))
