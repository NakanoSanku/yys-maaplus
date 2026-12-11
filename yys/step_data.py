"""Match results and naming tables shared by task steps."""

from enum import auto, Enum


BUFF_ENTRIES = ('封魔界面加成', '挑战界面加成', '组队加成', '局内加成', '探索主界面加成')
LABELS = {'觉醒加成': ('觉醒加成',), '御魂加成': ('御魂加成',), '封魔加成': ('封魔加成',),
          '金币加成': ('金币一百', '金币五十'), '经验加成': ('经验一百', '经验五十'),
          '金币经验加成': ('金币一百', '金币五十', '经验一百', '经验五十')}


class Outcome(Enum):
    NONE = 0
    BLOCKED = 1
    INTERMEDIATE = 2
    SUCCESS = 3
    FAILURE = 4


RETURNS = ('默认返回', '含青主题', '寒雪主题', '花踪主题', '金秋主题', '藏金主题',
           '幽芳主题', '之邦主题', '之境主题', '圣域主题', '蝶舞主题', '登云主题', '招财主题', '茨球返回')


class Withdrawal(Enum):
    RETURN = auto()
    CONFIRM = auto()
    RESULT = auto()


def boxes(hit):
    return tuple(hit.boxes or ((hit.box,) if hit.box else ()))


def ocr_rows(hit):
    rows = tuple(zip(hit.texts, hit.boxes))
    if rows:
        return rows
    if hit.text and hit.box:
        return ((hit.text, hit.box),)
    # A conjunction can expose an OCR branch as its selected result box. Keep
    # the filtered rows from that branch after its layout anchor has matched.
    for branch in getattr(getattr(hit, 'best', None), 'sub_results', ()):
        if branch.hit and branch.box and tuple(branch.box) == hit.box:
            rows = tuple((result.text, tuple(result.box)) for result in (branch.filtered_results or ())
                         if getattr(result, 'text', None))
            if rows:
                return rows
    return ()


def unique_text_row(rows, label):
    matching = [box for text, box in rows if text == label]
    return matching[0] if len(matching) == 1 else None


def aligned_text_rows(rows, anchor):
    """OCR labels sharing a row with an already identified card or list item."""
    _, y, _, height = anchor
    return tuple((text.strip(), box) for text, box in rows
                 if abs(box[1] + box[3] / 2 - (y + height / 2)) <= max(14, min(height, box[3]) * .8))


def region_box(region):
    left, top, right, bottom = region
    return left, top, right - left, bottom - top


def _expand_settlement_names(source, name, stack, expand):
    """Resolve one settlement alias or group using the caller's cached expansion."""
    name = source.DATA['aliases'].get(name, name)
    if name in stack:
        raise ValueError('settlement alias/group cycle')
    group = source.DATA['settlementGroups'].get(name)
    if group is not None:
        return tuple(child for member in group for child in expand(member, stack + (name,)))
    if name not in source.SETTLEMENTS:
        raise ValueError(f'未知结算: {name}')
    return (name,)
