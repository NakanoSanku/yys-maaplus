"""突破.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
GUILD_POPUP = 'tests/fixtures/live/doc_reference/05b-寮突对手详情-e20c6c4da5.png'
GUILD_TOOLTIP = 'tests/fixtures/live/doc_reference/03b-寮突次数恢复提示-262d6b133b.png'
GUILD_BOARD = 'tests/fixtures/live/doc_reference/03-寮突棋盘-720b8085c7.png'
GUILD_PRESET = 'tests/fixtures/live/doc_reference/04b-预设御魂已使用-e99cadbd94.png'
GUILD_BREACHED = 'tests/fixtures/live/doc_reference/03c-寮突已攻破-1264978a0b.png'
GUILD_DEFEAT = 'tests/fixtures/live/doc_reference/07d-失败结算-36534b7292.png'
GUILD_DARUMA = 'tests/fixtures/live/doc_reference/04b-达摩奖励-309154b5ad.png'

PERSONAL_CELLS = [('personal_board', f'cell_defeated_{i}', f'第 {i + 1} 格「破」印章') for i in range(9)]

SHOTS = [
 ('01-探索主界面', F + 'explore/20261112T151048_218955.png', [
   ('加成管理', '探索主界面加成', '探索加成栏（认页面）'),
   ('进入突破界面', '结界突破', '「结界突破」入口'),
 ]),
 ('02-个人突破棋盘', F + 'personal/20261112T154418_080256.png', [
   ('个人突破', '达摩', '底部达摩（认页面）'),
   ('进入突破界面', '个人突破', '「个人」页签已选（认页面）'),
   ('personal_board', '突破券数量', '突破券数量（OCR）'),
   ('个人突破', '刷新', '刷新按钮'),
   ('个人突破', '阵容上锁', '阵容已上锁'),
   ('个人突破', '阵容解锁', '阵容未上锁'),
   ('raid_target_dialog', '个突寮突预设', '队伍预设入口'),
   ('进入突破界面', '寮突', '「阴阳寮」页签（去寮突）'),
   ('退出突破界面', '退出', '右上角关闭'),
   *PERSONAL_CELLS,
   *[('personal_board', f'cell_failed_{i}', f'第 {i + 1} 格失败标记') for i in (5, 6, 7, 8)],
   *[('个人突破', f'jb{lv}', f'{lv} 级对手徽章') for lv in (55, 56, 57, 58, 59, 60)],
   ('personal_no_ticket_dialog', '突破无票', '突破券不足提示'),
 ]),
 ('03-寮突棋盘', 'tests/fixtures/live/doc_reference/03-寮突棋盘-720b8085c7.png', [
   ('寮突', '寮突一', '「阴阳寮」页签已选（认页面）'),
   ('进入突破界面', '个人突破一', '「个人」页签（去个人突破）'),
   ('guild_board', '左列亮卡', '左列可打的卡片'),
   ('guild_board', '右列亮卡', '右列可打的卡片'),
   ('guild_board', '左列暗卡', '左列变暗的卡片'),
   ('guild_board', '右列暗卡', '右列变暗的卡片'),
   ('guild_board', '寮突失败', '失败标记'),
   ('guild_board', '击败次数', '击败次数（OCR）'),
   ('guild_board', '击败次数说明', '「击败次数」文字'),
   ('guild_board', '已攻破', '「已攻破」印章（OCR）'),
   ('寮突', '寮突上锁', '阵容已上锁'),
   ('寮突', '寮突解锁', '阵容未上锁'),
   ('raid_target_dialog', '个突寮突预设', '队伍预设入口'),
   ('guild_select', '选择阴阳寮', '「选择阴阳寮」提示'),
 ]),
 ('03b-寮突次数恢复提示', 'tests/fixtures/live/doc_reference/03b-寮突次数恢复提示-262d6b133b.png', [
   ('guild_board', '击败次数', '击败次数（OCR）'),
   ('guild_board', '次数恢复提示', '次数恢复提示框'),
   ('guild_board', '下一次数恢复', '下一次数恢复倒计时（OCR）'),
 ]),
 ('03c-寮突已攻破', 'tests/fixtures/live/doc_reference/03c-寮突已攻破-1264978a0b.png', [
   ('guild_board', '已攻破', '「已攻破」印章（OCR）'),
   ('guild_board', '左列亮卡', '左列可打的卡片'),
   ('guild_board', '右列亮卡', '右列可打的卡片'),
   ('guild_board', '左列暗卡', '左列变暗的卡片'),
   ('guild_board', '右列暗卡', '右列变暗的卡片'),
   ('guild_board', '击败次数', '击败次数（OCR）'),
   ('寮突', '寮突上锁', '阵容已上锁（变暗版）'),
 ]),
 ('03d-寮突翻页后', F + 'guild/scrolled-mixed.png', [
   ('guild_board', '左列亮卡', '左列可打的卡片'),
   ('guild_board', '右列亮卡', '右列可打的卡片'),
   ('guild_board', '左列暗卡', '左列变暗的卡片'),
   ('guild_board', '右列暗卡', '右列变暗的卡片'),
   ('寮突', '寮突_已突破', '「破」印章'),
 ]),
 ('04-队伍预设', F + 'raid_preset/personal-selected-team.png', [
   ('preset', '预设滑块', '预设面板（认面板）'),
   ('preset', '突破预设滑块', '突破版面板布局'),
   ('preset', '突破预设组名', '预设分组名（OCR）'),
   ('preset', '突破预设队名', '预设队名（OCR）'),
   ('preset', '突破选中小组边框', '选中的分组'),
   ('preset', '突破选中队伍边框', '选中的队伍'),
   ('preset', '突破御魂快捷更换', '御魂快捷更换'),
   ('preset', '出战', '出战按钮'),
 ]),
 ('04b-预设御魂已使用', 'tests/fixtures/live/doc_reference/04b-预设御魂已使用-e99cadbd94.png', [
   ('preset', '预设御魂已使用', '「正在使用预设御魂」提示'),
   ('preset', '突破选中队伍边框', '选中的队伍'),
   ('preset', '出战', '出战按钮'),
   ('preset', '预设出战成功', '出战成功提示'),
 ]),
 ('05a-个人突破对手详情', F + 'personal_popup/20261112T154828_459275.png', [
   ('raid_target_dialog', 'slot_6', '第 6 格对应的「进攻」按钮'),
   ('个人突破', '个突_进攻', '「进攻」按钮（全屏搜索）'),
 ]),
 ('05b-寮突对手详情', 'tests/fixtures/live/doc_reference/05b-寮突对手详情-e20c6c4da5.png', [
   ('raid_target_dialog', '右列进攻', '右列「进攻」按钮'),
   ('raid_target_dialog', '左列进攻', '左列「进攻」按钮'),
   ('寮突', '进攻', '「进攻」按钮（全区搜索）'),
   ('寮突', '寮突一', '「阴阳寮」页签（被遮暗）'),
 ]),
 ('06-战斗鬼火', F + 'exploration_combat/exploration-combat-orbs.png', [
   ('battle', '准备_检测在战斗场景', '战斗中鬼火栏'),
   ('battle', '自动战斗_战斗界面鬼火8', '自动战斗鬼火（窄区）'),
 ]),
 ('07a-寮突达摩结算', 'tests/fixtures/live/doc_reference/04b-达摩奖励-309154b5ad.png', [
   ('结算', 'settlements/寮突达摩结算', '寮突达摩结算'),
   ('结算', 'settlements/个突达摩结算', '个突达摩结算'),
 ]),
 ('07b-个突达摩结算', F + 'personal_reward/20261112T155027_580626.png', [
   ('结算', 'settlements/个突达摩结算', '个突达摩结算'),
 ]),
 ('07c-寮突加成结算', F + 'guild_reward/20261112T155202_687080.png', [
   ('结算', 'settlements/寮突加成结算', '寮突加成结算'),
 ]),
 ('07d-失败结算', 'tests/fixtures/live/doc_reference/07d-失败结算-36534b7292.png', [
   ('结算', 'settlements/失败结算通用', '失败结算'),
   ('battle_retry_dialog', '个突_再次挑战', '「再次挑战」文字'),
 ]),
]
