"""Product names and identifiers shared by shop settings and the handler."""

PRODUCT_TITLES = {'御灵门票': '御灵境之钥', '神秘符咒': '神秘的符咒'}
MERIT_TITLES = {
    '功勋_功勋礼包': '功勋礼包', '功勋_经验手札': '经验手札·中', '功勋_奉为达摩': '奉为达摩',
    '功勋_神秘的符咒': '神秘的符咒', '功勋_随机六星': '随机六星御魂',
    '功勋_碎片礼包': '御行碎片礼包', '功勋_皮肤券': '皮肤券',
}
WEEKLY_SHOP_PRODUCTS = {
    '特殊': ('御灵门票',),
    '勋章': ('神秘符咒', '御行达摩', '随机六星御魂', '式神挑战券', '奉为达摩', '100体力'),
    '友情页': ('奉为达摩',),
    '功勋商店': tuple(MERIT_TITLES),
}
ALL_SHOP_PRODUCTS = 'all'
WEEKLY_SHOP_PRODUCT_GROUPS = {
    page: tuple(f'{page}/{product}' for product in products)
    for page, products in WEEKLY_SHOP_PRODUCTS.items()
}
WEEKLY_SHOP_PRODUCT_LABELS = {
    ALL_SHOP_PRODUCTS: '全部商品',
    **{f'{page}/{product}': MERIT_TITLES.get(product, PRODUCT_TITLES.get(product, product))
       for page, products in WEEKLY_SHOP_PRODUCTS.items() for product in products},
}


def validate_shop_products(value):
    if not isinstance(value, (list, tuple)) or not value or any(
        not isinstance(product, str) or product not in WEEKLY_SHOP_PRODUCT_LABELS for product in value
    ):
        raise ValueError('商品清单请选择至少一种可选商品')
    if len(set(value)) != len(value) or (ALL_SHOP_PRODUCTS in value and len(value) != 1):
        raise ValueError('商品清单不能重复，全部商品须单独选择')
    return tuple(value)
