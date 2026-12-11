"""Include native resource data and the built web application in distributions."""
import os
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class CustomBuildHook(BuildHookInterface):
    def initialize(self, version, build_data):
        if version == 'editable':
            return
        root = Path(self.root)
        dist = root / 'console/web/dist'
        configured = os.environ.get('YYS_BUILD_WEB_DIST')
        if configured:
            explicit = Path(configured).resolve()
            if (explicit / 'index.html').is_file():
                dist = explicit
        if not (dist / 'index.html').is_file():
            raise RuntimeError('Build console/web with pnpm before building a distribution.')
        force = build_data['force_include']
        if self.target_name == 'sdist':
            force[str(dist)] = 'console/web/dist'
        elif self.target_name == 'wheel':
            fixtures = root / 'tests/fixtures/live'
            force.update({
                str(root / 'resource'): 'yys/_assets/resource',
                str(root / 'config.example.toml'): 'yys/_assets/config.example.toml',
                str(root / 'docs/REQUIREMENTS.md'): 'yys/_assets/REQUIREMENTS.md',
                str(dist): 'yys/_assets/web',
                str(fixtures / 'courtyard/20261112T151027_589417.png'): 'yys/_assets/smoke/courtyard.png',
                str(fixtures / 'explore/20261112T151048_218955.png'): 'yys/_assets/smoke/explore.png',
            })
