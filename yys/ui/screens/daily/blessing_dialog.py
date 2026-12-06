"""吉闻祝福输入弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JColorMatch, JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'blessing_dialog'
SCREEN_NAME = '吉闻祝福输入弹窗'
SCENARIO = 'daily'
SCENARIO_NAME = '日常领取与社交'
FIXTURES = ()


class BlessingDialogUI(UI):
    祝福按钮 = JCustomRecognition(roi=(516, 405, 269, 115), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#402b22', 'points': [[3, 0, '#422c23'], [95, 16, '#87673d'], [98, 13, '#9f7844'], [69, 0, '#f3b25e'], [11, 24, '#d9bc95'], [85, 23, '#f3b25e'], [95, 0, '#f3b25e'], [5, 2, '#452d24'], [5, 22, '#796649']], 'tolerance': 15})

LOCATORS = BlessingDialogUI.locators()

LEGACY = {('一键每日', '祝福按钮'): '祝福按钮'}

CLICK_AREAS = {}

METADATA = {'祝福按钮': {'colorS': [[3, 0, '#422c23'],
                     [95, 16, '#87673d'],
                     [98, 13, '#9f7844'],
                     [69, 0, '#f3b25e'],
                     [11, 24, '#d9bc95'],
                     [85, 23, '#f3b25e'],
                     [95, 0, '#f3b25e'],
                     [5, 2, '#452d24'],
                     [5, 22, '#796649']],
          'firstColor': '#402b22',
          'region': [516, 405, 785, 520],
          'template': '祝福按钮',
          'threshold': 15}}

SETTLEMENTS = {}

DATA = {('一键每日', '吉闻祝福编辑保存区域'): [772, 443, 853, 507], ('一键每日', '吉闻祝福输入框区域'): [444, 316, 835, 405]}

# BEGIN SCREEN CUSTOMIZATIONS

EDITOR_CONFIRM_TEXT = r'^(?:保存|确定|确认|完成|OK|Done)$'
PLACEHOLDER_TEXT = '点此输入祝福赠言'
SKIP_TEXT = (
    r'(?:今日|今天).*(?:已.*祝福|祝福.*上限)|已(?:经)?祝福过|'
    r'祝福(?:次数)?.*(?:已达|上限|用完)|(?:暂无|没有|无)可(?:以)?祝福(?:的)?(?:好友|对象)'
)
FAILURE_TEXT = r'请(?:先)?(?:填写|输入)(?:祝福语|祝福赠言|赠言)|(?:祝福语|赠言).*(?:为空|不能为空)|祝福失败'
GREETING_AREA = (444, 316, 391, 89)
FOCUSED_GREETING_AREA = (444, 117, 391, 89)
BLANK_DISMISS_AREA = (86, 515, 24, 30)


class BlessingDialogUI(BlessingDialogUI):
    标题 = JTemplateMatch(template=['live/jiwen_blessing_title.png'], roi=(498, 220, 286, 66), threshold=[.88])
    上移标题 = JTemplateMatch(template=['live/jiwen_blessing_focused_title.png'], roi=(498, 24, 286, 66),
                           threshold=[.88])
    上移祝福按钮 = JTemplateMatch(template=['live/jiwen_blessing_focused_submit.png'], roi=(516, 217, 268, 100),
                             threshold=[.88])
    关闭 = JTemplateMatch(template=['live/jiwen_blessing_close.png'], roi=(794, 174, 100, 90), threshold=[.86])
    赠言占位 = JTemplateMatch(template=['live/jiwen_blessing_placeholder.png'], roi=(444, 316, 259, 50),
                            threshold=[.88])
    赠言内容 = JOCR(roi=GREETING_AREA, threshold=.70)
    上移赠言内容 = JOCR(roi=FOCUSED_GREETING_AREA, threshold=.70)
    # The blank edit box has a blinking teal cursor. Accept it as blank even while the cursor is on.
    上移赠言深色像素 = JColorMatch(roi=FOCUSED_GREETING_AREA, lower=[[0, 0, 0]], upper=[[105, 105, 105]], count=4)
    编辑确认 = JOCR(roi=(742, 377, 538, 343), expected=[EDITOR_CONFIRM_TEXT], threshold=.82)
    提交提示 = JOCR(roi=(300, 142, 680, 400), expected=[SKIP_TEXT, FAILURE_TEXT], threshold=.82)


LOCATORS = BlessingDialogUI.locators()


def blessing_dialog_visible(tick):
    return bool(tick.match(BlessingDialogUI.标题) or focused_blessing_dialog(tick))


def focused_blessing_dialog(tick):
    return bool(tick.match(BlessingDialogUI.上移标题))
