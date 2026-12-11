"""英杰试炼选择页。"""
from dataclasses import asdict

from maa.pipeline import JOCR, JAnd, JCustomRecognition, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'hero_selection'
SCREEN_NAME = '英杰试炼选择页'
SCENARIO = 'hero'
SCENARIO_NAME = '英杰试炼'
FIXTURES = ('tests/fixtures/live/hero_trial/expected.json', 'tests/fixtures/live/hero/expected.json')


def _trial_sign(name, artwork):
    return JAnd(all_of=[
        {'recognition': {'type': 'TemplateMatch', 'param': asdict(artwork)}},
        {'recognition': {'type': 'OCR', 'param': asdict(JOCR(
            roi=artwork.roi, expected=[f'^{name}$'], threshold=.78))}},
    ])


class HeroSelectionUI(UI):
    英杰试炼标题 = JTemplateMatch(template=['live/wave5_hero_trial_title.png'],
                           roi=(135, 12, 160, 52), threshold=[.91])
    切换英杰 = JTemplateMatch(template=['live/wave5_hero_trial_switch.png'],
                          roi=(90, 85, 57, 58), threshold=[.92])
    选择英杰标题 = JTemplateMatch(template=['live/wave5_hero_picker_title.png'],
                          roi=(137, 10, 160, 56), threshold=[.92])
    源赖光头像 = JTemplateMatch(template=['live/wave5_hero_genji_avatar.png'],
                         roi=(42, 101, 70, 83), threshold=[.94])
    源赖光卡 = JCustomRecognition(
        roi=(146, 79, 107, 150), custom_recognition='LegacyColorTemplate',
        custom_recognition_param={'templates': ['live/wave5_hero_picker_genji.png'],
                                  'thresholds': [.91], 'tolerance': 24, 'samples': 25, 'ratio': .65},
    )
    藤原道长灰卡 = JCustomRecognition(
        roi=(492, 101, 98, 129), custom_recognition='LegacyColorTemplate',
        custom_recognition_param={'templates': ['live/wave5_hero_picker_fujiwara_disabled.png'],
                                  'thresholds': [.91], 'tolerance': 24, 'samples': 25, 'ratio': .65},
    )
    英杰技能本_退出 = JTemplateMatch(template=['副本/英杰试炼/退出.png'], roi=(5, 5, 83, 74), threshold=[0.8])
    鬼兵演武招牌 = JTemplateMatch(template=['live/wave5_hero_trial_experience_sign.png'],
                           roi=(81, 331, 69, 160), threshold=[.88])
    兵藏秘境招牌 = JTemplateMatch(template=['live/wave5_hero_trial_skill_sign.png'],
                           roi=(1076, 336, 69, 162), threshold=[.88])
    英杰技能本_鬼兵演武副本 = _trial_sign('鬼兵演武', 鬼兵演武招牌)
    英杰技能本_传承试炼副本 = _trial_sign('兵藏秘境', 兵藏秘境招牌)
    英杰经验本_退出 = 英杰技能本_退出
    英杰经验本_鬼兵演武副本 = 英杰技能本_鬼兵演武副本
    英杰经验本_传承试炼副本 = 英杰技能本_传承试炼副本

LOCATORS = HeroSelectionUI.locators()

LEGACY = {('英杰技能本', '传承试炼副本'): '英杰技能本_传承试炼副本',
 ('英杰技能本', '退出'): '英杰技能本_退出',
 ('英杰技能本', '鬼兵演武副本'): '英杰技能本_鬼兵演武副本',
 ('英杰经验本', '传承试炼副本'): '英杰经验本_传承试炼副本',
 ('英杰经验本', '退出'): '英杰经验本_退出',
 ('英杰经验本', '鬼兵演武副本'): '英杰经验本_鬼兵演武副本'}

CLICK_AREAS = {'源赖光卡': (237, 234, 145, 196)}
