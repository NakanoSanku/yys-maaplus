"""庭院。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'courtyard'
SCREEN_NAME = '庭院'
SCENARIO = 'courtyard'
SCENARIO_NAME = '庭院与入口'
FIXTURES = ('tests/fixtures/live/courtyard/expected.json',)


class CourtyardUI(UI):
    式神录入口 = JTemplateMatch(template=['live/courtyard_roster.png'], roi=(1081, 646, 113, 54), threshold=[0.89])
    式神录文字 = JOCR(roi=(1088, 653, 98, 38), expected=['^式神录$'], threshold=0.70, only_rec=True)
    一键每日_庭院加成 = JTemplateMatch(template=['一键每日/庭院加成.png'], roi=(322, 1, 137, 129), threshold=[0.8])
    一键每日_加号按钮 = JCustomRecognition(roi=(813, 3, 100, 72), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e76f2e', 'points': [[3, 4, '#b73a20'], [15, 4, '#ec5026'], [13, 2, '#f7772f'], [13, 10, '#fa6828'], [14, 16, '#d74924'], [6, 4, '#dc3228'], [6, 6, '#f17028'], [10, 5, '#d81a20'], [3, 6, '#d9682c']], 'tolerance': 15})
    加号按钮_好友 = JCustomRecognition(roi=(813, 3, 100, 72), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e76f2e', 'points': [[3, 4, '#b73a20'], [15, 4, '#ec5026'], [13, 2, '#f7772f'], [13, 10, '#fa6828'], [14, 16, '#d74924'], [6, 4, '#dc3228'], [6, 6, '#f17028'], [10, 5, '#d81a20'], [3, 6, '#d9682c']], 'tolerance': 15})
    加号按钮_花合战 = JCustomRecognition(roi=(813, 3, 100, 72), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e76f2e', 'points': [[3, 4, '#b73a20'], [15, 4, '#ec5026'], [13, 2, '#f7772f'], [13, 10, '#fa6828'], [14, 16, '#d74924'], [6, 4, '#dc3228'], [6, 6, '#f17028'], [10, 5, '#d81a20'], [3, 6, '#d9682c']], 'tolerance': 15})
    副本组队_庭院加成 = JTemplateMatch(template=['副本/副本组队/庭院加成.png'], roi=(341, 18, 87, 84), threshold=[0.8])
    封魔界面加成 = JTemplateMatch(template=['副本/加成管理/封魔界面加成.png'], roi=(942, 0, 115, 101), threshold=[0.8])
    商店购买_庭院加成 = JTemplateMatch(template=['一键每日/庭院加成.png'], roi=(322, 1, 137, 129), threshold=[0.8])
    商店购买_加号按钮 = JCustomRecognition(roi=(813, 3, 100, 72), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e76f2e', 'points': [[3, 4, '#b73a20'], [15, 4, '#ec5026'], [13, 2, '#f7772f'], [13, 10, '#fa6828'], [14, 16, '#d74924'], [6, 4, '#dc3228'], [6, 6, '#f17028'], [10, 5, '#d81a20'], [3, 6, '#d9682c']], 'tolerance': 15})
    商店购买_加号按钮_商店 = JCustomRecognition(roi=(813, 3, 100, 72), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e76f2e', 'points': [[3, 4, '#b73a20'], [15, 4, '#ec5026'], [13, 2, '#f7772f'], [13, 10, '#fa6828'], [14, 16, '#d74924'], [6, 4, '#dc3228'], [6, 6, '#f17028'], [10, 5, '#d81a20'], [3, 6, '#d9682c']], 'tolerance': 15})
    地域鬼王_庭院加成 = JTemplateMatch(template=['副本/地域鬼王/加成.png'], roi=(315, 2, 150, 121), threshold=[0.8])
    寄养_阴阳寮 = JTemplateMatch(template=['阴阳寮/寄养/阴阳寮.png'], roi=(346, 576, 454, 135), threshold=[0.8])
    寄养_庭院加成 = JTemplateMatch(template=['阴阳寮/寄养/庭院加成.png'], roi=(220, 12, 488, 264), threshold=[0.8])
    对弈竞猜_庭院加成 = JTemplateMatch(template=['公用/加成.png'], roi=(315, 2, 150, 121), threshold=[0.8])
    右边侧栏下一页图标 = JCustomRecognition(roi=(1151, 115, 113, 480), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e4cd83', 'points': [[1, 18, '#ffec95'], [12, 20, '#ffee99'], [11, 11, '#4d280f'], [1, 8, '#785820'], [7, 6, '#875e27'], [13, 19, '#dbb26b'], [12, 19, '#e7c57b'], [9, 6, '#93561d'], [18, 16, '#36271d']], 'tolerance': 25})
    对弈竞猜入口_1 = JCustomRecognition(roi=(1169, 143, 84, 313), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#69121b', 'points': [[6, -7, '#a5d42a'], [-8, -11, '#fefeff'], [14, -11, '#ffffff'], [4, 15, '#d8e3ba'], [2, -22, '#e09d1f']], 'tolerance': 35})
    对弈竞猜入口_2 = JCustomRecognition(roi=(1169, 143, 84, 313), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#72151c', 'points': [[18, -12, '#ffffff'], [-8, -18, '#e3a129'], [11, 8, '#d34053'], [21, 16, '#d2cdc8'], [-14, -2, '#6cb623']], 'tolerance': 35})
    对弈竞猜入口_3 = JCustomRecognition(roi=(1169, 143, 84, 313), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#75151f', 'points': [[18, -12, '#e4e4e4'], [-8, -18, '#e3a129'], [11, 8, '#cd414e'], [21, 16, '#a4a19d'], [-14, -2, '#9bc467']], 'tolerance': 35})
    对弈竞猜入口_4 = JCustomRecognition(roi=(1169, 143, 84, 313), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f3f3f3', 'points': [[22, 0, '#ffffff'], [26, 10, '#dc698c'], [55, -15, '#d8d8c4'], [47, -10, '#d2d0bd'], [14, -17, '#110e0c'], [-11, -10, '#dbd4c6'], [-10, 11, '#67b61e']], 'tolerance': 35})
    庭院事务_庭院加成 = JTemplateMatch(template=['一键每日/庭院加成.png'], roi=(322, 1, 137, 129), threshold=[0.8])
    庭院事务_阴阳寮 = JTemplateMatch(template=['一键每日/每周商店/阴阳寮.png'], roi=(498, 590, 129, 120), threshold=[0.8])
    庭院事务 = JCustomRecognition(roi=(94, 264, 1141, 321), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#fff2af', 'points': [[6, 1, '#fef1bb'], [13, 1, '#f9edb7'], [16, 1, '#f5e6af'], [17, 19, '#e9d8ab'], [13, 20, '#f5e4b2'], [4, 20, '#f0e1ae'], [0, 22, '#fbf5b0'], [4, 15, '#ede1af'], [0, 9, '#fff2af'], [5, 21, '#f4e6b2']], 'tolerance': 15})
    庭院灯笼_加成 = JTemplateMatch(template=['公用/加成.png'], roi=(315, 2, 150, 121), threshold=[0.8])
    庭院灯笼 = JTemplateMatch(template=['主题/庭院灯笼/探索灯笼.png'], roi=(434, 61, 478, 176), threshold=[0.6])
    初语谧景 = JCustomRecognition(roi=(260, 94, 778, 278), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f4d29b', 'points': [[18, 61, '#ffffce'], [42, 38, '#ffe9ac'], [34, 25, '#fff8b5'], [28, 57, '#ffffd0'], [18, 4, '#414140'], [30, 15, '#ffe5ab'], [17, 19, '#fff3b8'], [45, 34, '#ffe1a8'], [2, 8, '#f9d2a3']], 'tolerance': 15})
    笔墨山河图色 = JCustomRecognition(roi=(213, 127, 579, 271), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#f5ce8f', 'points': [[12, 21, '#ffffe2'], [0, 20, '#ffffdd'], [0, 47, '#e09020'], [8, 0, '#ffe49f'], [10, 21, '#ffffbd'], [2, 0, '#0c0802'], [10, 28, '#856844'], [7, 41, '#624d37'], [0, 14, '#7f6343']], 'tolerance': 15})
    茨球灯笼 = JTemplateMatch(template=['主题/庭院灯笼/茨球灯笼.png'], roi=(204, 50, 692, 341), threshold=[0.6])
    茨球氪金 = JTemplateMatch(template=['主题/庭院灯笼/茨球氪金.png'], roi=(204, 50, 692, 341), threshold=[0.7])
    笔墨山河 = JTemplateMatch(template=['主题/庭院灯笼/笔墨山河.png'], roi=(204, 50, 692, 341), threshold=[0.7])
    望月幽庭 = JTemplateMatch(template=['主题/庭院灯笼/望月幽庭.png'], roi=(204, 50, 692, 341), threshold=[0.7])
    雪夜华庭 = JTemplateMatch(template=['主题/庭院灯笼/雪夜华庭.png'], roi=(204, 50, 692, 341), threshold=[0.7])
    云景庭院 = JTemplateMatch(template=['主题/庭院灯笼/云景庭院.png'], roi=(204, 50, 692, 341), threshold=[0.7])
    狐栖归处 = JTemplateMatch(template=['主题/庭院灯笼/狐栖归处.png'], roi=(226, 183, 963, 124), threshold=[0.65])
    龙庭庭院 = JTemplateMatch(template=['主题/庭院灯笼/龙庭庭院.png'], roi=(204, 50, 692, 341), threshold=[0.7])
    暖春翠庭 = JTemplateMatch(template=['主题/庭院灯笼/暖春翠庭.png'], roi=(204, 50, 692, 341), threshold=[0.7])
    枫色秋庭 = JTemplateMatch(template=['主题/庭院灯笼/枫色秋庭.png'], roi=(204, 50, 692, 341), threshold=[0.7])
    远洋航海 = JTemplateMatch(template=['主题/庭院灯笼/远洋航海.png'], roi=(204, 50, 692, 341), threshold=[0.7])
    织梦莲庭 = JTemplateMatch(template=['主题/庭院灯笼/织梦莲庭.png'], roi=(204, 50, 692, 341), threshold=[0.7])
    琼夜淬光 = JTemplateMatch(template=['主题/庭院灯笼/琼夜淬光.png'], roi=(204, 50, 692, 341), threshold=[0.7])
    缘结之庭 = JTemplateMatch(template=['主题/庭院灯笼/缘结之庭.png'], roi=(204, 50, 692, 341), threshold=[0.7])
    治武兵道 = JTemplateMatch(template=['主题/庭院灯笼/治武兵道.png'], roi=(204, 50, 692, 341), threshold=[0.7])
    悬赏封印_庭院加成 = JTemplateMatch(template=['公用/庭院加成.png'], roi=(300, 0, 180, 130), threshold=[0.85])
    封 = JCustomRecognition(roi=(2, 70, 1262, 438), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#454356', 'points': [[15, 0, '#baa89f'], [1, 17, '#987e5e'], [5, 8, '#fee6c2'], [14, 6, '#ffe7c0'], [8, 6, '#5d4f41'], [9, 9, '#64482c'], [4, 4, '#ffe9c8'], [15, 7, '#f2dcb1'], [13, 7, '#f5dfb3'], [17, 3, '#f1dcb3'], [0, 5, '#ffe9bd']], 'tolerance': 20})
    悬赏对勾入口 = JCustomRecognition(roi=(7, 110, 703, 476), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#9a9c97', 'points': [[2, 2, '#a0a5a5'], [3, 3, '#a3abaf'], [28, -1, '#76736d'], [27, 1, '#867f72'], [30, -2, '#818a93'], [34, -7, '#615545'], [37, -10, '#7c603e'], [7, -22, '#fde8b6'], [13, -15, '#e5c98d'], [28, -23, '#f7e6bb']], 'tolerance': 20})
    庭院界面 = JTemplateMatch(template=['公用/庭院加成.png'], roi=(328, 5, 114, 100), threshold=[0.8])
    每周商店_庭院加成 = JTemplateMatch(template=['一键每日/庭院加成.png'], roi=(322, 1, 137, 129), threshold=[0.8])
    每周商店_加号按钮 = JCustomRecognition(roi=(813, 3, 100, 72), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e76f2e', 'points': [[3, 4, '#b73a20'], [15, 4, '#ec5026'], [13, 2, '#f7772f'], [13, 10, '#fa6828'], [14, 16, '#d74924'], [6, 4, '#dc3228'], [6, 6, '#f17028'], [10, 5, '#d81a20'], [3, 6, '#d9682c']], 'tolerance': 15})
    每周商店_加号按钮_商店 = JCustomRecognition(roi=(813, 3, 100, 72), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#e76f2e', 'points': [[3, 4, '#b73a20'], [15, 4, '#ec5026'], [13, 2, '#f7772f'], [13, 10, '#fa6828'], [14, 16, '#d74924'], [6, 4, '#dc3228'], [6, 6, '#f17028'], [10, 5, '#d81a20'], [3, 6, '#d9682c']], 'tolerance': 15})
    每周商店_阴阳寮 = JTemplateMatch(template=['一键每日/每周商店/阴阳寮.png'], roi=(498, 590, 129, 120), threshold=[0.8])
    活动入口 = JCustomRecognition(roi=(8, 120, 1168, 485), custom_recognition="LegacyMultiColor", custom_recognition_param={'first': '#3e2617', 'points': [[4, 7, '#b6955c'], [6, 2, '#d4bb60'], [11, 8, '#482b16'], [10, 2, '#e1ca60'], [12, 11, '#472c19'], [15, 1, '#987a40'], [6, 7, '#674828'], [2, 10, '#fbea85'], [10, 7, '#492918'], [13, 10, '#492d1b'], [16, 1, '#3c2514']], 'tolerance': 25})
    清理御魂_邮件 = JTemplateMatch(template=['奉纳御魂/邮件.png'], roi=(1105, 2, 162, 89), threshold=[0.8])
    狭间暗域_庭院加成 = JTemplateMatch(template=['公用/庭院加成.png'], roi=(300, 0, 180, 130), threshold=[0.8])
    监听游戏异常_加成 = JTemplateMatch(template=['游戏弹窗处理/加成.png'], roi=(1095, 3, 142, 79), threshold=[0.8])
    返回_邮件 = JTemplateMatch(template=['奉纳御魂/邮件.png'], roi=(0, 0, 1280, 720), threshold=[0.8])
    进入突破界面_加成 = JTemplateMatch(template=['公用/加成.png'], roi=(315, 2, 150, 121), threshold=[0.8])
    庭院加成_遮挡 = JTemplateMatch(template=['公用/庭院加成_遮挡.png'], roi=(322, 8, 138, 90), threshold=[0.8])
    领取邮箱_庭院加成 = JTemplateMatch(template=['一键每日/庭院加成.png'], roi=(322, 1, 137, 129), threshold=[0.8])
    邮箱入口图片 = JTemplateMatch(template=['奉纳御魂/邮件.png'], roi=(1043, 2, 223, 81), threshold=[0.75])

LOCATORS = CourtyardUI.locators()

LEGACY = {('一键每日', '加号按钮'): '一键每日_加号按钮',
 ('一键每日', '加号按钮_好友'): '加号按钮_好友',
 ('一键每日', '加号按钮_花合战'): '加号按钮_花合战',
 ('一键每日', '庭院加成'): '一键每日_庭院加成',
 ('副本组队', '庭院加成'): '副本组队_庭院加成',
 ('加成管理', '封魔界面加成'): '封魔界面加成',
 ('商店购买', '加号按钮'): '商店购买_加号按钮',
 ('商店购买', '加号按钮_商店'): '商店购买_加号按钮_商店',
 ('商店购买', '庭院加成'): '商店购买_庭院加成',
 ('地域鬼王', '庭院加成'): '地域鬼王_庭院加成',
 ('寄养', '庭院加成'): '寄养_庭院加成',
 ('寄养', '阴阳寮'): '寄养_阴阳寮',
 ('对弈竞猜', '右边侧栏下一页图标'): '右边侧栏下一页图标',
 ('对弈竞猜', '对弈竞猜入口_1'): '对弈竞猜入口_1',
 ('对弈竞猜', '对弈竞猜入口_2'): '对弈竞猜入口_2',
 ('对弈竞猜', '对弈竞猜入口_3'): '对弈竞猜入口_3',
 ('对弈竞猜', '对弈竞猜入口_4'): '对弈竞猜入口_4',
 ('对弈竞猜', '庭院加成'): '对弈竞猜_庭院加成',
 ('庭院事务', '庭院事务'): '庭院事务',
 ('庭院事务', '庭院加成'): '庭院事务_庭院加成',
 ('庭院事务', '阴阳寮'): '庭院事务_阴阳寮',
 ('庭院灯笼', '云景庭院'): '云景庭院',
 ('庭院灯笼', '初语谧景'): '初语谧景',
 ('庭院灯笼', '加成'): '庭院灯笼_加成',
 ('庭院灯笼', '庭院灯笼'): '庭院灯笼',
 ('庭院灯笼', '暖春翠庭'): '暖春翠庭',
 ('庭院灯笼', '望月幽庭'): '望月幽庭',
 ('庭院灯笼', '枫色秋庭'): '枫色秋庭',
 ('庭院灯笼', '治武兵道'): '治武兵道',
 ('庭院灯笼', '狐栖归处'): '狐栖归处',
 ('庭院灯笼', '琼夜淬光'): '琼夜淬光',
 ('庭院灯笼', '笔墨山河'): '笔墨山河',
 ('庭院灯笼', '笔墨山河图色'): '笔墨山河图色',
 ('庭院灯笼', '织梦莲庭'): '织梦莲庭',
 ('庭院灯笼', '缘结之庭'): '缘结之庭',
 ('庭院灯笼', '茨球氪金'): '茨球氪金',
 ('庭院灯笼', '茨球灯笼'): '茨球灯笼',
 ('庭院灯笼', '远洋航海'): '远洋航海',
 ('庭院灯笼', '雪夜华庭'): '雪夜华庭',
 ('庭院灯笼', '龙庭庭院'): '龙庭庭院',
 ('悬赏封印', '封'): '封',
 ('悬赏封印', '庭院加成'): '悬赏封印_庭院加成',
 ('悬赏封印', '悬赏对勾入口'): '悬赏对勾入口',
 ('探索', '庭院界面'): '庭院界面',
 ('每周商店', '加号按钮'): '每周商店_加号按钮',
 ('每周商店', '加号按钮_商店'): '每周商店_加号按钮_商店',
 ('每周商店', '庭院加成'): '每周商店_庭院加成',
 ('每周商店', '阴阳寮'): '每周商店_阴阳寮',
 ('活动二', '活动入口'): '活动入口',
 ('清理御魂', '邮件'): '清理御魂_邮件',
 ('狭间暗域', '庭院加成'): '狭间暗域_庭院加成',
 ('监听游戏异常', '加成'): '监听游戏异常_加成',
 ('返回', '邮件'): '返回_邮件',
 ('进入突破界面', '加成'): '进入突破界面_加成',
 ('进入突破界面', '庭院加成_遮挡'): '庭院加成_遮挡',
 ('领取邮箱', '庭院加成'): '领取邮箱_庭院加成',
 ('领取邮箱', '邮箱入口图片'): '邮箱入口图片'}

CLICK_AREAS = {'副本组队_庭院加成': (1197, 600, 76, 106),
 '加号按钮_好友': (883, 626, 50, 45),
 '加号按钮_花合战': (769, 622, 51, 38),
 '商店购买_加号按钮_商店': (664, 622, 38, 44),
 '寄养_庭院加成': (1179, 595, 79, 116),
 '庭院加成_遮挡': (14, 457, 205, 105),
 '每周商店_加号按钮_商店': (664, 622, 38, 44)}

METADATA = {'一键每日_加号按钮': {'colorS': [[3, 4, '#b73a20'],
                          [15, 4, '#ec5026'],
                          [13, 2, '#f7772f'],
                          [13, 10, '#fa6828'],
                          [14, 16, '#d74924'],
                          [6, 4, '#dc3228'],
                          [6, 6, '#f17028'],
                          [10, 5, '#d81a20'],
                          [3, 6, '#d9682c']],
               'firstColor': '#e76f2e',
               'region': [813, 3, 913, 75],
               'template': '加号按钮',
               'threshold': 15},
 '一键每日_庭院加成': {'region': [322, 1, 459, 130], 'template': './img/一键每日/庭院加成.bmp', 'threshold': 0.8},
 '云景庭院': {'region': [204, 50, 896, 391], 'template': './img/主题/庭院灯笼/云景庭院.bmp', 'threshold': 0.7},
 '初语谧景': {'colorS': [[18, 61, '#ffffce'],
                     [42, 38, '#ffe9ac'],
                     [34, 25, '#fff8b5'],
                     [28, 57, '#ffffd0'],
                     [18, 4, '#414140'],
                     [30, 15, '#ffe5ab'],
                     [17, 19, '#fff3b8'],
                     [45, 34, '#ffe1a8'],
                     [2, 8, '#f9d2a3']],
          'firstColor': '#f4d29b',
          'region': [260, 94, 1038, 372],
          'template': '初语谧景',
          'threshold': 15},
 '副本组队_庭院加成': {'clickRegion': [1197, 600, 1273, 706],
               'disableGesture': True,
               'region': [341, 18, 428, 102],
               'template': './img/副本/副本组队/庭院加成.bmp',
               'threshold': 0.8},
 '加号按钮_好友': {'clickRegion': [883, 626, 933, 671],
             'colorS': [[3, 4, '#b73a20'],
                        [15, 4, '#ec5026'],
                        [13, 2, '#f7772f'],
                        [13, 10, '#fa6828'],
                        [14, 16, '#d74924'],
                        [6, 4, '#dc3228'],
                        [6, 6, '#f17028'],
                        [10, 5, '#d81a20'],
                        [3, 6, '#d9682c']],
             'firstColor': '#e76f2e',
             'region': [813, 3, 913, 75],
             'template': '加号按钮',
             'threshold': 15},
 '加号按钮_花合战': {'clickRegion': [769, 622, 820, 660],
              'colorS': [[3, 4, '#b73a20'],
                         [15, 4, '#ec5026'],
                         [13, 2, '#f7772f'],
                         [13, 10, '#fa6828'],
                         [14, 16, '#d74924'],
                         [6, 4, '#dc3228'],
                         [6, 6, '#f17028'],
                         [10, 5, '#d81a20'],
                         [3, 6, '#d9682c']],
              'firstColor': '#e76f2e',
              'region': [813, 3, 913, 75],
              'template': '加号按钮',
              'threshold': 15},
 '右边侧栏下一页图标': {'colorS': [[1, 18, '#ffec95'],
                          [12, 20, '#ffee99'],
                          [11, 11, '#4d280f'],
                          [1, 8, '#785820'],
                          [7, 6, '#875e27'],
                          [13, 19, '#dbb26b'],
                          [12, 19, '#e7c57b'],
                          [9, 6, '#93561d'],
                          [18, 16, '#36271d']],
               'firstColor': '#e4cd83',
               'region': [1151, 115, 1264, 595],
               'template': '右边侧栏下一页图标',
               'threshold': 25},
 '商店购买_加号按钮': {'colorS': [[3, 4, '#b73a20'],
                          [15, 4, '#ec5026'],
                          [13, 2, '#f7772f'],
                          [13, 10, '#fa6828'],
                          [14, 16, '#d74924'],
                          [6, 4, '#dc3228'],
                          [6, 6, '#f17028'],
                          [10, 5, '#d81a20'],
                          [3, 6, '#d9682c']],
               'firstColor': '#e76f2e',
               'region': [813, 3, 913, 75],
               'template': '加号按钮',
               'threshold': 15},
 '商店购买_加号按钮_商店': {'clickRegion': [664, 622, 702, 666],
                  'colorS': [[3, 4, '#b73a20'],
                             [15, 4, '#ec5026'],
                             [13, 2, '#f7772f'],
                             [13, 10, '#fa6828'],
                             [14, 16, '#d74924'],
                             [6, 4, '#dc3228'],
                             [6, 6, '#f17028'],
                             [10, 5, '#d81a20'],
                             [3, 6, '#d9682c']],
                  'firstColor': '#e76f2e',
                  'region': [813, 3, 913, 75],
                  'template': '加号按钮_商店',
                  'threshold': 15},
 '商店购买_庭院加成': {'region': [322, 1, 459, 130], 'template': './img/一键每日/庭院加成.bmp', 'threshold': 0.8},
 '地域鬼王_庭院加成': {'region': [315, 2, 465, 123], 'template': './img/副本/地域鬼王/加成.bmp', 'threshold': 0.8},
 '寄养_庭院加成': {'clickRegion': [1179, 595, 1258, 711],
             'region': [220, 12, 708, 276],
             'template': './img/阴阳寮/寄养/庭院加成.bmp',
             'threshold': 0.8},
 '寄养_阴阳寮': {'region': [346, 576, 800, 711], 'template': './img/阴阳寮/寄养/阴阳寮.bmp', 'threshold': 0.8},
 '对弈竞猜_庭院加成': {'region': [315, 2, 465, 123], 'silent': True, 'template': './img/公用/加成.bmp', 'threshold': 0.8},
 '对弈竞猜入口_1': {'colorS': [[6, -7, '#a5d42a'],
                         [-8, -11, '#fefeff'],
                         [14, -11, '#ffffff'],
                         [4, 15, '#d8e3ba'],
                         [2, -22, '#e09d1f']],
              'firstColor': '#69121b',
              'region': [1169, 143, 1253, 456],
              'template': '对弈竞猜入口_1',
              'threshold': 35},
 '对弈竞猜入口_2': {'colorS': [[18, -12, '#ffffff'],
                         [-8, -18, '#e3a129'],
                         [11, 8, '#d34053'],
                         [21, 16, '#d2cdc8'],
                         [-14, -2, '#6cb623']],
              'firstColor': '#72151c',
              'region': [1169, 143, 1253, 456],
              'template': '对弈竞猜入口_2',
              'threshold': 35},
 '对弈竞猜入口_3': {'colorS': [[18, -12, '#e4e4e4'],
                         [-8, -18, '#e3a129'],
                         [11, 8, '#cd414e'],
                         [21, 16, '#a4a19d'],
                         [-14, -2, '#9bc467']],
              'firstColor': '#75151f',
              'region': [1169, 143, 1253, 456],
              'template': '对弈竞猜入口_3',
              'threshold': 35},
 '对弈竞猜入口_4': {'colorS': [[22, 0, '#ffffff'],
                         [26, 10, '#dc698c'],
                         [55, -15, '#d8d8c4'],
                         [47, -10, '#d2d0bd'],
                         [14, -17, '#110e0c'],
                         [-11, -10, '#dbd4c6'],
                         [-10, 11, '#67b61e']],
              'firstColor': '#f3f3f3',
              'region': [1169, 143, 1253, 456],
              'template': '对弈竞猜入口_4',
              'threshold': 35},
 '封': {'colorS': [[15, 0, '#baa89f'],
                  [1, 17, '#987e5e'],
                  [5, 8, '#fee6c2'],
                  [14, 6, '#ffe7c0'],
                  [8, 6, '#5d4f41'],
                  [9, 9, '#64482c'],
                  [4, 4, '#ffe9c8'],
                  [15, 7, '#f2dcb1'],
                  [13, 7, '#f5dfb3'],
                  [17, 3, '#f1dcb3'],
                  [0, 5, '#ffe9bd']],
       'firstColor': '#454356',
       'region': [2, 70, 1264, 508],
       'template': '封',
       'threshold': 20},
 '封魔界面加成': {'disableGesture': True,
            'region': [942, 0, 1057, 101],
            'silent': True,
            'template': './img/副本/加成管理/封魔界面加成.bmp',
            'threshold': 0.8},
 '庭院事务': {'colorS': [[6, 1, '#fef1bb'],
                     [13, 1, '#f9edb7'],
                     [16, 1, '#f5e6af'],
                     [17, 19, '#e9d8ab'],
                     [13, 20, '#f5e4b2'],
                     [4, 20, '#f0e1ae'],
                     [0, 22, '#fbf5b0'],
                     [4, 15, '#ede1af'],
                     [0, 9, '#fff2af'],
                     [5, 21, '#f4e6b2']],
          'firstColor': '#fff2af',
          'region': [94, 264, 1235, 585],
          'template': '庭院事务',
          'threshold': 15},
 '庭院事务_庭院加成': {'region': [322, 1, 459, 130], 'template': './img/一键每日/庭院加成.bmp', 'threshold': 0.8},
 '庭院事务_阴阳寮': {'disableGesture': True,
              'region': [498, 590, 627, 710],
              'template': './img/一键每日/每周商店/阴阳寮.bmp',
              'threshold': 0.8},
 '庭院加成_遮挡': {'clickRegion': [14, 457, 219, 562],
             'region': [322, 8, 460, 98],
             'template': './img/公用/庭院加成_遮挡.bmp',
             'threshold': 0.8},
 '庭院灯笼': {'region': [434, 61, 912, 237], 'template': './img/主题/庭院灯笼/探索灯笼.bmp', 'threshold': 0.6},
 '庭院灯笼_加成': {'region': [315, 2, 465, 123], 'template': './img/公用/加成.bmp', 'threshold': 0.8},
 '庭院界面': {'region': [328, 5, 442, 105], 'template': './img/公用/庭院加成.bmp', 'threshold': 0.8},
 '悬赏对勾入口': {'colorS': [[2, 2, '#a0a5a5'],
                       [3, 3, '#a3abaf'],
                       [28, -1, '#76736d'],
                       [27, 1, '#867f72'],
                       [30, -2, '#818a93'],
                       [34, -7, '#615545'],
                       [37, -10, '#7c603e'],
                       [7, -22, '#fde8b6'],
                       [13, -15, '#e5c98d'],
                       [28, -23, '#f7e6bb']],
            'firstColor': '#9a9c97',
            'region': [7, 110, 710, 586],
            'template': '悬赏对勾入口',
            'threshold': 20},
 '悬赏封印_庭院加成': {'region': [300, 0, 480, 130], 'template': './img/公用/庭院加成.bmp', 'threshold': 0.85},
 '暖春翠庭': {'region': [204, 50, 896, 391], 'template': './img/主题/庭院灯笼/暖春翠庭.bmp', 'threshold': 0.7},
 '望月幽庭': {'region': [204, 50, 896, 391], 'template': './img/主题/庭院灯笼/望月幽庭.bmp', 'threshold': 0.7},
 '枫色秋庭': {'region': [204, 50, 896, 391], 'template': './img/主题/庭院灯笼/枫色秋庭.bmp', 'threshold': 0.7},
 '每周商店_加号按钮': {'colorS': [[3, 4, '#b73a20'],
                          [15, 4, '#ec5026'],
                          [13, 2, '#f7772f'],
                          [13, 10, '#fa6828'],
                          [14, 16, '#d74924'],
                          [6, 4, '#dc3228'],
                          [6, 6, '#f17028'],
                          [10, 5, '#d81a20'],
                          [3, 6, '#d9682c']],
               'firstColor': '#e76f2e',
               'region': [813, 3, 913, 75],
               'template': '加号按钮',
               'threshold': 15},
 '每周商店_加号按钮_商店': {'clickRegion': [664, 622, 702, 666],
                  'colorS': [[3, 4, '#b73a20'],
                             [15, 4, '#ec5026'],
                             [13, 2, '#f7772f'],
                             [13, 10, '#fa6828'],
                             [14, 16, '#d74924'],
                             [6, 4, '#dc3228'],
                             [6, 6, '#f17028'],
                             [10, 5, '#d81a20'],
                             [3, 6, '#d9682c']],
                  'firstColor': '#e76f2e',
                  'region': [813, 3, 913, 75],
                  'template': '加号按钮_商店',
                  'threshold': 15},
 '每周商店_庭院加成': {'region': [322, 1, 459, 130], 'template': './img/一键每日/庭院加成.bmp', 'threshold': 0.8},
 '每周商店_阴阳寮': {'disableGesture': True,
              'region': [498, 590, 627, 710],
              'template': './img/一键每日/每周商店/阴阳寮.bmp',
              'threshold': 0.8},
 '治武兵道': {'region': [204, 50, 896, 391], 'template': './img/主题/庭院灯笼/治武兵道.bmp', 'threshold': 0.7},
 '活动入口': {'colorS': [[4, 7, '#b6955c'],
                     [6, 2, '#d4bb60'],
                     [11, 8, '#482b16'],
                     [10, 2, '#e1ca60'],
                     [12, 11, '#472c19'],
                     [15, 1, '#987a40'],
                     [6, 7, '#674828'],
                     [2, 10, '#fbea85'],
                     [10, 7, '#492918'],
                     [13, 10, '#492d1b'],
                     [16, 1, '#3c2514']],
          'firstColor': '#3e2617',
          'region': [8, 120, 1176, 605],
          'template': '活动入口',
          'threshold': 25},
 '清理御魂_邮件': {'region': [1105, 2, 1267, 91], 'template': './img/奉纳御魂/邮件.bmp', 'threshold': 0.8},
 '狐栖归处': {'region': [226, 183, 1189, 307], 'template': './img/主题/庭院灯笼/狐栖归处.bmp', 'threshold': 0.65},
 '狭间暗域_庭院加成': {'region': [300, 0, 480, 130], 'template': './img/公用/庭院加成.bmp', 'threshold': 0.8},
 '琼夜淬光': {'region': [204, 50, 896, 391], 'template': './img/主题/庭院灯笼/琼夜淬光.bmp', 'threshold': 0.7},
 '监听游戏异常_加成': {'region': [1095, 3, 1237, 82], 'template': './img/游戏弹窗处理/加成.bmp', 'threshold': 0.8},
 '笔墨山河': {'region': [204, 50, 896, 391], 'template': './img/主题/庭院灯笼/笔墨山河.bmp', 'threshold': 0.7},
 '笔墨山河图色': {'colorS': [[12, 21, '#ffffe2'],
                       [0, 20, '#ffffdd'],
                       [0, 47, '#e09020'],
                       [8, 0, '#ffe49f'],
                       [10, 21, '#ffffbd'],
                       [2, 0, '#0c0802'],
                       [10, 28, '#856844'],
                       [7, 41, '#624d37'],
                       [0, 14, '#7f6343']],
            'firstColor': '#f5ce8f',
            'region': [213, 127, 792, 398],
            'template': '笔墨山河图色',
            'threshold': 15},
 '织梦莲庭': {'region': [204, 50, 896, 391], 'template': './img/主题/庭院灯笼/织梦莲庭.bmp', 'threshold': 0.7},
 '缘结之庭': {'region': [204, 50, 896, 391], 'template': './img/主题/庭院灯笼/缘结之庭.bmp', 'threshold': 0.7},
 '茨球氪金': {'region': [204, 50, 896, 391], 'template': './img/主题/庭院灯笼/茨球氪金.bmp', 'threshold': 0.7},
 '茨球灯笼': {'region': [204, 50, 896, 391], 'template': './img/主题/庭院灯笼/茨球灯笼.bmp', 'threshold': 0.6},
 '返回_邮件': {'template': './img/奉纳御魂/邮件.bmp', 'threshold': 0.8},
 '进入突破界面_加成': {'region': [315, 2, 465, 123], 'template': './img/公用/加成.bmp', 'threshold': 0.8},
 '远洋航海': {'region': [204, 50, 896, 391], 'template': './img/主题/庭院灯笼/远洋航海.bmp', 'threshold': 0.7},
 '邮箱入口图片': {'disableGesture': True,
            'region': [1043, 2, 1266, 83],
            'template': './img/奉纳御魂/邮件.bmp',
            'threshold': 0.75},
 '雪夜华庭': {'region': [204, 50, 896, 391], 'template': './img/主题/庭院灯笼/雪夜华庭.bmp', 'threshold': 0.7},
 '领取邮箱_庭院加成': {'region': [322, 1, 459, 130], 'template': './img/一键每日/庭院加成.bmp', 'threshold': 0.8},
 '龙庭庭院': {'region': [204, 50, 896, 391], 'template': './img/主题/庭院灯笼/龙庭庭院.bmp', 'threshold': 0.7}}

SETTLEMENTS = {}

DATA = {('一键每日', '打开卷轴区域'): [1212, 616, 1276, 676],
 ('商店购买', '打开卷轴区域'): [1212, 616, 1276, 676],
 ('每周商店', '打开卷轴区域'): [1212, 616, 1276, 676]}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/bounty/expected.json', 'tests/fixtures/live/hyakki/expected.json')


class CourtyardEntryUI(UI):
    庭院事务清单 = JTemplateMatch(template=['live/courtyard_agency_list.png'], roi=(94, 264, 1141, 321),
                            threshold=[.89])
    町中招牌 = JTemplateMatch(template=['live/courtyard_town_sign.png'], roi=(400, 180, 655, 270), threshold=[0.88])
    版本活动入口 = JOCR(roi=(1174, 172, 59, 28), expected=['^活动$'], threshold=0.5, only_rec=True)
    # The badge shifts within the upper-left courtyard and changes to a check mark when ready.
    悬赏封印入口 = JTemplateMatch(template=['live/bounty_seal_center.png', 'live/bounty_claim_badge.png'],
                                roi=(145, 86, 201, 110), threshold=[0.88, 0.88])


LOCATORS.update(CourtyardEntryUI.locators())
