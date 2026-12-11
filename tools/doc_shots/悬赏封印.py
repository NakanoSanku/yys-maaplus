"""悬赏封印.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
LIST = [
   ('bounty_list', '悬赏封印界面', '「悬赏封印」标题（认页面）'),
   ('bounty_list', '悬赏领取', '「领取」按钮'),
   ('bounty_list', '委托进度', '委托进度（OCR）'),
   ('bounty_list', '悬赏_自己进度已满', '自己的进度条已满'),
   ('bounty_list', '勾协图色', '勾玉奖励图标'),
   ('bounty_list', '线索', '「线索」锁定标记'),
   ('reward_dialog', '悬赏封印_获得奖励', '「获得奖励」回执'),
]
SHOTS = [
 ('01a-庭院', 'tests/fixtures/live/doc_reference/01-庭院-b567ce67ae.png', [
   ('courtyard', '悬赏封印入口', '悬赏入口徽章（封字或金色对勾）'),
   ('courtyard', '悬赏对勾入口', '悬赏入口对勾（旧图色）'),
   ('悬赏封印', '封', '悬赏入口封字（旧图）'),
 ]),
 ('01b-可领取时的入口', F+'bounty/bounty-complete-entry.png', [
   ('courtyard', '悬赏封印入口', '悬赏入口徽章（封字或金色对勾）'),
 ]),
 ('02a-悬赏封印列表', 'tests/fixtures/live/doc_reference/02a-悬赏封印列表-42627d194a.png', LIST),
 ('02b-协作委托', F+'bounty/bounty-open-7.png', LIST),
 ('05-秘闻挑战', F+'secret/secret_challenge_20261113.png', [
   ('secret_challenge', '体力挑战', '「挑战」按钮（体力）'),
   ('秘闻副本', '秘闻挑战', '「挑战」按钮'),
   ('秘闻副本', '挑战', '「挑战」按钮（旧图）'),
   ('秘闻副本', '秘闻上锁', '阵容已上锁（认页面）'),
   ('秘闻副本', '秘闻解锁', '阵容未上锁（认页面）'),
 ]),
 ('06a-战斗鬼火', F+'exploration_combat/exploration-combat-orbs.png', [
   ('准备', '检测在战斗场景', '战斗中鬼火栏'),
   ('自动战斗', '战斗界面鬼火8', '自动战斗鬼火（窄区）'),
 ]),
 ('06b-胜利结算', F+'spirit_result_御灵胜利结算/20261112T152650_226782-banner.png', [
   ('结算', 'settlements/通用胜利结算', '胜利结算'),
 ]),
 ('06c-达摩奖励', F+'personal_reward/20261112T155027_580626.png', [
   ('结算', 'settlements/通用达摩奖励', '达摩奖励'),
 ]),
 ('06d-失败结算', F+'qiling/163759_568430.png', [
   ('结算', 'settlements/失败结算通用', '失败结算'),
 ]),
]
