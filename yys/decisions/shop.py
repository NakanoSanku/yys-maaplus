"""Purchase decisions never infer success from a disappearing dialog."""
from enum import Enum, auto


class PurchaseAction(Enum):
    CANCEL = auto()
    ALL = auto()
    BUY = auto()
    REWARD = auto()
    WAIT = auto()


CURRENCIES = ('金币购买', '勋章购买', '友情点购买', '功勋购买')
PRODUCTS = {
    '特殊': ('御灵门票',),
    '勋章': ('神秘符咒', '御行达摩', '随机六星御魂', '式神挑战券', '奉为达摩', '100体力'),
    '友情页': ('奉为达摩',),
    '功勋商店': ('功勋_功勋礼包', '功勋_经验手札', '功勋_奉为达摩', '功勋_神秘的符咒',
                 '功勋_随机六星', '功勋_碎片礼包', '功勋_皮肤券'),
}


def choose(visible, *, read_only, selected_all=False, submitted=False):
    if '获得奖励' in visible or '购买成功' in visible:
        return PurchaseAction.REWARD
    dialog = '全买' in visible or any(key in visible for key in CURRENCIES)
    if read_only and dialog:
        return PurchaseAction.CANCEL
    if submitted:
        return PurchaseAction.WAIT
    if '全买' in visible and not selected_all:
        return PurchaseAction.ALL
    if any(key in visible for key in CURRENCIES):
        return PurchaseAction.BUY
    return PurchaseAction.WAIT
