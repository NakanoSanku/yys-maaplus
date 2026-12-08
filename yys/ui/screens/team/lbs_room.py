"""现世组队房间。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'lbs_room'
SCREEN_NAME = '现世组队房间'
SCENARIO = 'team'
SCENARIO_NAME = '组队与现世'
FIXTURES = ()

class LbsRoomUI(UI):
    LBS现世_现世组队 = JCustomRecognition(roi=(1043, 533, 216, 175), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['测试/现世组队.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    LBS现世_点击挑战 = JTemplateMatch(template=['测试/点击挑战.png'], roi=(1011, 528, 269, 192), threshold=[0.8])
    测试_现世组队 = JCustomRecognition(roi=(1043, 533, 216, 175), custom_recognition="LegacyColorTemplate", custom_recognition_param={'templates': ['测试/现世组队.png'], 'thresholds': [0.8], 'tolerance': 20, 'samples': 9, 'ratio': 0.5})
    测试_点击挑战 = JTemplateMatch(template=['测试/点击挑战.png'], roi=(1011, 528, 269, 192), threshold=[0.8])

LOCATORS = LbsRoomUI.locators()

LEGACY = {('LBS现世', '点击挑战'): 'LBS现世_点击挑战',
 ('LBS现世', '现世组队'): 'LBS现世_现世组队',
 ('测试', '点击挑战'): '测试_点击挑战',
 ('测试', '现世组队'): '测试_现世组队'}

# BEGIN SCREEN CUSTOMIZATIONS

def title_marker(label, *, task_key):
    """Configured literal title for this page; no task may supply a regex."""
    import re
    return type(f'Round5_{task_key}_UI', (UI,), {
        'title': JOCR(roi=(0, 0, 1280, 300), expected=[re.escape(label or '__title_required__')], threshold=0.85)
    }).title
