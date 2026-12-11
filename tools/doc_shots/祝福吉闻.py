"""祝福吉闻.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SHOTS = [
 ('01-庭院', F+'round3_courtyard/20261112T163420_179180.png', [
   ('courtyard','一键每日_加号按钮','顶栏体力图标（判断底栏已展开）'),
   ('bond_dialog','羁绊提升','羁绊提升弹窗'),
 ]),
 ('02-好友页', 'tests/fixtures/live/doc_reference/02-好友页-39eca5d106.png', [
   ('friends','吉闻图色','左上角「吉闻」按钮（认页面）'),
 ]),
 ('03-吉闻页', 'tests/fixtures/live/doc_reference/03-吉闻页-5d78e3ab94.png', [
   ('jiwen','吉闻标题','「吉闻」标题（认页面）'),
   ('jiwen','吉闻标题常用位置','「吉闻」标题（常用位置图色）'),
   ('jiwen','吉闻界面','「吉闻」标题栏（图色）'),
   ('jiwen','当前屏祝福按钮','列表里的「祝福」按钮（OCR）'),
   ('jiwen','一键祝福','「一键祝福」按钮'),
 ]),
 ('04a-赠言弹窗', F+'jiwen_blessing/gift-navigation-blocked.png', [
   ('blessing_dialog','标题','弹窗标题（认页面）'),
   ('blessing_dialog','赠言占位','「点此输入祝福赠言」占位'),
   ('blessing_dialog','赠言内容','赠言框文字（OCR）'),
   ('blessing_dialog','祝福按钮','「祝福」按钮'),
   ('blessing_dialog','关闭','粉色关闭叉'),
   ('blessing_dialog','编辑确认','独立编辑器的保存/确定（OCR）'),
   ('blessing_dialog','提交提示','游戏提示文字（OCR）'),
 ]),
 ('04b-赠言弹窗上移', F+'jiwen_blessing/focused-empty.png', [
   ('blessing_dialog','上移标题','上移后的弹窗标题（认页面）'),
   ('blessing_dialog','上移赠言内容','上移后的赠言框文字（OCR）'),
   ('blessing_dialog','上移赠言深色像素','上移后赠言框里的字迹'),
   ('blessing_dialog','上移祝福按钮','上移后的「祝福」按钮'),
 ]),
]
