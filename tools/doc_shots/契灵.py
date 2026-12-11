"""契灵.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SHOTS = [
 ('01-探索主界面', F+'explore/20261112T151048_218955.png', [
   ('加成管理','探索主界面加成','探索加成栏（认页面）'),
   ('explore','契灵_契灵之境入口','底栏「契灵之境」入口'),
 ]),
 ('02-契灵之境地图', F+'investigation/investigation-team-picker-7.png', [
   ('qiling_map','qiling_title','「契灵之境」标题栏（认页面）'),
   ('qiling_map','qiling_count_0','镇墓兽数量（OCR）'),
   ('qiling_map','qiling_count_1','火灵数量（OCR）'),
   ('qiling_map','qiling_count_2','茨球数量（OCR）'),
   ('qiling_map','qiling_count_3','小黑数量（OCR）'),
   ('qiling_map','qiling_empty_0','镇墓兽下方的加号'),
   ('qiling_map','qiling_empty_1','火灵下方的加号'),
   ('qiling_map','qiling_empty_2','茨球下方的加号'),
   ('qiling_map','qiling_empty_3','小黑下方的加号'),
   ('qiling_challenge','探查契灵预设','队伍预设入口'),
   ('qiling_map','探查解锁','探查阵容未上锁'),
   ('qiling_map','探查上锁','探查阵容已上锁'),
   ('qiling_map','五倍已选','五倍探查：已勾选'),
   ('qiling_map','五倍未选','五倍探查：未勾选'),
   ('qiling_map','qiling_search','探查按钮'),
   ('qiling_map','契灵_契灵返回','左上角返回'),
 ]),
 ('02a-契灵之境标题', F+'qiling/qiling_select_20261113.png', [
   ('qiling_map','qiling_title','「契灵之境」标题栏（认页面）'),
   ('qiling_map','地域页标题','地域页标题'),
 ]),
 ('02b-地图数量', F+'qiling/map_counts_20261113.png', [
   ('qiling_map','qiling_count_0','镇墓兽数量（OCR）'),
   ('qiling_map','qiling_count_1','火灵数量（OCR）'),
   ('qiling_map','qiling_count_2','茨球数量（OCR）'),
   ('qiling_map','qiling_count_3','小黑数量（OCR）'),
 ]),
 ('02c-未发现加号', F+'qiling/tomb-beast-empty.png', [
   ('qiling_map','qiling_empty_0','镇墓兽下方的加号（未发现）'),
 ]),
 ('02d-探查按钮', F+'qiling/qiling_map_20261113.png', [
   ('qiling_map','qiling_search','探查按钮'),
 ]),
 ('02e-五倍勾选', F+'qiling/fivefold-enabled-check.png', [
   ('qiling_map','五倍已选','五倍探查：已勾选'),
   ('qiling_map','五倍未选','五倍探查：未勾选'),
 ]),
 ('02f-强力探查符为零', F+'qiling/fivefold-zero-stock.png', [
   ('qiling_map','强力探查符为零','强力探查符库存 0/200（OCR）'),
 ]),
 ('02g-强力探查符购买窗', F+'qiling/qiling-fivefold-7.png', [
   ('qiling_map','强力探查符标题','强力探查符购买窗标题'),
 ]),
 ('02h-玩法说明', F+'qiling/qiling-main-rules-7.png', [
   ('qiling_map','说明关闭','玩法说明的关闭按钮'),
 ]),
 ('03a-搜索设置', F+'qiling_search_settings/settings-title.png', [
   ('qiling_search_settings','搜索设置标题','搜索设置标题'),
 ]),
 ('03b-搜索设置取消', F+'qiling_search_settings/settings-cancel.png', [
   ('qiling_search_settings','搜索设置取消','取消按钮'),
 ]),
 ('03c-优先搜索规则', F+'qiling_search_settings/search-priority-rules.png', [
   ('qiling_search_settings','搜索规则标题','优先搜索规则浮层的标题'),
 ]),
 ('04a-探查预设', F+'investigation/investigation-team-picker-7.png', [
   ('preset','探查预设滑块','探查预设面板滑块（认面板）'),
   ('preset','探查预设组名','预设分组名（OCR）'),
   ('preset','探查预设队名','预设队名（OCR）'),
   ('preset','探查选中小组边框','选中的分组'),
   ('preset','探查选中队伍边框','选中的队伍'),
   ('preset','探查御魂快捷更换','御魂快捷更换'),
   ('preset','出战','「出战」按钮'),
 ]),
 ('04b-探查结算', F+'investigation/162355_564016.png', [
   ('结算','settlements/探查结算','探查达摩奖励'),
 ]),
 ('04c-发现契灵', F+'qiling/tomb-beast-available.png', [
   ('qiling_map','qiling_count_0','镇墓兽数量（OCR）'),
   ('qiling_map','qiling_empty_0','镇墓兽下方的加号（未发现）'),
 ]),
 ('05-鸣契召唤', F+'qiling/summon-five-tomb-beasts.png', [
   ('qiling_summon','全部召唤','全部数量按钮'),
   ('qiling_summon','鸣契召唤','「鸣契」按钮'),
 ]),
 ('06a-结契页目标名', F+'qiling_target/black-detail.png', [
   ('qiling_challenge','契灵名称','契灵名称（OCR）'),
 ]),
 ('06b-结契预设', F+'qiling/annotated-contract-preset.png', [
   ('preset','结契预设队名','预设队名（OCR）'),
   ('preset','结契御魂快捷更换','御魂快捷更换'),
 ]),
 ('06c-预设御魂未保存', F+'qiling/163505_288480.png', [
   ('preset','预设御魂未保存','预设御魂未保存提示'),
   ('preset','预设御魂已使用','「全队正在使用预设御魂和阴阳术」'),
 ]),
 ('06d-式盘余量提示', F+'qiling_target/stock-warning.png', [
   ('battle_reminder_dialog','契灵式盘余量提示','式盘余量提示正文（OCR）'),
 ]),
 ('06e-式盘提示下的目标名', F+'qiling_target/fire-detail.png', [
   ('qiling_challenge','契灵名称','契灵名称（OCR）'),
 ]),
 ('08a-三式神连线说明', F+'qiling/intermediate-compass-instruction.png', [
   ('qiling_compass','连线三名','「一笔连线选择三名」说明'),
 ]),
 ('08b-连线推荐', F+'qiling/intermediate-compass-recommended.png', [
   ('qiling_compass','连线推荐','推荐标志（连线起点）'),
 ]),
 ('08c-捕获成功', F+'qiling/tomb-beast-captured.png', [
   ('qiling_caught','捕获成功_图色','捕获成功详情'),
 ]),
 ('08d-结契达摩奖励', F+'qiling/tomb-beast-reward.png', [
   ('结算','settlements/契灵达摩结算','契灵达摩奖励'),
 ]),
 ('08e-再次结契', F+'qiling/intermediate-capture-retry-button.png', [
   ('qiling_compass','再次结契','「再次结契」按钮'),
 ]),
 ('08f-结契次数', F+'qiling/intermediate-capture-attempt-count.png', [
   ('qiling_compass','连续结契次数','连续结契次数（OCR）'),
 ]),
 ('08g-结契战败', F+'qiling/163759_568430.png', [
   ('结算','settlements/失败结算通用','失败结算'),
 ]),
]
