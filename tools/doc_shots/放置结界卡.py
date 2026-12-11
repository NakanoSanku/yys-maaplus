"""放置结界卡.md 的标注截图规格。"""
F = 'tests/fixtures/live/barrier_cards/'
SHOTS = [
 ('01-庭院', 'tests/fixtures/live/doc_reference/01-庭院-b567ce67ae.png', [
   ('寄养', '阴阳寮', '底栏「阴阳寮」入口'),
 ]),
 ('02-阴阳寮', 'tests/fixtures/live/doc_reference/02-阴阳寮-3eed3ea35f.png', [
   ('寄养', '进入结界', '「结界」按钮（认页面）'),
   ('庭院事务', '阴阳寮返回', '左上「返回庭院」图标'),
 ]),
 ('03-自己的结界', 'tests/fixtures/live/doc_reference/放置结界卡-自己的结界-annotated.jpg', [
   ('寄养', '结界换肤', '结界换肤按钮（认页面）'),
   ('barrier', '结界卡入口', '「结界卡」招牌'),
   ('barrier', '结界卡奖励', '到期结界卡的奖励圈'),
   ('寄养', '一键返回', '左上「返回庭院」图标'),
 ]),
 ('04-结界卡配置', 'tests/fixtures/live/barrier_cards/inventory-first.png', [
   ('barrier_cards', '标题', '「结界卡」标题（认页面）'),
   ('barrier_cards', '关闭', '右上关闭（认页面）'),
   ('barrier_cards', '配置选中', '右侧「配置」页签已选中'),
   ('barrier_cards', '空卡槽', '空卡槽'),
   ('barrier_cards', '运行中', '卡槽倒计时（OCR）'),
   ('barrier_cards', '可激活', '金色「激活」按钮'),
   ('barrier_cards', '星级降序', '排序：星级降序'),
   ('barrier_cards', '星级升序', '排序：星级升序'),
   ('barrier_cards', '打开卡种', '卡种筛选的下拉箭头'),
   ('barrier_cards', '卡种菜单', '卡种下拉菜单'),
   ('barrier_cards', '已筛太鼓', '筛选已选「太鼓」'),
   ('barrier_cards', '库存数量', '结界卡数量（OCR）'),
   ('barrier_cards', '库存滑块到顶', '库存滚动条在最顶上'),
   ('barrier_cards', '库存首行对齐', '库存第一行完整露出'),
   ('barrier_cards', '默认公开', '「结界寄养：开放寄养」'),
   ('barrier_cards', '公开选项', '「开放寄养」勾选项'),
   ('barrier_cards', '公开已选', '「开放寄养」已勾选'),
 ]),
 ('05a-库存首项太鼓', F+'inventory-first.png', [
   ('barrier_cards', '首项太鼓', '首项是太鼓'),
   ('barrier_cards', '首项时长', '首项时长（OCR）'),
   ('barrier_cards', '首项经验', '首项式神经验（OCR）'),
   ('barrier_cards', '首项收益', '首项额外收益（OCR）'),
 ]),
 ('05b-库存首项斗鱼', F+'douyu-inventory.png', [
   ('barrier_cards', '首项名称', '首项卡名（OCR）'),
   ('barrier_cards', '首项时长', '首项时长（OCR）'),
   ('barrier_cards', '首项经验', '首项式神经验（OCR）'),
   ('barrier_cards', '首项收益', '首项额外收益（OCR）'),
 ]),
 ('05c-库存首项特殊变异', F+'special-inventory.png', [
   ('barrier_cards', '首项名称', '首项卡名（OCR）'),
   ('barrier_cards', '首项时长', '首项时长（OCR）'),
   ('barrier_cards', '首项经验', '首项式神经验（OCR）'),
   ('barrier_cards', '首项收益', '首项额外收益（OCR）'),
 ]),
 ('06a-卡槽预览太鼓', F+'taiko-preview.png', [
   ('barrier_cards', '卡槽太鼓', '卡槽里是太鼓'),
   ('barrier_cards', '卡槽时长', '卡槽时长（OCR）'),
   ('barrier_cards', '卡槽经验', '卡槽式神经验（OCR）'),
   ('barrier_cards', '卡槽收益', '卡槽额外收益（OCR）'),
 ]),
 ('06b-卡槽预览太阴符咒', F+'moon-preview.png', [
   ('barrier_cards', '卡槽名称', '卡槽卡名（OCR）'),
   ('barrier_cards', '卡槽时长', '卡槽时长（OCR）'),
   ('barrier_cards', '卡槽经验', '卡槽式神经验（OCR）'),
   ('barrier_cards', '卡槽收益', '卡槽额外收益（OCR）'),
 ]),
 ('06c-激活按钮可用', F+'activation-ready.png', [
   ('barrier_cards', '可激活', '金色「激活」按钮'),
 ]),
 ('06d-激活按钮灰色', F+'activation-disabled.png', [
   ('barrier_cards', '可激活', '金色「激活」按钮'),
 ]),
 ('06e-开放寄养', F+'public-checked.png', [
   ('barrier_cards', '公开选项', '「开放寄养」勾选项'),
   ('barrier_cards', '公开已选', '「开放寄养」已勾选'),
   ('barrier_cards', '默认公开', '「结界寄养：开放寄养」'),
 ]),
]
