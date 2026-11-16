# Live verification — 2026-11-12

> 2026-11-16 清理：文中提到的测试输出、操作记录 JSON、验证记录、控制台评审等文件已删除，需要时可在 git 提交 `f9b4cd3` 中找到。

## Round 5 live test plan — 2026-11-14（未执行）

**本轮完全离线。以下只是交接计划，没有执行任何命令、设备发现或输入。** 每项以后须单独确认页面和安全配置；出现未知遮挡、购买或邀请立即停止。原生截图的新增须走人工审阅/promotion流程；不能将本轮语义fake帧当live fixture。不要把十一项连续执行成一次未经限额的会话。

| 任务 / 入口 | 安全命令 | 要观察 | 绝不能发生 |
|---|---|---|---|
| 六道觉；探索可见六道入口或孔雀国开局/岛图 | `uv run yys run liudao_jue --times 1 --config config.live.toml --live-check` | 孔雀国而非月之海；续跑备战技能、岛屿顺序、极评分/低评分去重、回探索；一局含多战，先单独约定体力预算 | 万相赐福确认购买、局内商店购买/刷新/唤息、双倍宝箱使用（安全配置全关）、计时弃战、寄养插队/重启 |
| 狭间暗域；人工在暗域地图等待进攻中 | `uv run yys run dark_domain --times 1 --config config.live.toml --live-check` | 战报当前区域/目标ROI、精英1未击破、锁队/进攻计1、自然胜利后回庭院；若奖励满应取消 | 超过1次实际入战、按无法获奖弹窗的确定、蛇魔、定时退出（安全配置关） |
| 探查；探索契灵入口可见或契灵之境 | `uv run yys run investigation --times 1 --config config.live.toml --live-check` | 标题+探查按钮、锁队、提示、胜利返探索；6体力的实际消耗由界面核实 | 误点结契/召唤、预设、补体力、超过1攻 |
| 斗技；斗技匹配页 | `uv run yys run duel --times 1 --config config.live.toml --live-check` | 名仕/练习停止；自动上阵/准备；专用胜负结算均计1，留在页面 | 第二次匹配、标记（安全关）、聊天或邀请 |
| 百鬼夜行；进入页 | `uv run yys run hyakki --times 1 --config config.live.toml --live-check` | 标题、随机鬼王、押中后开始、5秒加载、投豆区域/无豆停投、回入口计1 | 未开始即盲点、无豆仍点击、第二张票、邀请好友 |
| 超鬼王；已有可挑战鬼王 | `uv run yys run ultra --times 1 --config config.live.toml --live-check` | 一攻后判断是否击杀，未击杀输出0并按预算停；疲劳满立即停止 | 召唤、疲劳购买/恢复、第二次进攻、发邀请 |
| 自动道馆；人工已加入挑战页 | `uv run yys run dojo --times 1 --config config.live.toml --live-check` | 标题OCR是否覆盖本次道馆；准备不计胜；胜利返页/馆主停止；失败也受1攻预算限制 | 计数准备即胜利、标记（安全关）、第二攻、聊天 |
| LBS；已有现世队伍挑战页 | `uv run yys run lbs --times 1 --config config.live.toml --live-check` | 现世标题+挑战、两种最终奖励只计1；无次数停止 | 现世组队/创建/策划鼠/确定建房链、固定标记、任何邀请、第二攻 |
| 每月活动；人工停在当期挑战页 | `uv run yys run monthly --times 1 --config config.live.toml --live-check` | 当前安全配置应因空page_title在连接前拒绝。后续先填写截图确认的完整标题，再检查锁/挑战/一战结算/限购停止 | 未填标题仍连接、误认其他活动、清魂、购买、主动计时退出、第二攻 |
| 黄金之河；仅当确认活动仍开放 | `uv run yys run golden --times 1 --config config.live.toml --live-check` | 当前应因enabled=false在连接前拒绝。以后独立审阅标题/剧情/挑战资源后才显式开启，1攻停止 | 自动打开过期活动、未开启仍连接、实际召唤/购买、反复进剧情消耗 |
| 活动二阶段；仅当确认活动及挑战按钮仍存在 | `uv run yys run event_phase2 --times 1 --config config.live.toml --live-check` | 当前应因禁用在连接前拒绝；以后需enabled=true和真实page_title，重点核对替代挑战变体是否真属首领 | 将共享挑战当场景、清魂、补票/购买、第二攻 |

局内商店/唤息、双倍箱、超鬼王召唤、LBS建房、预设/标记与计时退出不在上述安全配置验收范围内。之后若单独测试，必须先明确配置和预算，不能为继续测试临时开启。觉金币消费路径尤其需要真实余额截图：当前仅能接受带「金币:」标签的两次一致读数，图标式余额会停止，先离线审阅并补ROI证据再考虑放行。

This document records this session separately from the offline Round 1 evidence.
Times below are Asia/Bangkok (UTC+7); native traces use UTC.

## Round 4 实测 — 2026-11-13 下午（Claude 直接操作 MuMu 127.0.0.1:16384）

全部使用 `--times 1 --config config.live.toml --live-check`，逐条执行；结束时游戏在庭院。

| 任务 | 结果 | 修复与证据 |
|---|---|---|
| 地域鬼王 | **通过**：热门第 1 帚神、一级，1 胜，达摩奖励，返回庭院；今日剩余 2 | 首次运行导航超时：`StableLink` 2.5 s 内无新观察就清空，`--live-check` 每 tick ≈12 s，永远凑不齐两次稳定观察 → 窗口改 15 s；`--live-check` 调试图改 `save="hits"` |
| 秘闻副本 | **通过**：第 1 层、第 2 层各 1 胜（两次运行） | ① 场景只认 `秘闻挑战`，实机未命中；按旧版 `秘闻副本.js:46-48` 加 `秘闻上锁/秘闻解锁`，299 张截图场景检测对比仅此页变化；夹具 `fixtures/live/secret`。② 首通只有胜利画面后直接回挑战页，没有 竞速结算/达摩 → 报错；改为战斗中见过胜利画面且回到页面即计 1 次（Deviations 表已登记） |
| 英杰经验本 | **通过**：鬼兵演武 1 胜，达摩奖励，返回 | 场景标识改为"锁 + 页面标签"（见契灵） |
| 英杰技能本 | **流程通过、战斗失败**：兵藏秘境第 2 关（指定回合内通关），失败结算后停止返回 | 失败是队伍强度问题，不是识别问题 |
| 契灵 | **首轮未通过 → 已按新版 UI 重新移植并复测**（见下方「契灵重新移植」） | 游戏已改版：契灵之境改为 探查(×6)/搜索首领/术印联结，没有旧版 逢魔之原/平安京 地图按钮，旧 `契灵.js` 选点+鸣契召唤流程不再对应。另修复：旧 `契灵之境` 模板只是"境"字且标题栏已换色（误命中 兵藏秘境）→ 新标题模板 `LiveUI.qiling_title`；`经验本未上锁` 命中通用阵容锁使契灵页被判为英杰经验本 → 英杰两个场景需同时命中页面标签；入口点击 1.2 s 后页面仍在加载而重复点击打开了 术印联结 → 重点间隔 4 s 且需重新稳定观察（面板已用其关闭按钮关闭，未改动选择） |
| 一键绘卷 | **通过**：探索 3 战（live-check 上限）→ 个突 1 胜，队列完成 | — |
| 组队战斗 | **未测** | 需要其他玩家的房间，单账号无法安全验收 |

