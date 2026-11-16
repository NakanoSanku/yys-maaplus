"""百鬼夜行入口页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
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

CLICK_AREAS = {}

METADATA = {'百鬼进入': {'region': [1000, 500, 1280, 720], 'template': './img/公用/百鬼进入.bmp', 'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS


def title_marker(label, *, task_key):
    """Configured literal title for this page; no task may supply a regex."""
    import re
    return type(f'Round5_{task_key}_UI', (UI,), {
        'title': JOCR(roi=(0, 0, 1280, 300), expected=[re.escape(label or '__title_required__')], threshold=0.85)
    }).title
