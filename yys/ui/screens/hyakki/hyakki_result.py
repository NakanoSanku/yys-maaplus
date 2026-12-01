"""百鬼夜行结束页。只定义此画面的识别与点击数据，不编排任务。

旧资源由 tools/migrate_legacy.py 按显式归属生成；实测修正在文件末尾。
"""
import re

from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'hyakki_result'
SCREEN_NAME = '百鬼夜行结束页'
SCENARIO = 'hyakki'
SCENARIO_NAME = '百鬼夜行'
FIXTURES = ()


class HyakkiResultUI(UI):
    百鬼结束 = JTemplateMatch(template=['公用/百鬼结束.png'], roi=(88, 213, 83, 114), threshold=[0.8])

LOCATORS = HyakkiResultUI.locators()

LEGACY = {('准备', '百鬼结束'): '百鬼结束'}

CLICK_AREAS = {'百鬼结束': (348, 646, 755, 59)}

METADATA = {'百鬼结束': {'clickRegion': [348, 646, 1103, 705],
          'region': [88, 213, 171, 327],
          'template': './img/公用/百鬼结束.bmp',
          'threshold': 0.8}}

SETTLEMENTS = {}

DATA = {}

# BEGIN SCREEN CUSTOMIZATIONS

FIXTURES += ('tests/fixtures/live/hyakki/expected.json',)


SHARD_LINE = re.compile(r'共获得\s*([0-9]{1,3})\s*片契约书碎片')


class HyakkiReceiptUI(UI):
    碎片总数 = JOCR(roi=(224, 106, 324, 45), expected=[SHARD_LINE.pattern], threshold=0.8, only_rec=True)


LOCATORS.update(HyakkiReceiptUI.locators())


def shard_count(tick):
    observed = tick.match(HyakkiReceiptUI.碎片总数)
    count = SHARD_LINE.fullmatch(observed.text.strip()) if observed and observed.text else None
    return int(count.group(1)) if count else None