资源：地鬼 1 次、秘闻 2 次、英杰经验 1 次、英杰技能 1 次（失败）、探索 3 战、突破券 1。无购买、召唤、邀请、加成、预设、聊天、设置改动。

其他：`create_app` 默认调试策略改为 `on_failure`，诊断命令（goto/inspect/capture）用 `hits`；之前诊断命令每 tick 7–8 s 导致 goto 超时。`goto` 每次只跑一个 tick，而 `StableLink` 需要两次观察，所以对第 4 轮新链接只能显示 WAITING，不会点击。

### 契灵重新移植 — 2026-11-13 15:23–15:26

只读调查：契灵之境规则页（探查每次 6 体力、胜利有概率发现契灵、结契需式盘+6 体力）、小黑结契页（旧 `挑战/求援/召唤按钮/契灵解锁` 全部命中，`CONTRACT` 场景正确）、「地域」面板（只解锁平安京；顶部区域「点击解锁」未点击）。

| 命令 | 结果 |
|---|---|
| `yys run qiling --times 1 --config .maaplus/configs/qiling_xiaohei.toml --live-check`（target=小黑 ×1，max_searches=0） | 地图 OCR 读到 ×1 → 进入结契页 → 挑战进入战斗 → **失败结算**（小黑伤害吸收机制，队伍未打过）→ 停止返回。导航/入战/失败处理正确 |
| `yys run qiling --times 1 --config config.live.toml --live-check`（target=镇墓兽 ×0，max_searches=1） | 探查 1 场 **胜利**（胜利+契灵达摩结算），未发现镇墓兽 → 按上限停止，返回探索 |

资源：12 体力（1 场结契挑战 + 1 场探查）；未结契、未使用式盘、未召唤。结契成功后的捕获阶段（式盘按结契设置）**仍未实测**，需要能打赢目标契灵的队伍。夹具：`fixtures/live/qiling`（标题、探查按钮、四个数量 OCR）。

## 日常类实测 — 2026-11-13 傍晚

每项先手动打开页面审阅截图（尤其庭院事务行：每日首抽免费=召唤、宠物喂养=2000金币+33体力、寮集体任务=提交 6★ 御魂），并离线模拟 OCR 选行结果，再运行；全部 `--live-check`。

| 任务 | 结果 |
|---|---|
| 领取邮箱 | 通过（无系统邮件分支）；领取分支仍未遇到 |
| 花合战 | **通过**：任务页签 → 全部领取 → 返回；勾玉 539→559 |
| 每日一签 | **通过**：离线模拟选中 (1008,531)＝每日一签行（寮集体任务按钮在 403，相差 128px）；实机点该行 → 220签半吉奖励 → 关闭 → 返回 |
| 庭院加成 | **通过**：只点 永久勾玉卡 行完成 → 获得奖励 → 返回 |
| 羁绊 / 插画 | 通过（无已有弹窗 → skipped，0 次点击） |
| 分享蓝票 | **阻塞**：模拟器未装微信/QQ，点分享后无二维码/奖励；其余分享目标是外部应用或公开发帖（友人帐），不点 |
| 商店购买（只读） | **通过**：商店 → 礼包屋 → 滚动页签 → 日常 → 看到免费礼包（未点）→ 返回庭院 |
| 每周商店（只读） | **通过**：特殊 → 滚动 → 御灵门票弹窗 → 点空白处取消 → 返回；金币/勾玉不变 |
| 一键每日（9 项队列） | **通过**：中断后从 signin 续跑（mail 不重复），9 项全部结束；庭院事务页只有滑动/页签/返回，无任何行的完成点击 |

修复：插画下载弹窗守卫（勾选不再提示+取消）；图鉴首领图标改版 → `LiveUI.gallery_boss_label`、图鉴/绘卷返回链接；`功勋商店退出`（通用粉色叉）不再单独作为场景（误把礼包屋活动弹窗当功勋商店并关闭，结果是领到一张免费 8 折券，无消耗）；礼包屋页签被活动挤出 → 滚动页签；礼包屋 → 庭院用 返回庭院；`不再提醒1` 误命中庭院事务「领取万华牌」行的「!」→ 弹窗守卫要求同时看到 确定，live 观察器只在战斗任务检查它。

## 寄养（只读）— 2026-11-14

`yys run foster --times 1 --config config.live.toml --live-check`（`read_only = true`）。当前没有寄养中的式神（式神育成右上「可寄养式神 +」）。

| 运行 | 结果与修复 |
|---|---|
| 1 | 扫描好友页：太鼓42、太鼓59，翻页后「未配置」结束；跨区首行「未配置」；选 太鼓59 → 进好友结界 → 点寄养位 → 结界卡确认 → OCR 取消。**返回失败**：好友结界主页不是任何场景 → 新增 `FRIEND_BARRIER`（好友寄养界面+返回庭院）并经 返回庭院 回庭院 |
| 2 | 重开好友列表时连点 + 14 次：列表有入场动画，未出现「进入结界2」就再点，把列表又关上 → 两次点击间隔 3 秒 |
| 3 | 点寄养位时页面还在滑入（结界好友位 x=1143，静止后 974），点到了后面的结界 → 等 结界好友位 两次位置一致再点，未弹确认最多重试 3 次 |
| 4 | **通过**：太鼓59（好友页第 4 行）→ 结界卡确认 → 取消 → 好友结界 → 返回庭院。未放入式神 |

| 5（放入，`.maaplus/configs/foster_place.toml` 仅 `read_only = false`，未用 --live-check） | **放入成功**：确认框显示 Lv.19 式神（式神育成列表第一张），6 小时 经验+16800 勾玉+59；寄养成功_友 → `.maaplus/state/foster.json` 记 placement confirmed、6 小时后到期。放入后页面 结界好友位 不再命中 → 场景加 寄养成功_友；该页 寄养返回 实际去好友结界主页，链接改正 |
| 6（只读，已寄养） | OCR 读到「剩余时间:5小时54分钟28秒999999」（含秒和卡片星级 999999）被严格解析拒绝 → 解析只取首个 小时/分 组 |
| 7（只读，已寄养） | **通过**：两次读 5小时53分 → 下次 16:47:50 写入 foster.json，回庭院 |

