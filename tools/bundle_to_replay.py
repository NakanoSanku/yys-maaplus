"""Generate a pytest reproduction from a recorded failure."""
import argparse
from pathlib import Path

from yys.bundle_replay import compare, run


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--emit-test', type=Path, nargs='?', const=Path('test_failure_replay.py'))
    args = parser.parse_args()
    raise SystemExit(run(args.source, args.emit_test))
