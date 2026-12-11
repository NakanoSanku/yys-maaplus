"""探索.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SHOTS = [
 ('01-庭院', F+'courtyard/20261112T151027_589417.png', [
   *[('庭院灯笼', k, f'探索灯笼（{k}）') for k in ('初语谧景','笔墨山河图色','庭院灯笼','狐栖归处','笔墨山河','龙庭庭院','暖春翠庭','望月幽庭','雪夜华庭','枫色秋庭','远洋航海','织梦莲庭','缘结之庭','琼夜淬光','云景庭院','治武兵道','茨球灯笼','茨球氪金')]]),
 ('02-探索主界面', F+'explore/20261112T151048_218955.png', [
   ('加成管理','探索主界面加成','探索加成栏（认页面）'),
   ('explore','主线章节列表','章节列表（OCR 读章节名）'),
   ('explore_chapter','探索章节展开','章节列表展开按钮'),
   ('explore','玩法界面','章节列表面板'),
   ('explore','宝箱','列表旁的地图宝箱'),
   ('进入突破界面','返回庭院','左上角返回'),
 ]),
 ('02b-探索主界面宝箱', F+'chapter_entry/returned-global-chest.png', [('explore','宝箱','地图宝箱')]),
 ('03-章节入口页', F+'chapter28/20261112T155307_214762.png', [
   ('explore_chapter','探索按钮','「探索」按钮（认页面）'),
   ('explore_chapter','章节标题','章节标题（OCR）'),
   ('explore_chapter','普通页签','普通页签'),
   ('explore_chapter','困难页签','困难页签'),
   ('explore_chapter','普通已选中','普通高亮'),
   ('explore_chapter','困难已选中','困难高亮'),
   ('explore_exit_dialog','探索退出按钮','左上角返回'),
 ]),
 ('04-章节地图', F+'exploration_map/20261112T155330_066213.png', [
   ('explore_map','探索界面','「探索界面」标记（认页面）'),
   ('explore_map','式神录','式神录按钮（认页面）'),
   ('explore_map','队伍预设','队伍预设入口'),
   ('explore_rotation','轮换设置','轮换设置按钮'),
   ('explore_rotation','已开启自动轮换','自动轮换：已开启'),
   ('explore_rotation','未开启自动轮换','自动轮换：未开启'),
   ('explore_map','阵容未上锁','阵容未上锁'),
   ('explore_map','探索阵容上锁','阵容已上锁'),
   ('explore_map','局内宝箱','地图内宝箱'),
   ('explore_map','大怪','首领'),
   ('explore_map','小怪','小怪'),
   ('explore_exit_dialog','探索退出按钮','左上角返回'),
   ('raid_ticket_full_dialog','突破满票','突破券已满弹窗'),
 ]),
 ('06a-站位蓝圈', F+'exploration_combat/formation-without-combat-hud.png', [
   ('battle_prepare','探索站位蓝圈','站位蓝圈（已离开地图）'),
   ('准备','准备','准备按钮'),
 ]),
 ('06b-战斗鬼火', F+'exploration_combat/exploration-combat-orbs.png', [
   ('battle','准备_检测在战斗场景','战斗中鬼火栏'),
   ('battle','自动战斗_战斗界面鬼火8','自动战斗鬼火（窄区）'),
 ]),
 ('06c-探索结算', F+'exploration_reward/20261112T155736_992026.png', [
   ('结算','settlements/探索结算','数据统计（探索结算）'),
 ]),
 ('07-宝箱奖励', F+'chapter_entry/returned-global-chest-reward.png', [
   ('结算','settlements/宝箱奖励','宝箱奖励结算'),
 ]),
 ('09-退出确认弹窗', F+'exploration_exit/20261112T155354_382103.png', [
   ('explore_exit_dialog','探索退出战斗','「退出战斗」文字'),
   ('explore_exit_dialog','探索_退出确认','确认按钮'),
 ]),
 ('04b-队伍预设', F+'exploration_preset/explore-daily-team.png', [
   ('preset','探索预设组名','预设分组名（OCR）'),
   ('preset','探索预设队名','预设队名（OCR）'),
   ('preset','探索选中小组边框','选中的分组'),
   ('preset','探索选中队伍边框','选中的队伍'),
   ('preset','探索御魂快捷更换','御魂快捷更换'),
 ]),
 ('04c-预设御魂确认', F+'exploration_preset/explore-soul-confirm.png', [
   ('preset_confirm','更换预设御魂','更换预设御魂提示'),
   ('preset_confirm','更换确定','确定'),
 ]),
]
