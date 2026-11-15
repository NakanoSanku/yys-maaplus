"""Audited single recognition-gated input for discovering navigation, never a loop."""
import argparse
import time
from maaplus import Tick
from yys.bootstrap import create_app
from yys.diagnostics import save_capture, validate_live_settings
from yys.settings import load
from yys.tasks import find_task
from yys.ui import click, locator

parser = argparse.ArgumentParser()
parser.add_argument('group')
parser.add_argument('key')
parser.add_argument('--expect-group', required=True)
parser.add_argument('--expect-key', required=True)
parser.add_argument('--dismiss-raid', action='store_true')
args = parser.parse_args()
allowed = {
    ('进入突破界面', '结界突破'), ('进入突破界面', '寮突'), ('进入突破界面', '个人突破一'),
    ('退出突破界面', '退出'), ('探索', '玩法界面'), ('探索', '第二十八章'),
    ('探索', '探索按钮'), ('探索', '探索退出按钮'), ('探索', '探索_退出确认'),
}
if args.dismiss_raid:
    if (args.expect_group, args.expect_key) not in {('个人突破', '个突_进攻'), ('寮突', '进攻')}:
        raise ValueError('Raid dismissal requires a recognized attack popup')
elif (args.group, args.key) not in allowed:
    raise ValueError('This tool only allows the reviewed navigation controls; use yys run for battles')
settings = load('config.live.toml')
validate_live_settings(settings, find_task('solo'), 1)
with create_app(settings) as app:
    runtime = app.scheduler.runtime
    tick = Tick(runtime, runtime.screenshot())
    save_capture(tick.image, 'review_before')
    if not tick.match(locator(args.expect_group, args.expect_key)):
        raise RuntimeError('Expected screen absent; no input')
    if args.dismiss_raid:
        tick.click_area((560, 70, 120, 30))
    elif not click(tick, args.group, args.key):
        raise RuntimeError('Reviewed button absent; no input')
    time.sleep(1.5)
    save_capture(runtime.screenshot(), 'review_after')
