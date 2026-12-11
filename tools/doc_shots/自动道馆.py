"""自动道馆.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SHOTS = [
 ('03-战斗中', F+'exploration_combat/exploration-combat-orbs.png', [
   ('battle','准备_检测在战斗场景','战斗中鬼火栏'),
 ]),
 ('04a-胜利奖励', 'tests/fixtures/live/doc_reference/04b-达摩奖励-309154b5ad.png', [
   ('结算','settlements/settleReward','达摩奖励（胜利）'),
   ('结算','settlements/通用胜利结算','胜利动画（中间态）'),
 ]),
 ('04b-失败结算', 'tests/fixtures/live/qiling/163759_568430.png', [
   ('结算','settlements/settleFail','失败结算'),
   ('结算','settlements/藏金台阁失败','藏金台阁失败'),
 ]),
]
