"""六道椒图.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SP = F + 'six_paths/'
MAP = 'tests/fixtures/live/doc_reference/06-岛屿地图-825bdbc43d.png'
PREP = 'tests/fixtures/live/doc_reference/07-备战页-69531c849d.png'
ROSTER = 'tests/fixtures/live/doc_reference/01-式神录队伍预设-0a56ebd869.png'
L = '六道椒图'
SHOTS = [
 ('01-式神录队伍预设', 'tests/fixtures/live/doc_reference/01-式神录队伍预设-0a56ebd869.png', [
   ('preset', '式神录预设', '「预设」页签（OCR）'),
   ('preset', '式神录队伍预设', '「队伍预设」标题（OCR，认页面）'),
   ('preset', '式神录预设组名', '分组名（OCR）'),
   ('preset', '式神录预设队名', '队伍名（OCR）'),
   ('preset', '式神录选中小组边框', '选中的分组'),
   ('preset', '式神录御魂快捷更换', '同排的御魂更换按钮'),
   ('preset', '式神录选中御魂快捷更换', '选中队伍的御魂更换按钮'),
   ('preset', '式神录返回', '左上角返回'),
 ]),
 ('02-探索主界面', F + 'explore/20261112T151048_218955.png', [
   (L, '探索主界面加成', '探索加成栏（认页面）'),
   ('explore', '六道快捷入口', '底栏「六道之门」快捷入口'),
   ('explore', '六道之门入口', '地图上的六道之门入口'),
 ]),
 ('03a-六道之门', SP + 'moon-hub.png', [
   ('six_paths_selection', '六道标题', '「六道之门」标题（认页面）'),
   ('six_paths_selection', '月之海', '月之海入口'),
   ('six_paths_selection', '孔雀国', '孔雀国入口'),
   ('six_paths_selection', '更替副本', '「更替」按钮'),
 ]),
 ('03b-更替浮层', SP + 'realm-picker.png', [
   ('six_paths_picker', '更替标题', '更替浮层中央标记（认页面）'),
 ]),
 ('03c-更替浮层月之海图标', SP + 'realm-picker-moon.png', [
   ('six_paths_picker', '月之海图标', '月之海图标'),
 ]),
 ('04a-月之海大厅标题', SP + 'moon-lobby.png', [
   ('liudao_entry', '月之海标题', '「月之海」标题'),
 ]),
 ('04b-月之海大厅玩法详情', SP + 'moon-lobby-rules.png', [
   ('liudao_entry', '六道玩法详情', '「玩法详情」文字（区分大厅和已开局的地图）'),
 ]),
 ('06-岛屿地图', 'tests/fixtures/live/doc_reference/06-岛屿地图-825bdbc43d.png', [
   (L, '唤息', '右下「唤息」（认页面）'),
   (L, '唤息一', '右下「唤息」（另一种样式）'),
   (L, '神秘_图色', '神秘之屿（取色）'),
   (L, '神秘', '神秘之屿（模板）'),
   (L, '鏖战_图色', '鏖战之屿（取色）'),
   (L, '鏖战', '鏖战之屿（模板）'),
   (L, '星之屿_图色', '星之屿（取色）'),
   (L, '星之屿', '星之屿（模板）'),
   (L, '宁息_图色', '宁息之屿（取色）'),
   (L, '宁息', '宁息之屿（模板）'),
   (L, '混沌', '混沌之屿（模板）'),
   (L, '首领界面', '首领页标记'),
   (L, '放弃试炼', '放弃试炼确认'),
   (L, '备战按钮', '左下「备战」按钮'),
   ('liudao_map', '场景加载', '转场加载图标'),
 ]),
 ('07-备战页', 'tests/fixtures/live/doc_reference/07-备战页-69531c849d.png', [
   (L, '备战界面', '「备战」标题（认页面）'),
   (L, '一级柔风', '柔风抱暖 1 级角标'),
   (L, '二级柔风', '柔风抱暖 2 级角标'),
   (L, '三级柔风', '柔风抱暖 3 级角标'),
   (L, '四级柔风', '柔风抱暖 4 级角标'),
   (L, '伍级柔风', '柔风抱暖 5 级角标'),
   (L, '退出', '左上角返回（读完等级后点）'),
   ('liudao_prepare', '备战式神录', '右下「式神录」（OCR，应用御魂用）'),
 ]),
 ('14-战斗', SP + 'moon-active-battle.png', [
   ('battle', '准备_检测在战斗场景', '战斗中鬼火栏'),
   ('battle', '自动战斗_战斗界面鬼火8', '自动战斗鬼火（窄区）'),
 ]),
 ('15a-获得奖励', SP + 'moon-ordinary-reward.png', [
   (L, '结算获得奖励', '「获得奖励」'),
 ]),
 ('15b-双倍宝箱', SP + 'moon-double-chest.png', [
   (L, '双倍宝箱使用', '「消耗」万相赐福（使用双倍）'),
 ]),
 ('15c-通关评分', SP + 'moon-rating.png', [
   (L, '六道评分极', '「极」评分徽章'),
 ]),
]
