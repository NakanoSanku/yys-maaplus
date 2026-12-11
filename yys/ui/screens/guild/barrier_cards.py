"""配置自己的结界卡。卡槽、库存和寄养权限各自核验。"""
from maa.pipeline import JCustomRecognition, JOCR, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'barrier_cards'
SCREEN_NAME = '结界卡配置'
SCENARIO = 'guild'
SCENARIO_NAME = '阴阳寮与结界'
FIXTURES = ('tests/fixtures/live/barrier_cards/expected.json',)

def filter_item(asset, top):
    return JTemplateMatch(template=[f'live/own_barrier_select_{asset}.png'],
                          roi=(351, top, 170, 66), threshold=[0.94])

def selected_filter(asset):
    return JTemplateMatch(template=[f'live/own_barrier_filter_{asset}.png'],
                          roi=(355, 94, 135, 56), threshold=[0.94])

CARD_BONUS_TEXT = r'(?:勾玉|体力|金币|随机奖励)\s*[+＋]\s*[1-9][0-9]{0,5}\s*[/／]\s*h'

class BarrierCardsUI(UI):
    标题 = JTemplateMatch(template=['live/own_barrier_cards_title.png'], roi=(562, 32, 149, 65), threshold=[0.90])
    配置选中 = JTemplateMatch(template=['live/own_barrier_cards_config.png'], roi=(1195, 144, 74, 134), threshold=[0.94])
    关闭 = JTemplateMatch(template=['live/own_barrier_cards_close.png'], roi=(1135, 76, 82, 80), threshold=[0.9])
    空卡槽 = JTemplateMatch(template=['live/own_barrier_tray_empty.png', 'live/own_barrier_tray_empty_alternate.png'],
                         roi=(676, 249, 91, 135), threshold=[0.96, 0.96])
    可激活 = JCustomRecognition(roi=(1006, 529, 183, 145), custom_recognition='LegacyColorTemplate',
                             custom_recognition_param={'templates': ['live/own_barrier_activate_enabled.png'],
                                                       'thresholds': [0.9], 'tolerance': 35, 'samples': 36, 'ratio': 0.8})
    星级降序 = JTemplateMatch(template=['live/own_barrier_sort_desc.png'], roi=(210, 94, 130, 55), threshold=[0.94])
    星级升序 = JTemplateMatch(template=['live/own_barrier_sort_asc.png'], roi=(210, 94, 130, 55), threshold=[0.94])
    库存滑块到顶 = JTemplateMatch(template=['live/own_barrier_inventory_thumb_top.png'],
                               roi=(128, 163, 27, 29), threshold=[0.97])
    库存首行对齐 = JTemplateMatch(template=['live/own_barrier_inventory_row_top.png'],
                               roi=(172, 164, 30, 22), threshold=[0.97])
    打开卡种 = JTemplateMatch(template=['live/own_barrier_filter_arrow.png'], roi=(473, 94, 56, 54), threshold=[0.91])
    卡种菜单 = JTemplateMatch(template=['live/own_barrier_filter_list.png'], roi=(350, 169, 170, 65), threshold=[0.95])
    选太鼓 = filter_item('taiko', 238)
    选斗鱼 = filter_item('douyu', 303)
    选伞室内 = filter_item('umbrella', 369)
    选太阴符咒 = filter_item('moon', 435)
    选特殊变异 = filter_item('special', 501)
    已筛太鼓 = selected_filter('taiko')
    已筛斗鱼 = selected_filter('douyu')
    已筛伞室内 = selected_filter('umbrella')
    已筛太阴符咒 = selected_filter('moon')
    已筛特殊变异 = selected_filter('special')
    首项太鼓 = JTemplateMatch(template=['live/own_barrier_row_taiko.png'], roi=(296, 178, 96, 51), threshold=[0.92])
    卡槽太鼓 = JTemplateMatch(template=['live/own_barrier_tray_taiko.png'], roi=(796, 251, 105, 48), threshold=[0.92])
    公开选项 = JTemplateMatch(template=['live/own_barrier_public_label.png'], roi=(625, 577, 150, 67), threshold=[0.94])
    公开已选 = JTemplateMatch(template=['live/own_barrier_public_checked.png'], roi=(582, 576, 58, 71), threshold=[0.96])
    默认公开 = JTemplateMatch(template=['live/own_barrier_public_default.png'], roi=(655, 578, 323, 70), threshold=[0.92])
    自动邀请 = JTemplateMatch(template=['live/own_barrier_invite_settings.png'], roi=(1041, 489, 112, 48), threshold=[0.9])
    首项名称 = JOCR(roi=(302, 188, 136, 34), expected=[r'.+'], only_rec=True)
    # These fixed rectangles each contain a single text line.
    首项时长 = JOCR(roi=(435, 185, 81, 42), expected=[r'^[1-9][0-9]?小时$'], only_rec=True)
    首项经验 = JOCR(roi=(302, 222, 211, 33), expected=['式神经验'], only_rec=True)
    首项收益 = JOCR(roi=(302, 247, 207, 33), expected=[CARD_BONUS_TEXT], only_rec=True)
    卡槽名称 = JOCR(roi=(802, 257, 130, 36), expected=[r'.+'], only_rec=True)
    卡槽时长 = JOCR(roi=(925, 253, 83, 41), expected=[r'^[1-9][0-9]?小时$'], only_rec=True)
    卡槽经验 = JOCR(roi=(802, 296, 214, 33), expected=['式神经验'], only_rec=True)
    卡槽收益 = JOCR(roi=(802, 324, 214, 32), expected=[CARD_BONUS_TEXT], only_rec=True)
    库存数量 = JOCR(roi=(366, 637, 117, 30), expected=[r'^\d{1,5}\s*/\s*10000$'], only_rec=True)
    # Once placed, the countdown replaces the duration in the card header.
    运行中 = JOCR(roi=(901, 247, 128, 57), expected=[
        r'[0-9]+小时\s*[0-9]+分|[0-9]+分(?:钟)?\s*[0-9]+秒|[0-9]{1,2}\s*[:：]\s*[0-5][0-9]\s*[:：]\s*[0-5][0-9]'])

