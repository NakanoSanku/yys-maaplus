"""One reviewed free/navigation action, with normal global guards and trace."""
import argparse
import time
from maaplus import DONE, Tick
from yys.bootstrap import create_app
from yys.diagnostics import install_live_observer, save_capture, validate_live_settings
from yys.navigation import Scene
from yys.settings import load
from yys.tasks import DAILY
from yys.ui import click


ALLOWED = {
    ('庭院事务', '领取成功界面'), ('庭院事务', '返回'),
    ('庭院事务', '日常未点击'),
    ('领取邮箱', '红叉'),
    ('悬赏封印', '悬赏封印界面'), ('悬赏封印', '发现地点'),
    ('寄养', '剩余时间'), ('寄养', '寄养界面'), ('寄养', '寄养返回'),
    ('一键每日', '分享蓝票_图鉴首领'), ('一键每日', '分享蓝票_式神绘卷'),
    ('一键每日', '分享蓝票_绘卷分享'), ('一键每日', '分享蓝票_图鉴返回'),
    ('一键每日', '分享蓝票_绘卷返回'), ('一键每日', '分享蓝票_分享返回'),
    ('商店购买', '商店日常'), ('商店购买', '返回'),
    ('每周商店', '特殊'), ('每周商店', '杂货铺'), ('每周商店', '御灵门票'),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('group')
    parser.add_argument('key')
    parser.add_argument('--expect', required=True, choices=[s.name for s in Scene])
    args = parser.parse_args()
    if (args.group, args.key) not in ALLOWED:
        raise ValueError('Action not in the reviewed free/navigation allow-list')
    settings = load('config.live.toml')
    validate_live_settings(settings, DAILY, 1)
    with create_app(settings) as app:
        install_live_observer(app, DAILY)

        def action(tick):
            save_capture(tick.image, 'round3_step_before')
            if app.navigator.detect(tick) is not Scene[args.expect]:
                raise RuntimeError('Expected scene absent; stopped without input')
            if not click(tick, args.group, args.key):
                raise RuntimeError('Expected control absent; stopped without input')
            return DONE

        app.task('reviewed step', action, timeout=15000, retries=0).submit()
        app.run(interval=500, raise_on_failure=True)
        time.sleep(2)
        save_capture(app.scheduler.runtime.screenshot(), 'round3_step_after')


if __name__ == '__main__':
    main()
