"""荣誉、魅力、秘魂屋及礼包屋的页签、商品与交易回执。"""
from maa.pipeline import JOCR, JCustomRecognition, JTemplateMatch
from maaplus import UI
from ..common.courtyard_return import corner_exit

SCREEN_ID = 'specialty_shop'
SCREEN_NAME = '扩展商店与免费礼包'
SCENARIO = 'shop'
SCENARIO_NAME = '商店'
FIXTURES = ('tests/fixtures/live/weekly_shop_categories/expected.json', 'tests/fixtures/live/specialty_shop/expected.json')


class SpecialtyShopUI(UI):
    货架标题 = JOCR(roi=(30, 0, 1050, 125), expected=['^(?:荣誉商店|魅力商店|秘魂屋|神秘商店|神秘商人)$'], threshold=.85)
    页签 = JOCR(roi=(1035, 65, 235, 590), threshold=.81)
    斗技页签 = JTemplateMatch(template=['live/wave5_shop_honor_tab.png'],
                          roi=(1170, 84, 87, 517), threshold=[.92])
    魅力页签 = JTemplateMatch(template=['live/wave5_shop_charm_tab.png'],
                          roi=(1170, 84, 87, 517), threshold=[.92])
    斗技页签已选 = JCustomRecognition(
        roi=(1163, 177, 93, 106), custom_recognition='LegacyColorTemplate',
        custom_recognition_param={'templates': ['live/wave5_honor_shop_selected.png'],
                                  'thresholds': [.92], 'tolerance': 24, 'samples': 25, 'ratio': .65},
    )
    魅力页签已选 = JCustomRecognition(
        roi=(1163, 480, 93, 106), custom_recognition='LegacyColorTemplate',
        custom_recognition_param={'templates': ['live/wave5_charm_shop_selected.png'],
                                  'thresholds': [.92], 'tolerance': 24, 'samples': 25, 'ratio': .65},
    )
    秘魂屋已选 = JTemplateMatch(template=['live/wave5_soul_shop_selected.png'],
                          roi=(589, 637, 96, 82), threshold=[.91])
    秘魂屋计时牌 = JTemplateMatch(template=['live/wave5_soul_shop_refresh_header.png'],
                           roi=(475, 9, 140, 49), threshold=[.92])
    秘魂屋标价金币 = JTemplateMatch(
        template=['live/wave5_soul_shop_shelf_coin.png', 'live/wave5_soul_shop_shelf_coin_lower.png'],
        roi=(177, 273, 736, 306), threshold=[.9, .9],
    )
    秘魂屋顶栏金币 = JTemplateMatch(template=['live/wave5_soul_shop_wallet_coin.png'],
                            roi=(900, 5, 55, 51), threshold=[.91])
    秘魂屋顶栏金币数值 = JOCR(roi=(946, 11, 98, 38), expected=[r'^\d+(?:\.\d+)?[万亿]?$'],
                           threshold=.78, only_rec=True)
    秘魂屋刷新勾玉 = JTemplateMatch(template=['live/wave5_soul_shop_refresh_jade.png'],
                            roi=(1064, 263, 42, 44), threshold=[.89])
    秘魂屋刷新费用 = JOCR(roi=(1098, 268, 97, 30), expected=[r'^\d{1,8}\s*[/／]\s*\d{1,4}$'],
                     threshold=.78, only_rec=True)
    秘魂屋上排价格 = JOCR(roi=(228, 276, 775, 40), expected=[r'^\d{1,8}$'], threshold=.8)
    秘魂屋下排价格 = JOCR(roi=(228, 523, 775, 40), expected=[r'^\d{1,8}$'], threshold=.8)
    门店入口 = JOCR(roi=(5, 50, 1240, 657), expected=['^(?:秘魂屋|神秘商店|神秘商人)$'], threshold=.84)
    商品清单 = JOCR(roi=(100, 94, 1008, 516), threshold=.80)
    钱包 = JOCR(roi=(340, 0, 915, 105), threshold=.82)
    交易详情 = JOCR(roi=(208, 92, 870, 555), threshold=.83)
    免费刷新 = JOCR(roi=(125, 485, 1100, 211), expected=['^免费刷新(?:[（(]1[)）])?$'], threshold=.88)
    刷新回执 = JOCR(roi=(120, 100, 1050, 500), expected=['^(?:刷新成功|已免费刷新|商品已刷新)$'], threshold=.86)
    返回 = corner_exit()
    礼包页标题 = JOCR(roi=(78, 0, 1044, 121), threshold=.83)
    礼包回执 = JOCR(roi=(120, 88, 1040, 475), expected=['^(?:领取成功|获得奖励)$'], threshold=.87)


LOCATORS = SpecialtyShopUI.locators()
LEGACY = {}

ALIASES = {'荣誉商店': ('荣誉商店', '荣誉'), '魅力商店': ('魅力商店', '魅力'),
           '秘魂屋': ('秘魂屋',), '神秘商店': ('神秘商店', '神秘商人')}


def tab_box(tick, names):
    from yys.steps import ocr_rows

    if '荣誉商店' in names:
        marker = SpecialtyShopUI.斗技页签
        names = (*names, '斗技')
    elif '魅力商店' in names:
        marker = SpecialtyShopUI.魅力页签
    else:
        marker = None
    if marker and (hit := tick.match(marker)) and hit.box:
        return tuple(hit.box)
    tabs = [(text, box) for text, box in ocr_rows(tick.match(SpecialtyShopUI.页签)) if text in names]
    return tuple(tabs[0][1]) if len(tabs) == 1 else None


def page_open(tick, page):
    from yys.ui import locator
    if page == '秘魂屋' and soul_shelf_open(tick):
        return True
    if tick.match(SpecialtyShopUI.货架标题).text in ALIASES[page]:
        return True
    if page in ('荣誉商店', '魅力商店'):
        selected = SpecialtyShopUI.斗技页签已选 if page == '荣誉商店' else SpecialtyShopUI.魅力页签已选
        if tick.match(selected) and tick.match(locator('weekly_shop', '杂货铺')):
            return True
        box = tab_box(tick, ALIASES[page])
        highlight = tick.match(locator('weekly_shop', '已选分类')).box if box else None
        return bool(highlight and highlight[1] <= box[1] + box[3] / 2 <= highlight[1] + highlight[3])
    return False


def soul_shelf_open(tick):
    return bool(tick.match(SpecialtyShopUI.秘魂屋已选) and tick.match(SpecialtyShopUI.秘魂屋计时牌))
