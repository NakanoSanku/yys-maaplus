"""每日礼包.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
G = F + 'shop_gift/'
SHOTS = [
 ('01-庭院', F+'round3_courtyard/20261112T163420_179180.png', [
   ('courtyard','商店购买_加号按钮_商店','顶栏体力图标（判断底栏已展开）'),
 ]),
 ('02-礼包屋返回', G+'gift-shop-home.png', [
   ('商店购买','返回庭院','左上角「返回庭院」'),
   ('商店购买','返回','左上角返回'),
 ]),
 ('02b-活动货架', G+'event-shelf.png', [
   ('shop_gifts','首格每日礼包','首格「每日礼包」标题'),
   ('shop_gifts','首格免费领取','首格免费领取按钮'),
   ('shop_gifts','首格魂玉标价','首格魂玉标价'),
 ]),
 ('03a-免费礼包标题', G+'free-daily-gift-20261125.png', [
   ('shop_gifts','首格每日礼包','首格「每日礼包」标题'),
 ]),
 ('03b-免费领取按钮', G+'free-daily-gift.png', [
   ('shop_gifts','首格免费领取','首格免费领取按钮'),
   ('shop_gifts','首格魂玉标价','首格魂玉标价'),
 ]),
 ('03c-付费礼包', G+'paid-daily-gift.png', [
   ('shop_gifts','首格每日礼包','首格「每日礼包」标题'),
   ('shop_gifts','首格免费领取','首格免费领取按钮'),
   ('shop_gifts','首格魂玉标价','首格魂玉标价'),
 ]),
 ('04-获得奖励', G+'free-gift-reward.png', [
   ('reward_dialog','商店购买_获得奖励','「获得奖励」弹窗'),
 ]),
 ('05-每日礼包弹窗', G+'claimed-daily-gift-dialog.png', [
   ('shop_gifts','每日礼包弹窗边框','弹窗边框'),
   ('shop_gifts','每日礼包','弹窗标题「每日礼包」'),
   ('shop_gifts','免费一列已领取','免费一列的「已领取」印章'),
 ]),
]
