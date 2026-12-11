"""组队战斗.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SHOTS = [
 ('01-庭院', 'tests/fixtures/live/courtyard/20261112T151027_589417.png', [
   ('courtyard','副本组队_庭院加成','左上的「加成」灯笼（命中后点的是右下角卷轴）'),
   ('team_room','体力','顶部体力图标'),
   ('team_selection','组队入口','底栏「组队」入口'),
 ]),
 ('06a-战斗鬼火', F+'exploration_combat/exploration-combat-orbs.png', [
   ('battle','准备_检测在战斗场景','战斗中鬼火栏'),
   ('battle','自动战斗_战斗界面鬼火8','自动战斗鬼火（窄区）'),
 ]),
 ('06b-数据统计结算', F+'exploration_reward/20261112T155736_992026.png', [
   ('team_result','settlements_组队专用结算','左侧「数据统计」图标（组队结算）'),
 ]),
 ('06c-失败结算', F+'qiling/163759_568430.png', [
   ('结算','settlements/失败结算通用','失败结算'),
   ('team_result','战败标题','组队战败标题'),
 ]),
]
