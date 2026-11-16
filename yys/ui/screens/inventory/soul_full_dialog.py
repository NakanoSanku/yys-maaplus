"""御魂容量已满弹窗。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'soul_full_dialog'
SCREEN_NAME = '御魂容量已满弹窗'
SCENARIO = 'inventory'
SCENARIO_NAME = '式神与御魂整理'
FIXTURES = ()


class SoulFullDialogUI(UI):
    业原火_御魂满 = JTemplateMatch(template=['公用/御魂满.png'], roi=(449, 246, 392, 133), threshold=[0.8])
    业原火_知道了 = JTemplateMatch(template=['公用/知道了.png'], roi=(433, 232, 413, 262), threshold=[0.8])
    六道椒图_御魂满 = JTemplateMatch(template=['公用/御魂满.png'], roi=(449, 246, 392, 133), threshold=[0.8])
    副本组队_御魂满 = JTemplateMatch(template=['副本/副本组队/御魂满.png'], roi=(449, 246, 392, 133), threshold=[0.8])
    副本组队_御魂满确认 = JTemplateMatch(template=['副本/副本组队/御魂满确认.png'], roi=(454, 378, 382, 92), threshold=[0.8])
    副本组队_知道了 = JTemplateMatch(template=['副本/副本组队/知道了.png'], roi=(622, 364, 226, 114), threshold=[0.8])
    单人挑战_御魂满 = JTemplateMatch(template=['公用/御魂满.png'], roi=(436, 234, 407, 152), threshold=[0.8])
    单人挑战_知道了 = JTemplateMatch(template=['公用/知道了.png'], roi=(606, 333, 306, 193), threshold=[0.8])
    御灵_御魂满 = JTemplateMatch(template=['公用/御魂满.png'], roi=(449, 246, 392, 133), threshold=[0.8])
    御灵_知道了 = JTemplateMatch(template=['公用/知道了.png'], roi=(433, 232, 413, 262), threshold=[0.8])
    探索_御魂满 = JTemplateMatch(template=['公用/御魂满.png'], roi=(449, 246, 392, 133), threshold=[0.8])
    探索_知道了 = JTemplateMatch(template=['公用/知道了.png'], roi=(433, 228, 406, 266), threshold=[0.7])
    探索_御魂满确认 = JTemplateMatch(template=['公用/御魂满确认.png'], roi=(454, 378, 382, 92), threshold=[0.8])
    活动_御魂满 = JTemplateMatch(template=['活动/御魂满.png'], roi=(436, 234, 407, 152), threshold=[0.8])
    活动_知道了 = JTemplateMatch(template=['活动/知道了.png'], roi=(606, 333, 306, 193), threshold=[0.8])
    活动二_御魂满 = JTemplateMatch(template=['活动/御魂满.png'], roi=(436, 234, 407, 152), threshold=[0.8])
    活动二_知道了 = JTemplateMatch(template=['活动/知道了.png'], roi=(606, 333, 306, 193), threshold=[0.8])
    清理御魂_知道了 = JTemplateMatch(template=['奉纳御魂/知道了.png'], roi=(647, 360, 190, 118), threshold=[0.8])
    guards_御魂满 = JTemplateMatch(template=['公用/御魂满.png'], roi=(449, 246, 392, 133), threshold=[0.8])
    guards_知道了 = JTemplateMatch(template=['公用/知道了.png'], roi=(431, 229, 414, 260), threshold=[0.8])
    guards_御魂满确认 = JTemplateMatch(template=['公用/御魂满确认.png'], roi=(454, 378, 382, 92), threshold=[0.8])
    英杰技能本_御魂满 = JTemplateMatch(template=['公用/御魂满.png'], roi=(449, 246, 392, 133), threshold=[0.8])
    英杰技能本_知道了 = JTemplateMatch(template=['公用/知道了.png'], roi=(606, 333, 306, 193), threshold=[0.8])
    英杰经验本_御魂满 = JTemplateMatch(template=['公用/御魂满.png'], roi=(449, 246, 392, 133), threshold=[0.8])
    英杰经验本_御魂满确认 = JTemplateMatch(template=['公用/御魂满确认.png'], roi=(454, 378, 382, 92), threshold=[0.8])
    英杰经验本_知道了 = JTemplateMatch(template=['公用/知道了.png'], roi=(606, 333, 306, 193), threshold=[0.8])

LOCATORS = SoulFullDialogUI.locators()

LEGACY = {('业原火', '御魂满'): '业原火_御魂满',
 ('业原火', '知道了'): '业原火_知道了',
 ('六道椒图', '御魂满'): '六道椒图_御魂满',
 ('副本组队', '御魂满'): '副本组队_御魂满',
 ('副本组队', '御魂满确认'): '副本组队_御魂满确认',
 ('副本组队', '知道了'): '副本组队_知道了',
 ('单人挑战', '御魂满'): '单人挑战_御魂满',
 ('单人挑战', '知道了'): '单人挑战_知道了',
 ('御灵', '御魂满'): '御灵_御魂满',
 ('御灵', '知道了'): '御灵_知道了',
 ('探索', '御魂满'): '探索_御魂满',
 ('探索', '御魂满确认'): '探索_御魂满确认',
 ('探索', '知道了'): '探索_知道了',
 ('活动', '御魂满'): '活动_御魂满',
 ('活动', '知道了'): '活动_知道了',
 ('活动二', '御魂满'): '活动二_御魂满',
 ('活动二', '知道了'): '活动二_知道了',
 ('清理御魂', '知道了'): '清理御魂_知道了',
 ('结算', 'guards/御魂满'): 'guards_御魂满',
 ('结算', 'guards/御魂满确认'): 'guards_御魂满确认',
 ('结算', 'guards/知道了'): 'guards_知道了',
 ('英杰技能本', '御魂满'): '英杰技能本_御魂满',
 ('英杰技能本', '知道了'): '英杰技能本_知道了',
 ('英杰经验本', '御魂满'): '英杰经验本_御魂满',
 ('英杰经验本', '御魂满确认'): '英杰经验本_御魂满确认',
 ('英杰经验本', '知道了'): '英杰经验本_知道了'}

CLICK_AREAS = {}

METADATA = {'guards_御魂满': {'region': [449, 246, 841, 379], 'template': './img/公用/御魂满.bmp', 'threshold': 0.8},
 'guards_御魂满确认': {'region': [454, 378, 836, 470], 'template': './img/公用/御魂满确认.bmp', 'threshold': 0.8},
 'guards_知道了': {'region': [431, 229, 845, 489], 'template': './img/公用/知道了.bmp', 'threshold': 0.8},
 '业原火_御魂满': {'region': [449, 246, 841, 379], 'template': './img/公用/御魂满.bmp', 'threshold': 0.8},
 '业原火_知道了': {'region': [433, 232, 846, 494], 'template': './img/公用/知道了.bmp', 'threshold': 0.8},
 '六道椒图_御魂满': {'region': [449, 246, 841, 379], 'template': './img/公用/御魂满.bmp', 'threshold': 0.8},
 '副本组队_御魂满': {'region': [449, 246, 841, 379], 'template': './img/副本/副本组队/御魂满.bmp', 'threshold': 0.8},
 '副本组队_御魂满确认': {'region': [454, 378, 836, 470], 'template': './img/副本/副本组队/御魂满确认.bmp', 'threshold': 0.8},
 '副本组队_知道了': {'region': [622, 364, 848, 478], 'template': './img/副本/副本组队/知道了.bmp', 'threshold': 0.8},
 '单人挑战_御魂满': {'region': [436, 234, 843, 386], 'template': './img/公用/御魂满.bmp', 'threshold': 0.8},
 '单人挑战_知道了': {'region': [606, 333, 912, 526], 'template': './img/公用/知道了.bmp', 'threshold': 0.8},
 '御灵_御魂满': {'region': [449, 246, 841, 379], 'template': './img/公用/御魂满.bmp', 'threshold': 0.8},
 '御灵_知道了': {'region': [433, 232, 846, 494], 'template': './img/公用/知道了.bmp', 'threshold': 0.8},
 '探索_御魂满': {'region': [449, 246, 841, 379], 'template': './img/公用/御魂满.bmp', 'threshold': 0.8},
 '探索_御魂满确认': {'region': [454, 378, 836, 470], 'template': './img/公用/御魂满确认.bmp', 'threshold': 0.8},
 '探索_知道了': {'region': [433, 228, 839, 494], 'template': './img/公用/知道了.bmp', 'threshold': 0.7},
 '活动_御魂满': {'region': [436, 234, 843, 386], 'template': './img/活动/御魂满.bmp', 'threshold': 0.8},
 '活动_知道了': {'region': [606, 333, 912, 526], 'template': './img/活动/知道了.bmp', 'threshold': 0.8},
 '活动二_御魂满': {'region': [436, 234, 843, 386], 'template': './img/活动/御魂满.bmp', 'threshold': 0.8},
 '活动二_知道了': {'region': [606, 333, 912, 526], 'template': './img/活动/知道了.bmp', 'threshold': 0.8},
 '清理御魂_知道了': {'region': [647, 360, 837, 478], 'template': './img/奉纳御魂/知道了.bmp', 'threshold': 0.8},
 '英杰技能本_御魂满': {'region': [449, 246, 841, 379], 'template': './img/公用/御魂满.bmp', 'threshold': 0.8},
 '英杰技能本_知道了': {'region': [606, 333, 912, 526], 'template': './img/公用/知道了.bmp', 'threshold': 0.8},
 '英杰经验本_御魂满': {'region': [449, 246, 841, 379], 'template': './img/公用/御魂满.bmp', 'threshold': 0.8},
 '英杰经验本_御魂满确认': {'region': [454, 378, 836, 470], 'template': './img/公用/御魂满确认.bmp', 'threshold': 0.8},
 '英杰经验本_知道了': {'region': [606, 333, 912, 526], 'template': './img/公用/知道了.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS
