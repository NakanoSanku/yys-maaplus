"""阴界之门.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
CHALLENGE = 'tests/fixtures/live/doc_reference/04-阴界之门挑战窗口-4a6d51989c.png'
SHOTS = [
 ('01-庭院', 'tests/fixtures/live/doc_reference/01-庭院-b567ce67ae.png', [
   ('寄养', '阴阳寮', '底栏「阴阳寮」入口'),
 ]),
 ('02a-阴阳寮', 'tests/fixtures/live/doc_reference/02-阴阳寮-3eed3ea35f.png', [
   ('寄养', '进入结界', '「结界」按钮（认页面）'),
   ('guild', '活动列表已展开', '左上活动列表已展开'),
   ('guild', '阴界之门入口', '活动列表里的「阴界之门」'),
   ('庭院事务', '阴阳寮返回', '左上「返回庭院」图标'),
 ]),
 ('02b-阴阳寮聊天面板', 'tests/fixtures/live/yinjie_chat/guild-chat-open.png', [
   ('寄养', '进入结界', '「结界」按钮（认页面）'),
   ('guild', '活动列表已展开', '左上活动列表已展开'),
   ('guild', '阴界之门入口', '活动列表里的「阴界之门」'),
   ('chat_panel', '频道系统', '聊天面板「系统」频道'),
   ('chat_panel', '送信', '聊天面板「送信」'),
   ('chat_panel', '收起', '聊天面板收起箭头'),
 ]),
 ('04-阴界之门挑战窗口', 'tests/fixtures/live/doc_reference/04-阴界之门挑战窗口-4a6d51989c.png', [
   ('yinjie_challenge', '标题', '「阴界之门」标题（认页面）'),
   ('yinjie_challenge', '关闭', '右上关闭（认页面）'),
   ('yinjie_challenge', '队伍预设', '队伍预设入口'),
   ('yinjie_challenge', '挑战', '「挑战」按钮'),
   ('yinjie_challenge', '开始轮数', '开始轮数（OCR）'),
 ]),
 ('06-起始轮次确认', 'tests/fixtures/live/doc_reference/04-阴界之门挑战窗口-4a6d51989c.png', [
   ('yinjie_challenge', '起始轮次提示', '确认框提示文字（OCR）'),
   ('yinjie_challenge', '起始轮次确定', '「确定」'),
 ]),
 ('08a-战斗鬼火', F+'exploration_combat/exploration-combat-orbs.png', [
   ('battle', '准备_检测在战斗场景', '战斗中鬼火栏'),
 ]),
 ('08b-胜利结算', F+'spirit_result_御灵胜利结算/20261112T152650_226782-banner.png', [
   ('结算', 'settlements/通用胜利结算', '胜利结算'),
 ]),
 ('08c-失败结算', F+'qiling/163759_568430.png', [
   ('结算', 'settlements/失败结算通用', '失败结算'),
 ]),
 ('08d-获得奖励', F+'six_paths/moon-ordinary-reward.png', [
   ('领取邮箱', '获得奖励', '「获得奖励」弹窗'),
 ]),
]
