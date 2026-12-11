"""英杰试炼.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SHOTS = [
 ('01-探索主界面', F+'explore/20261112T151048_218955.png', [
   ('加成管理','探索主界面加成','探索加成栏（认页面）'),
   ('explore','英杰经验本_英杰试炼入口','底栏「英杰试炼」入口'),
 ]),
 ('03a-鬼兵演武标识', F+'hero/20261113T145531_506806.png', [
   ('hero_experience_challenge','hero_experience_label','鬼兵演武页标识（认页面）'),
   ('hero_skill_challenge','hero_skill_label','兵藏秘境页标识'),
 ]),
 ('03b-经验本队伍预设', F+'hero_experience/hero_experience-164147_166034.png', [
   ('hero_experience_challenge','队伍预设','队伍预设入口'),
 ]),
 ('03c-英杰预设面板', F+'hero_experience/hero-team-group-7.png', [
   ('preset','英杰预设队名','预设队名（OCR）'),
   ('preset','英杰选中队伍边框','选中的队伍'),
   ('preset','英杰御魂快捷更换','御魂快捷更换'),
 ]),
 ('05a-兵藏秘境标识', F+'hero/20261113T145702_289956.png', [
   ('hero_skill_challenge','hero_skill_label','兵藏秘境页标识（认页面）'),
   ('hero_experience_challenge','hero_experience_label','鬼兵演武页标识'),
 ]),
 ('05b-技能本队伍预设', F+'hero_skill/hero_skill-164929_339227.png', [
   ('hero_skill_challenge','队伍预设','队伍预设入口'),
 ]),
 ('07-升级回执', F+'hero_skill/165238_524525.png', [
   ('hero_skill_challenge','升级成功','「已升至 Lv.N」回执（OCR）'),
 ]),
 ('08a-战斗鬼火', F+'exploration_combat/exploration-combat-orbs.png', [
   ('battle','准备_检测在战斗场景','战斗中鬼火栏'),
 ]),
 ('08b-经验本达摩奖励', F+'hero_experience/164558_614603.png', [
   ('结算','settlements/经验本达摩奖励','经验本达摩奖励'),
 ]),
]
