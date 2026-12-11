"""秘闻副本.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SHOTS = [
 ('01-探索主界面', F+'explore/20261112T151048_218955.png', [
   ('加成管理','探索主界面加成','探索加成栏（认页面）'),
   ('explore','秘闻副本入口','底栏「秘闻副本」入口'),
 ]),
 ('03a-竞速挑战页', F+'secret/secret_challenge_20261113.png', [
   ('secret_challenge','普通副本标题','副本名（OCR）'),
   ('secret_challenge','层标题','层名（OCR，每行都读）'),
   ('secret_challenge','选中层底色','当前选中层的金色底'),
   ('secret_challenge','层未解锁','「未解锁」字样'),
   ('secret_challenge','竞速页标记','「竞速」标记（认竞速页）'),
   ('secret_challenge','竞速层边角','竞速层卡片右上角'),
   ('secret_challenge','竞速首奖数量','竞速层首通奖励数量（OCR）'),
   ('secret_challenge','竞速选中层底色','竞速页选中层的金色底'),
   ('secret_challenge','竞速层未解锁','竞速页「未解锁」字样'),
   ('secret_challenge','秘闻挑战','挑战按钮'),
   ('secret_challenge','体力挑战','带体力的挑战按钮'),
   ('secret_challenge','秘闻式神录','式神录入口'),
   ('secret_challenge','秘闻解锁','阵容未上锁'),
   ('secret_challenge','秘闻上锁','阵容已上锁'),
   ('secret_challenge','返回一','左上角返回'),
 ]),
 ('03b-选中层底色', F+'secret_floor/selected-fill.png', [
   ('secret_challenge','选中层底色','选中层的金色底'),
 ]),
 ('03c-体力挑战与式神录', F+'secret_preset/challenge-entry.png', [
   ('secret_challenge','秘闻式神录','式神录入口'),
   ('secret_challenge','体力挑战','带体力的挑战按钮'),
 ]),
 ('04-式神录预设', F+'secret_preset/roster-team.png', [
   ('preset','式神录选中小组边框','选中的分组'),
   ('preset','式神录御魂快捷更换','目标队伍同一行的御魂更换'),
 ]),
 ('06a-备战预设已选中', F+'secret_preset/selected-only.png', [
   ('preset','备战选中队伍边框','选中的队伍'),
   ('preset','备战预设已出战','出战标记（双刀）'),
 ]),
 ('06b-备战预设已出战', F+'secret_preset/verified-deployed.png', [
   ('preset','备战选中队伍边框','选中的队伍'),
   ('preset','备战预设已出战','出战标记（双刀）'),
 ]),
 ('07a-战斗鬼火', F+'exploration_combat/exploration-combat-orbs.png', [
   ('battle','准备_检测在战斗场景','战斗中鬼火栏'),
 ]),
 ('07b-达摩奖励', F+'personal_reward/20261112T155027_580626.png', [
   ('结算','settlements/通用达摩奖励','达摩奖励（胜利结算）'),
 ]),
]
