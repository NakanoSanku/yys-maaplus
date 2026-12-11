"""Select a signed-in account using exact text and verify the role on return to the courtyard."""
from maaplus import CONTINUE, DONE
from ..game_login import login_target, require_login_verification
from ..login_channels import CHANNELS, channel_labels, package_channel
from ..navigation import Scene
from ..steps import now, ocr_rows, unique_text_row
from ..ui import locator
from ..ui.screens.common.login import AccountSwitchUI as UI
from ..ui.screens.courtyard.skin_promotion import SkinPromotionUI, close_skin_promotion
from .common import HandlerResult, Status


def account_row(rows, login_id, channel):
    exact = unique_text_row(rows, login_id)
    if exact:
        return exact
    # Providers can display the same masked identifier on two rows.
    candidates = [box for text, box in rows if text == login_id]
    names = (channel,) if isinstance(channel, str) else channel
    channels = [box for text, box in rows if text in names]
    matches = [box for box in candidates if any(
        abs(box[1] + box[3] / 2 - tag[1] - tag[3] / 2) <= max(box[3], tag[3]) / 2 for tag in channels)]
    return matches[0] if len(matches) == 1 else None


class AccountSwitchHandler:
    def __init__(self, settings, navigator):
        self.settings, self.navigator = settings, navigator
        self.state_key = object()
        self.result = None

    def __call__(self, tick):
        config = self.settings
        if not all((config.role, config.server, config.login_id)):
            raise ValueError('切换账号需要先配置登录标识、区服和角色名')
        at = now(tick)
        state = tick.state.setdefault(self.state_key, {'started': at, 'phase': '归庭', 'observed': None, 'clicked': None})
        if tick.state.pop('recovered_to_home', False):
            state.update(started=at, phase='归庭', observed=None, clicked=None, identity_verified=False, server_entered=False)
        paused = tick.state.pop('network_resumed_from', None)
        if paused is not None:
            state['started'] += max(0, at - max(paused, state['started']))
        if at - state['started'] > config.wait_timeout_ms:
            raise TimeoutError(f"切换账号在「{state['phase']}」阶段超时，未能核对区服和角色")
        if tick.match(SkinPromotionUI.skin_promotion):
            close_skin_promotion(tick)
            state['observed'] = None
            return CONTINUE
        package = getattr(tick.runtime, 'game_package', '')
        channel = config.channel if config.channel in CHANNELS - {'auto'} else package_channel(package)
        labels = channel_labels(config.channel, package)
        if not tick.match(locator('courtyard', '庭院灯笼_加成')):
            require_login_verification(tick, channel)
        panel = tick.match(UI.面板标题)
        titles = set(panel.texts or ([panel.text] if panel.text else []))
        rows = ocr_rows(tick.match(UI.账号行)) if titles else ()
        label, area = None, None
        if titles & {'个人信息', '角色信息', '设置'}:
            if unique_text_row(rows, config.role) and unique_text_row(rows, config.server):
                state['identity_verified'] = True
                close = tick.match(UI.面板返回)
                if close:
                    label, area = 'close', close.box
            else:
                label, area = 'open_center', unique_text_row(rows, '用户中心') or unique_text_row(rows, '切换账号')
        elif titles & {'选择登录方式', '选择渠道'}:
            candidates = [box for text, box in rows if text in labels]
            if len(candidates) == 1:
                label, area = 'select_channel', candidates[0]
        elif titles & {'用户中心', '切换账号', '账号管理'}:
            exact = account_row(rows, config.login_id, labels)
            if exact:
                label, area = 'select_account', exact
            else:
                label, area = 'switch', unique_text_row(rows, '切换账号')
        elif '选择服务器' in titles:
            label, area = 'select_server', unique_text_row(rows, config.server)
        elif '选择角色' in titles:
            label, area = 'select_role', unique_text_row(rows, config.role)
        elif tick.match(locator('login', '监听游戏异常_游戏登录界面')):
            server_rows = ocr_rows(tick.match(UI.登录页区服))
            if unique_text_row(server_rows, config.server):
                label, area = 'enter_server', login_target(tick, channel)
            else:
                label, area = 'open_servers', unique_text_row(server_rows, '选择服务器') or unique_text_row(server_rows, '切换区服')
        elif (scene := self.navigator.detect(tick)) is Scene.COURTYARD:
            player = tick.match(UI.庭院角色名)
            if player and (player.text or '').strip() == config.role and (state.get('identity_verified') or state.get('server_entered')):
                if state['observed'] == 'home_verified':
                    self.result = HandlerResult(Status.COMPLETED, '已核对庭院角色和区服', {'account_verified': True})
                    return DONE
                state['observed'] = 'home_verified'
                return CONTINUE
            if player:
                label, area = 'open_profile', (10, 16, 91, 95)
        elif scene is not None:
            self.navigator.ensure(Scene.COURTYARD, tick)
        phase = {'open_profile': '庭院核验', 'open_center': '退登', 'switch': '退登', 'select_channel': '切号',
                 'select_account': '切号', 'open_servers': '选区', 'select_server': '选区', 'select_role': '选区',
                 'enter_server': '进入区服', 'close': '回庭院'}.get(label)
        if phase and phase != state['phase']:
            state.update(phase=phase, started=at)
        if not area:
            state['observed'] = None
            return CONTINUE
        target = label, tuple(area)
        if state['observed'] == target and state['clicked'] != target:
            if not tick.click_area(area):
                raise RuntimeError('切号界面未受理操作')
            state['clicked'] = target
            if label in ('select_channel', 'select_account', 'select_server'):
                state.pop('identity_verified', None)
                state.pop('server_entered', None)
            if label == 'enter_server':
                state['server_entered'] = True
        if state['observed'] != target:
            state['clicked'] = None
        state['observed'] = target
        return CONTINUE
