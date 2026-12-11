"""Read recognized game entry and provider verification screens before issuing login input."""

from .login_channels import NETEASE, TENCENT
from .ui import locator
from .ui.screens.common.login import CLICK_AREAS, AccountSwitchUI, ChannelLoginUI


LOGIN_VERIFICATION = 'LOGIN_VERIFICATION_REQUIRED'
_PROVIDER_MARKERS = {NETEASE: ChannelLoginUI.网易登录验证, TENCENT: ChannelLoginUI.腾讯登录验证}


class LoginVerificationRequired(RuntimeError):
    def __init__(self, *, qr=False, image=None):
        self.qr = qr
        self.image = image
        super().__init__('游戏要求扫码登录，请在模拟器上完成验证后继续' if qr else '游戏要求登录验证，请在模拟器上处理后继续')

    def outcome(self, policy):
        return {'status': 'failed', 'reason': str(self), 'details': {
            'manual_input_required': True, 'classification': LOGIN_VERIFICATION,
            'login_verification_image': self.qr and policy.push_login_verification_image,
        }}


def require_login_verification(tick, channel):
    markers = (_PROVIDER_MARKERS[channel],) if channel in _PROVIDER_MARKERS else tuple(_PROVIDER_MARKERS.values())
    labels = []
    for marker in (ChannelLoginUI.人工验证, *markers):
        hit = tick.match(marker)
        if hit:
            labels.extend(hit.texts or ([hit.text] if hit.text else []))
    if labels:
        raise LoginVerificationRequired(qr=any('扫码' in text or '二维码' in text for text in labels), image=tick.image)


def login_target(tick, channel):
    if (tick.match(locator('network_dialog', '监听游戏异常_正在连接'))
            or tick.match(ChannelLoginUI.登录载入)
            or tick.match(AccountSwitchUI.面板标题)):
        return None
    if not tick.match(locator('login', '监听游戏异常_游戏登录界面')):
        return None
    if enter := tick.match(ChannelLoginUI.进入游戏):
        return enter.box
    if channel == 'auto':
        return CLICK_AREAS['监听游戏异常_游戏登录界面']
    return None
