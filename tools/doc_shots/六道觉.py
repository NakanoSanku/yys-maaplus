"""六道觉.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SP = F + 'six_paths/'
J = '六道觉'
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
   (J, '探索主界面加成', '探索加成栏（认页面）'),
   ('explore', '六道快捷入口', '底栏「六道之门」快捷入口'),
   (J, '六道之门入口', '地图上的六道之门入口'),
 ]),
 ('03a-六道之门', SP + 'peacock-hub.png', [
   ('six_paths_selection', '六道标题', '「六道之门」标题（认页面）'),
   ('six_paths_selection', '孔雀国', '孔雀国入口'),
   ('six_paths_selection', '月之海', '月之海入口'),
   ('six_paths_selection', '更替副本', '「更替」按钮'),
 ]),
 ('03b-更替浮层', SP + 'realm-picker.png', [
   ('six_paths_picker', '更替标题', '更替浮层中央标记（认页面）'),
 ]),
 ('03c-更替浮层孔雀国图标', SP + 'realm-picker-peacock.png', [
   ('six_paths_picker', '孔雀国图标', '孔雀国图标'),
 ]),
 ('04a-孔雀国大厅标题', SP + 'peacock-lobby.png', [
   ('jue_entry', '孔雀国标题', '「孔雀国」标题'),
 ]),
 ('04b-孔雀国大厅玩法详情', SP + 'peacock-lobby-rules.png', [
   ('liudao_entry', '六道玩法详情', '「玩法详情」文字（区分大厅和已开局的地图）'),
 ]),
 ('05-上阵页开启按钮', SP + 'peacock-empty-formation.png', [
   ('jue_entry', '开启灰色', '灰色的「开启」按钮'),
   (J, '二次开启', '可用的「开启」按钮'),
 ]),
]
