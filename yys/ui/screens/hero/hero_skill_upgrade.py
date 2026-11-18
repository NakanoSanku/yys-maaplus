"""英杰技能升级选择页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hero_skill_upgrade'
SCREEN_NAME = '英杰技能升级选择页'
SCENARIO = 'hero'
SCENARIO_NAME = '英杰试炼'
FIXTURES = ()


class HeroSkillUpgradeUI(UI):
    技能确定 = JTemplateMatch(template=['副本/英杰试炼/技能本/技能确定.png'], roi=(520, 606, 247, 93), threshold=[0.8])
    梦墟确定 = JTemplateMatch(template=['副本/英杰试炼/技能本/确定.png'], roi=(516, 600, 249, 99), threshold=[0.8])
    技能满级 = JTemplateMatch(template=['副本/英杰试炼/技能本/技能满级.png'], roi=(422, 256, 440, 75), threshold=[0.8])
    取消 = JTemplateMatch(template=['副本/英杰试炼/技能本/取消.png'], roi=(399, 331, 486, 200), threshold=[0.8])
    红叉 = JTemplateMatch(template=['副本/英杰试炼/技能本/红叉.png'], roi=(1025, 98, 156, 122), threshold=[0.8])

LOCATORS = HeroSkillUpgradeUI.locators()

LEGACY = {('英杰技能本', '取消'): '取消',
 ('英杰技能本', '技能满级'): '技能满级',
 ('英杰技能本', '技能确定'): '技能确定',
 ('英杰技能本', '梦墟确定'): '梦墟确定',
 ('英杰技能本', '红叉'): '红叉'}

CLICK_AREAS = {}

METADATA = {'取消': {'region': [399, 331, 885, 531], 'template': './img/副本/英杰试炼/技能本/取消.bmp', 'threshold': 0.8},
 '技能满级': {'region': [422, 256, 862, 331], 'template': './img/副本/英杰试炼/技能本/技能满级.bmp', 'threshold': 0.8},
 '技能确定': {'region': [520, 606, 767, 699], 'template': './img/副本/英杰试炼/技能本/技能确定.bmp', 'threshold': 0.8},
 '梦墟确定': {'region': [516, 600, 765, 699], 'template': './img/副本/英杰试炼/技能本/确定.bmp', 'threshold': 0.8},
 '红叉': {'region': [1025, 98, 1181, 220], 'template': './img/副本/英杰试炼/技能本/红叉.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {('英杰技能本', '技能选择区域'): [88, 426, 278, 576]}

# BEGIN SCREEN CUSTOMIZATIONS

class HeroSkillUpgradeUI(HeroSkillUpgradeUI):
    # The four-card reward sheet uses a gold outline to acknowledge the first card tap.
    首张奖励未选 = JCustomRecognition(
        roi=(45, 256, 7, 9), custom_recognition='LegacyMultiColor',
        custom_recognition_param={
            'first': '#8c6f55', 'tolerance': 18,
            'points': [[0, 110, '#8c6e54'], [0, 262, '#8c6f55'], [54, 343, '#9f6b3a'],
                       [125, 343, '#b37c41'], [194, -135, '#3e2614']],
        },
    )
    首张奖励已选 = JCustomRecognition(
        roi=(46, 256, 7, 9), custom_recognition='LegacyMultiColor',
        custom_recognition_param={
            'first': '#ffffe7', 'tolerance': 18,
            'points': [[0, 110, '#ffffe7'], [0, 262, '#ffffe7'], [53, 343, '#fefbe1'],
                       [124, 343, '#fefbe1'], [193, -135, '#feffe8']],
        },
    )
    # The confirmation button still matches beneath the submission overlay.
    首张奖励提交中 = JCustomRecognition(
        roi=(46, 256, 7, 9), custom_recognition='LegacyMultiColor',
        custom_recognition_param={
            'first': '#66665c', 'tolerance': 12,
            'points': [[0, 110, '#66665c'], [0, 262, '#66665c'], [53, 343, '#66645a'],
                       [124, 343, '#66645a'], [193, -135, '#66665d']],
        },
    )

LOCATORS = HeroSkillUpgradeUI.locators()
