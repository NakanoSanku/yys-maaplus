"""有限恢复脚本。原生 app lifecycle API 是项目边界，不修改 MaaPlus。"""
from maaplus import script
from .ui import GROUPS, click, locator


def checked(job, label):
    if not job.wait().succeeded:
        raise RuntimeError(f'{label} 失败')


def make_recovery(settings, restart=False):
    timeout = settings.guards.recovery_timeout_ms

    @script(default_timeout=timeout)
    def recover(session):
        if restart:
            checked(session.tick.runtime.controller.post_stop_app(settings.device.package), '停止游戏')
            yield
            yield from session.sleep(1500)
            checked(session.tick.runtime.controller.post_start_app(settings.device.package), '启动游戏')
            yield
        home = locator('courtyard', '庭院灯笼_加成')
        login = locator('login', '监听游戏异常_游戏登录界面')
        continuation = locator('battle_reconnect_dialog', '继续战斗')
        battle = locator('battle', '准备_检测在战斗场景')
        chosen, _ = yield from session.wait_any(home, continuation, battle, login, timeout=timeout)
        if chosen is login:
            click(session.tick, 'login', '监听游戏异常_游戏登录界面')
            yield
            yield from session.wait_gone(login, timeout=timeout)
            # 旧项目无第二登录页标识：只在已确认登录页消失后有限点击进入区域。
            for _ in range(3):
                if any(session.tick.match(mark) for mark in (home, continuation, battle)):
                    break
                area = GROUPS['监听游戏异常'].CLICK_AREAS['登录后进入游戏']
                if not session.tick.click_area(area):
                    raise RuntimeError('进入游戏点击失败')
                yield
                yield from session.sleep(4000)
            chosen, _ = yield from session.wait_any(home, continuation, battle, timeout=timeout)
        if chosen is continuation:
            click(session.tick, 'battle_reconnect_dialog', '继续战斗')
            yield
            yield from session.wait_gone(continuation, timeout=timeout)
            chosen, _ = yield from session.wait_any(battle, home, timeout=timeout)
        session.state['recovered_to_home'] = chosen is home
    return recover
