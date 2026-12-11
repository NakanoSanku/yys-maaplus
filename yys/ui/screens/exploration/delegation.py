"""探索式神委派的任务列表、派遣队伍与结果。"""
from functools import lru_cache

from maa.pipeline import JOCR, JTemplateMatch
from maaplus import UI

SCREEN_ID = 'delegation'
SCREEN_NAME = '式神委派'
SCENARIO = 'exploration'
SCENARIO_NAME = '探索'
FIXTURES = ('tests/fixtures/live/delegation/expected.json',)

TAG = r'(?:推荐(?:式神)?|满星|[六6]星|★{6})'
NAME = r'[\u3400-\u9fff]{1,12}(?:[·・][\u3400-\u9fff]{1,8})?'
NOT_MISSION_STATE = r'(?!(?:式神委派|委派任务|进行中|委派中|已完成|领取奖励|领取|已选式神|可委派|前往委派)$)'
NOT_ROSTER_CONTROL = r'(?!(?:式神委派|搜索式神|委派式神|已选式神|一键选择|未选择|全选|全部|出发)$)'
MISSION_NAME = rf'^{NOT_MISSION_STATE}[\u3400-\u9fff·・]{{2,14}}$'
CANDIDATE = rf'^{NOT_ROSTER_CONTROL}(?:{NAME}(?:[ ·|/（(【\[]+{TAG}[）)】\]]*)?|{TAG})$'
# Maa uses byte-oriented native regexes. Reject ASCII-only results before applying the Unicode name pattern.
NATIVE_MISSION_NAME = rf'^{NOT_MISSION_STATE}(?![ -~]+$).+$'
NATIVE_CANDIDATE = rf'^{NOT_ROSTER_CONTROL}(?![ -~]+$).+$'


@lru_cache(maxsize=96)
def number_after_icon(box, value_width):
    x, y, width, height = box
    return JOCR(roi=(x + width + 1, y - 2, value_width, height + 4), only_rec=True,
                expected=[r'^[0-9]{1,3}$'], threshold=.76)


