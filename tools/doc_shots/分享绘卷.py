"""分享绘卷.md 的标注截图规格。"""
F = 'tests/fixtures/live/'
SHOTS = [
 ('01-庭院', F+'round3_courtyard/20261112T163420_179180.png', [
   ('courtyard','一键每日_加号按钮','顶栏体力图标（判断底栏已展开）'),
 ]),
 ('03a-首领详情关闭', F+'boss_scroll_share/boss-detail-close.png', [
   ('gallery','首领详情关闭','首领详情关闭按钮'),
 ]),
 ('03b-首领绘卷入口', F+'boss_scroll_share/boss-detail-scroll.png', [
   ('gallery','分享蓝票_式神绘卷','首领绘卷入口'),
 ]),
 ('05-分享菜单', F+'boss_scroll_share/wechat-and-moments.png', [
   ('share','绘卷微信按钮','微信图标'),
 ]),
 ('06-未安装提示', F+'boss_scroll_share/wechat-unavailable.png', [
   ('share','分享客户端未安装','「未安装相关应用」提示'),
 ]),
 ('08-获得奖励', F+'round3_courtyard_agency/permanent-jade-reward.png', [
   ('reward_dialog','一键每日_获得奖励','「获得奖励」弹窗'),
 ]),
]