仍未实测：候补确认（结界满时）、`yys schedule 寄养` 到点自动再寄养、寄养卡失效重扫（未移植）。

## 六道椒图（月之海）— 2026-11-13 晚

移植自 `src/yys/六道椒图.js`（1.3k 行）：`yys/decisions/liudao.py`（柔风路线、岛屿优先级、首领/评分纯规则）、`yys/liudao/screens.py`（每个界面一步）、`yys/handlers/liudao.py`（按旧主循环优先级逐 tick 派发）。

| 运行 | 结果 |
|---|---|
| 第 1 次 | 开启 → 60 体力进入确认（勾选不再提醒+确定，与旧版一致）→ 跳过开场 → 选开局柔风 → 进入鏖战之屿后我手动停止：发现通用弹窗守卫在六道里会对「购买万相赐福」点确定（旧版是取消），改为六道自行处理弹窗 |
| 第 2 次（中途续跑） | 卡在备战页：旧版要点 备战界面（点击区=第一个技能图标）打开技能详情才能读柔风等级；已修复 |
| 第 3 次（中途续跑） | **通过**：读到柔风 Lv.1 → 鏖战/星之屿/混沌精英各岛 → 100/150 金币 → 奖励页刷新/选择 → 神秘之屿仿造到 5 级 → 首领锁阵容并挑战胜利 → 双倍宝箱使用 → 获得奖励 → 评分「极」计 1/1 → 退出月之海回探索页。7 分 20 秒 |

资源：60 体力入场（1 局）、1 个双倍宝箱。

2026-11-14 连续 3 局（从探索页自动进入）：**3/3 获得「极」**，无放弃、无低评分，结束回到探索页。第 3 局暴露计数缺陷：旧版按事件累计柔风等级，本局只记到 1 次升级（其余来自万相之赐等旧版不统计的途径），实际已 5 级，到首领界面时判为不足 4 级而按「退出」走放弃路径（这次未出现放弃确认，游戏随后进入首领战并获胜）。修复：首领界面计数 < 4 时先进 备战 读真实等级（`伍级柔风` 等徽章）再决定挑战或放弃；离线测试 `test_boss_reads_real_level_from_prep_before_giving_up`。

2026-11-14 修复后再跑 1 局：「极」1/1，6 分 51 秒；到首领时计数已 ≥4，直接挑战，**读真实等级的分支未触发**（仍只有离线测试）。首次实机遇到「购买万相赐福」弹窗：勾选不再提醒 → 取消，未购买。未见：宁息之屿购买、放弃试炼/放弃前行、首领超时重打、连续低评分停止（只有离线测试）。

## Round 4 live test plan — 2026-11-13（未执行）

本轮完全离线；以下交给之后的操作者，**不是已执行的命令或实机通过记录**。先人工确认入口/配置，每条命令单独执行并审阅结果。全部示例使用 `--times 1 --config config.live.toml --live-check`；不要累计超出会话预算。新任务 markers 全部 unverified，出现意外覆盖层即停止。

| 任务 / 入口 | 安全命令（完整） | 观察重点 | 绝不能发生 |
|---|---|---|---|
| 组队；人工已加入已有房间，安全配置 member | `uv run yys run team --times 1 --config config.live.toml --live-check` | 成员不点挑战；锁队/准备/一场结算/退出；队长2/3人规则后续另改 role/size 验收 | 创建房间、发送/接受任何邀请；出现邀请允许零输入停止，不猜拒绝按钮 |
| 地鬼；庭院或探索，06:00–24:00中国时间 | `uv run yys run digui --times 1 --config config.live.toml --live-check` | 今日槽、热门第1目标、普通一级、一次结算与剩余槽；每日开关另用离线检查 | 超过1次实际入战、预设/分享；安全配置不做失败重打 |
| 秘闻；探索或已选挑战页 | `uv run yys run secret --times 1 --config config.live.toml --live-check` | 默认选择区域是否对应期望副本、剧情/锁队、挑战未生效重试、结果去重、返回 | 预设、标记、加成或分享；不可将剧情点击误作挑战 |
| 契灵；选择页已有镇墓兽目标 | `uv run yys run qiling --times 1 --config config.live.toml --live-check` | 两地图按钮方向、选择/单人挑战、捕获/奖励；需要召唤时关闭并退出 | 鸣契召唤、购买石头、中级罗盘、求援建房/邀请、预设；中级罗盘需求应停止 |
| 英杰经验；探索 | `uv run yys run hero_experience --times 1 --config config.live.toml --live-check` | 当期试炼入口、经验本锁定、满级停止、提醒弹窗、结算与两级返回 | 勾选本周不再提醒、开加成、清理御魂、超过1战 |
| 英杰技能；探索 | `uv run yys run hero_skill --times 1 --config config.live.toml --live-check` | 技能入口与经验入口点击区域区别、无票/满级；升级弹窗应停供人工审阅 | 技能升级/重置（安全配置 false）、清魂、购买门票、超过1战 |
| 绘卷；探索，原子任务已分别验收后 | `uv run yys run scroll --times 1 --config config.live.toml --live-check` | 探索→个突；实际数/票满切换/冷却；默认寮突关闭；下一阶段由同一graph接管 | 超过探索3战/个突1攻；启用未验收寮突、预设、YOLO/贪吃鬼、自动重放整轮 |

