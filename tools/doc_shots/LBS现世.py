"""LBS现世.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SHOTS = [
 ('03-战斗中', F+'exploration_combat/exploration-combat-orbs.png', [
   ('battle','准备_检测在战斗场景','战斗中鬼火栏'),
 ]),
 ('04a-加成结算', F+'guild_reward/20261112T155202_687080.png', [
   ('结算','settlements/加成结算_图色','加成结算'),
 ]),
 ('04b-达摩奖励', 'tests/fixtures/live/doc_reference/04b-达摩奖励-309154b5ad.png', [
   ('结算','settlements/通用达摩奖励','达摩奖励'),
 ]),
 ('04c-失败结算', 'tests/fixtures/live/qiling/163759_568430.png', [
   ('结算','settlements/失败结算通用','失败结算'),
 ]),
]