LOCATORS = BarrierCardsUI.locators()
class BarrierAccessUI(UI):
    权限 = JOCR(roi=(487, 541, 600, 117), expected=['好友', '邀请'], threshold=0.78)
    选中 = JTemplateMatch(template=['live/own_barrier_public_checked.png'], roi=(495, 540, 540, 123), threshold=[0.95])

LOCATORS.update(BarrierAccessUI.locators())
LEGACY = {}
CLICK_AREAS = {'公开选项': (589, 588, 49, 46)}


class BarrierSynthesisUI(UI):
    合成页签 = JOCR(roi=(1020, 90, 253, 547), expected=['^(?:合成|卡片合成)$'], threshold=.84)
    合成标题 = JOCR(roi=(435, 10, 447, 160), expected=['^(?:结界卡合成|合成结界卡)$'], threshold=.84)
    材料列表 = JOCR(roi=(83, 132, 498, 485), expected=['.+'], threshold=.82)
    已选材料 = JOCR(roi=(572, 158, 609, 342), expected=['.+'], threshold=.82)
    合成数量 = JOCR(roi=(565, 92, 623, 478), expected=[r'已选.{0,3}[0-3]\s*/\s*3'], threshold=.82)
    提交合成 = JOCR(roi=(724, 455, 452, 210), expected=['^(?:合成|开始合成)$'], threshold=.85)
    合成成功 = JOCR(roi=(353, 116, 590, 240), expected=['^(?:合成成功|合成结果)$'], threshold=.85)
    领取合成结果 = JOCR(roi=(403, 370, 495, 272), expected=['^(?:领取|收下|确定)$'], threshold=.86)

LOCATORS.update(BarrierSynthesisUI.locators())
