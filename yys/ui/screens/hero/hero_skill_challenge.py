"""英杰技能挑战页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hero_skill_challenge'
SCREEN_NAME = '英杰技能挑战页'
SCENARIO = 'hero'
SCENARIO_NAME = '英杰试炼'
FIXTURES = ('tests/fixtures/live/hero_skill/expected.json',)


class HeroSkillChallengeUI(UI):
    队伍预设 = JTemplateMatch(template=['live/hero_preset_badge.png'], roi=(893, 550, 72, 68), threshold=[0.9])
    升级成功 = JOCR(roi=(448, 217, 408, 46), expected=[r'已升至\s*Lv\.?\s*\d+'])
    开始挑战 = JTemplateMatch(template=['副本/英杰试炼/经验本/开始挑战.png'], roi=(386, 258, 495, 284), threshold=[0.8])
    挑战 = JTemplateMatch(template=['副本/英杰试炼/技能本/技能挑战.png'], roi=(1092, 550, 167, 155), threshold=[0.8])
    式神录 = JTemplateMatch(template=['副本/英杰试炼/技能本/技能挑战.png'], roi=(1068, 527, 206, 181), threshold=[0.8])
    秘境解锁 = JTemplateMatch(template=['副本/英杰试炼/技能本/秘境解锁.png'], roi=(835, 634, 121, 72), threshold=[0.8])
    秘境上锁 = JTemplateMatch(template=['副本/英杰试炼/技能本/秘境上锁.png'], roi=(835, 634, 121, 72), threshold=[0.8])
    梦墟解锁 = JTemplateMatch(template=['副本/英杰试炼/技能本/梦墟解锁.png'], roi=(835, 634, 121, 72), threshold=[0.8])
    梦墟上锁 = JTemplateMatch(template=['副本/英杰试炼/技能本/梦墟上锁.png'], roi=(835, 634, 121, 72), threshold=[0.8])

LOCATORS = HeroSkillChallengeUI.locators()

LEGACY = {('英杰技能本', '开始挑战'): '开始挑战',
 ('英杰技能本', '式神录'): '式神录',
 ('英杰技能本', '挑战'): '挑战',
 ('英杰技能本', '梦墟上锁'): '梦墟上锁',
 ('英杰技能本', '梦墟解锁'): '梦墟解锁',
 ('英杰技能本', '秘境上锁'): '秘境上锁',
 ('英杰技能本', '秘境解锁'): '秘境解锁'}

CLICK_AREAS = {'式神录': (996, 567, 34, 35)}

METADATA = {'开始挑战': {'region': [386, 258, 881, 542], 'template': './img/副本/英杰试炼/经验本/开始挑战.bmp', 'threshold': 0.8},
 '式神录': {'clickRegion': [996, 567, 1030, 602],
         'disableGesture': True,
         'region': [1068, 527, 1274, 708],
         'template': './img/副本/英杰试炼/技能本/技能挑战.bmp',
         'threshold': 0.8},
 '挑战': {'region': [1092, 550, 1259, 705], 'template': './img/副本/英杰试炼/技能本/技能挑战.bmp', 'threshold': 0.8},
 '梦墟上锁': {'region': [835, 634, 956, 706], 'template': './img/副本/英杰试炼/技能本/梦墟上锁.bmp', 'threshold': 0.8},
 '梦墟解锁': {'region': [835, 634, 956, 706], 'template': './img/副本/英杰试炼/技能本/梦墟解锁.bmp', 'threshold': 0.8},
 '秘境上锁': {'region': [835, 634, 956, 706], 'template': './img/副本/英杰试炼/技能本/秘境上锁.bmp', 'threshold': 0.8},
 '秘境解锁': {'region': [835, 634, 956, 706], 'template': './img/副本/英杰试炼/技能本/秘境解锁.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class HeroSkillChallengeUI(HeroSkillChallengeUI):
    hero_skill_label = JTemplateMatch(
        template=['live/hero_skill_label.png'], roi=(15, 405, 115, 95), threshold=[0.85]
    )
    当前关卡边框 = JTemplateMatch(template=['live/hero_skill_current_ring.png'],
                                    roi=(1138, 175, 43, 310), threshold=[0.91])
    关卡序号 = JOCR(roi=(1165, 444, 38, 39), expected=[r'^[1-9][0-9]?$'], threshold=0.48, only_rec=True)
    敌方阵容预览 = JTemplateMatch(template=['live/hero_skill_enemy_preview.png'],
                                  roi=(706, 52, 144, 66), threshold=[0.88])

LOCATORS = HeroSkillChallengeUI.locators()
