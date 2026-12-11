"""Collect and review a full-screen capture using the installed yys calibration command."""

import sys

from yys.cli import main

if __name__ == '__main__':
    raise SystemExit(main(['calibrate-screen', *sys.argv[1:]]))
