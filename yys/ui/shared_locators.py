"""Shared recognition markers with identical assets, regions and thresholds."""

from maa.pipeline import JOCR, JCustomRecognition, JTemplateMatch

from .challenge_tabs import selected_challenge_row_params, selected_challenge_tab_params


ACTIVITY_BACK_ARROW = JTemplateMatch(
    template=["live/activity_back.png"], roi=(3, 4, 77, 67), threshold=[0.87]
)
GILT_BACK_ARROW = JCustomRecognition(
    custom_recognition="LegacyMultiColor",
    roi=(1, 2, 91, 92),
    custom_recognition_param={
        "first": "#b38960",
        "points": [
            [30, 24, "#b47c47"],
            [11, 32, "#a5774c"],
            [3, 25, "#a4784d"],
            [5, 19, "#ba8149"],
            [18, 9, "#f2de9e"],
            [16, 10, "#f3e09f"],
            [12, 24, "#be8445"],
            [26, 7, "#ce9458"],
            [31, 10, "#b07a48"],
        ],
        "tolerance": 15,
    },
)
THIRD_SELECTED_CHALLENGE_TAB = JCustomRecognition(**selected_challenge_tab_params(2))
FIRST_SELECTED_CHALLENGE_TAB = JCustomRecognition(**selected_challenge_tab_params(0))
SELECTED_CHALLENGE_FLOOR = JCustomRecognition(**selected_challenge_row_params())
FOURTH_SELECTED_CHALLENGE_TAB = JCustomRecognition(**selected_challenge_tab_params(3))
SECOND_SELECTED_CHALLENGE_TAB = JCustomRecognition(**selected_challenge_tab_params(1))
CENTER_CONFIRM_BUTTON = JTemplateMatch(
    template=["公用/通用确定按钮.png"], roi=(415, 226, 461, 304), threshold=[0.8]
)
UPPER_RIGHT_RED_CLOSE = JTemplateMatch(
    template=["奉纳御魂/大红叉.png"], roi=(1135, 75, 130, 115), threshold=[0.6]
)
LOWER_CENTER_CONFIRM_BUTTON = JTemplateMatch(
    template=["公用/通用确定按钮.png"], roi=(391, 378, 489, 125), threshold=[0.8]
)
RESULT_BONUS_PANEL = JCustomRecognition(
    custom_recognition="LegacyMultiColor",
    roi=(115, 606, 365, 93),
    custom_recognition_param={
        "first": "#f6e43d",
        "points": [
            [0, 4, "#f7e731"],
            [0, 9, "#f1d110"],
            [0, 1, "#f8ee3d"],
            [0, 6, "#f7e721"],
            [88, -10, "#d3c8b2"],
            [88, -5, "#d7c7b2"],
            [89, -7, "#d7c7b2"],
            [88, -4, "#d7c7b2"],
            [90, -7, "#d7c7b2"],
        ],
        "tolerance": 15,
    },
)
GALLERY_SCROLL_HANDLE = JCustomRecognition(
    custom_recognition="LegacyMultiColor",
    roi=(1130, 610, 75, 75),
    custom_recognition_param={
        "first": "#d6cab8",
        "points": [[9, -10, "#c6925d"], [28, -25, "#bf544f"], [23, 18, "#e2ddc9"]],
        "tolerance": 15,
    },
)
COURTYARD_BONUS_TAB = JTemplateMatch(
    template=["公用/加成.png"], roi=(341, 18, 87, 84), threshold=[0.8]
)
DARK_REWARD_LIMIT_NOTICE = JTemplateMatch(
    template=["狭间暗域/蛇魔次数满.png"], roi=(438, 241, 399, 81), threshold=[0.8]
)
TEAM_EXIT_CONFIRM_BUTTON = JTemplateMatch(
    template=["公用/通用确定按钮.png"], roi=(397, 388, 474, 111), threshold=[0.8]
)
DARUMA_RESULT_BANNER = JTemplateMatch(
    template=["结算/通用达摩奖励.png"], roi=(472, 554, 145, 101), threshold=[0.8]
)
DARUMA_REWARD_BANNER = JTemplateMatch(
    template=["结算/通用达摩奖励.png"], roi=(478, 540, 126, 111), threshold=[0.8]
)
MAP_RETURN_ARROW = JTemplateMatch(template=["公用/返回庭院.png"], roi=(15, 3, 242, 90))
EXPLORE_CHAPTER_BUTTON = JTemplateMatch(
    template=["探索/探索按钮.png"], roi=(819, 397, 441, 318), threshold=[0.8]
)
EXPLORATION_CHAPTER_MARKER = JTemplateMatch(
    template=["探索/探索界面.png"], roi=(975, 586, 214, 46), threshold=[0.8]
)
EXPLORATION_MAP_CHEST = JCustomRecognition(
    custom_recognition="LegacyMultiColor",
    roi=(6, 504, 470, 127),
    custom_recognition_param={
        "first": "#e36450",
        "points": [
            [19, 17, "#9e2216"],
            [20, 12, "#b23419"],
            [25, 0, "#d08a39"],
            [24, 25, "#c98b12"],
            [29, 3, "#4f0707"],
            [18, 11, "#b23519"],
            [9, 17, "#f4d855"],
            [11, 0, "#e75517"],
            [13, 23, "#951c16"],
        ],
        "tolerance": 15,
    },
)
JIWEN_CORNER_CONTROL = JCustomRecognition(
    custom_recognition="LegacyMultiColor",
    roi=(1, 18, 114, 97),
    custom_recognition_param={
        "first": "#ca8436",
        "points": [
            [36, 11, "#ad823f"],
            [31, 7, "#977034"],
            [5, 21, "#c38b3f"],
            [14, 21, "#f2bb5f"],
            [21, 11, "#ebb95f"],
            [36, 17, "#b28445"],
            [9, 8, "#59391a"],
            [16, 21, "#f2bb5f"],
            [30, 4, "#d7a551"],
        ],
        "tolerance": 15,
    },
)
GUILD_BREAKTHROUGH_TAB = JCustomRecognition(
    custom_recognition="LegacyColorTemplate",
    roi=(1183, 202, 90, 310),
    custom_recognition_param={
        "ratio": 0.5,
        "samples": 9,
        "templates": ["突破/寮突/寮突一.png"],
        "thresholds": [0.8],
        "tolerance": 20,
    },
)
DONT_REMIND_CHECKBOX = JTemplateMatch(
    template=["公用/通用不再提醒未勾选.png"], roi=(503, 334, 121, 58), threshold=[0.8]
)
RIGHT_CONFIRM_BUTTON = JTemplateMatch(
    template=["公用/通用确定按钮.png"], roi=(632, 110, 255, 574), threshold=[0.8]
)
SIX_PATHS_ABANDON_OPTION = JTemplateMatch(
    template=["六道椒图/放弃前行.png"], roi=(405, 299, 486, 231), threshold=[0.8]
)
SIX_PATHS_ABANDON_CONFIRM = JTemplateMatch(
    template=["六道椒图/放弃前行确认.png"], roi=(405, 299, 486, 231), threshold=[0.8]
)
SIX_PATHS_ABANDON_DIALOG = JTemplateMatch(
    template=["六道椒图/放弃弹窗.png"], roi=(430, 223, 415, 166), threshold=[0.8]
)
SIX_PATHS_BUY_BLESSING = JTemplateMatch(
    template=["六道椒图/购买万相赐福.png"], roi=(636, 284, 152, 54), threshold=[0.8]
)
SIX_PATHS_150_COIN_REWARD = JTemplateMatch(
    template=["六道椒图/150奖励.png"], roi=(493, 298, 302, 163), threshold=[0.85]
)
SIX_PATHS_100_COIN_REWARD = JTemplateMatch(
    template=["六道椒图/100奖励.png"], roi=(493, 298, 302, 163), threshold=[0.85]
)
SIX_PATHS_GOD_UPGRADE = JTemplateMatch(
    template=["六道觉/御神升级.png"], roi=(355, 539, 185, 102), threshold=[0.8]
)
SIX_PATHS_BACK_ARROW = JTemplateMatch(
    template=["六道觉/左上角返回.png"], roi=(0, 6, 79, 73), threshold=[0.8]
)
SIX_PATHS_TOP_RATING = JTemplateMatch(
    template=["六道觉/六道评分极.png"], roi=(61, 83, 255, 263), threshold=[0.8]
)
SIX_PATHS_REWARD_TITLE = JTemplateMatch(
    template=["结算/获得奖励.png"], roi=(492, 31, 298, 663), threshold=[0.8]
)
REGIONAL_BOSS_WECHAT_ICON = JTemplateMatch(
    template=["副本/地域鬼王/分享微信.png"], roi=(751, 626, 103, 88), threshold=[0.8]
)
SECRET_DUNGEON_WECHAT_ICON = JTemplateMatch(
    template=["副本/秘闻副本/分享微信.png"], roi=(685, 607, 102, 79), threshold=[0.8]
)
DUNGEON_HEADER_TEXT = JOCR(roi=(0, 0, 1280, 200), threshold=0.78)
SOUL_AND_SPIRIT_FAILURE_SCREEN = JTemplateMatch(
    template=["副本/业原火/业原火失败.png"], roi=(0, 0, 1280, 720), threshold=[0.9]
)
SOUL_AND_SPIRIT_FAILURE_BANNER = JTemplateMatch(
    template=["结算/失败结算通用.png"], roi=(311, 428, 202, 181), threshold=[0.8]
)
