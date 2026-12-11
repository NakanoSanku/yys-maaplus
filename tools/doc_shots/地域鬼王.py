"""地域鬼王.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SHOTS = [
 ('01-探索主界面', F+'explore/20261112T151048_218955.png', [
   ('加成管理','探索主界面加成','探索加成栏（认页面）'),
   ('explore','地鬼入口','底栏「地域鬼王」入口'),
 ]),
 ('02a-今日挑战栏', F+'digui_slots/two-open.png', [
   ('digui_filter','今日挑战栏已展开','今日挑战栏已展开'),
   ('digui_filter','未选择','未占用的挑战位'),
   ('digui_filter','第三位需一万声望','第三位需 10000 声望'),
 ]),
 ('02b-今日挑战栏已满', F+'digui_slots/after-danxia.png', [
   ('digui_filter','今日挑战栏已展开','今日挑战栏已展开'),
   ('digui_filter','未选择','未占用的挑战位'),
   ('digui_filter','第三位需一万声望','第三位需 10000 声望'),
 ]),
 ('02c-今日挑战栏收起', F+'digui_slots/collapsed.png', [
   ('digui_filter','今日挑战栏已展开','今日挑战栏已展开'),
   ('digui_filter','未选择','未占用的挑战位'),
 ]),
 ('03-热门列表', F+'digui_hot_list/third-rank.png', [
   ('digui_hot_list','热门列表上半','第 3 名徽记在上半屏位置（认列表上半）'),
   ('digui_hot_list','热门列表下半','第 3 名徽记在下半屏位置（认列表下半）'),
   ('digui_filter','热门','「热门」页签已打开'),
   ('digui_hot_list','地域鬼王挑战','卡片上的挑战按钮'),
   ('digui_hot_list','悬赏','卡片上的悬赏标记'),
 ]),
 ('04a-挑战详情页', F+'digui_preset/challenge-entry.png', [
   ('digui_challenge','地鬼挑战按钮','挑战按钮（认页面）'),
   ('digui_challenge','地鬼预设','队伍预设入口'),
   ('digui_challenge','地鬼上锁','阵容已上锁'),
   ('digui_challenge','地鬼解锁','阵容未上锁'),
 ]),
 ('04b-普通等级', F+'digui_level/normal-level-28.png', [
   ('digui_challenge','难度等级','普通等级数字（OCR）'),
 ]),
 ('05a-预设面板', F+'digui_preset/selected-team.png', [
   ('preset','地鬼预设滑块','地鬼预设面板滑块（认面板）'),
   ('preset','地鬼选中小组边框','选中的分组'),
   ('preset','地鬼选中队伍边框','选中的队伍'),
   ('preset','地鬼出战','「出战」按钮'),
   ('digui_challenge','地鬼挑战按钮','底下的挑战按钮'),
 ]),
 ('05b-预设御魂回执', F+'digui_preset/soul-receipt.png', [
   ('preset','预设御魂已使用','「全队正在使用预设御魂和阴阳术」'),
   ('preset','预设出战成功','「设置成功」'),
 ]),
 ('05c-出战回执', F+'digui_preset/deploy-receipt.png', [
   ('preset','预设御魂已使用','「全队正在使用预设御魂和阴阳术」'),
   ('preset','预设出战成功','「设置成功」'),
 ]),
 ('06a-战斗鬼火', F+'exploration_combat/exploration-combat-orbs.png', [
   ('battle','准备_检测在战斗场景','战斗中鬼火栏'),
   ('battle','自动战斗_战斗界面鬼火8','自动战斗鬼火（窄区）'),
 ]),
 ('06b-达摩奖励', F+'personal_reward/20261112T155027_580626.png', [
   ('结算','settlements/通用达摩奖励','达摩奖励（胜利结算）'),
 ]),
 ('06c-失败结算', F+'qiling/163759_568430.png', [
   ('结算','settlements/失败结算通用','失败结算'),
 ]),
]
