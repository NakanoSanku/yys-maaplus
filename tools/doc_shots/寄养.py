"""寄养.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SHOTS = [
 ('01-庭院', 'tests/fixtures/live/doc_reference/01-庭院-b567ce67ae.png', [
   ('寄养', '阴阳寮', '底栏「阴阳寮」入口'),
 ]),
 ('02-阴阳寮', 'tests/fixtures/live/doc_reference/02-阴阳寮-3eed3ea35f.png', [
   ('寄养', '进入结界', '「结界」按钮（认页面）'),
   ('庭院事务', '阴阳寮返回', '左上「返回庭院」图标'),
 ]),
 ('03-自己的结界', 'tests/fixtures/live/doc_reference/寄养-自己的结界-annotated.jpg', [
   ('寄养', '结界换肤', '结界换肤按钮（认页面）'),
   ('寄养', '一键返回', '左上「返回庭院」图标'),
 ]),
 ('05-寄养剩余时间', F+'foster/remaining-time.png', [
   ('寄养', '剩余时间', '「剩余时间」字样（认页面）'),
   ('foster_countdown', '小时', '「小时」'),
   ('foster_countdown', '分钟', '「分钟」'),
   ('foster_countdown', 'foster_time', '倒计时（OCR）'),
 ]),
 ('06a-好友列表标题', F+'foster/list-header.png', [
   ('foster_friends', '列表标题', '列表标题（认页面）'),
   ('foster_friends', '列表已就绪', '标题栏亮度正常（列表已加载完）'),
 ]),
 ('06b-列表加载中', F+'foster/list-loading.png', [
   ('foster_friends', '列表已就绪', '标题栏亮度正常（列表已加载完）'),
 ]),
 ('06c-页签', F+'foster/friend-tab.png', [
   ('foster_friends', '好友选中', '「好友」页签高亮'),
   ('foster_friends', '跨区选中', '「跨区好友」页签高亮'),
 ]),
 ('06d-选中第一行', F+'foster/selected-first.png', [
   ('foster_friends', '首行选中', '第 1 行紫框'),
   ('foster_friends', '第二行选中', '第 2 行紫框'),
   ('foster_friends', '第三行选中', '第 3 行紫框'),
   ('foster_friends', '第四行选中', '第 4 行紫框'),
 ]),
 ('06e-结界卡斗鱼', F+'foster/selected-douyu.png', [
   ('foster_card', '斗鱼', '卡种：斗鱼'),
   ('foster_card', '太鼓', '卡种：太鼓'),
   ('foster_card', '斗鱼134', '收益：斗鱼 134'),
 ]),
 ('06f-结界卡太鼓', F+'foster/selected-taiko.png', [
   ('foster_card', '太鼓', '卡种：太鼓'),
   ('foster_card', '斗鱼', '卡种：斗鱼'),
   ('foster_card', '太鼓76', '收益：太鼓 76'),
 ]),
]
