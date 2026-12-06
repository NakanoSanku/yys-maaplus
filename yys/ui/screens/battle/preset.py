"""阵容预设面板。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from dataclasses import replace

from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'preset'
SCREEN_NAME = '阵容预设面板'
SCENARIO = 'battle'
SCENARIO_NAME = '公共战斗与结算'
FIXTURES = ()


class PresetUI(UI):
    出战 = JCustomRecognition(roi=(250, 250, 800, 450), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['阵容预设/出战.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    预设滑块 = JTemplateMatch(template=['阵容预设/预设滑块.png'], roi=(753, 152, 519, 564), threshold=[0.85])
    紧凑预设边框 = JTemplateMatch(template=['阵容预设/紧凑预设边框.png'], roi=(914, 502, 54, 47), threshold=[0.93])
    首队编号 = JTemplateMatch(template=['阵容预设/首队编号.png'], roi=(560, 163, 34, 34), threshold=[0.93])
    预设组名 = JOCR(roi=(412, 158, 104, 356), expected=['.+'])
    预设队名 = JOCR(roi=(562, 157, 242, 319), expected=['.+'])
    御魂快捷更换 = JTemplateMatch(template=['阵容预设/御魂快捷更换.png'], roi=(864, 158, 49, 317), threshold=[0.8])
    第四队御魂按钮 = JTemplateMatch(template=['阵容预设/第四队御魂按钮.png'],
                              roi=(863, 444, 49, 38), threshold=[0.92])
    选中队伍边框 = JTemplateMatch(template=['阵容预设/选中队伍边框.png'], roi=(526, 143, 31, 338), threshold=[0.9])
    选中小组边框 = JCustomRecognition(
        roi=(414, 151, 6, 381), custom_recognition='LegacyMultiColor',
        custom_recognition_param={
            'first': '#f8d18d', 'tolerance': 12,
            'points': [[30, 0, '#f8d89f'], [97, 0, '#f3c16d'], [0, 5, '#f8d18d']],
        },
    )
    预设御魂已使用 = JOCR(roi=(420, 160, 440, 105), expected=['全队正在使用预设御魂和阴阳术'])
    预设御魂未保存 = JOCR(roi=(222, 162, 836, 57), expected=['完成全队式神的御魂预设后'])
    预设出战成功 = JOCR(roi=(515, 160, 250, 105), expected=['^设置成功$'])

LOCATORS = PresetUI.locators()

LEGACY = {('预设阵容', '出战'): '出战', ('预设阵容', '预设滑块'): '预设滑块'}

CLICK_AREAS = {'预设滑块': (208, 668, 230, 48)}

METADATA = {'出战': {'colorMatchRatio': 0.5,
        'colorSampleCount': 9,
        'colorThreshold': 20,
        'disableGesture': True,
        'isColor': True,
        'region': [250, 250, 1050, 700],
        'template': './img/阵容预设/出战.bmp',
        'threshold': 0.8},
 '预设滑块': {'clickRegion': [208, 668, 438, 716],
          'disableGesture': True,
          'region': [753, 152, 1272, 716],
          'template': './img/阵容预设/预设滑块.bmp',
          'threshold': 0.85}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/preset_switch/expected.json',
             'tests/fixtures/live/exploration_preset/expected.json',
             'tests/fixtures/live/hero_experience/expected.json',
             'tests/fixtures/live/investigation/expected.json',
             'tests/fixtures/live/raid_preset/expected.json',
             'tests/fixtures/live/sougenbi_preset/expected.json',
             'tests/fixtures/live/secret_preset/expected.json')


# The chapter map opens a taller panel, further left and lower on the screen.
class ExplorationPresetUI(UI):
    探索预设组名 = replace(PresetUI.预设组名, roi=(365, 225, 109, 377))
    探索预设队名 = replace(PresetUI.预设队名, roi=(515, 223, 237, 374))
    探索选中队伍边框 = replace(PresetUI.选中队伍边框, roi=(477, 215, 49, 390))
    探索御魂快捷更换 = replace(PresetUI.御魂快捷更换, roi=(817, 220, 49, 377), threshold=[0.86])
    探索选中小组边框 = JCustomRecognition(
        roi=(365, 227, 5, 374), custom_recognition='LegacyMultiColor',
        custom_recognition_param={
            'first': '#dfb056', 'tolerance': 12,
            'points': [[4, 0, '#f8d28e'], [15, 0, '#f8d89f'], [98, 0, '#f3c16d']],
        },
    )


LOCATORS.update(ExplorationPresetUI.locators())


# The breakthrough board opens the picker beside the right-hand board tabs.
class RaidPresetUI(UI):
    突破预设滑块 = replace(PresetUI.预设滑块, roi=(1146, 174, 35, 335))
    突破预设组名 = replace(PresetUI.预设组名, roi=(638, 178, 104, 356))
    突破预设队名 = replace(PresetUI.预设队名, roi=(788, 177, 242, 319))
    突破选中队伍边框 = replace(PresetUI.选中队伍边框, roi=(755, 176, 27, 319))
    突破选中小组边框 = replace(ExplorationPresetUI.探索选中小组边框, roi=(637, 178, 5, 360))
    突破御魂快捷更换 = replace(PresetUI.御魂快捷更换, roi=(1090, 178, 49, 317), threshold=[0.86])


LOCATORS.update(RaidPresetUI.locators())


class DiguiPresetUI(UI):
    地鬼预设滑块 = replace(PresetUI.预设滑块, roi=(1119, 158, 38, 320))
    地鬼预设组名 = replace(PresetUI.预设组名, roi=(613, 148, 104, 374))
    地鬼预设队名 = replace(PresetUI.预设队名, roi=(763, 148, 242, 319))
    地鬼选中队伍边框 = replace(PresetUI.选中队伍边框, roi=(730, 141, 28, 334))
    地鬼选中小组边框 = replace(ExplorationPresetUI.探索选中小组边框, roi=(611, 145, 5, 374))
    地鬼御魂快捷更换 = replace(PresetUI.御魂快捷更换, roi=(1065, 149, 49, 319), threshold=[0.86])
    地鬼出战 = replace(PresetUI.出战, roi=(850, 461, 152, 66))


LOCATORS.update(DiguiPresetUI.locators())


class YinjiePresetUI(UI):
    阴界预设边框 = JTemplateMatch(template=['live/yinjie_preset_frame.png'], roi=(538, 520, 56, 58), threshold=[0.94])
    阴界预设组名 = replace(PresetUI.预设组名, roi=(41, 192, 105, 368))
    阴界预设队名 = replace(PresetUI.预设队名, roi=(220, 191, 200, 317))
    阴界选中小组边框 = replace(ExplorationPresetUI.探索选中小组边框, roi=(36, 189, 9, 368))
    阴界选中队伍边框 = replace(PresetUI.选中队伍边框, roi=(154, 184, 28, 325))
    阴界首队编号 = JTemplateMatch(template=['live/yinjie_preset_first.png'], roi=(182, 189, 41, 39), threshold=[0.94])
    阴界御魂快捷更换 = JTemplateMatch(template=['live/yinjie_preset_soul.png'], roi=(491, 189, 45, 319), threshold=[0.86])
    阴界出战 = replace(PresetUI.出战, roi=(286, 507, 141, 59))


LOCATORS.update(YinjiePresetUI.locators())


class InvestigationPresetUI(UI):
    探查预设滑块 = replace(PresetUI.预设滑块, roi=(1107, 145, 39, 323))
    探查预设组名 = replace(PresetUI.预设组名, roi=(597, 148, 109, 369))
    探查预设队名 = replace(PresetUI.预设队名, roi=(749, 147, 242, 321))
    探查选中队伍边框 = replace(PresetUI.选中队伍边框, roi=(710, 139, 31, 339))
    探查选中小组边框 = replace(ExplorationPresetUI.探索选中小组边框, roi=(595, 148, 8, 371))
    探查御魂快捷更换 = replace(PresetUI.御魂快捷更换, roi=(1050, 145, 45, 325))


LOCATORS.update(InvestigationPresetUI.locators())


class ContractPresetUI(UI):
    结契预设滑块 = replace(PresetUI.预设滑块, roi=(933, 145, 39, 323))
    结契预设组名 = replace(PresetUI.预设组名, roi=(425, 148, 108, 369))
    结契预设队名 = replace(PresetUI.预设队名, roi=(575, 147, 242, 321))
    结契选中队伍边框 = replace(PresetUI.选中队伍边框, roi=(537, 139, 32, 339))
    结契选中小组边框 = replace(ExplorationPresetUI.探索选中小组边框, roi=(421, 148, 9, 371))
    结契御魂快捷更换 = replace(PresetUI.御魂快捷更换, roi=(876, 145, 48, 324))


LOCATORS.update(ContractPresetUI.locators())


class HeroPresetUI(UI):
    英杰预设滑块 = replace(PresetUI.预设滑块, roi=(1068, 143, 39, 323))
    英杰预设组名 = replace(PresetUI.预设组名, roi=(558, 146, 109, 369))
    英杰预设队名 = replace(PresetUI.预设队名, roi=(710, 145, 242, 321))
    英杰选中队伍边框 = replace(PresetUI.选中队伍边框, roi=(672, 137, 31, 339))
    英杰选中小组边框 = replace(ExplorationPresetUI.探索选中小组边框, roi=(556, 146, 8, 371))
    英杰御魂快捷更换 = replace(PresetUI.御魂快捷更换, roi=(1011, 143, 45, 325))


LOCATORS.update(HeroPresetUI.locators())


class RosterPresetUI(UI):
    式神录标题 = JTemplateMatch(template=['live/roster_title.png'], roi=(91, 3, 125, 49), threshold=[0.9])
    式神录预设 = JOCR(roi=(326, 73, 98, 50), expected=['^预设$'])
    式神录队伍预设 = JOCR(roi=(721, 81, 138, 43), expected=['^队伍预设$'])
    式神录装备御魂成功 = JOCR(roi=(480, 210, 320, 57), expected=['^(?:装备御魂成功|全队正在使用预设御魂)$'])
    式神录返回 = JTemplateMatch(template=['阵容预设/式神录返回.png'], roi=(7, 0, 72, 65), threshold=[0.9])
    式神录预设组名 = JOCR(roi=(1085, 76, 155, 545), expected=['.+'])
    式神录预设队名 = JOCR(roi=(578, 142, 270, 480), expected=['.+'])
    式神录选中小组边框 = JCustomRecognition(
        roi=(1088, 75, 5, 553), custom_recognition='LegacyMultiColor',
        custom_recognition_param={
            'first': '#f9cf8d', 'tolerance': 12,
            'points': [[25, 0, '#f8d89e'], [148, 0, '#f4c06b'], [0, 6, '#f9cf8d']],
        },
    )
    式神录预设列表顶部 = JTemplateMatch(
        template=['阵容预设/式神录预设滑块.png'], roi=(1022, 122, 41, 46), threshold=[0.95],
    )
    式神录预设列表滑块 = replace(式神录预设列表顶部, roi=(1022, 124, 42, 510), threshold=[0.88])
    式神录预设列表底部 = JTemplateMatch(template=['live/roster_list_bottom.png'], roi=(1021, 582, 43, 56),
                                  threshold=[0.92])
    式神录队伍行 = JTemplateMatch(
        template=['live/roster_team_row.png', 'live/roster_team_row_active.png'],
        roi=(515, 129, 43, 497), threshold=[0.93, 0.93],
    )
    式神录队伍行文字 = JOCR(roi=(574, 133, 306, 490), expected=['.+'])
    式神录御魂快捷更换 = JTemplateMatch(
        template=['阵容预设/式神录换装图标.png'], roi=(967, 140, 50, 491), threshold=[0.88],
    )
    式神录选中御魂快捷更换 = replace(式神录御魂快捷更换, template=['阵容预设/式神录选中换装图标.png'],
                                  threshold=[0.9])


class ReadyPresetUI(UI):
    备战预设灯笼 = JTemplateMatch(
        template=['阵容预设/备战预设灯笼.png'], roi=(24, 627, 69, 93), threshold=[0.87],
    )
    备战预设滑块 = JTemplateMatch(
        template=['阵容预设/备战预设滑块.png'], roi=(669, 246, 38, 368), threshold=[0.88],
    )
    备战预设组名 = JOCR(roi=(29, 238, 137, 451), expected=['.+'])
    备战预设队名 = JOCR(roi=(261, 239, 309, 392), expected=['.+'])
    备战第1队编号 = JTemplateMatch(
        template=['阵容预设/备战第1队编号.png'], roi=(229, 236, 19, 395), threshold=[0.94],
    )
    备战第2队编号 = replace(备战第1队编号, template=['阵容预设/备战第2队编号.png'])
    备战第3队编号 = replace(备战第1队编号, template=['阵容预设/备战第3队编号.png'])
    备战第4队编号 = replace(备战第1队编号, template=['阵容预设/备战第4队编号.png'])
    备战选中小组边框 = JCustomRecognition(
        roi=(36, 228, 5, 449), custom_recognition='LegacyMultiColor',
        custom_recognition_param={
            'first': '#f8d18d', 'tolerance': 12,
            'points': [[23, 0, '#f8d89f'], [123, 0, '#f3c16d'], [0, 5, '#f8d18d']],
        },
    )
    备战选中队伍边框 = JTemplateMatch(
        template=['阵容预设/备战选中队伍边框.png'], roi=(176, 221, 26, 409), threshold=[0.88],
    )
    备战预设出战 = JTemplateMatch(
        template=['阵容预设/备战预设出战.png'], roi=(341, 630, 169, 77), threshold=[0.92],
    )
    备战预设已出战 = JTemplateMatch(
        template=['阵容预设/备战预设出战标记.png'], roi=(602, 228, 53, 403), threshold=[0.9],
    )
    备战调整御魂 = JTemplateMatch(
        template=['阵容预设/备战调整御魂.png'], roi=(984, 629, 109, 91), threshold=[0.89],
    )
    备战御魂页 = JOCR(roi=(94, 13, 95, 52), expected=['^御魂$'])
    备战御魂返回 = JTemplateMatch(
        template=['阵容预设/备战御魂返回.png'], roi=(7, 0, 76, 78), threshold=[0.90],
    )


LOCATORS.update(RosterPresetUI.locators())
LOCATORS.update(ReadyPresetUI.locators())
