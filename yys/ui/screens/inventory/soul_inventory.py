"""御魂整理页。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI
from ..common.courtyard_return import corner_exit

SCREEN_ID = 'soul_inventory'
SCREEN_NAME = '御魂整理页'
SCENARIO = 'inventory'
SCENARIO_NAME = '式神与御魂整理'
FIXTURES = ('tests/fixtures/live/soul_inventory/expected.json',)


def live_template(name, roi, threshold=.90):
    return JTemplateMatch(template=[f'live/calibrated/soul_inventory/{name}.png'], roi=roi,
                          threshold=[threshold])


class SoulNativeUI(UI):
    式神录御魂轮盘 = live_template('roster_soul_wheel', (536, 353, 91, 90))
    御魂标题 = live_template('inventory_title', (89, 12, 100, 65))
    库容图标 = live_template('capacity_icon', (408, 7, 59, 63))
    库容数值 = JOCR(roi=(462, 22, 163, 37), only_rec=True, threshold=.84,
                  expected=[r'^\d{1,5}\s*[/／]\s*\d{1,5}$'])
    主页返回 = live_template('inventory_back', (8, 4, 75, 70))
    装配已选 = live_template('equip_on', (1145, 57, 93, 109))
    装配灯笼 = live_template('equip_lantern', (1156, 63, 74, 112))
    奉纳灯笼 = live_template('offer_lantern', (1154, 195, 75, 111))
    奉纳已选 = live_template('offer_on', (1147, 191, 94, 115))
    奉纳弃置已选 = live_template('offer_tab_discarded', (20, 101, 128, 70))
    奉纳弃置页签 = JOCR(roi=(28, 111, 113, 51), only_rec=True, threshold=.78, expected=['^已弃置$'])
    奉纳零件 = live_template('offer_zero', (822, 412, 83, 108))
    奉纳弃置徽标 = live_template('offer_discarded_soul', (84, 174, 466, 510), .88)
    奉纳单件已勾 = live_template('offer_blue_check', (84, 174, 466, 510), .87)
    奉纳详情已弃置 = live_template('offer_detail_discarded', (779, 182, 56, 52))
    奉纳详情未锁 = live_template('offer_detail_unlocked', (834, 182, 50, 52))
    原生奉纳可按 = live_template('offer_ready', (798, 614, 153, 99))
    奉纳名称 = JOCR(roi=(673, 251, 168, 32), only_rec=True, threshold=.83, expected=[r'^[一-鿿]{1,12}$'])
    奉纳详情位置 = JOCR(roi=(590, 191, 91, 37), only_rec=True, threshold=.83, expected=[r'^[壹贰叁参肆伍陆]号位$'])
    奉纳格内字段 = JOCR(roi=(85, 174, 467, 494), threshold=.73,
                     expected=[r'^[+＋](?:[0-9]|1[0-5])$', r'^方案中$'])
    整理灯笼 = live_template('organize_lantern', (1154, 320, 81, 115))
    整理已选 = live_template('organizer_on', (1146, 320, 94, 115))
    贪吃鬼入口 = live_template('glutton', (1142, 598, 99, 109))
    贪吃鬼小屋 = live_template('glutton_title', (539, 148, 202, 62))
    贪吃鬼进食习惯 = live_template('glutton_habits', (808, 516, 189, 87))
    贪吃鬼关闭 = live_template('glutton_close', (917, 197, 69, 70))
    待整理已选 = live_template('tab_waiting', (152, 80, 116, 61))
    筛选已选 = live_template('filter_tab_on', (627, 97, 128, 63))
    筛选标签 = live_template('filter_tab', (642, 102, 99, 60))
    方案标签 = live_template('scheme_tab', (770, 108, 72, 44))
    方案已选 = live_template('scheme_tab_on', (739, 95, 133, 70))
    全选未勾 = live_template('select_all_off', (479, 92, 46, 49))
    全选已勾 = live_template('select_all_on', (479, 92, 46, 49))
    格内勾选 = live_template('soul_checked', (87, 153, 466, 466), .88)
    原生弃置可按 = live_template('discard_enabled', (215, 623, 178, 86))
    重置筛选 = live_template('organizer_reset', (1066, 622, 71, 77))
    无匹配御魂 = JOCR(roi=(172, 193, 264, 46), only_rec=True, threshold=.85,
                     expected=['^暂无符合条件的御魂$'])
    方案行 = JOCR(roi=(683, 258, 270, 367), threshold=.88)
    方案件数 = JOCR(roi=(1030, 258, 72, 367), threshold=.82, expected=[r'^[0-9]{1,5}$'])
    格内字段 = JOCR(roi=(86, 151, 466, 474), threshold=.73,
                   expected=[r'^[+＋](?:[0-9]|1[0-5])$', r'^9{1,6}$', r'^方案中$'])
    格内锁定 = live_template('locked_soul', (87, 151, 465, 459), .84)
    格内方案中 = live_template('scheme_soul', (88, 209, 463, 415), .82)
    格内方案中红框 = live_template('scheme_soul_red', (88, 209, 463, 415), .87)


def _detail_stat(y, width=92):
    return (JOCR(roi=(842, y, 123, 29), only_rec=True, threshold=.78, expected=[r'^[一-鿿]{2,8}$']),
            JOCR(roi=(1015, y, width, 29), only_rec=True, threshold=.78,
                 expected=[r'^[+＋]?\d{1,6}(?:\.\d{1,2})?[％%]?$']))


class SoulDetailUI(UI):
    装配详情卷边 = live_template('equipped_detail_edge', (813, 43, 71, 45), .89)
    装配详情六星 = live_template('equipped_detail_six_stars', (915, 155, 121, 36), .89)
    装配详情位 = JOCR(roi=(844, 69, 85, 38), only_rec=True, threshold=.80,
                    expected=[r'^[壹贰叁参肆伍陆]号位$'])
    装配详情套装 = JOCR(roi=(922, 129, 137, 28), threshold=.83, expected=[r'^[一-鿿]{2,12}$'])
    装配详情强化等级 = JOCR(roi=(1078, 140, 51, 34), only_rec=True, threshold=.83,
                        expected=[r'^[+＋](?:[0-9]|1[0-5])$'])
    装配详情属性名称0, 装配详情属性数值0 = _detail_stat(202, 114)
    装配详情属性名称1, 装配详情属性数值1 = _detail_stat(234)
    装配详情属性名称2, 装配详情属性数值2 = _detail_stat(266)
    装配详情属性名称3, 装配详情属性数值3 = _detail_stat(298)
    装配详情属性名称4, 装配详情属性数值4 = _detail_stat(330)


_DETAIL_STATS = tuple((getattr(SoulDetailUI, f'装配详情属性名称{index}'), getattr(SoulDetailUI, f'装配详情属性数值{index}'))
                      for index in range(5))

class SoulInventoryUI(UI):
    御魂清理入口 = JTemplateMatch(template=['副本/副本组队/御魂清理入口.png'], roi=(22, 123, 102, 118), threshold=[0.6])
    奉纳界面 = JTemplateMatch(template=['奉纳御魂/奉纳界面.png'], roi=(588, 366, 64, 63), threshold=[0.8])
    等级和星级 = JTemplateMatch(template=['奉纳御魂/等级和星级.png'], roi=(363, 256, 207, 109), threshold=[0.8])
    奉纳一御魂 = JTemplateMatch(template=['奉纳御魂/奉纳一御魂.png'], roi=(841, 430, 36, 45), threshold=[0.8])
    奉纳零御魂 = JTemplateMatch(template=['奉纳御魂/奉纳零御魂.png'], roi=(835, 442, 59, 54), threshold=[0.8])
    等级升序 = JTemplateMatch(template=['奉纳御魂/等级升序.png'], roi=(300, 158, 165, 82), threshold=[0.8])
    等级升序一 = JTemplateMatch(template=['奉纳御魂/等级升序一.png'], roi=(305, 166, 155, 76), threshold=[0.8])
    红叉 = JTemplateMatch(template=['奉纳御魂/红叉.png'], roi=(891, 177, 124, 96), threshold=[0.7])
    御魂清理 = JTemplateMatch(template=['奉纳御魂/御魂清理.png'], roi=(449, 380, 178, 89), threshold=[0.8])
    奉纳 = JCustomRecognition(roi=(775, 613, 201, 97), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['奉纳御魂/奉纳.png'], 'thresholds': [0.8], 'tolerance': 5, 'samples': 1, 'ratio': 0.7})
    进入奉纳 = JTemplateMatch(template=['奉纳御魂/进入奉纳.png'], roi=(1139, 184, 102, 125), threshold=[0.8])
    已弃置界面 = JTemplateMatch(template=['奉纳御魂/已弃置界面.png'], roi=(15, 99, 165, 71), threshold=[0.8])

LOCATORS = SoulInventoryUI.locators()
LOCATORS.update(SoulNativeUI.locators())
LOCATORS.update(SoulDetailUI.locators())

# BEGIN SCREEN CUSTOMIZATIONS

class SoulAuditUI(UI):
    返回 = corner_exit()
    整理入口 = JOCR(roi=(56, 88, 1170, 584), expected=['^(?:御魂整理|御魂清理)$'], threshold=.85)
    已选详情 = JOCR(roi=(569, 86, 640, 485), threshold=.83)
    选中统计 = JOCR(roi=(475, 355, 736, 300), expected=[r'^(?:已选中|已选择|共选择)[:：\s]*[0-9]{1,3}\s*(?:件|个)(?:御魂)?$'], threshold=.86)
    列表 = JOCR(roi=(52, 145, 590, 430), expected=[r'^.+[1-6]星.*(?:未锁定|已锁定).*$'], threshold=.85)
    弃置按钮 = JOCR(roi=(598, 355, 590, 289), expected=['^(?:弃置此御魂|标记弃置)$'], threshold=.85)
    清理回执 = JOCR(roi=(207, 58, 867, 354), expected=['^(?:喂食成功|进食成功|奉纳奖励|奉纳成功|已标记弃置|弃置成功)$'], threshold=.85)
    回执关闭 = JOCR(roi=(350, 371, 645, 300), expected=['^(?:点击空白处关闭|点击屏幕继续|领取奖励)$'], threshold=.85)

LOCATORS.update(SoulAuditUI.locators())

LEGACY = {('副本组队', '御魂清理入口'): '御魂清理入口',
 ('清理御魂', '奉纳'): '奉纳',
 ('清理御魂', '奉纳一御魂'): '奉纳一御魂',
 ('清理御魂', '奉纳界面'): '奉纳界面',
 ('清理御魂', '奉纳零御魂'): '奉纳零御魂',
 ('清理御魂', '已弃置界面'): '已弃置界面',
 ('清理御魂', '御魂清理'): '御魂清理',
 ('清理御魂', '等级升序'): '等级升序',
 ('清理御魂', '等级升序一'): '等级升序一',
 ('清理御魂', '等级和星级'): '等级和星级',
 ('清理御魂', '红叉'): '红叉',
 ('清理御魂', '进入奉纳'): '进入奉纳'}


class ReviewedCaptureUI(UI):
    奉纳神赐 = JTemplateMatch(template=['live/calibrated/soul_inventory/e286cd6d6d2890b319c9.png'], roi=(567, 133, 146, 98), threshold=[0.90])

LOCATORS.update(ReviewedCaptureUI.locators())