class DelegationUI(UI):
    探索入口 = JTemplateMatch(template=['live/wave4_delegation_entry.png'], roi=(425, 627, 99, 59), threshold=[.88])
    探索入口文字 = JOCR(roi=(419, 676, 103, 39), expected=['^式神委派$'], threshold=.82)
    标题 = JTemplateMatch(template=['live/wave4_delegation_title.png'], roi=(148, 7, 160, 57), threshold=[.89])
    返回 = JTemplateMatch(template=['live/explore_back.png'], roi=(10, 3, 87, 76), threshold=[.91])
    列表标识 = JTemplateMatch(template=['live/wave4_delegation_panel.png'], roi=(826, 113, 74, 85), threshold=[.89])
    折叠列表 = JTemplateMatch(template=['live/wave4_delegation_folded.png'], roi=(1166, 114, 65, 83), threshold=[.89])
    任务卡 = JTemplateMatch(template=['live/wave4_delegation_card.png', 'live/wave4_delegation_card_selected.png'],
                          roi=(1226, 118, 33, 534), threshold=[.94, .94], order_by='Vertical')
    新任务标记 = JTemplateMatch(template=['live/wave4_delegation_new.png'], roi=(1240, 118, 28, 530), threshold=[.9])
    任务名称 = JOCR(roi=(1118, 135, 120, 471), expected=[NATIVE_MISSION_NAME], threshold=.78, order_by='Vertical')
    任务体力图标 = JTemplateMatch(template=['live/wave4_delegation_sushi.png'], roi=(1168, 184, 31, 434),
                             threshold=[.90], order_by='Vertical')
    任务人数图标 = JTemplateMatch(template=['live/wave4_delegation_member.png'], roi=(1168, 164, 34, 442),
                             threshold=[.91], order_by='Vertical')
    任务状态 = JOCR(roi=(1109, 138, 144, 498), expected=[
        '^(?:已完成|委派完成|进行中|委派中|可委派|前往委派|领取奖励|领取)$',
    ], threshold=.81)
    剩余时间 = JOCR(roi=(1078, 160, 171, 477), expected=[
        r'(?:\d{1,2}[:：][0-5]\d[:：][0-5]\d|\d+小时(?:\d+分(?:钟)?)?|\d+分(?:钟)?\d+秒)',
    ], threshold=.80)
    奖励类型 = JOCR(roi=(1064, 170, 102, 456), expected=['^(?:体力|经验|金币|御魂|碎片|达摩)(?:奖励)?$'], threshold=.82)
    奖励达摩 = JTemplateMatch(template=['live/wave4_delegation_reward_daruma.png'],
                           roi=(1076, 166, 67, 463), threshold=[.87])
    奖励碎片 = JTemplateMatch(template=['live/wave4_delegation_reward_shard.png'],
                           roi=(1076, 166, 67, 463), threshold=[.87])
    空列表 = JOCR(roi=(960, 126, 301, 530), expected=['^(?:暂无委派任务|暂无可委派任务)$'], threshold=.85)
    末页 = JOCR(roi=(960, 593, 300, 72), expected=['^(?:没有更多|已到末页|到底了)$'], threshold=.84)
    剧情跳过 = JOCR(roi=(651, 507, 105, 57), expected=['^跳过$'], threshold=.85)
    详情标题 = JOCR(roi=(312, 64, 341, 42), expected=['^我觉得这些式神比较合适$'], threshold=.79, only_rec=True)
    详情任务名 = JOCR(roi=(313, 146, 291, 44), expected=[NATIVE_MISSION_NAME], threshold=.85)
    委派式神 = JOCR(roi=(984, 299, 149, 61), expected=['^委派式神$'], threshold=.79)
    详情取消 = JOCR(roi=(935, 421, 135, 42), expected=['^再考虑下$'], threshold=.79)
    详情体力图标 = JTemplateMatch(template=['live/wave4_delegation_detail_sushi.png'],
                             roi=(401, 439, 59, 56), threshold=[.90])
    详情人数图标 = JTemplateMatch(template=['live/wave4_delegation_detail_member.png'],
                             roi=(320, 437, 44, 62), threshold=[.90])
    详情奖励金币 = JTemplateMatch(template=['live/wave4_delegation_reward_coins.png'],
                             roi=(317, 292, 478, 84), threshold=[.89])
    详情奖励经验 = JTemplateMatch(template=['live/wave4_delegation_reward_exp.png'],
                             roi=(322, 294, 465, 81), threshold=[.89])
    详情奖励体力 = JTemplateMatch(template=['公用/体力.png', '一键每日/每周商店/100体力.png'],
                             roi=(321, 295, 473, 83), threshold=[.92, .90])
    出发体力图标 = JTemplateMatch(template=['live/wave4_delegation_departure_sushi.png'],
                             roi=(1116, 665, 52, 47), threshold=[.91])
    空上阵位 = JTemplateMatch(template=['live/wave4_delegation_empty_slot.png', 'live/wave4_delegation_empty_slot_end.png'],
                            roi=(168, 359, 955, 71), threshold=[.93, .94])
    队伍进度 = JOCR(roi=(154, 313, 925, 156), expected=[r'^(?:已选式神|已选|委派式神)[:：\s]*[0-6]\s*[/／]\s*[1-6]$'], threshold=.85)
    已选式神 = JOCR(roi=(154, 326, 925, 139), expected=[NATIVE_CANDIDATE], threshold=.85)
    候选式神 = JOCR(roi=(156, 613, 929, 33), expected=[NATIVE_CANDIDATE], threshold=.85)
    体力消耗 = JOCR(roi=(1077, 658, 162, 55), expected=[r'^(?:消耗体力|体力消耗)[:：\s]*[0-9]{1,3}$', '^免费委派$'], threshold=.85)
    开始 = JOCR(roi=(1108, 558, 119, 70), expected=['^(?:出发|开始委派|委派)$'], threshold=.85)
    最终确认 = JOCR(roi=(538, 436, 217, 130), expected=['^确认委派$'], threshold=.86)
    派遣成功 = JOCR(roi=(450, 125, 377, 253), expected=['^(?:委派成功|已开始委派)$'], threshold=.86)


def delegation_page(tick):
    ui = DelegationUI
    return bool(tick.match(ui.标题) and tick.match(ui.返回) and tick.match(ui.列表标识)
                and delegation_return(tick) is None and not tick.match(ui.最终确认))


def delegation_return(tick):
    ui = DelegationUI
    if tick.match(ui.折叠列表):
        if tick.match(ui.详情取消):
            return '详情取消'
        if tick.match(ui.剧情跳过):
            return '剧情跳过'
    if (tick.match(ui.返回) and tick.match(ui.开始)
            and (tick.match(ui.出发体力图标) or tick.match(ui.队伍进度))):
        return '返回'


def delegation_scene(tick):
    return delegation_page(tick) or delegation_return(tick) is not None


LOCATORS = DelegationUI.locators()
LEGACY = {}
