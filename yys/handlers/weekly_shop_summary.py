"""Text summaries for the weekly shop purchase results."""

from yys.shop_choices import MERIT_TITLES, PRODUCT_TITLES


def purchase_summary(products):
    groups = {}
    for item in products:
        groups.setdefault(item['status'], []).append(item)
    parts = [f"本次购入 {len(groups.get('purchased', []))} 种"]
    if bought := groups.get('already recorded: purchased'):
        parts.append(f'已有购买记录 {len(bought)} 种')
    for status, label in (('sold_out', '售罄'), ('missing', '未找到'),
                          ('insufficient_funds', '余额不足'), ('locked', '未解锁'), ('closed', '未开放'),
                          ('discount_filtered', '未达到折扣条件'), ('currency_disabled', '未启用该货币'), ('unverified', '价格未确认'),
                          ('already recorded: intent: outcome unknown', '先前购买结果待核对')):
        if items := groups.get(status):
            pages = {}
            for item in items:
                product = item['product']
                title = MERIT_TITLES.get(product, PRODUCT_TITLES.get(product, product))
                pages.setdefault(item['page'], []).append(title)
            parts.append(f'{label} ' + '，'.join(f"{page}（{'、'.join(names)}）" for page, names in pages.items()))
    return '，'.join(parts)
