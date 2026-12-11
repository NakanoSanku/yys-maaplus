"""百鬼夜行入口页。"""
from functools import cache

from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hyakki_entry'
SCREEN_NAME = '百鬼夜行入口页'
SCENARIO = 'hyakki'
SCENARIO_NAME = '百鬼夜行'
FIXTURES = ()

class HyakkiEntryUI(UI):
    百鬼进入 = JTemplateMatch(template=['公用/百鬼进入.png'], roi=(1000, 500, 280, 220), threshold=[0.8])

LOCATORS = HyakkiEntryUI.locators()

LEGACY = {('准备', '百鬼进入'): '百鬼进入'}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/hyakki/expected.json',)

class HyakkiAdmissionUI(UI):
    邀请同行 = JOCR(roi=(175, 220, 855, 345), expected=['^(?:邀请好友|邀请同行)$'], threshold=0.82)
    最近好友 = JOCR(roi=(130, 54, 990, 170), expected=['^(?:最近|最近好友)$'], threshold=0.82)
    百鬼入口关闭 = JTemplateMatch(template=['live/hyakki_entry_close.png'], roi=(1035, 161, 105, 88), threshold=[0.82])
    百鬼门票 = JOCR(roi=(927, 581, 94, 46), expected=[r'^[0-9]{1,6}$'], threshold=0.85, only_rec=True)

LOCATORS.update(HyakkiAdmissionUI.locators())

@cache
def companion_name(name, *, selected):
    import re
    area = (175, 225, 855, 340) if selected else (230, 185, 850, 356)
    return JOCR(roi=area, expected=['^' + re.escape(name) + '$'], threshold=0.86)

@cache
def title_marker(label, *, task_key):
    """Configured literal title of the ghost selection screen."""
    import re
    return type(f'Round5_{task_key}_UI', (UI,), {
        'title': JOCR(roi=(531, 2, 221, 76), expected=[re.escape(label or '__title_required__')], threshold=0.85)
    }).title

def is_entry(tick):
    return bool(tick.match(HyakkiAdmissionUI.百鬼入口关闭) and tick.match(HyakkiEntryUI.百鬼进入))
