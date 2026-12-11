"""Plain-language per-task metadata derived from handlers and docs/LIVE_TEST.md."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass
from functools import lru_cache
from typing import Any

from ..decisions import KIRIN_WINDOW_LABEL
from ..settings import BARRIER_CARD_TYPES, Settings
from ..tasks import (
    ACTIVITY_KEYS, ALL_TASKS, CUT_IN_KEYS, DEFAULT_CUT_IN_KEYS, DUAL_TEAM_PRESET_KEYS, INTERNAL_TASK_KEYS, NON_BATTLE_ONCE_KEYS, REMAINING_QUEUE_KEYS,
    TASK_CHALLENGE_OPTIONS, TASK_DEVICE_OPTIONS, TEAM_PRESET_KEYS,
)


@dataclass(frozen=True)
class TaskInfo:
    summary: str
    stop_when: str
    start_screen: str
    notes: str
    verified: bool
    times_label: str = ''

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


TASK_INFO: dict[str, TaskInfo] = {
    'stamina_box': TaskInfo('领取自己结界中积存的体力。', '已核对领取回执或食盒为空。', '庭院或自己的结界。', '须先核对食盒。', False),
    'account_switch': TaskInfo('切换已登录的游戏账号并核对区服和角色。', '在庭院连续核对目标身份时完成。', '任一可返回庭院的场景或账号选择页。', '使用设备上已登记的登录资料。', False),
    'barrier_synth': TaskInfo('按已选策略核对三张结界卡并合成。', '每日合成上限、材料不足或上次提交待核对。', '庭院或结界卡管理。', '每次提交先登记材料。', False),
    'bet': TaskInfo('为指定场次、阵营与金币档位提交竞猜。', '已收取回执、场次已参与或此前结果待核对。', '庭院或竞猜界面。', '须在设备配置明确开启。', False),
    'event_tower': TaskInfo(
        '从第一层升至目标楼层，按门票、体力和二阶段首领的预算连续挑战。',
        '达到目标次数或可用预算时结束。可对单场战斗设定退战时限。',
        '本期活动入口、爬塔页或挑战页。',
        '可为爬层、门票、体力和首领分别指定预设，也可使用已批准的本期活动包。', False),
    'true_orochi': TaskInfo(
        '单人或双人挑战真·八岐大蛇，各层核对大名单、锁阵和标记。',
        '十层结算、挑战失败或本周两次机会已用完。',
        '探索页或真·八岐大蛇入口。', '单人和双人各有独立的大名单。', False),
    'yokai_seal': TaskInfo(
        '通过队伍列表加入或匹配妖气封印、经验妖怪、金币妖怪、年兽和石距。',
        '达到目标胜场、战败或等候超时。', '组队列表或所选妖怪的队伍页。',
        '妖气封印可指定完整式神名，入队前会核对同一行显示的目标。', False),
    'six_paths_realms': TaskInfo(
        '在香行域、净佛刹或错季森选择试炼式神、岛屿和奖励，挑战所选副本的首领。',
        '首领结算或试炼失败。', '六道之门或所选试炼的入口。',
        '可为当前副本指定试炼式神与技能优先级。', False),
    'guild_boss': TaskInfo('周六核对铁鼠、年兽挑战和退治奖励。', '核对选定首领的结算与领奖回执。',
                          '阴阳寮神社。', '周六 10:00–23:00。', False),
    'guild_feast': TaskInfo('按黑蛋、蓝蛋、体力和经验优先级享用料理。', '宴会结束、完成单次检查或达到停留时限。',
                           '阴阳寮宴会厅。', '可调整优先级与停留时间。', False),
    'guild_daily': TaskInfo('按配置发布 SSR/SP 祈愿、赠予多余碎片并捐献。', '核对启用项目的回执。',
                           '阴阳寮。', '赠片保留库存，捐献逐项设置每日上限。', False),
    'delegation': TaskInfo('从探索领取已完成的委派，可按优先表与体力上限派遣推荐或满星式神。',
                           '领取完成并达到派遣上限，或没有匹配的委派。', '庭院、探索或式神委派列表。',
                           '默认只领奖。派遣须在本机配置中开启。', False),
    'experience_box': TaskInfo('前往自己的结界领取经验酒壶。', '取出经验或确认当前无法取出。',
                               '庭院、阴阳寮或自己的结界。', '也可以在放置结界卡时顺手领取。', False),
    'soul_cleanup': TaskInfo('预检御魂或按配置喂食、奉纳、弃置。', '处理达到上限或库存中没有符合条件的御魂。',
                             '庭院、御魂整理页或御魂容量提示。', '默认只预检，执行前需在本机批准资源操作。', False),
    'shrine_return': TaskInfo('核对未锁定的一级 R 卡返魂预览。', '取消预览并确认选中数归零。',
                               '庭院、召唤屋或神龛。', '预览一张 R 卡，UR、SP 和 SSR 受硬保护。', False),
    'courtyard_sweep': TaskInfo('领取已核对的免费勾玉卡事务，或检查宠物小屋与后院。', '完成已启用的项目并返回庭院。',
                                 '庭院、日常事务页或宠物小屋与后院。', '领取与宠物只读检查可在设备配置中独立开启。', False),
    'flower': TaskInfo('检查今日、本周、本月和等级奖励，按偏好选择花札礼盒。', '领取完成或各页没有待领奖励。',
                       '庭院或花合战。', '任务页签和今日进度已用仓库实拍识别。', False),
    'kirin': TaskInfo('按星期核对麒麟，可应用当日队伍预设并标记指定目标。', '确认狩猎结算后返回庭院。',
                      '庭院、阴阳寮或狩猎战。', f'{KIRIN_WINDOW_LABEL} 开放。', False),
    'demon_encounter': TaskInfo('探索四次、领取达摩，可加入极逢魔与普通逢魔的首领集结。', '确认四次探索、奖励以及配置的首领战结算。',
                                '庭院、町中或现世逢魔。', '现世逢魔 17:00–23:00 开放。双首领模式会核对剩余次数，可分别配置每周预设。', False),
    'otherworld_demon': TaskInfo('核对彼世逢魔的剩余挑战次数和资源，支持队伍预设及开战前锁定阵容。',
                                '达到当日或本次挑战上限、次数用尽、资源不足或未能核对开战条件时返回庭院。',
                                '庭院、町中、逢魔大厅或彼世逢魔。', '全天开放。在设备配置中开启后可运行。',
                                False, '本次挑战上限'),
    'solo': TaskInfo(
        summary='可选八岐大蛇第1～10层、悲鸣或神罚，也可沿用当前单人挑战页。',
        stop_when='达到设定成功次数或失败结算后结束；等待超时、识别到体力不足或御魂满时中止。',
        start_screen='指定御魂关卡时可从庭院启动。选「当前挑战页」时先手动进入支持的单人挑战页。',
        notes='MuMu 从火麒麟十层挑战页核对「日常/觉醒5s」预设后完成 6/6 场。其余挑战页仍待验证。',
        verified=True,
    ),
    'sougenbi': TaskInfo(
        summary='选择贪之阵、嗔之阵或痴之阵挑战，也可仅核对当前页的三种挑战券。挑战模式支持预设、锁定阵容和加成。',
        stop_when='核对时读取连续两帧的挑战券数量。挑战时达到目标胜场、确认缺券或出现失败结算即结束。',
        start_screen='核对券数时先打开业原火挑战页。挑战模式可从庭院、探索或业原火挑战页启动。',
        notes='MuMu 已完成痴之阵和嗔之阵的实机挑战，也验证了贪之阵缺券时的反馈。',
        verified=True,
    ),
    'spirit': TaskInfo(
        summary='进入指定御灵的挑战页，可指定 1～3 层或沿用当前层数。每次开打前复核御灵种类和层数，支持锁定阵容、预设与加成管理。',
        stop_when='达到设定成功次数或失败结算后结束；等待超时或守卫拦截时中止，不保证关闭加成。',
        start_screen='可从庭院、探索或御灵选择页进入，也可在御灵挑战页直接切换种类。',
        notes='MuMu 核对四种御灵的三层选项。暗白藏主三层实测八胜。暗黑豹二层在换装后纠正种类和层数，再挑战一次并获胜。',
        verified=True,
    ),
    'awakening': TaskInfo(
        summary='自动进入觉醒挑战页，可指定 1～10 层或沿用当前层数。每场开打前核对麒麟和层数，支持阵容预设和加成管理。',
        stop_when='达到设定成功次数或失败结算后结束；等待超时、体力不足或御魂满时中止，不保证关闭加成。',
        start_screen='庭院或探索主界面（经觉醒之塔进入；挑战火麒麟等页）。',
        notes='MuMu 实战完成火麒麟十层、风麒麟二层、水麒麟三层和雷麒麟九层，并验证了预设出战和御灵插队后恢复觉醒。',
        verified=True,
        times_label='目标觉醒胜场',
    ),
    'personal': TaskInfo(
        summary='可仅核对突破券和九宫格，或按胜场与进攻上限挑战。每次运行可指定正常进攻、保级、降级或按对手等级自动选择。',
        stop_when='达到目标胜场或进攻上限、突破券用尽，或需要等待 5 分钟刷新冷却时停止。',
        start_screen='庭院或探索界面（自动导航到个人突破面板）。',
        notes='核对结果保存突破券和九宫格状态。自动策略可能选择保级或降级，两者会主动退战。已实测普通胜场、换盘、保级和无票停止。降级、失败后刷新和五分钟冷却待实测。',
        verified=True,
        times_label='目标个人突破胜场',
    ),
    'guild': TaskInfo(
        summary='可仅核对当前画面的击败次数和对手，或按胜场、进攻上限和翻页次数进行单人挑战。',
        stop_when='达到目标胜场、进攻上限或翻页上限，或识别到已突破、未选目标寮、无次数时停止。',
        start_screen='庭院或探索界面（自动导航至突破页并切换到寮突页签）。',
        notes='次数耗尽后核对「下一次数恢复」并安排下一次。确认无可打目标后顺延到第二天 12:00。定时任务在 21:00 起可连续进攻。',
        verified=True,
        times_label='目标寮突胜场',
    ),
    'exploration': TaskInfo(
        summary='选择第 1～28 章和难度，确认固定阵容或自动轮换后挑战怪物及首领并领取宝箱。',
        stop_when='完成目标章节数、探索战败、未在选定时限内确认入战，或开启满券停止且结界突破券已满时结束。默认沿用点怪重试策略。',
        start_screen='可从庭院、探索主界面或章节详情启动。已在章节地图时，任务先返回详情页核对章号。',
        notes='进度区显示核对章节难度、等待章节地图和等待入战确认。确认入战后记录识别到的章节和难度。MuMu 困难 28 章完成 6 章、40 胜。普通第 1 章验证自动轮换通关。',
        verified=True,
        times_label='目标通关章数',
    ),
    'agency': TaskInfo(
        summary='确认日常页有可完成事务后，提交一次「一键完成」。已有领取回执时直接处理。',
        stop_when='确认领取回执或没有可完成的事务后返回庭院。',
        start_screen='庭院或庭院事务界面。',
        notes='游戏的一键完成可能触发免费首抽、宠物喂养和寮集体任务。',
        verified=True,
    ),
    'yinjie': TaskInfo(
        summary='从阴阳寮待办进入狩猎战地图，应用指定队伍预设，从第 36 轮单人挑战阴界之门。',
        stop_when='战斗结算并确认返回后完成，随后继续队列或恢复被插队的任务。',
        start_screen='庭院、阴阳寮或阴界之门挑战窗口。',
        notes='请在添加任务时选择队伍预设，也可以使用已保存的设备默认预设。游戏提供第 36 轮起点时才发起挑战。',
        verified=False,
    ),
    'mail': TaskInfo(
        summary='打开邮箱，可仅核对当前页的附件状态，或提交一次一键领取。核对区分有可领取附件、无可领取附件和空列表。',
        stop_when='确认附件状态或领取结果后返回庭院。发现待手动处理的邮箱弹窗时暂停队列。',
        start_screen='庭院或邮箱界面。',
        notes='运行区显示等待领取确认、等待领取回执及返回庭院。结果记录普通奖励、聊天挂件或完整邮箱列表的领取凭据。',
        verified=True,
    ),
    'share': TaskInfo(
        summary='可仅核对首领绘卷的微信入口，也可尝试领取分享奖励。尝试领取时提交一次微信入口，等待游戏反馈。',
        stop_when='观察到奖励、未安装提示或绘卷反馈等待到期时结束。已有未安装提示直接记录并返回庭院。',
        start_screen='庭院或绘卷分享界面。',
        notes='MuMu 已实测「未安装相关应用」和返回庭院。任务区显示打开入口、等待分享反馈、二维码处理和返回庭院。',
        verified=False,
    ),
    'bond': TaskInfo(
        summary='进入好友吉闻，执行「一键祝福」。',
        stop_when='处理祝福结果或没有可祝福的好友时返回庭院。',
        start_screen='庭院。',
        notes='可通过设备配置的 blessing_text 自定义祝福语。',
        verified=False,
    ),
    'shop': TaskInfo(
        summary='领取每日免费礼包，并按配置扫描礼包屋其他页签。',
        stop_when='确认领取结果或当前无可领取礼包后返回庭院。',
        start_screen='庭院、商店礼包货架或每日礼包弹窗。',
        notes='每日礼包已有实机回执。其他页签按免费标价、商品名称与领取回执核对。',
        verified=True,
    ),
    'weekly_shop': TaskInfo(
        summary='购买清单中勾选的商品，支持杂货、功勋、荣誉与魅力货架。秘魂屋和神秘商店按折扣筛选。',
        stop_when='处理完商品清单后返回庭院。购买结果不明时停止并保留待核对记录。',
        start_screen='庭院、杂货铺、阴阳寮神社或指定商店。',
        notes='每笔按日期、货架和商品登记。扩展货架用回放验证，免费刷新限周三、周六，每日每个货架一次。',
        verified=True,
    ),
    'foster': TaskInfo(
        summary='先核对寄养倒计时，有空位时按范围和策略选择好友结界卡。',
        stop_when='核对已有或刚放入的寄养倒计时后返回。无可用卡时跳过。上次放入待核对时，本次先查已有寄养或可寄养空位。',
        start_screen='庭院、自己的式神育成页、好友列表或寄养倒计时。',
        notes='寄养结果记录卡种、收益及扫描行数。续签时间由核对倒计时和实际寄养更新。MuMu 已实测放入太鼓76和斗鱼126。',
        verified=True,
    ),
    'barrier_card': TaskInfo(
        summary='按优先级找首个有库存的卡种，选取星级降序的首张卡并公开放置。',
        stop_when='先领取到期奖励，确认卡槽清空后再放置新卡。已有生效卡时只核对倒计时。所选卡种均缺货时跳过。',
        start_screen='庭院或自己的结界卡配置页。',
        notes='结果保留本次检查的库存。激活会消耗一张选中的结界卡。自动邀请按游戏内当前设置处理。启用推送后会收到缺货提示。',
        verified=True,
    ),
    'bounty': TaskInfo(
        summary='可选仅领奖、挑战勾玉悬赏或挑战已接委托。挑战模式可指定路线和入战等待时限。',
        stop_when='达到进攻上限、无可执行目标、战败或缺少入战及结算凭据时结束。已接委托模式在最后一次胜利后补查奖励。',
        start_screen='庭院或悬赏封印界面。',
        notes='每场提交一次挑战，确认入战后记录实际路线。已实测九命猫碎片和河童秘闻各胜一场并返回庭院。九命猫委托已领奖。',
        verified=True,
        times_label='最多悬赏进攻次数',
    ),
    'roster_catalog': TaskInfo(
        summary='从式神录读取全部预设或单个指定分组，供设备的任务配置按名称选择。',
        stop_when='读完预设并返回庭院，保存本次读取结果。',
        start_screen='庭院、式神录或队伍预设界面。',
        notes='任务表单可按已读分组筛选队伍。指定分组可更新该组的队伍和读取时间。分组改名或删除后可全量读取以重建名单。',
        verified=True,
    ),
    'team': TaskInfo(
        summary='队长可创建仅邀请房间挑战御魂、永生之海、日轮之陨或觉醒。队员可手动接邀，或按可信好友名单自动接邀。',
        stop_when='达到目标胜场、战败或等候队友到期。',
        start_screen='自动建房的队长可从庭院启动，也可从仅邀请房间开始。打手可在游戏内等候邀请。',
        notes='可为两个角色分别配置阵容预设和绿标。曾实测四种御魂关卡的建房和退队。魂王、魂海四层和日轮三层的双角色连刷已通过离线回放。',
        verified=False,
    ),
    'digui': TaskInfo(
        summary='每日 06:00–24:00（北京时间）挑战地域鬼王。支持自动选目标或固定运行时的热门榜第 1–5 名，开打前复核普通等级或极境。',
        stop_when='自动选榜时，次数留空会打完今日可用挑战位，填写次数可限制本次新增的挑战位。固定名次最多完成一场胜利。战败重试用尽或无合适目标时结束。',
        start_screen='庭院或探索界面（自动经探索进入地域鬼王首页）。',
        notes='入战确认后记录榜位、难度和读到的地点。对应地区通关普通 60 级后开放极境。极境自动选榜时优先查找悬赏。星级和词条沿用游戏设置。',
        verified=True,
        times_label='挑战位上限',
    ),
    'secret': TaskInfo(
        summary='可为单次任务选择普通秘闻或本期竞速，指定第 1～10 层或跟随游戏层数。阵容预设支持按组号和队号或按名称选择，并在开打前核对。',
        stop_when='完成设定通关次数或战斗失败时关闭加成并回到探索主界面。',
        start_screen='庭院、探索主界面、秘闻副本列表或挑战页。',
        notes='入战确认后记录画面识别到的副本和层数。MuMu 实测山兔大暴走按名称预设连续六胜。荒川之怒一层按名称核对预设后连续两胜，使用编号 8-3 也完成一胜。可选标记和分享待验证。',
        verified=True,
        times_label='目标秘闻胜场',
    ),
    'qiling': TaskInfo(
        summary='单人可按优先级在平安京和逢魔之原探查、结契已有目标或核对数量。组队可分别配置队长、打手的阵容预设和绿标。',
        stop_when='达到结契目标、探查达到上限且地图暂无目标、战败或组队等候到期时结束。建房遇式盘余量提示时返回探索。',
        start_screen='单人可从庭院进入。队长可从结契页求援建房，打手可在游戏内等候指定队长的邀请。',
        notes='组队可手动接邀或按完整可信昵称自动接邀。队列、组合方案和定时计划可覆盖设备的探查上限或组队等候时限。MuMu 已确认六只镇墓兽的单人捕获。队长与打手的两轮结算经过离线回放。',
        verified=True,
    ),
    'hero_experience': TaskInfo(
        summary='从探索进入英杰经验本，确认倍率和阵容后挑战。默认普通，也可选择按游戏选择或五倍。',
        stop_when='完成设定次数、识别到「御灵等级满」（开启满级停止时）或战败时返回探索。',
        start_screen='庭院或探索主界面。',
        notes='入战确认后记录画面识别到的倍率。五倍每场额外消耗 5 勾玉。已实测应用「英杰/鬼兵演武」预设后连续 8 胜。',
        verified=True,
        times_label='目标经验本胜场',
    ),
    'hero_skill': TaskInfo(
        summary='从探索进入英杰试炼→技能本（传承试炼/兵藏秘境），检查门票与技能满级状态，锁定阵容挑战并可在配置允许时自动选技能升级/重置，否则遇升级弹窗安全报错供人工确认。',
        stop_when='超过最高挑战关卡、达到成功次数、无门票、技能满级或战败时结束。',
        start_screen='庭院或探索主界面。',
        notes='入战确认后记录画面识别到的关卡。MuMu 核对「英杰/鬼兵演武」后首通第 2、3 关，看到天下布武·刀降升至 Lv.2。第 4 关在第 20 回合战败并返回探索。',
        verified=True,
        times_label='目标技能本胜场',
    ),
    'liudao': TaskInfo(
        summary='在六道之门月之海选择柔风、推进岛屿和首领，以极评分计数；宁息商店可用局内金币购买柔风，取消万相赐福购买。',
        stop_when='达到「极」评分局数，或连续未达「极」的局数达到设置的上限后结束。上限可选 1～10 局，默认 3 局。御魂异常或识别超时会报错。',
        start_screen='庭院、探索、六道之门，或在月之海地图及备战页内续跑。',
        notes='预先在游戏里选好阵容。任务可从式神录应用两套御魂方案。默认使用双倍宝箱；首领战默认从确认战斗画面起计时 65 秒，超时退战重试。',
        verified=True,
        times_label='目标「极」评分局数',
    ),
    'liudao_jue': TaskInfo(
        summary='在六道之门孔雀国按岛屿和技能优先级推进，优先获取六道轰雷；按实际金币读数进行局内商店购买、刷新或召唤商店，以极评分计数。',
        stop_when='达到「极」评分局数，或连续未达「极」的局数达到设置的上限后结束。上限可选 1～10 局，默认 3 局。金币、技能读数异常或识别超时会报错。',
        start_screen='庭院、探索、六道之门，或在孔雀国开局及岛屿界面内续跑。',
        notes='预先在游戏里选好阵容。任务可从式神录应用两套御魂方案。灰色开启或御魂不全时停在上阵页。局内商店购买、召唤商店及双倍宝箱默认开启。整局评分待实机验证。',
        verified=False,
        times_label='目标「极」评分局数',
    ),
    'dark_domain': TaskInfo(
        summary='从狭间暗域战报选择目标。可自定首选和次选区域、候补区域、进攻顺序、普通目标退战时间及蛇魔范围。',
        stop_when='完成配置的挑战次数（默认 12 次）、目标或奖励配额耗尽、挑战结束或战败时返回；奖励满额只跳过对应目标类别，不立即结束全部任务；超时原地报错。',
        start_screen='活动开启后先从阴阳寮进入狭间暗域地图。庭院或阴阳寮主页启动时直接提示入口。',
        notes='普通目标默认入战 10 秒后退战。执行次数按已确认的进攻计，蛇魔默认关闭。战斗流程待实测。',
        verified=False,
        times_label='最多进攻次数',
    ),
    'investigation': TaskInfo(
        summary='自动进入契灵之境，可固定普通或五倍，也可沿用游戏当前选择。每场胜利计入一次探查。',
        stop_when='发现指定契灵、达到目标胜场、战败或挑战重试用尽时结束。五倍探查缺少强力探查符时跳过。',
        start_screen='支持从庭院、探索主界面和其他可导航场景进入契灵之境。',
        notes='普通每场消耗 6 体力，五倍每场消耗 30 体力和 1 张强力探查符。入战后记录实际倍率，结算未确认时保留画面。',
        verified=True,
        times_label='目标探查胜场',
    ),
    'duel': TaskInfo(
        summary='从庭院进入町中武馆，匹配单人斗技对手并处理战斗。斗技结算的胜负都计入局数。',
        stop_when='打满设定局数、检测到「名仕」段位五角星或处于「斗技练习」关闭状态时停止。',
        start_screen='可从庭院、町中、町中武馆或斗技匹配页启动。',
        notes='可设置匹配确认时限。指定秒数时每局提交一次，超时保留现场。MuMu 已实测从庭院进入并获胜一局，排名展示询问选择取消。',
        verified=True,
        times_label='目标斗技局数',
    ),
    'hyakki': TaskInfo(
        summary='可仅核对门票，或设置门票保留线、鬼王、投豆档位和投豆间隔后入场。',
        stop_when='入场模式达到设定局数或门票保留线时停止。豆数归零时等待结算。档位无法确认时，在本局结算后停止。',
        start_screen='从庭院经町中打开入口。已在选鬼王页时，入场模式可继续本局。',
        notes='运行区显示押注、投豆、等候结算及返回入口。结果保留确认的鬼王位置、投豆档位和契约书碎片读数。',
        verified=True,
        times_label='目标百鬼局数',
    ),
    'ultra': TaskInfo(
        summary='超鬼王自动挑战：面对已有可挑战鬼王时反复进攻、自动准备及结算，以真正击杀后重新出现「召唤鬼王」计为完成 1 次（单次未击杀只耗攻次不计完成）。',
        stop_when='完成目标击杀数、疲劳满、关闭自动召唤且暂无目标时停止。本期活动结束时跳过并返回庭院。',
        start_screen='可从超鬼王挑战页启动。任务标题填「祸至无日」时可从庭院检查本期入口。',
        notes='已实测本期结束后跳过。活动开放时的挑战、召唤和结算仍待实测。自动召唤沿用设备配置。',
        verified=False,
    ),
    'dojo': TaskInfo(
        summary='可核对今日道馆剩余次数，或在已开启的挑战页按目标胜场和进攻上限执行。',
        stop_when='到达道馆总览时等待选择目标。出战时达到胜场或进攻上限，或核对馆主结算后结束。',
        start_screen='可从庭院进入道馆总览，也可从选定目标后的道馆挑战页启动。',
        notes='馆主挑战须在设备配置中开启，可单独设置预设并先预览挑战页。',
        verified=False,
        times_label='目标道馆胜场',
    ),
    'lbs': TaskInfo(
        summary='在现世挑战房间读取「不公开（仅邀请）」权限。可仅核对房间，或按次数挑战并处理结算。',
        stop_when='房间或权限无法确认时跳过。挑战模式在达到设定胜场、次数用完或战败时结束。',
        start_screen='通过指定队友的邀请进入现世挑战房间。',
        notes='现世活动开放后，可填写挑战页的完整标题。队伍由玩家邀请建立，实际出战与结算待开放期验证。',
        verified=False,
    ),
    'monthly': TaskInfo(
        summary='按填写的活动页标题核对挑战入口，支持阵容预设、锁阵和定时退战。',
        stop_when='达到设定局数、战败或挑战重试用尽时结束。定时退战计入局数，御魂满或出现购买提示时停止。',
        start_screen='先打开本期活动挑战页，并在任务设置中填写完整标题。',
        notes='本期活动的实际挑战和结算待开放期验证。',
        verified=False,
    ),
}


def get_task_info(task_key: str) -> dict[str, Any]:
    info = TASK_INFO.get(task_key)
    if info is None:
        return {
            'summary': '',
            'stop_when': '',
            'start_screen': '',
            'notes': '',
            'verified': False,
        }
    return info.to_dict()


@lru_cache(maxsize=1)
def _task_catalog() -> tuple[dict[str, Any], ...]:
    from .plans import OBSERVED_BATTLE_COST, STAMINA_COST_OPTIONS
    defaults = Settings()
    catalog: list[dict[str, Any]] = []
    for spec in ALL_TASKS:
        takes_times = hasattr(getattr(defaults, spec.key, None), 'times')
        if spec.key in NON_BATTLE_ONCE_KEYS:
            category = 'routine'
            takes_times = False
        elif spec.key in ACTIVITY_KEYS:
            category = 'activity'
        else:
            category = 'battle'
        catalog.append({
            'key': spec.key,
            'name': spec.name,
            'scene': spec.scene.value,
            'start_hint': spec.scene.value,
            'enabled_by_default': spec.enabled_by_default,
            'takes_times': takes_times,
            'supports_cut_in': spec.key in CUT_IN_KEYS,
            'live_verified': spec.live_verified,
            'accepts_stamina_cost': spec.key in STAMINA_COST_OPTIONS,
            **({'default_stamina_cost': OBSERVED_BATTLE_COST[spec.key]} if spec.key in OBSERVED_BATTLE_COST else {}),
            'default_cut_in': spec.key in DEFAULT_CUT_IN_KEYS,
            'category': category,
            **({'card_types': list(BARRIER_CARD_TYPES)} if spec.key == 'barrier_card' else {}),
            **({'challenge_options': TASK_CHALLENGE_OPTIONS[spec.key]} if spec.key in TASK_CHALLENGE_OPTIONS else {}),
            **({'device_options': TASK_DEVICE_OPTIONS[spec.key]} if spec.key in TASK_DEVICE_OPTIONS else {}),
            **({'supports_team_preset': True} if spec.key in TEAM_PRESET_KEYS else {}),
            **({'team_preset_count': 2} if spec.key in DUAL_TEAM_PRESET_KEYS else {}),
            **({'supports_queue_remaining': True} if spec.key in REMAINING_QUEUE_KEYS else {}),
            **({'internal': True} if spec.key in INTERNAL_TASK_KEYS else {}),
            **get_task_info(spec.key),
        })
    return tuple(catalog)


def task_catalog() -> list[dict[str, Any]]:
    """Every task as the console lists it. The tasks are fixed for the process; callers get a copy."""
    return deepcopy(list(_task_catalog()))
