"""Compatibility accessor for regional-boss hot-list cards."""
from .screens.digui.digui_hot_list import CARDS, DiguiUI


def marker(kind, page, index):
    return getattr(DiguiUI, f'{kind}_{page}_{index}')
