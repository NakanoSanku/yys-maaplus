"""每周商店.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SHOTS = [
 ('01-庭院', F+'courtyard/20261112T151027_589417.png', [
   ('courtyard','一键每日_加号按钮','顶栏加号（底栏已展开的依据）'),
   ('courtyard','每周商店_加号按钮_商店','商店入口（命中在顶栏加号，实际点底栏「商店」）'),
   ('courtyard','寄养_阴阳寮','底栏「阴阳寮」入口'),
 ]),
 ('03a-杂货铺分类栏', F+'weekly_shop_categories/special-selected.png', [
   ('weekly_shop','分类_特殊','「特殊」分类灯笼'),
   ('weekly_shop','分类_勋章','「勋章」分类灯笼'),
   ('weekly_shop','分类_友情页','「友情」分类灯笼'),
   ('weekly_shop','已选分类','选中灯笼的粉色边'),
 ]),
 ('03b-分类栏滚动后', F+'weekly_shop_categories/categories-scrolled.png', [
   ('weekly_shop','分类_特殊','「特殊」分类灯笼'),
   ('weekly_shop','分类_勋章','「勋章」分类灯笼'),
   ('weekly_shop','分类_友情页','「友情」分类灯笼'),
   ('weekly_shop','已选分类','选中灯笼的粉色边'),
 ]),
 ('03c-勋章货架', F+'weekly_shop_stock/medal-shelf.png', [
   ('weekly_shop','神秘符咒','神秘符咒'),
   ('weekly_shop','御行达摩','御行达摩'),
   ('weekly_shop','随机六星御魂','随机六星御魂'),
   ('weekly_shop','式神挑战券','式神挑战券'),
   ('weekly_shop','奉为达摩','奉为达摩'),
   ('weekly_shop','item_100体力','100 体力'),
   ('weekly_shop','剩余购买次数','「剩余购买次数：N」（OCR）'),
   ('weekly_shop','御灵门票','御灵门票（特殊页）'),
   ('weekly_shop','御灵门票售罄','御灵门票已售罄（特殊页）'),
 ]),
 ('03d-御灵门票售罄', F+'weekly_shop_stock/sold-spirit-key.png', [
   ('weekly_shop','御灵门票售罄','御灵门票已售罄'),
   ('weekly_shop','御灵门票','御灵门票（可买）'),
 ]),
 ('04a-购买弹窗', F+'weekly_shop_purchase/medals-daruma-quantity-two.png', [
   ('shop_purchase_dialog','商品标题','商品标题（OCR）'),
   ('shop_purchase_dialog','购买数量','购买数量（OCR）'),
   ('shop_purchase_dialog','全买','全买（最大数量）'),
   ('shop_purchase_dialog','勋章购买','勋章购买按钮'),
   ('shop_purchase_dialog','金币购买','金币购买按钮'),
   ('shop_purchase_dialog','友情点购买','友情点购买按钮'),
 ]),
 ('04b-单件购买弹窗', F+'weekly_shop_purchase/medals-single-amulet.png', [
   ('shop_purchase_dialog','商品标题','商品标题（OCR）'),
   ('shop_purchase_dialog','全买','全买（最大数量）'),
   ('shop_purchase_dialog','勋章购买','勋章购买按钮'),
 ]),
 ('05a-购买成功', F+'weekly_shop_purchase/medals-six-star-soul-receipt.png', [
   ('reward_dialog','购买成功','「购买成功」标题'),
   ('reward_dialog','每周商店_获得奖励','「获得奖励」'),
 ]),
 ('05b-获得奖励', F+'round3_courtyard_agency/permanent-jade-reward.png', [
   ('reward_dialog','每周商店_获得奖励','「获得奖励」'),
   ('reward_dialog','购买成功','「购买成功」标题'),
 ]),
 ('06-阴阳寮主页', 'tests/fixtures/live/doc_reference/02-阴阳寮-3eed3ea35f.png', [
   ('guild','进入结界','「结界」入口（认页面）'),
   ('guild','寮信息','「寮信息」入口'),
   ('guild','阴阳寮返回','左上角庭院图标（返回）'),
 ]),
 ('07-寮信息页', 'tests/fixtures/live/doc_reference/07-寮信息页-6deeda2a7a.png', [
   ('guild_info','神社','右侧「神社」页签'),
   ('weekly_shop','一键返回','左上角庭院图标（返回）'),
 ]),
 ('08-神社', 'tests/fixtures/live/doc_reference/08-神社-874daca58c.png', [
   ('shrine','功勋商店卡片','功勋商店卡片（图色）'),
   ('shrine','功勋商店标题','「功勋商店」标题（OCR）'),
   ('weekly_shop','一键返回','左上角庭院图标（返回）'),
 ]),
 ('09a-功勋货架', F+'merit_shop/shelf-top.png', [
   ('merit_shop','货架标题','货架标题（认页面）'),
   ('merit_shop','商品名称','货架文字（OCR：商品名、库存、单价）'),
   ('merit_shop','余额','功勋余额（OCR）'),
   ('merit_shop','功勋商店退出','关闭货架'),
 ]),
 ('09b-功勋货架底部', F+'merit_shop/shelf-bottom.png', [
   ('merit_shop','货架标题','货架标题（认页面）'),
   ('merit_shop','商品名称','货架文字（OCR：商品名、库存、单价）'),
   ('merit_shop','余额','功勋余额（OCR）'),
 ]),
 ('10-功勋购买弹窗', F+'merit_shop/gift-five.png', [
   ('merit_shop','弹窗后货架标题','弹窗背后的货架标题（认弹窗）'),
   ('merit_shop','购买标题','商品标题（OCR）'),
   ('shop_purchase_dialog','购买数量','购买数量（OCR）'),
   ('shop_purchase_dialog','全买','全买（最大数量）'),
   ('merit_shop','付款总价','付款总价（OCR）'),
   ('shop_purchase_dialog','功勋购买','功勋购买按钮'),
 ]),
]