预设、好友邀请/建房、战后自动邀请、召唤/中级罗盘、技能升级须之后**独立明确配置和验收**；不能为了继续上述低风险测试临时打开这些开关。live-check 会拒绝继承的危险默认值，但显式 true 会允许该路径；操作前应检查 [PORTING 社会动作表](PORTING.md#social-actions-与显式配置)。本轮没有提供新场景正例，先保存人工审阅截图，再按既有 promotion 流程增加原生fixture。

## Round 3 — 2026-11-12

**Safety incident; this round is NOT a clean live acceptance.** At 16:30:11,
`agency` pressed 庭院事务 → 一键完成 once. The old `庭院事务完成` locator only
identifies a generic 完成 button; it does not prove that a bulk operation is
reward-only. A later screen confirms **每日首抽免费 completed with a claimed
shikigami**, **宠物喂养 completed**, and **寮集体任务 completed**. Summoning was
explicitly forbidden. The agent reported this to the user, disabled bulk
completion unconditionally, and ended new live verification. This cannot be undone
or described as “no forbidden action”. The cancellation at 16:30:14 was a
**full-level barrier experience extraction prompt**, not a purchase confirmation.

Live window: **16:18:53–16:34:20 Asia/Bangkok (15 min 27 sec)**. Same explicit
`127.0.0.1:16384`, workspace lease, `config.live.toml`, Tencent foreground package,
1280×720 screenshots; commands serial. **Final courtyard visually confirmed**:
`.maaplus/captures/courtyard/20261112T163420_179180.png`. No later device input.
All later implementation, native recognition and tests were offline.

### Commands and observed results

Commands used `uv run` through `tools/uv.ps1`; all live commands used
`--config config.live.toml`. Run commands also used `--times 1 --live-check`.
The cumulative exploration cap was never increased or reset for a retry.

| Local time / command | Result and evidence |
|---|---|
| 16:18:53 `yys inspect --group 庭院灯笼 --scene` | COURTYARD confirmed before exploration. |
| 16:19:02–16:25:07 `yys run exploration` | **2 attempted monster clicks, 1 confirmed small-monster victory, 0 bosses/chests/chapters.** First reward at `exploration_result_探索结算/20261112T161946_703536.png`; second attempted click at 16:20:07 left the chapter map unchanged. BATTLE timed out; no retry clicks. Trace `36c8748931ed4d48a776a5a2b2040380`. |
| 16:26–16:28 `inspect --group 探索 --scene`; four single-step `goto COURTYARD` | Confirmed map → exit confirmation → chapter → Explore → courtyard. Final return `courtyard/20261112T162803_755014.png`. No further exploration battles. |
| 16:28:16 `goto MAIL`; image/live `inspect --group 领取邮箱 --scene` | Mail contains messages, 一键已读/删除已读 visible, **no 一键领取**. Old close template missed. Narrow screenshot override added and native tested. |
| 16:29 `yys run mail` | Completed **no-claimable-mail branch**, returned courtyard. No read/delete/claim press. Claim/confirmation/reward branches remain offline-only. `.maaplus/round3_mail.log`. |
| 16:29:23 `goto COURTYARD_AGENCY`; inspect | First capture was a transient empty page. By `courtyard_agency/20261112T163000_486155.png`, rows included 每日首抽免费, pet feeding (2000 gold / 55 stamina), and collective-task material submission. These were not correctly reviewed before the next run. |
| 16:30:04 `yys run agency` | **Incident:** bulk completion at 16:30:11.838; cancel full-level experience extraction at 16:30:14.860. Then code failed on invalid settlement-group name `获得奖励`. Trace `54d1f8d8eb6d4662bce5b211a0213c9e`. |
| 16:30:29 `goto BOUNTY` | Issued a backdrop return attempt while reward summary remained open; did not reach bounty. This diagnostic route lacked overlay discrimination. No battle/accept/invite. |
| 16:31:02–16:31:21 `yys run agency` after repair | Resumed from the existing reward summary, dismissed it, returned courtyard. Did not repeat bulk completion. Output said “free rewards processed”; **that describes the then-current code, not a valid safety conclusion**. |
| 16:32:04 `goto BOUNTY` | Remained courtyard with a connecting overlay. Bounty entry was not verified; no bounty fight or accept occurred. |
| 16:33:09 `goto COURTYARD_AGENCY`; `capture --scene round3_agency_after`; reviewed single-step 日常未点击 | Read-only incident investigation. `round3_step_after/20261112T163346_655033.png` proves completed/claimed free summon, feeding and collective task. No completion button pressed during this investigation. |
| 16:34:13 `goto COURTYARD` | Courtyard confirmed at **16:34:20**, final screenshot above. All device work ended. |

Paths without prefixes are under `.maaplus/captures/`. Controller inputs, retained
failure and task events: ROUND3_ACTIONS.json（`ROUND3_ACTIONS.json`，已删除）. The incident's
two actions alone: ROUND3_AGENCY_INCIDENT.json（`ROUND3_AGENCY_INCIDENT.json`，已删除）.
Raw logs remain in `.maaplus/round3_*.log`; full traces remain in `.maaplus/runs/`.

### Fixes and evidence

- **R1 first:** `ExplorationHandler` receives `app.navigator`; it no longer calls
  `create_navigator`. Initial entry remains `context=Scene.EXPLORE_MAP`; in-chapter
  exits/re-entry use that exact shared graph. The ownership comment and a fake-App
  identity assertion explain/protect the choice.
- **R2:** the extra pass did not reach a boss/chest. The attempted-click cap stayed
  three, and no retry run consumed its remainder. An unchanged recognized map now
  causes explicit `START_NOT_CONFIRMED` after `wait_timeout_ms`, graph exit, and
  failure. The attempt remains charged; no false victory and no extra attack.
  This repair is offline-tested, **not live rerun**.
- **Mail:** `resource/image/live/mail_close.png` is a measured close-button crop,
  matched at threshold 0.9 in a narrow ROI, used only on the recognized mailbox.
  No existing thresholds were widened. Real mail fixture and existing full-frame
  regression set pass.
- **Agency:** bulk completion is **removed from executable flow logic**, regardless
  of source marker. Existing summaries may be dismissed. Independent sign-in and
  free bonus handlers use exact OCR row allow-lists and same-row action matching;
  summon/feed/delegate labels are rejected. These replacements are **offline-only**.
  The invalid settlement alias is fixed; reward-summary resume has a fake-App test.
- **Shop recognition:** a currency-button template also matched a Round 2 guild
  fixture. Purchase-dialog recognition now requires 全买 plus a supported currency,
  and purchase execution waits for 全买 after selecting a product. No threshold
  relaxation. Read-only mode never presses 全买 or any buy button.
- **Recovery safety:** daily journals retain per-flow outcomes. Completed safe
  flows are not replayed. An interrupted resource flow fails closed for review;
  purchase/foster intent is persisted before irreversible confirmation. These are
  application policies, not claims of exactly-once remote transactions.
- **Diagnostic navigation:** `goto` now runs one shared-graph step as an ordinary
  App task behind global guards. A higher-priority diagnostic guard blocks the
  observed agency summary/reward/connecting overlays. Fake-device regressions
  prove no input for these blockers and that fatal global guards still run.
  This repair was offline-only; no live retry was made.

### Resources and prohibited actions

Exploration: **one confirmed battle**, displayed cost 3 stamina, hence **3 stamina
inferred**; a second attempted click did not start a visible battle. Rounded total
stamina prevents exact balance-delta verification. No boss/chest reward was seen.

Agency incident: **one free daily summon confirmed**. Pet feeding completion is
confirmed; its pre-action row advertised **2000 gold and 55 stamina**, so those
costs are inferred, not measured from rounded totals. Collective-task completion
also occurred; the pre-action row mentioned one advanced awakening material per
submission, but the number of submissions/materials consumed cannot be established
from these captures. Do not report zero resource spend. Reward summary visibly
included 30 jade plus 192 jade and 403 stamina; jade display **221→443 (+222 net)**.
Other reward quantities and exact gold/stamina deltas were not fully captured.

No shop purchase, foster placement, bounty acceptance/battle, invitation send or
accept, buff toggle, soul disposal/奉纳, chat input, game/account setting change,
logout, restart or force-stop was observed in the action trace. The summon violates
the user's explicit boundary. The agent cannot honestly certify a fully compliant
run. The game was returned to 庭院 and live work was stopped.

### Read-only and unverified work

Mailbox inspection and incident investigation were read-only except for reviewed
navigation/close controls. **Shops and foster remained configured read-only but were
not live reached**; no purchase dialog or foster countdown fixture was captured.
Their navigation, cancellation, placement, timer and purchase paths are offline-only.
Independent sign-in, share, bonus, flower, bond and illustration flows were not live
verified; agency's automatic behavior must not be counted as their acceptance.
Bounty discovery/acceptance/selection/battles were not verified (0/2 allowed battles).
No new bounty acceptance implementation is claimed. Present-world/locked-clue exit,
expired foster-card recovery, download/guide overlays and standalone sign-in entry
remain incomplete. See PORTING's explicit branch-level status.

### Offline results and fixtures

Curated screenshots: **36 PNG / 22,282,608 bytes (21.25 MiB)**; entire fixture tree
**22,314,992 bytes**, below 25,000,000 bytes. Six additions include mailbox,
agency transient page, loaded agency rows before the incident, reward summary,
incident confirmation crop and final full-frame courtyard. Promotions use
`tools/round3_fixtures.py` calling the existing
`promote_fixture` tool; every PNG has reviewed native assertions. Debug images stay
ignored. OCR models are separate runtime assets, not screenshot fixtures.

Full regression output is retained in ROUND3_TEST_OUTPUT.txt（`ROUND3_TEST_OUTPUT.txt`，已删除）.
Final tail: **206 passed in 14.40s** (`uv run pytest -q` through `tools/uv.ps1`).
Offline doctor reports 44 UI groups, 982 locators and zero missing generated images;
both TOML profiles load, and all three native OCR model hashes match the manifest.
There are no remaining offline test failures. This does not repair the live safety
violation or verify the untested/incomplete gameplay branches.
Native synthetic foster OCR passed; this is not live countdown evidence. No commit,
dependency upgrade, reference-source edit or further device input was made.

## Environment and boundaries

- Device: running MuMu, explicit address `127.0.0.1:16384`. The additional `emulator-5554` address was not used.
- Foreground package detected through read-only `dumpsys activity activities`: `com.tencent.tmgp.yys.zqb` (Tencent channel).
- MaaFramework capture: 1280×720; physical Android display is portrait-oriented.
- Live window: 15:10:23–15:36:21 (about 26 minutes, including offline diagnosis pauses). Final screenshot: `tests/fixtures/live/courtyard/20261112T153620_087093.png`; visually confirmed COURTYARD. All later work was offline.
- `config.live.toml`: invitations refuse, all buffs empty, login/kicked/restart recovery disabled. Battle invocations use explicit `--times 1` or `2` and `--live-check`.
- One device process at a time. Offline recognition/tests may run while a live process owns the device; those use memory controllers and cannot discover ADB or send input.
- No commits; MaaPlus, 打包版 and MaaYYS are read-only. Existing locked dependency versions were retained; no dependency version was selected or upgraded.

## Commands and observations

All commands run through `tools/uv.ps1`, which sets repository-local caches and disables bytecode writes to the editable MaaPlus tree. Equivalent command prefix: `uv run`.

```powershell
uv run pytest -q
uv run yys inspect --config config.live.toml --group 庭院灯笼 --scene
uv run yys goto EXPLORE --config config.live.toml
uv run yys goto COURTYARD --config config.live.toml
uv run yys capture --config config.live.toml --scene promotion
uv run yys inspect --config config.live.toml --image <captured.png> --group <group> --scene
uv run yys goto AWAKENING_TOWER --config config.live.toml
uv run yys goto AWAKENING --config config.live.toml
uv run yys goto SOUL_SELECTION --config config.live.toml
uv run yys goto SOUGENBI --config config.live.toml
uv run yys goto SPIRIT_SELECTION --config config.live.toml
uv run yys goto SPIRIT --config config.live.toml
uv run yys goto EXPLORE --config config.live.toml
uv run yys run awakening --times 1 --live-check --config config.live.toml
uv run yys run solo --times 1 --live-check --config config.live.toml
uv run yys run sougenbi --times 1 --live-check --config config.live.toml
uv run yys run spirit --times 1 --live-check --config config.live.toml # first setup failed; retried after fixture fix
uv run yys run spirit --times 2 --live-check --config config.live.toml
uv run yys goto COURTYARD --config config.live.toml # twice: spirit -> Explore -> courtyard
```

`goto` sends at most one graph-edge action, captures the immediate transition, waits 1.5 seconds, and captures the resulting screen. It never runs recovery or popup guards. Each resulting screenshot was reviewed before the next navigation action. `inspect --image` is strictly offline. Custom recognitions without native confidence expose `score: null`, not an invented confidence.

## Courtyard scan (B3)

Evidence: `tests/fixtures/live/courtyard/20261112T151027_589417.png`.
Scene detection: COURTYARD, correct. All 19 courtyard locators checked:

| Locator | Hit / score | Visual interpretation |
|---|---|---|
| 加成 | true / 0.996402 | Correct badge at (370,56,16,16); recognition only, never clicked |
| 庭院灯笼 | true / 0.853572 | Correct Explore lantern at (712,151,23,14) |
| 枫色秋庭 | true / 0.747439 | Overlapping artwork on the same Explore lantern, safe target; not evidence that the courtyard theme is identified |
| 初语谧景、笔墨山河图色、茨球灯笼、茨球氪金、笔墨山河、望月幽庭、雪夜华庭、云景庭院、狐栖归处、龙庭庭院、暖春翠庭、远洋航海、织梦莲庭、琼夜淬光、缘结之庭、治武兵道 | all false | No spurious remote target; these alternate themes were not present and their positive cases remain unverified |

## Fixes and evidence

| Fix | Evidence and result |
|---|---|
| Explicit serial bypasses Toolkit discovery | `connect_device` uses `maa.define` Default screencap/input masks and settings/PATH ADB. Offline mocks forbid discovery. Real explicit connections finish in seconds. Multi-address error explains emulator aliases. |
| Detect foreground package when unset | Tencent and NetEase foreground parsing tested; unknown foreground requires explicit configuration. Recovery receives the resolved settings; actual restart/relogin remains offline only. |
| Battle handler readability | Phase dispatch with small phase methods; original 118 tests passed immediately after refactor. Other hand-written orchestration variables expanded. |
| Static locator references | AST scan of calls, tuple arguments, navigation marker/link tables, plus every BattleSpec challenge/lock/result tuple. Scanner mutation examples prove literal typos are collected. |
| Return locator targets adjacent control | Legacy return matched (97,33,36,21), trace `2a5be2c5e9664ea5af54b486e38d004e` clicked (118,46). First action led through loading to a skin promotion; the exact cause of that promotion is not established. A later retry stayed in Explore with a changed map. Replacement matches the visible arrow within (0,0,80,80), threshold 0.9. Positive and negative captured screens tested; corrected return reaches courtyard: `courtyard/20261112T151343_503008.png`. |
| Explicit skin-promotion dismissal | `promotion/20261112T151137_893777.png`; frozen loading screen `unknown/20261112T151105_203732.png`. Inputs paused while inspecting. Added title + close recognition for this exact promotion, never a generic red-cross policy. After close: `courtyard/20261112T151233_057230.png`. No purchase button touched. |
| Shared challenge artwork mislabels awakening as spirit | `awakening/20261112T151418_551378.png`: spirit button score 0.897448 on awakening. Specific awakening title precedes generic markers; spirit now also requires its own top-left title. |
| Shared/obscured 式神录 marker mislabels awakening as sougenbi and misses actual sougenbi | `awakening/20261112T151458_414935.png` and `sougenbi/20261112T151527_839954.png`. Replaced sougenbi page/setup/challenge predicates with unique right-side 业原火 title (threshold 0.9), preserving reviewed click regions. Negative cross-scene regression added; generated files untouched. |
| Sougenbi back edge | Actual back returns directly to Explore (`explore/20261112T151634_569847.png`), graph destination corrected. |
| Manual solo context overlaps specific awakening scene | `awakening_cleanup/20261112T151952_268451.png`: 单人御魂觉醒 score 0.997877 and solo locked marker 0.999704. Solo now accepts the already-open supported page without asking the navigator to invent a SOLO route. Unknown initial page fails explicitly. |

Additional fix: spirit floor-three selection was visibly correct but the migrated multi-color pattern (copied from the floor-one glyph) missed it. Evidence: `spirit/20261112T152501_574705.png`, failed trace `785b087e1b2f4146879c7411a7163e29`. Two floor-selection clicks, zero challenge clicks: no ticket spent on that failed attempt. A tight template of the selected third-floor label at ROI (90,355,125,55), threshold 0.95, now passes and is tested against every captured PNG. First-floor and unrelated scenes are negative cases. The repaired run completed 1, followed by the required 2-battle repeat (spirit was the least reliable task). No further battles were run.

Process safety: all live commands now acquire a workspace-wide OS file lock before connecting, including address aliases. The offline second-owner test verifies refusal and release. `--live-check` blocks automatic recovery/setting-related dialogs, enforces safe configuration, and saves raw phase/result images before further actions. It does not provide an unlimited-session cumulative battle ledger; the six actual battles were tracked for this session.

No threshold was widened. New templates/ROIs were checked against captured cross-scene negatives. All fixture images are local game screens; no chat panels or account identifiers beyond in-game names are intentionally retained.

## Final battle results

| Task | Requested | Confirmed completed | Evidence |
|---|---:|---:|---|
| 单人觉醒 | 1 | 1 | Fire Kirin floor 10 selected visibly; `awakening_start/20261112T151919_589023.png`; reward then challenge return `awakening_cleanup/20261112T151952_268451.png`; trace `562e0f23ffc74d25a4ca382c0023f08d` |
| 单人副本 | 1 | 1 | Same already-open awakening page; `solo_cleanup/20261112T152112_736712.png`; no additional entry or formation changes |
| 业原火 | 1 | 1 | 痴之阵; `sougenbi_start/20261112T152202_692349.png` → `sougenbi_cleanup/20261112T152312_087078.png`; ticket 78→77; trace `19b689c527ff46a2ba8edb1d62f4298d` |
| 御灵 | 1, then 2 | 3 | 暗白藏主 floor 3; repaired selected-state recognition; `spirit_cleanup/20261112T152957_990526.png`; tickets 251→248; traces `ee1a92555a6e41e489a2dc1731399bf5`, `7aee672224e34a70ae9b8072a3f4776a` |

## Still unverified

Recovery/relogin/restart, invitations (including actual refusal dialogs), kicked-account handling, network/maintenance interruptions, buffs, failure settlement, full inventory/no-resource dialogs, alternate courtyard themes, other solo dungeon variants, and all task types outside this round are not live-verified. No unsafe recovery was exercised to improve coverage. Native offline tests and existing fake-device tests cover software behavior only, not all game appearances.

## Step status

| Step | Result |
|---|---|
| A1 explicit serial bootstrap | Passed, offline regression and repeated live connections; no Toolkit discovery used |
| A2 channel package | Passed Tencent foreground detection; restart uses configured package in offline fake only |
| A3 readability | Passed original behavior suite; phase methods extracted |
| A4 source references | Passed AST/literal registry checks |
| B1/B2 capture/inspect | Passed native 1280×720 capture, live and PNG inspection |
| B3 courtyard | Passed all 19 locators reviewed; shared lantern overlap noted |
| C1 navigation | Fixed return control, shared challenge markers and exact promotion close; all listed stable scenes reached and challenge pages returned through Explore |
| C2 tasks | Passed counts above; spirit setup failure fixed before any ticket spend |
| C3 regressions/retry | Passed real native screenshot regressions; spirit two-battle repeat passed |
| D fixtures | 26 curated annotated PNGs with 256 hit/box expectations in FixtureSet `expected.json`; additional raw phase/transition screenshots retained as evidence |
| E documentation | LIVE_TEST, PORTING, VERIFICATION, README and framework boundaries updated |

Direct menu exits were also verified, with no additional battles:

- `goto AWAKENING_TOWER`, then `goto EXPLORE`: passed, `awakening_tower/20261112T153455_068677.png` → `explore/20261112T153507_496584.png`.
- `goto SOUL_SELECTION`, then `goto EXPLORE`: passed, `soul_selection/20261112T153519_549673.png` → `explore/20261112T153533_714861.png`.
- `goto SPIRIT_SELECTION`, then `goto EXPLORE`: passed, `spirit_selection/20261112T153551_946864.png` → `explore/20261112T153605_901411.png`.
- Final `goto COURTYARD`: passed, `courtyard/20261112T153620_087093.png`.

All these commands used `--config config.live.toml` and captured immediate transition frames. The final three menu-exit checks ran 15:34:34–15:36:21 after the earlier battle checks had ended; the 26-minute window includes this final pass.

## Fixture and trace artifacts

`tests/fixtures/live/*/expected.json` uses MaaPlus FixtureSet's filename-keyed object format. Each annotated item records its visually reviewed scene plus locator expectations; positive boxes were measured only after assigning semantic expected hits. `tests/test_live_fixtures.py` runs those expectations through real MaaFramework and the project resource with a memory controller that rejects all input. It also scans the broader capture set for new-marker false positives. The `native` pytest marker can be deselected with `uv run pytest -q -m "not native"`, or skipped using `YYS_SKIP_NATIVE=1`.

There are 140 captured PNGs (26 annotated gold fixtures, 114 supporting captures) and six small live template crops. Supporting captures include intermediate animations, reward overlays and repeated phase evidence; they are not all independent ground-truth recognition cases. Shared buff/lock/challenge artwork is not treated as a unique scene classifier. In particular the Explore buff locator also matches awakening's buff icon; the specific scene markers prevent misrouting on the tested screens.

Battle action excerpts, task result and run IDs are retained in `docs/LIVE_ACTIONS.json`; full native traces/debug images remain in ignored `.maaplus/runs/`. Raw PNGs do not include debug overlays. No chat panel was opened; incidental in-game nickname notification banners are present on some screens, with no chat content beyond a photo-message notification label.

## Final safety outcome

Six battles total: awakening 1, solo 1, sougenbi 1, spirit 3. No task exceeded three battles. Two awakening battles consumed the displayed six stamina each (one via awakening, one via solo); sougenbi consumed one 痴 ticket and spirit three tickets. No premium currency, purchases, summons, invitation accept/send, soul disposal, buffs, chat, preset/team composition changes, game/account settings, logout, app restart/force-stop, or uninstall occurred. Only the required lock toggles and dungeon/floor selection were used. The game was left in the courtyard at 15:36:21.

No failure remains on the exercised paths after the fixes. Remaining coverage limits: spirit floors 1/2 were not battled; only fire Kirin floor 10, 痴之阵 and 暗白藏主 floor 3 were battled. Awake/solo teams were already locked, and prepare-button interaction was not separately exercised. Selection of awakening floor 10 and 痴之阵 was visually verified in this session, but the runtime still lacks explicit selected-state locators for those two settings. Debug image output makes some live ticks several seconds long; long-running performance and unlocked-team prepare timing still need separate validation.

## Final offline regression output

```text
uv run pytest -q
........................................................................ [ 52%]
.................................................................        [100%]
137 passed in 12.49s
```

Full output: `docs/LIVE_TEST_OUTPUT.txt`. The existing 118 tests still pass alongside the new checks. `git diff --check` reports no errors; files remain uncommitted. No additional device input was sent after the final courtyard capture.

## Round 2 — 2026-11-12

This section supersedes the historical fixture locations and counts above. The Round 2 live window was **15:43:33–15:59:35 Asia/Bangkok (about 16 minutes)**, within the 75-minute limit. The same running MuMu, `127.0.0.1:16384`, Tencent package, 1280×720 image, `config.live.toml`, and workspace OS lock were used. Commands ran serially; no discovery, restart or force-stop was performed. All device work ended at the final courtyard capture. Later tests and documentation were offline.

### Fixture repair before new live work

Before: **140 PNGs, 180,864,057 bytes (172.49 MiB)** under `tests/fixtures`. The original images were archived without alteration to ignored `.maaplus/captures/round1/<old-relative-path>`. Redundant/supporting frames were removed from the fixture tree; assertions on retained gold images remain. Five region-only Round 1 cases were cropped with margin, retaining the crop origin to translate locator ROIs and expected boxes. Full frames remain where scene classification or cross-scene negatives require them. All retained PNGs are losslessly optimized; no palette quantization or JPEG conversion was used.

After adding Round 2 evidence: **30 annotated PNGs, 17,610,919 bytes (16.80 MiB)**, about **90.3% smaller** than the original PNG set. Every retained PNG is referenced by `expected.json` and exercised by native tests. Supporting captures and trace/debug output stay under ignored `.maaplus/`. `yys capture` now defaults there. Promotion is explicit through `tools/promote_fixture.py`, with reviewed annotations and optional crop coordinates. `config.live.toml` is intentionally versionable: it contains no secrets and documents the safe profile; no commit was made.

### Commands and results

All commands below used `uv run` through `tools/uv.ps1` and `--config config.live.toml`. Before **each** `run` command, `yys inspect --scene` captured and recognized the expected page. `tools/live_step.py` was used for individually reviewed navigation controls and saves before/after images. It is not a general battle-click tool. The exact controller coordinates, run IDs and task outcomes are in ROUND2_ACTIONS.json（`ROUND2_ACTIONS.json`，已删除）; full evidence remains in `.maaplus/runs/<run-id>/`.

| Local time / command or step | Observed result and evidence |
|---|---|
| 15:43–15:44: inspect; courtyard → Explore → breakthrough; personal ↔ 阴阳寮 tabs | Personal board: 11 tickets, five defeated cells. Guild tab: open, 6/6 attempts. `review_after/20261112T154418_080256.png`, `review_after/20261112T154444_053166.png`. No attacks. |
| 15:48: inspect personal; `yys run personal --times 1 --live-check` | Selected sixth cell, then SELECT timeout before attack. Trace `f3d7b9b6f5a243199da5bc89deec5190`; zero tickets consumed. Popup recorded in `personal_select/20261112T154828_459275.png`. |
| 15:49: known popup dismissal; inspect personal again | Dismissed by the reviewed blank title area, not a guessed close control. `personal_breakthrough/20261112T154932_062665.png` confirms board before retry. |
| 15:49:38–15:50:34: `yys run personal --times 1 --live-check` | **1 attack, 1 victory**, ticket **11→10**, defeated cells **5→6**. No refresh or deliberate loss. Trace `88c2af4da20643ec8c7400045dc987d3`; return `personal_board/20261112T155032_665748.png`. |
| 15:51:03: inspect guild; 15:51:12–15:52:13: `yys run guild --times 1 --live-check` | **1 attack, 1 victory**, attempts **6→5**, progress **4.38%→5.00%**. Trace `25c8b0b46cda4cb6a0e70922706d400c`; return `guild_board/20261112T155212_258101.png`. |
| 15:52–15:54: return Explore; chapter tab → chapter 28 → map → exit confirmation → chapter page → list | Navigation-only pass, **zero battles**. Existing difficulty was 困难. Chapter/map/confirm markers and buttons visually reviewed. `review_after/20261112T155307_214762.png`, `...155330_066213.png`, `...155354_382103.png`, `explore/20261112T155445_370082.png`. |
| 15:56:47: inspect Explore; 15:57:01–15:59:20: `yys run exploration --times 1 --live-check` | **3 small-monster attacks, 3 victories, 0 bosses, 0 completed chapters**. Hard battle cap returned through the confirmed graph to the chapter list. Trace `449686a269bc4485b3a1fafef71e90e2`; final `exploration_list_chest/20261112T155917_322004.png`. Fodder off, existing team already locked. |
| 15:59:35: `yys goto COURTYARD`; final capture | **Courtyard visually confirmed** in `.maaplus/captures/courtyard/20261112T155935_415019.png`. Its reviewed lantern crop is retained in `tests/fixtures/live/round2_final_courtyard/`. No further device input. |

Unprefixed screenshot paths in this table are relative to `.maaplus/captures/`. The old Auto.js `进入突破界面.js` uses the **阴阳寮 tab inside breakthrough**, reached through Explore. That is the verified guild route; no unobserved route through the courtyard guild hall was invented.

### Evidence-driven fixes

- **Personal SELECT timeout:** the opponent popup visibly dims/occludes the daruma board marker, while `个突_进攻` is present. The handler previously required the board marker again in SELECT. SELECT now relies on its recognized-board transition and the attack-button locator. The actual popup crop and an end-to-end fake whose popup has no board markers prevent regression. No threshold changed; the single retry succeeded.
- **Explore page overlap:** the chapter challenge page also contains the generic Explore buff marker. Specific chapter/map/exit-confirm scenes are checked before the generic Explore page. Real full-frame scene tests cover the overlap; no relaxed thresholds or blind BACK recovery were added.
- **Exploration evidence indexing:** stage capture identity uses actual attacks, not completed chapters, so the three small-monster reward sequences are separately retained even though chapter completion is zero.
- **Offline review:** failure counting commits once after return to the board; deliberate losses are separate; cooldown is written atomically before refresh confirmation; cropped tests translate coordinates; exhausted fodder candidates close the editor without enabling rotation. These branches are tested offline and are not claimed as live successes.

### Resource and safety accounting

Five attacks total: personal **1/3 allowed**, guild **1/2 allowed**, exploration **3/3 allowed**. Personal consumed **1 breakthrough ticket**; guild consumed **1 attempt**. Exploration showed **3 stamina per entry to battle**, so **9 stamina is inferred** from three attacks. The total stamina display was rounded (`3.1万`), so an exact before/after total delta could not be read. No manual refresh occurred. The initial personal failure stopped before an attack and consumed no ticket.

No premium currency, purchases, summons, 奉纳/soul disposal, chat, game/account settings, logout, restart/force-stop, invitation acceptance/sending, buff toggles, fodder replacement, preset/team composition change or deliberate loss occurred. Existing return/permanent bonuses were visible but untouched. The game was left in **庭院**. Invitations were configured to refuse; no actual invitation dialog was encountered.

### Remaining limitations and unverified branches

No failure remains on the exercised paths after the popup fix. This is bounded verification, not full gameplay coverage: personal failure stamps, three-failure skipping, manual/automatic refresh, restart persistence of the cooldown during a real game session, keep/drop strategies, exhausted tickets, guild closed/no-attempts/scrolling/failures, exploration map swipes, boss completion, chest pickup, unlocked-team interaction, fodder replacement and alternate chapters/difficulties were not live exercised. Personal failure recognition reuses the source guild failure stamp; all cell positions have native synthetic tests and actual-board negative tests, but **a real personal failed-cell positive is still needed**.

Fodder replacement is implemented with offline fake/native tests, defaults off and is rejected by `--live-check`. The source's **贪吃鬼 feeding core** is an offline-only helper with explicit stages and fake tests. Its unverified soul-page entry/return routes and automatic inventory-full integration remain **unimplemented**; it is not registered as a live task. Normal exploration still stops on full inventory. Testing or integrating disposal/feeding/settings paths was not used to expand this live authorization. YOLO/探索达摩 remain out of scope. Recovery, network, maintenance and unknown-dialog behavior still have the Round 1 live limitations.

### Round 2 offline regression

```text
uv run pytest -q
........................................................................ [ 44%]
........................................................................ [ 88%]
..................                                                       [100%]
162 passed in 6.34s
```

Full output: ROUND2_TEST_OUTPUT.txt（`ROUND2_TEST_OUTPUT.txt`，已删除）. Includes exhaustive pure board policies, strategy/cooldown boundaries, real MaaPlus fake-device runs per task with guards/navigation/duplicate rewards, optional fodder/glutton helper tests, and real MaaFramework gold/cross-scene tests. Tests prohibit ADB and discovery. No dependencies were upgraded, reference sources modified, commits created, or device input sent during final regression.

Final offline review also connected the exploration exit decision module to the handler: an unknown/non-exploration page waits for the bounded timeout instead of requesting another route. The existing graph still performs every exit action. The full 162-test suite above was rerun after this change; no further live run was needed or attempted. `yys doctor` reports zero missing generated images and `yys list` lists all seven tasks.

## 2026-11-13 — 个人突破保级、探索多章（由 Claude 直接操作 MuMu 127.0.0.1:16384）

临时配置在被忽略的 `.maaplus/configs/`（与 `config.live.toml` 相同的守卫/拒绝邀请/无加成，仅放大次数）。

| 运行 | 结果 | 资源 |
|---|---|---|
| 个人突破 off，5 胜上限 | 5 攻 5 胜；清完旧盘第 7–9 格，游戏九胜自动换盘，新盘再胜 2 | 突破券 11→6 |
| 探索 28 章 ×3（第 1 次） | 1 胜后停止：小怪点击未进入战斗即按 Round 3 规则退出 | 约 3 体力 |
| 探索（第 2 次，恢复旧版"未生效继续找怪"后） | BOSS 1、小怪 2 后连续 5 次点击未生效，按上限退出 | — |
| 探索（第 3 次，加静止判定后） | SEARCH 超时：每 tick ≈5.5 s，怪物一直移动 | — |
| 探索（第 4 次，关闭逐识别调试图后） | **3 章完成，21 战含 3 BOSS**，8 分钟，tick ≈1.2 s | 突破券 6→8 |
| 个人突破 auto，9 胜/30 攻上限 | 识别 57×7、58×2 → keep；6 胜到第 8 格；第 9 格解锁阵容故意退出 4 次；上锁正式打赢；换盘后重识别（57×5、58×3、60×1 → keep），再胜 1；突破无票停止 | 12 攻 8 胜，券 8→0；**故意失败不消耗突破券** |

修复与证据：
- **保级未移植**：旧版「是否保级」默认开、按 jb55–jb60 计数自动选策略；新增 `strategy = "auto"`（默认），`yys/decisions/raid.py:level_strategy`，换盘后重识别。原生夹具测试 `test_personal_board_levels_select_keep_strategy`。
- **探索点击未生效即终止**：旧版 `探索核心.js` 小怪 2 s 未离开地图即继续找怪、BOSS 每 5 s 重点；已恢复，并限制连续 5 次。
- **移动中的小怪点不中**：`diag2` 实测点击后 0.3 s 怪物已移动约 200 px。小怪需在两次观察中位置不变（±8 px）才点击，最多等 6 次。
- **tick 过慢**：每次识别保存调试 PNG，单次匹配 15 ms → 80 ms，每 tick 56 次识别 ≈4.5 s。MaaPlus 新增 `Debug(save=...)`：`yys run` 默认 `on_failure`（识别留在内存，任务失败时把最近 50 次写进失败报告，单次匹配 14.5 ms），`--debug-images` 或 `--live-check` 为 `all`。

仍未实测：降级策略（59/60 级盘）、保级第九格正式失败 6 次后刷新、手动刷新与五分钟冷却、探索宝箱拾取（日志中未出现局内宝箱）。
