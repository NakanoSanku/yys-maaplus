"""突破对手详情页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from dataclasses import replace
from functools import lru_cache

from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'raid_target_dialog'
SCREEN_NAME = '突破对手详情页'
SCENARIO = 'raid'
SCENARIO_NAME = '个人与寮突破'
FIXTURES = ()


class RaidTargetDialogUI(UI):
    个突_进攻 = JTemplateMatch(template=['突破/进攻.png'], roi=(128, 122, 1152, 598), threshold=[0.7])
    阵容上锁 = JTemplateMatch(template=['突破/阵容上锁.png'], roi=(794, 562, 91, 74), threshold=[0.8])
    阵容解锁 = JTemplateMatch(template=['突破/阵容解锁.png'], roi=(794, 562, 91, 74), threshold=[0.8])
    式神录 = JCustomRecognition(roi=(1175, 578, 104, 122), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['公用/式神录.png'], 'thresholds': [0.9], 'tolerance': 8, 'samples': 1, 'ratio': 0.7})
    # The left panel dims once the opponent guild is stamped 「已攻破」 (live 2026-12-05 21:57):
    # the normal lock scored 0.65 there, so neither state matched and the board waited without input.
    寮突上锁 = JTemplateMatch(template=['突破/寮突/寮突上锁.png', 'live/guild_lock_locked_dimmed.png'],
                          roi=(173, 586, 97, 63), threshold=[0.8, 0.8])
    寮突解锁 = JTemplateMatch(template=['突破/寮突/寮突解锁.png', 'live/guild_lock_unlocked_dimmed.png'],
                          roi=(173, 586, 97, 63), threshold=[0.8, 0.8])
    进攻 = JTemplateMatch(template=['突破/进攻.png'], roi=(395, 115, 716, 597), threshold=[0.7])
    个突寮突预设 = JTemplateMatch(template=['阵容预设/个突寮突预设.png'], roi=(1161, 499, 112, 194), threshold=[0.8])

LOCATORS = RaidTargetDialogUI.locators()

LEGACY = {('个人突破', '个突_进攻'): '个突_进攻',
 ('个人突破', '阵容上锁'): '阵容上锁',
 ('个人突破', '阵容解锁'): '阵容解锁',
 ('寮突', '寮突上锁'): '寮突上锁',
 ('寮突', '寮突解锁'): '寮突解锁',
 ('寮突', '式神录'): '式神录',
 ('寮突', '进攻'): '进攻',
 ('预设阵容', '个突寮突预设'): '个突寮突预设'}

CLICK_AREAS = {}

METADATA = {'个突_进攻': {'region': [128, 122, 1280, 720], 'template': './img/突破/进攻.bmp', 'threshold': 0.7},
 '个突寮突预设': {'disableGesture': True,
            'region': [1161, 499, 1273, 693],
            'template': './img/阵容预设/个突寮突预设.bmp',
            'threshold': 0.8},
 '寮突上锁': {'region': [173, 586, 270, 649], 'template': './img/突破/寮突/寮突上锁.bmp', 'threshold': 0.8},
 '寮突解锁': {'region': [173, 586, 270, 649], 'template': './img/突破/寮突/寮突解锁.bmp', 'threshold': 0.8},
 '式神录': {'colorThreshold': 8,
         'isColor': True,
         'region': [1175, 578, 1279, 700],
         'template': './img/公用/式神录.bmp'},
 '进攻': {'region': [395, 115, 1111, 712], 'template': './img/突破/进攻.bmp', 'threshold': 0.7},
 '阵容上锁': {'disableGesture': True,
          'region': [794, 562, 885, 636],
          'template': './img/突破/阵容上锁.bmp',
          'threshold': 0.8},
 '阵容解锁': {'disableGesture': True,
          'region': [794, 562, 885, 636],
          'template': './img/突破/阵容解锁.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

# The personal opponent popup follows its cell. In the recorded 1280x720
# board, the 110x38 attack button moves 332 px per column and 135 px per row.
PersonalAttackUI = type('PersonalAttackUI', (UI,), {
    f'slot_{index + 1}': replace(RaidTargetDialogUI.个突_进攻,
                                roi=(315 + (index % 3) * 332, 353 + (index // 3) * 135, 142, 70))
    for index in range(9)
})
PERSONAL_ATTACK_BUTTONS = tuple(getattr(PersonalAttackUI, f'slot_{index + 1}') for index in range(9))
LOCATORS.update(PersonalAttackUI.locators())


class GuildAttackUI(UI):
    左列进攻 = replace(RaidTargetDialogUI.进攻, roi=(576, 163, 174, 521))
    右列进攻 = replace(RaidTargetDialogUI.进攻, roi=(913, 163, 174, 521))
    组队文字 = JTemplateMatch(template=['live/guild_popup_team_label.png'], threshold=[0.86])


LOCATORS.update(GuildAttackUI.locators())
GUILD_ATTACK_BUTTONS = (GuildAttackUI.左列进攻, GuildAttackUI.右列进攻)


@lru_cache(maxsize=48)
def guild_team_label(x, y):
    return replace(GuildAttackUI.组队文字, roi=(x - 152, y - 5, 116, 54))


def guild_solo_attack(tick, column, marker):
    attack = None
    if marker == RaidTargetDialogUI.进攻:
        attack = tick.match(GUILD_ATTACK_BUTTONS[column])
    if not attack:
        attack = tick.match(marker)
    if not attack or not attack.box:
        return None
    x, y, width, _ = attack.box
    if x < 152 or y < 5 or (x + width / 2 >= 820) != bool(column) or not tick.match(guild_team_label(x, y)):
        return None
    return attack
