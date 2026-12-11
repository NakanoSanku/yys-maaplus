"""探查.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
Q = F + 'qiling/'
MAP = F + 'investigation/investigation-team-picker-7.png'
T = '探查'
SHOTS = [
 ('01-探索主界面', F + 'explore/20261112T151048_218955.png', [
   (T, '探索主界面加成', '探索加成栏（认页面）'),
   (T, '契灵之境入口', '「契灵之境」入口'),
 ]),
 ('02a-契灵之境地图', MAP, [
   ('qiling_map', 'qiling_title', '「契灵之境」标题（认页面）'),
   (T, '探查按钮', '「探查」按钮'),
   (T, '探查解锁', '阵容未上锁'),
   (T, '探查上锁', '阵容已上锁'),
   ('qiling_map', '五倍已选', '五倍：已勾选'),
   ('qiling_map', '五倍未选', '五倍：未勾选'),
   ('qiling_map', '强力探查符为零', '强力探查符库存为 0（OCR）'),
   ('qiling_challenge', '探查契灵预设', '「队伍预设」入口'),
   (T, '契灵返回', '左上角返回'),
 ]),
 ('02b-契灵数量', Q + 'map_counts_20261113.png', [
   ('qiling_map', 'qiling_count_0', '镇墓兽数量（OCR）'),
   ('qiling_map', 'qiling_count_1', '火灵数量（OCR）'),
   ('qiling_map', 'qiling_count_2', '茨球数量（OCR）'),
   ('qiling_map', 'qiling_count_3', '小黑数量（OCR）'),
 ]),
 ('02b2-火灵数量', Q + '163208_573971.png', [
   ('qiling_map', 'qiling_count_1', '火灵数量（OCR）'),
 ]),
 ('02c-未发现加号', Q + 'tomb-beast-empty.png', [
   ('qiling_map', 'qiling_empty_0', '镇墓兽未发现时的加号'),
 ]),
 ('02d-五倍已勾选', Q + 'fivefold-enabled-check.png', [
   ('qiling_map', '五倍已选', '五倍：已勾选'),
   ('qiling_map', '五倍未选', '五倍：未勾选'),
 ]),
 ('02e-强力探查符为零', Q + 'fivefold-zero-stock.png', [
   ('qiling_map', '强力探查符为零', '强力探查符库存为 0（OCR）'),
 ]),
 ('03-队伍预设面板', MAP, [
   ('preset', '探查预设滑块', '预设面板滑块（认面板）'),
   ('preset', '探查预设组名', '分组名（OCR）'),
   ('preset', '探查预设队名', '队伍名（OCR）'),
   ('preset', '探查选中小组边框', '选中的分组'),
   ('preset', '探查选中队伍边框', '选中的队伍'),
   ('preset', '探查御魂快捷更换', '同排的御魂更换按钮'),
   ('preset', '出战', '「出战」按钮'),
 ]),
 ('04a-玩法说明', Q + 'qiling-main-rules-7.png', [
   ('qiling_map', '说明关闭', '玩法说明的关闭按钮'),
 ]),
 ('04b-强力探查符购买窗', Q + 'qiling-fivefold-7.png', [
   ('qiling_map', '强力探查符标题', '强力探查符购买窗标题'),
 ]),
 ('04c-搜索设置', F + 'qiling_search_settings/settings-title.png', [
   ('qiling_search_settings', '搜索设置标题', '搜索设置标题'),
 ]),
 ('04d-搜索设置取消', F + 'qiling_search_settings/settings-cancel.png', [
   ('qiling_search_settings', '搜索设置取消', '「取消」按钮'),
 ]),
 ('07a-探查结算', F + 'investigation/162355_564016.png', [
   ('结算', 'settlements/探查结算', '探查达摩奖励'),
 ]),
 ('07b-失败结算', Q + '163759_568430.png', [
   ('结算', 'settlements/通用胜利结算', '通用胜利结算'),
   ('结算', 'settlements/失败结算通用', '失败结算'),
 ]),
]
