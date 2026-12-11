"""每月活动.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SHOTS = [
 ('03-战斗中', F+'exploration_combat/exploration-combat-orbs.png', [
   ('battle','准备_检测在战斗场景','战斗中鬼火栏'),
 ]),
 ('04a-胜利动画', F+'spirit_result_御灵胜利结算/20261112T152650_226782-banner.png', [
   ('结算','settlements/通用胜利结算','胜利动画（中间态）'),
 ]),
 ('04b-失败结算', 'tests/fixtures/live/qiling/163759_568430.png', [
   ('结算','settlements/失败结算通用','失败结算'),
 ]),
]
