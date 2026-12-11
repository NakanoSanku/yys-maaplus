"""游戏登录页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from .courtyard_return import corner_exit

SCREEN_ID = 'login'
SCREEN_NAME = '游戏登录页'
SCENARIO = 'common'
SCENARIO_NAME = '公共弹窗与系统'
FIXTURES = ('tests/fixtures/live/login/expected.json',)

class LoginUI(UI):
    探索_游戏登录界面 = JTemplateMatch(template=['公用/游戏登录界面.png'], roi=(1180, 207, 86, 293), threshold=[0.8])
    监听游戏异常_游戏登录界面 = 探索_游戏登录界面

LOCATORS = LoginUI.locators()

LEGACY = {('探索', '游戏登录界面'): '探索_游戏登录界面', ('监听游戏异常', '游戏登录界面'): '监听游戏异常_游戏登录界面', ('监听游戏异常', '登录后进入游戏'): '登录后进入游戏'}

CLICK_AREAS = {'登录后进入游戏': (540, 515, 214, 92), '监听游戏异常_游戏登录界面': (563, 578, 145, 34)}


class AccountSwitchUI(UI):
    庭院角色名 = JOCR(roi=(124, 27, 177, 30), only_rec=True, expected=['.+'], threshold=.78)
    面板标题 = JOCR(roi=(32, 12, 1180, 164), expected=['^(?:个人信息|角色信息|用户中心|账号管理|切换账号|选择渠道|选择登录方式|选择服务器|选择角色|设置)$'],
                 threshold=.78)
    账号行 = JOCR(roi=(32, 75, 1210, 600), expected=['.+'], threshold=.78)
    登录页区服 = JOCR(roi=(130, 170, 1050, 450), expected=['.+'], threshold=.78)
    面板返回 = corner_exit()

LOCATORS.update(AccountSwitchUI.locators())


class ChannelLoginUI(UI):
    进入游戏 = JOCR(roi=(480, 563, 340, 70), expected=['^(?:登录后)?进入游戏$'], threshold=.86)
    登录载入 = JTemplateMatch(template=['live/login_loading_spinner.png'], roi=(580, 308, 126, 109), threshold=[.88])
    人工验证 = JOCR(roi=(285, 112, 710, 505), expected=[
        r'^(?:扫码登录|二维码已过期|请.{0,15}(?:扫一扫|扫描二维码)|安全验证|身份验证|二次验证|短信验证|验证码登录|健康系统提示|用户协议和隐私政策)$',
    ], threshold=.88)
    腾讯登录验证 = JOCR(roi=(285, 112, 710, 505), expected=[
        r'^(?:QQ扫码登录|微信扫码登录|QQ授权登录|微信授权登录|请在.{0,20}(?:QQ|微信).{0,8}确认)$',
    ], threshold=.88)
    网易登录验证 = JOCR(roi=(285, 112, 710, 505), expected=[
        r'^(?:网易通行证登录|网易账号登录|手机验证码登录|网易账号安全验证)$',
    ], threshold=.88)


LOCATORS.update(ChannelLoginUI.locators())
