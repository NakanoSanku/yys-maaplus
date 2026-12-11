"""百鬼夜行.md 的标注截图规格。"""
F = 'tests/fixtures/live/hyakki/'
SHOTS = [
 ('01-庭院', F+'courtyard-town-sign.png', [('courtyard','町中招牌','町中招牌')]),
 ('02a-町中模式设置', F+'town-mode-title.png', [
   ('town_mode','町中模式标题','町中模式设置标题'),
   ('town_mode','町中模式关闭','关闭按钮'),
 ]),
 ('02b-町中设置提示', F+'town-mode-guide.png', [
   ('town_guide','町中设置路径','设置路径说明'),
   ('town_guide','町中提示继续','「继续」提示'),
 ]),
 ('03-町中', F+'town-hyakki-sign.png', [
   ('town','百鬼夜行招牌','百鬼夜行招牌'),
   ('town','町中返回','左上角返回'),
 ]),
 ('04-入口页', F+'entry-tickets-after-one.png', [
   ('hyakki_entry','百鬼门票','门票数量（OCR）'),
   ('hyakki_entry','百鬼入口关闭','右上角关闭（认页面）'),
   ('hyakki_entry','百鬼进入','「进入」按钮（认页面）'),
 ]),
 ('05-选鬼王页', F+'ghost-selected.png', [
   ('hyakki_bet','鬼王区域押中','押注标记（鬼王区域内）'),
   ('hyakki_bet','百鬼押中','押注标记（整屏）'),
   ('hyakki_bet','百鬼开始','「开始」按钮'),
   ('hyakki_bet','退出提示','中途退出提示（OCR）'),
   ('hyakki_bet','取消退出','退出提示的「取消」（OCR）'),
 ]),
 ('06a-投豆画面', F+'gameplay-250-beans.png', [
   ('hyakki_throw','百鬼豆袋','豆袋图标（认投豆画面）'),
   ('hyakki_throw','百鬼豆数','剩余豆数（OCR）'),
   ('hyakki_throw','百鬼无豆','豆已用完'),
   ('hyakki_throw','百鬼倒计时','倒计时（OCR）'),
 ]),
 ('06b-投豆滑块', F+'slider-5-beans.png', [
   ('hyakki_throw','投豆滑块','滑块旋钮'),
   ('hyakki_throw','投豆数量','滑块上的数字（OCR）'),
 ]),
 ('06c-倒计时归零', F+'gameplay-time-over.png', [
   ('hyakki_throw','百鬼倒计时','倒计时（OCR）'),
 ]),
 ('07-结束页', F+'result-with-shards.png', [
   ('hyakki_result','百鬼结束','契约书（认结束页）'),
   ('hyakki_result','碎片总数','碎片总数（OCR）'),
 ]),
]
