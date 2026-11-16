# 移植范围与核对记录

> 2026-11-16 清理：文中提到的测试输出、操作记录 JSON、验证记录、控制台评审等文件已删除，需要时可在 git 提交 `f9b4cd3` 中找到。

## Round 5 — 2026-11-14（仅离线）

本轮未运行 adb、未发现或连接设备、未执行 live `yys run/goto/capture/inspect`。Auto.js `打包版` 和 MaaPlus 只读；无提交、无依赖升级、无新版本选择、无新实机截图。以下状态只表示代码和离线脚本测试，**不是游戏界面已验证**。六道椒图既有 5 局实测记录保留，本轮抽出共用评分提交和宝箱策略。

| 旧文件（`src/yys/`） | 状态 | 本轮实现及边界 |
|---|---|---|
| `六道觉.js` | ported+offline-only | `decisions/liudao_jue.py`、`liudao/jue_state.py`、`liudao/jue_screens.py`、`handlers/liudao_jue.py`。孔雀国开局/续跑、备战技能实读、三阶段岛序、轰雷优先奖励/力量二级菜单、神秘/绽放离开、混沌精英、宁息购买/刷新/召唤、首领首次+2次重试、极评分/低评分3次停止、放弃、双倍宝箱、万相赐福取消。共用椒图 Run/Round 基础状态、评分规则/提交、宝箱策略、准备/退出步骤。**插队寄养、卡住重启、平均耗时日志未移植**；金币OCR和技能缺失时停止，见下表。 |
| `狭间暗域.js` | ported+offline-only | `handlers/dark_domain.py`（规则、状态和执行）。进攻阶段等待、战报/四区域/四种次序、6/4/2配额与备用区域、封印/已击破、前往/换区确认、阵容锁、挑战重试、分类型计时主动退出、蛇魔20槽/当前区域优先且自然结算、奖励上限取消、结算/返庭院。默认12次实际挑战预算；旧JSON自定义目标队列/配额不开放TOML覆盖。 |
| `探查.js` | ported+offline-only | `round5/*`、`handlers/activities.py`：探索入口、契灵之境标题+探查按钮、预设、锁队、提醒、4次重试、失败停止、去重结算、返回探索。复用已存在的新版契灵标题资源。 |
| `斗技.js` | ported+offline-only | 匹配页标题+挑战、名仕/休战停止、晋升关闭、自动上阵、准备/自动战斗、可选血条标记；斗技专用结算胜负均计次；4次挑战重试。 |
| `百鬼夜行.js` | ported+offline-only | 标题+进入、随机三选一鬼王、押中/开始、固定范围砸豆、无豆等结束、回入口计一轮；6次入口重试。没有邀请好友。 |
| `超鬼王.js` | ported+offline-only | 召唤（开关保护）、挑战/准备、疲劳满停止、结算消失两帧后判击杀；仍有挑战则同一鬼王重打，重新出现召唤才计击杀。战斗场次与击杀数分别记录，不再设置额外进攻上限。 |
| `自动道馆.js` | ported+offline-only | 标题+挑战、道馆准备、可选标记、失败继续、胜利去重、馆主停止；修复源代码在准备时加胜场，按配置目标胜场停止。 |
| `LBS现世.js` | ported+offline-only | 标题+现世组队/创建/策划鼠/确认链（独立开关）、挑战、准备、旧固定区域标记、无次数/失败停止、两种最终奖励去重。**不接受/发送好友邀请或文字**；默认邀请仍由全局守卫停止。 |
| `活动.js`（每月活动） | ported+offline-only | 三种挑战/阵容锁、准备、默认关闭的120秒计时退出、失败/限购/满仓停止、奖励去重；预设 helper 可选。必须配置当期 `page_title`，无资源支持的自动入口未添加。清魂 not ported。 |
| `黄金之河.js` | ported+offline-only，disabled by default | 源实际使用 `活动二.json`：跳过剧情/获得式神动画、主支线/遭遇/挑战、准备、结算、限购停止。manifest 注释行的 loader 实为 `活动1`，本轮按用户指定的 `黄金之河.js` 移植。**活动专用，可能已过期**。 |
| `活动二阶段.js` | ported+offline-only，disabled by default | 源实际使用 `活动.json`：锁队/首领挑战意图、准备/结算/限购。缺失的首领键以现有挑战变体+明确活动标题处理；预设引用错误修复；清魂 not ported。**活动专用，可能已过期**。 |
| `对弈竞猜.js` | **not ported (external network + betting; user decision)** | legacy manifest 已注释；读取外部 RSS 下注方向并下注。未注册、未实现任何网络获取或下注代码。迁移时已有的静态资源不代表玩法实现。 |

### Round 5 默认值与风险开关

次数来源：`src/core/taskManifest.js:22–29,36,40–44`：觉520、暗域12、探查/斗技/百鬼/超鬼/道馆/月活动/两个旧活动520、LBS40。`src/core/taskConfig.js:138–141,195–204,213–238,246–260,287–299`：觉首领65秒且默认开；暗域三类型各10秒、计时开、孔雀/白藏主、per_domain_forward、蛇魔两个开关关；斗技/道馆标记关；LBS标记开、区域 `[603,564,642,623]`；月活动计时关、120秒；预设默认关。

新增 `liudao_jue.shop_buy=true`、`summon_shop=true`、`double_chest=true`，`ultra.auto_summon=true`，`lbs.create_room=true`，普通模式保留旧自动行为。`--live-check` 对这些启用路径以及新任务预设要求 TOML 中**显式 true**，不能继承危险默认。六道商店/唤息只消费局内金币；仍给独立开关便于小预算验收。万相赐福始终取消，无购买开关；没有勾玉补票/疲劳恢复/商店资产购买、式神召唤、御魂处置路径。LBS建房不等于好友邀请。

`config.live.toml` 每项 `times=1`，召唤/建房/预设/标记/六道购买/唤息/双倍宝箱及主动计时退出全部关闭。月活动 `page_title=""` 会在连接前拒绝；操作者以后须先填写真实标题。两个禁用活动的 `enabled=false` 同样在连接前拒绝；只有确认活动仍存在后才显式启用。普通任务和 live-check 均按目标 times 运行，没有额外进攻次数上限。六道 `times` 是极评分局数，**并非单战数**，65秒重试和低评分重开仍可能增加消耗；安全配置关闭首领计时。

### Round 5 Deviations

此表与下面历史 Deviations 共同生效。行号来自本轮只读源；所有功能差异在此列出。未知界面/资源证据不足不归咎于 MaaPlus。

| 旧文件:行 | 旧行为 | 新行为 | 原因 / 状态 |
|---|---|---|---|
| `六道觉.js:1171–1190`；`探查.js:22–77` | 检测庭院并进探索，部分进退无限循环 | 无 `context=`，接受手动目标页或可见探索入口；不从庭院代导航。所有进退有期限 | 按本轮手动入口约定；复用原椒图结构。未知页面保持现场。 |
| `六道觉.js:109–181,1377–1408` | 续跑按备战读取；未识别力量判0；首领按累计轰雷决定放弃 | 首领计数缺轰雷、购买/召唤前先在备战确认实际技能；力量1..5/大于5标志须两次一致，读不到不猜0、不放弃 | 消除事件累计漂移。无可靠0级正标时停止待查，技能徽章未实测。 |
| `六道觉.js:328–369,762–871,1221–1288,1358–1375` | 用事件金币数决定召唤/买/刷新 | 保留150/200/离开50的累计；消费前使用两次一致的带标签金币OCR覆盖计数，含购买确认前复核；读不到停止 | **保守差异**：原资源无金币ROI，图标式余额可能无法读取。只在消费阶段OCR，未捏造live ROI；需后续截图适配。 |
| `六道觉.js:552–687,711–729,1325–1375` | 部分奖励/离开事件点后即加金币 | 已知下一页面连续两次出现才提交技能/金币；重复页不重复计数；没有转场按冷却重试 | 防止动画/重复截图引起计数漂移；同构评分提交与椒图共享。 |
| `六道觉.js:1308–1321` | 万相赐福用未定义的 `config.取消` | 勾选一次不再提醒，再用已生成 `取消按钮`；所有通用确认之前优先处理 | 修复源缺键。觉/暗域及本轮小任务加入 popup_guard 作用域，避免全局确认购买或奖励上限。 |
| `六道觉.js:1196–1201,1363–1374,960–986` | 选择技能卡住时重启；整局可插队寄养 | 卡住停止保留现场；不重启、不插队寄养；独立寄养任务保留 | **not ported**：没有跨任务恢复证明，沿用椒图已登记边界。 |
| `六道觉.js:1018–1061` | Toast、平均/累计耗时统计 | 返回实际极/结算/放弃/低评分/停止原因；没有平均耗时与Toast | PC日志取舍，非玩法或收益指标。 |
| `狭间暗域.js:1074–1184`；`自动道馆.js:28–29,58–61` | 暗域忽略times、默认配额12外另加蛇魔20；道馆无限直到馆主且准备时加胜利 | 暗域times为整个运行实际进攻硬预算（默认12，蛇魔也在内）；道馆按实见胜利返页计数并按 times 目标运行 | 本轮必须支持真正的一战验收；要跑12普通+20蛇魔需设置times至少32；只蛇魔20次需times至少20。 |
| `狭间暗域.js:264–303,315–323` | 可由内部JSON提供自定义目标顺序和配额 | 复现当前taskConfig可达的4种次序、4区备用和6/4/2；不开放旧内部JSON的任意队列/配额参数 | 未使用的内部配置扩展 **not ported**，不伪装为UI默认功能。 |
| `狭间暗域.js:464–472,595–624,952–963` | 奖励满提示把类型计满并累加完成；结算空白3.5秒即当完成 | 奖励满仍取消并标记配额，但输出completed仅计本次实际战斗；见胜利后须回到地图/战报才提交，没有最终奖励也可成功 | 明确已有配额与新消耗区别；不把动画空档当返页，不因跳过最终奖励再打一次。 |
| `狭间暗域.js:631–677,798–900,1007–1030` | 部分红叉缺失直接点固定区域；寻路/退出重试时间短或继续轮询 | 红叉仅在已知战报或本任务打开的挑战弹窗使用；无标识不盲点。目标2次、挑战3次；前往20秒、退出等结算60秒，阶段/总期限停止 | 保留有界重试；转场失败可能跳过目标或保留现场停止，不能保证自动回庭院。 |
| `探查.js:138–154`；`斗技.js:53–65`；`LBS现世.js:49–69`；`活动.js:86–97`；`活动二阶段.js:55–62`；`黄金之河.js:44–50` | 多以最终奖励立即计数；部分可能重复计/跳过最终页漏计 | 有挑战所属的本场结果在回到带标题的页面时只提交一次；胜利画面后直接返页也算成功；孤立奖励不计数 | 复用本周秘闻经验。斗技仍按专用结算计胜负场；超鬼王仍按击杀，不能混用。 |
| `探查.js:80–161`；`斗技.js:21–70`；`百鬼夜行.js:35–77`；`超鬼王.js:29–105`；`自动道馆.js:28–93`；`LBS现世.js:22–76`；两个活动主循环 | 启动时可立即处理已有准备/战斗/结算画面 | 小任务须从文档指定入口页建立本场所有权，不接管孤立战斗/百鬼投豆中途/孤立结算；六道觉仍支持地图续跑 | 防止把上次残留结算计入新的预算。手动入口是显式恢复边界，未知页零输入后超时。 |
| `超鬼王.js:29–50,75–98`；小任务各主循环 | 单只鬼王未死可无限继续；脚本未统一总战斗预算 | 已移除额外 max_attacks 上限；同只未死继续挑战，直到目标击杀数或游戏提示停止 | 击杀次数与战斗场次分别记录。超鬼王疲劳满直接停止，不点可能涉及恢复的弹窗。 |
| `LBS现世.js:29–34`；`超鬼王.js:58–63` | 自动建房/确认、自动召唤无独立开关 | create_room/auto_summon普通true；live-check启用需TOML显式true；关闭则停，不输入 | 用户本轮要求的社交/召唤边界；不实现邀请发送/接受。 |
| `活动.js:39–59,117–127`；`活动二阶段.js:21–37`；`斗技.js:25–38`；`自动道馆.js:32–49`；`LBS现世.js:29–37` | 可单凭共享挑战/锁/叉图操作 | 挑战须标题OCR+本任务按钮；探查用既有LiveUI契灵标题。月活动及二阶段必须配置真实标题；未知标题连接前拒绝 | 防止已发生的跨场景误检；新增OCR标题无live正例，可能需后续调整。 |
| `活动二阶段.js:22,36,75–88`；`src/config/活动.json` | `presetApplied`、`清理御魂`、`waitForActivityCondition`未定义，`首领挑战`资源不存在 | 预设复用optional_step；使用已存在三种活动挑战变体+显式活动标题；满仓无条件停止 | 修复不可执行分支，但不能证明过期活动兼容。未补造缺图，两个活动仍默认禁用。 |
| `活动.js:8,78–85,98–104`；`活动二阶段.js:67–88` | 御魂满自动清理/奉纳 | 全局及任务内停止；无处置开关或自动处置路径 | **not ported**，用户明确的资产边界。 |
| `src/core/taskConfig.js:203–204,248–260`；`活动.js`、`黄金之河.js` | 探查支持预设；月活动/黄金之河传入预设但源任务没应用 | 探查复现；月活动/两个旧活动显式开启预设时也使用既有helper | 修复配置未生效；默认false，live-check显式启用，仍未实测。 |
| `百鬼夜行.js:37–65`；各新任务入口/挑战/结算循环 | 即时点击或随机短等待；百鬼有两处只调用随机时间函数未sleep | 输入目标两次同box、至少3秒冷却、动作有重试上限；砸豆沿原固定范围但实际等待400–3000ms，开始后等5秒 | 动画安全与CPU/输入频率约束；砸豆是已进入投豆阶段的固定范围动作例外。短随机时序不逐毫秒复刻。 |
| `src/core/taskManifest.js:24–25,47–48` | 黄金/二阶段/竞猜注释 | 黄金/二阶段注册为默认禁用，需显式enabled；竞猜不注册不实现 | 用户明确决定；事件可能过期。正整数约束继承既有规则，0不表示无限。 |

新代码只使用现有 MaaPlus Tick/App、原生JOCR、已有资源和共享步骤；无新框架缺口。`InputGate` 负责稳定观察/冷却/有界点击；各任务保存自己的阶段期限，重复点击不能无限延长同一阶段。新标识/标题/金币OCR **unverified live positives**，测试中的语义帧不是实机证据。

## Round 4 — 2026-11-13（仅离线）

本节优先于下面历史范围表和旧的“默认低次数/未移植”描述。**没有运行 ADB、连接设备、执行 live run/goto/capture/inspect；没有修改 Auto.js 或 MaaPlus，没有提交。** 新功能全部 `ported+offline-only`，并非完整实机验收或全部旧分支等价。

普通默认按 `src/core/taskConfig.js` 和 `taskManifest.js`：组队/契灵/两个英杰/绘卷 520 次（绘卷是轮数）、秘闻 10、地鬼 3；每日地鬼默认 **true**。安全低次数只写在 `config.live.toml`，不会再悄悄改变普通默认。个突 `strategy=auto`、探索未入战重找/有界重试、移动怪物稳定判定、普通 Debug `save="on_failure"` 均保留。

| 旧文件 / 子流程 | 状态 | 已移植及未覆盖边界 |
|---|---|---|
| `src/yys/组队战斗.js` | ported+offline-only | 队长/队友、2/3人、两人挑战按钮可用即开始、三人两等级框或第二空位消失；锁队、准备、结算去重、失败退出。御魂列表选择、创建权限确认、最近1/2好友邀请、战后默认邀请、成员接受由独立开关保护。局内清魂 not ported。 |
| `src/yys/地域鬼王.js` | ported+offline-only | 06:00–24:00，中国时间；今日未选择槽最多3、三读；热门两页/五张卡、极难优先悬赏、普通优先1/2/3、三次卡片重试/五轮选卡；普通一级/极难、预设、锁队、失败重试1、结算后重查剩余次数、可选QR奖励、返回庭院。daily 真正调用，不再是 stub。 |
| `src/yys/秘闻副本.js` | ported+offline-only | 选择/进入、剧情/对话、无锁兼容、六次未生效挑战重试、预设、加成、血条标记、竞速/达摩去重、失败停止、可选分享与图导航退出。 |
| `src/yys/契灵.js` | ported+offline-only | 八目标/两地图、单人/队长/成员；全部召唤和30分钟召唤、鸣契石不足关闭且不购买；不公开房间、好友/跨区最近组队、最多5次邀请、默认邀请、准备、捕获、15秒中级罗盘且仅用一次/结算后停止。寄养插队 not ported。 |
| `src/yys/英杰经验本.js` | ported+offline-only | 鬼兵演武/传承试炼入口、经验锁队、经验加成提醒、御灵满级停止（默认开）、经验/达摩去重；失败退出。清魂/寄养插队 not ported。 |
| `src/yys/英杰技能本.js` | ported+offline-only | 相同试炼枢纽，使用本任务独立点击区域；秘境/梦墟锁、开始确认、无票/满级关闭、技能选择/升级/重置（普通默认开）、结算与四次挑战重试；清魂 not ported。 |
| `src/yys/一键绘卷.js` | ported+offline-only | `ScrollQueue` 依次 submit 原探索/个突/可选寮突 handle；20章/30胜、票满提前切换、保留个突冷却、寮已破到中国06:00重置；5–10轮三角分布，55%/35%/10%分段120–500秒休息，原生 `s.sleep`，逐阶段实际结果。无限次数、YOLO、自动贪吃鬼、被顶后整轮重放 not ported。 |
| `src/tasks/预设阵容.js` | ported+offline-only | 1-1..8-4；滑块相对偏移、列表归顶、分组、御魂一键预设/最多10确认、选队、出战；失败回退，默认关闭。接入地鬼/秘闻/契灵/个突/寮突，绘卷复用突破配置。 |
| `src/tasks/血条标记.js` | ported+offline-only | 血条去重/质量、阴阳师锚点、五式神组合评分、缺中间位推算、避开下一条血条的点击区域；每战最多三次，1200ms间隔；新增两次稳定观察。秘闻/个突/寮突可选，默认关闭。 |
| 清理御魂 / 御魂副本清御魂 / 奉纳御魂 | not ported | 保留全局御魂满停止；没有可靠的筛选/资源消耗验收，不把独立进食 helper 当自动清仓能力。 |
| fosterScheduler 的战斗插队调用 | not ported | 独立 `schedule foster` 仍可用；本轮队列没有在运行中的副本插入寄养，不能宣称完成旧插队行为。 |

### Social actions 与显式配置

`load()` 保存 TOML 实际出现的 `section.key`。`--live-check` 对下列**启用且可达**的路径要求显式 `true`；继承默认值会在连接前报错。显式 `false` 不发送；拒绝邀请没有可信的拒绝按钮时 **ABORT、零点击**，不是猜一个取消坐标。普通模式仍遵循旧默认。全局 `guards.invitations` 是悬赏协作策略，不是下面的组队策略。

| 发送/创建路径 | 开关及普通默认 | 来源 |
|---|---|---|
| 庭院组队→御魂/层→创建队伍→权限已勾选的创建区域 | `team.create_room=false`，需 `role="leader"` | `组队战斗.js:483–574`；`core/taskConfig.js:150–155` |
| 右侧空位→最近→好友位1（3人另选位2）→邀请 | `team.invite_friends=false`，需 leader | `组队战斗.js:310–357,401–448` |
| 队长战后“不再提醒/组队确认”继续邀请 | `team.auto_invite=true`，只对 leader | `组队战斗.js:582–609,840–844` |
| 契灵求援→不公开→创建 | `qiling.create_room=true`，只对 `mode="leader"` | `契灵.js:433–472` |
| 契灵空位→好友/跨区最近组队→邀请 | `qiling.invite_friends=true`，只对 leader | `契灵.js:475–539` |
| 契灵战后默认邀请勾选/确认 | `qiling.auto_invite=true`，只对 leader | `契灵.js:615–640` |
| 接受游戏队伍邀请（不主动发送好友邀请） | `team.accept_invites=true`；`qiling.accept_invites=true`（成员） | `组队战斗.js:611–640`；`契灵.js:740–768` |
| 应用预设（改变式神/御魂队伍） | 对应任务 `preset_enabled=false`、`preset="1-1"`；live-check 开启也需显式 true | `core/taskConfig.js:78–82`；`tasks/预设阵容.js:286–355` |

Qiling `auto_summon=true`、`intermediate_compass=true`、技能 `upgrade_skill=true`、经验 `suppress_boost_reminder=true` 也按同样规则要求 live-check 显式启用。安全配置全部关闭这些资源/设置动作，示例新任务 `times=1`，每日地鬼关闭；次数可自由配置，live-check 不再缩减探索、个突、寮突目标。修改普通配置不会自动成为本轮实机授权记录。

### Deviations

下表是当前第四轮及其继承的相关限制；旧文件路径相对于只读 Auto.js 根目录，副本文件省略前缀时均位于 `src/yys/`。新增分支差异必须继续登记，不能用“安全”或“离线”默默删掉旧行为。

| 旧文件:行 | 旧行为 | 新行为 | 原因 / 状态 |
|---|---|---|---|
| `src/yys/组队战斗.js:804–884`；`地域鬼王.js:203,251,460,510`；`秘闻副本.js:138,212,342`；`英杰经验本.js:63,119`；`英杰技能本.js:74,130` | 部分入口/等待/退出无限轮询；组队挑战未生效没有统一上限 | 图边6次、转场/整任务期限、战斗期限；组队未生效最多6次，保留地鬼3/秘闻6/技能4/契灵4次 | 有界故障退出。未生效先重新识别再试，不立即失败。普通整任务默认3600000ms、单战300000ms，可显式调大。 |
| `src/yys/组队战斗.js:653–687`；`契灵.js:380–418` | 组队退出最长60秒；会按源 UI 循环退出 | 共享图导航，默认 wait_timeout_ms=30000；没有可识别场景则停止 | 统一导航所有权；超时不猜 BACK。 |
| `src/yys/组队战斗.js:804–835`；`契灵.js:803–818` | 启动可直接接管战斗/挑战页 | team 从已有房间或建房进入；Qiling 单人/队长初始 context 为选择页，已在挑战页会先返回选择；战斗中重启不自动接管 | 图 context 的恢复边界，避免把孤立结算归给新执行；本轮须按 LIVE_TEST 入口启动。 |
| `src/yys/组队战斗.js:582–640,840–844`；`契灵.js:615–640,740–768` | 默认邀请/接受不单独询问，leader 分支直接确认 | 新独立开关默认保留原行为；live-check 必须显式 opt-in；关闭但没有可信拒绝按钮则停止，不点击 | 新的显式社会动作约束；不会声称已发送拒绝响应。 |
| `src/yys/组队战斗.js:857–866,903–911`；`英杰经验本.js:226–240`；`英杰技能本.js:267–281` | 御魂满继续自动奉纳/清理 | 全局守卫停止，清魂流程未接入 | 延续已有项目资产边界，筛选和消耗策略未验收。**not ported**，不是 MaaPlus 缺陷。 |
| `src/yys/地域鬼王.js:44–59,556–558` | 先检查时间，单任务在06:00前停止，多任务跳过 | context 入地鬼首页后检查中国时间，统一结果 skipped，零挑战 | 场景已知后返回结果；最多额外导航，不消耗挑战次数。 |
| `src/yys/地域鬼王.js:571,609–621`；`tasks/预设阵容.js:150–176,286–355` | 地鬼预设10秒失败回退；预设关闭失败也可能继续 | 两轮预设尝试后按源回退；窗口关闭无法确认则停止；不使用地鬼专有10秒静默跳过 | 避免在预设覆盖层上按挑战；显式更严格，尚无现场证据。 |
| `src/tasks/血条标记.js:539–611`；`组队战斗.js:263–287`；`地域鬼王.js:400–420` | 血条/选卡可立即点，滚动主要靠固定等待 | 新活动目标/列表选项两次观察位置相差≤8px才点击；仍保留重试上限 | 避免ADB延迟带来的移动误点；不新增逐tick无条件血条扫描。 |
| `src/yys/组队战斗.js:878–882`；`英杰技能本.js:290–296`；`契灵.js:679–696` | 识别最终结算即增加计数，部分无跨帧去重 | 每局最终结果锁定，清到可识别返回页后计数；重复奖励继续清理但只计一次 | 避免重复截图/多结算页重复计数；返回无最终结算停止而不猜胜负。 |
| `src/yys/契灵.js:240–298,648–659` | 召唤购买页关闭后继续；捕获成功固定点三次 | 同样不购买；捕获每次都重认，标志消失即停点击 | 维持源资源策略，减少动画切页后的陈旧输入。 |
| `src/yys/契灵.js:437–472,568–610` | 首次即邀请；已加入者离队后15秒再确认邀请 | 每次队长开战前先最多等15秒，再三次确认空位并邀请；最多5次/好友跨区回退不变 | 合并首次等待与离队确认，可能较旧版首次邀请慢15秒；不改变收件人策略。 |
| `src/yys/契灵.js:433–539` | 创建/邀请失败尝试退出队伍和副本 | 可确认成功/无石/无目标会图退出；未知邀请/创建状态、识别超时保留现场并失败 | 不在未知覆盖层盲退；自动清理不能保证，见框架边界。 |
| `src/yys/英杰经验本.js:198–222`；`契灵.js:350–358,437–446` | 到挑战边界时插入 fosterScheduler | 不在本轮战斗脚本中插入寄养；独立 schedule 仍保留 | **not ported**：恢复上下文和收益记录未完成，不宣称等价。 |
| `src/yys/英杰经验本.js:165–177`；`英杰技能本.js:211–231` | 本周不再提醒、技能升级/重置自动操作 | 普通默认 true；安全 live 配置 false，升级弹窗停止；经验关闭抑制时只确认挑战、不勾选 | 显式设置动作保护；安全配置的差异是可见选择，不影响普通默认。技能结果返页中仍会处理必要升级弹窗，最终一场出现该弹窗也受同一开关控制。 |
| `src/yys/秘闻副本.js:342–411`；`地域鬼王.js:110–197` | 秘闻分享部分无限重试；地鬼二维码最多3次 | 两者统一最多3次二维码尝试及总期限，未返回则失败 | 两个流程仅分享QR奖励同构；不打开聊天/外部应用。 |
| `src/yys/秘闻副本.js:480–504`；`英杰经验本.js:279–285` | 加成开启失败各任务处理不一致，经验可继续挑战 | 配置非空加成必须确认开关完成，否则停止；硬中断不保证关加成 | 复用已有原生加成步骤，禁止假报加成成功。 |
| `src/yys/一键绘卷.js:194,209`；`core/taskManifest.js:17,26,31,37–42` | times=0 部分代表无限，部分跳过 | 严格正整数，全部有限执行；旧正数默认恢复；新增实际进攻/探索预算 | 有界资源预算。地鬼最多3目标；live-check 独立收紧。 |
| `src/yys/一键绘卷.js:248–269,291–306` | 固定20探索/30个突，票满结束；无新项目 max_attacks/max_battles 限制 | 默认20/30；允许TOML调整，探索不限制战斗场数，突破也不限制进攻场数 | times 为完成目标；失败和主动认输只记 attacks，不挤占目标胜场。 |
| `src/yys/一键绘卷.js:185,195,248–269`；`core/taskConfig.js:360` | 可选达摩探索/首次贪吃鬼，普通默认关闭；御魂满应急清理 | 只普通探索；没有YOLO/自动贪吃鬼选项，满仓仍停止 | **not ported**，原有 helper 不冒充可执行任务。 |
| `src/yys/一键绘卷.js:85–99,231–235,271–277,314–320,365–371` | 被顶后等待恢复并重跑当前整轮 | 全局恢复守卫保留；中断绘卷则失败，不自动重放已消耗资源的整轮；输出当前已完成阶段 | **not ported**：没有远端事务/安全重放证明。 |
| `src/yys/一键绘卷.js:288,339,383–413` | 阶段间固定sleep；休息期间Toast播报 | 跨场景由图判定；大休息保留分布，通过独立原生 script 的 `s.sleep`，不发Toast | PC运行方式改变；休息仍受全局守卫和取消控制，无 handler `time.sleep`。 |
| `src/yys/组队战斗.js:149,329,645`；`秘闻副本.js:64,308,550`；`契灵.js:650,702`；`src/tasks/预设阵容.js:194–195,238,255,298,307` | 多个短转场/战后等待随机化，契灵10%概率多休息 | 短等待使用有界固定稳定窗口（如800/1000/1500ms）和重新识别；契灵不额外做10%短休息；绘卷大休息随机分布完整保留 | 降低离线状态机的不确定性，保证动态坐标重新观察；不是声称复现全部旧随机时序。 |
| `src/yys/一键每日.js` 调用地鬼；`core/taskConfig.js:342` | 地鬼默认开且每天可随其他战斗执行 | 普通 daily 默认恢复 true；live-check daily 仍拒绝含战斗队列，要求逐任务小次数验收；中断地鬼日志拒绝自动重放 | 沿用已有每日安全验收/持久化规则，明确新增风险项。 |
| `src/yys/秘闻副本.js:536–552` | 只在 竞速结算/通用达摩奖励 计数；未出现则不计数，继续点挑战，连续未计数 6 次停止 | 战斗中见到胜利结算（中间结算）后回到挑战页即按胜利计数；仍没有任何胜利画面才报错 | 2026-11-13 实机：秘闻首次通关只有胜利画面，随即回到挑战页，旧版会少计且重复挑战下一层。 |
| `src/yys/契灵.js:38–69` | 平安京/逢魔之原 左右切图按钮识别当前地图，点目标位 | 新版契灵之境（2026-11-13 实机）：没有切图按钮，地域在「地域」面板切换；OCR 读目标头像下的「×N」，N>0 点目标进结契页，N=0 时「探查」（6 体力/场，胜利有概率发现）直到发现目标或战败；逢魔之原目标明确停止 | 游戏改版。已验证账号只解锁平安京，逢魔之原入口与「地域」面板切换 **not ported** |
| `src/yys/契灵.js`（无对应） | 目标未出现时用鸣契石「全部召唤/鸣契召唤」 | 用探查代替召唤找目标，已取消额外探查次数上限；旧召唤分支保留（`auto_summon`） | 新玩法；探查消耗体力而不是鸣契石 |
| `src/yys/契灵.js:655–700` | 低级罗盘停滞 15 秒后自动点中级罗盘，默认开 | `intermediate_compass` 默认 false：不点任何罗盘，式盘按游戏内「结契设置」；显式 true 恢复旧行为 | 用户 2026-11-13 决定 |
| `src/tasks/商店购买.js:107–123` | 点礼包屋最多 3 次、间隔 5 秒，找不到日常页签即失败 | 点一次礼包屋，之后只滑动右侧页签列表直到看到日常（受导航超时约束） | 2026-11-13 实机：活动页签把日常挤出可见区 |
| `src/yys/一键每日.js:810–850` | 插画下载弹窗：勾选 30 天不再提示后点下载 | 全局守卫 `插画下载`：勾选一次后点取消，从不下载 | 用户 2026-11-13 决定 |
| `src/yys/六道椒图.js`（主循环/插队寄养） | 阻塞式子函数循环；整轮结算后可插队寄养 | 每 tick 一步按旧优先级派发；新增 `stuck_timeout_ms`（5 分钟无动作停止）；不插队寄养（寄养仍是独立定时任务） | 框架模型；插队需跨任务恢复，未移植 |
| `src/tasks/监听游戏异常.js` 弹窗与六道 | 六道自己处理「不再提醒」：购买万相赐福 → 取消，其余 → 确定 | 通用弹窗守卫在六道中不处理，交给六道自身步骤 | 2026-11-13 实机：通用守卫会对购买万相赐福点确定 |
| `src/yys/六道椒图.js:1112–1143`（柔风计数） | 只按事件累计柔风等级，不足 4 级直接放弃试炼 | 首领界面计数不足 4 级时先进备战读真实等级再决定 | 2026-11-14 实机：计数 1 级而实际 5 级，旧版会放弃一局能打的首领 |

历史 Round 1–3 中列出的签到/事务/悬赏/商店/寄养子集限制仍有效，未借本轮解除庭院事务一键完成禁令。上表不把这些已明示的未移植分支改称完整移植。

### 未实机见过的标识与资源

`副本组队`、`地域鬼王`、`秘闻副本`、`契灵`、`英杰经验本`、`英杰技能本`、`预设阵容` 全组，以及 `个人突破/血条`、派生 BloodUI 和 DiguiUI 卡片 ROI，均 **unverified live positives**。代码在 `ui/__init__.py`、`routes/dungeons.py`、`routes/team.py`、相关共享步骤有 UNVERIFIED 注释。新增 TEAM_*、DIGUI_*、SECRET_SELECT/STORY、HERO_*、CONTRACT_*、PRESET 场景均未经现场确认。

旧资源已在生成 UI 中：没有缺失的本轮运行时 locator，无须手改生成文件；好友位仍是 CLICK_AREAS。迁移报告原有9缺图/region0警告保留，没有捏造替代图。原生回归发现共享“确认退出”会命中已审阅探索退出图，已让原探索联合标识优先；保留原夹具断言，未放宽阈值。没有新增截图或合成“实机夹具”。

### 本轮触及文件状态

下列新/修改实现全部 `ported+offline-only`；测试/文档不代表 live-verified。其余生成 UI 和图像未改。

| 文件 | 状态 / 职责 |
|---|---|
| `yys/settings.py`, `tasks.py`, `cli.py`, `diagnostics.py`, `daily.py`, `scroll.py` | ported+offline-only：严格设置/显式键、唯一注册表、命令计数、live预算/阶段证据、每日及绘卷队列 |
| `yys/navigation.py`, `routes/daily.py`, `routes/dungeons.py`, `routes/team.py` | ported+offline-only：所有新入口/退出图边、稳定观察、受配置保护的建房导航 |
| `yys/guards.py`, `team_guards.py` | ported+offline-only：任务专属社会弹窗全局守卫，保留原世界守卫，御魂满停止 |
| `yys/flows/dungeon.py`, `dungeon_hooks.py`, `digui.py`, `team.py`, `qiling.py` | ported+offline-only：小脚本仅玩法选择/循环，明确共享经验/技能生命周期与各自差异 |
| `yys/steps/observed.py`, `dungeon_battle.py`, `dungeon_setup.py`, `digui_selection.py`, `team_invite.py`, `qiling.py`, `qiling_team.py`, `preset.py`, `marking.py`, `share_reward.py` | ported+offline-only：有界转场、稳定识别、单战计数、召唤/邀请/预设/标记等共享子流程 |
| `yys/decisions/dungeons.py`, `decisions/marking.py`, `ui/digui.py`, `ui/__init__.py` | ported+offline-only：纯策略、几何、派生只读ROI和未验证标识清单 |
| `yys/handlers/raid.py`, `handlers/raid.py`, `steps/raid_battle.py` | ported+offline-only（新增部分）：预设/标记；状态数据移出 handler，旧 auto 保级策略未改变 |
| `yys/handlers/exploration.py`, `exploration/state.py`, `exploration/search_flow.py` | ported+offline-only（新增部分）：绘卷票满停止、状态数据/搜索步骤移出 handler（188行）；原移动怪/未入战重试不变 |
| `tests/test_dungeon_{flows,decisions,shared,queue,social,boundaries}.py` | ported+offline-only 验证：每任务真实App假设备、穷举纯策略、队列、敏感路径、稳定/重试、去重 |
| `tests/test_navigation.py`, `tests/test_round3_flows.py` | ported+offline-only 验证更新：移除“契灵未注册/地鬼stub”的过时断言，保留旧行为断言 |
| `config.example.toml`, `config.live.toml`, `tools/porting_inventory.py` | ported+offline-only：中文选项、普通旧默认与安全显式关闭值、逐文件状态生成 |
| `README.md`, `docs/PORTING.md`, `VERIFICATION.md`, `FRAMEWORK_GAPS.md`, `LIVE_TEST.md`, `ROUND4_TEST_OUTPUT.txt` | 本轮交付文档/离线证据，全部未实机验收 |

详见 验证记录（`VERIFICATION.md`，已删除） 和 [下一轮实机计划](LIVE_TEST.md)。

## Round 3 — 2026-11-12

本轮**部分移植，实机验收中止**。庭院事务批量完成造成禁止的召唤及其他资源操作，不能标记整体通过；详细证据见 [LIVE_TEST](LIVE_TEST.md#round-3--2026-11-12)。下表为最终分支状态，优先于后面的历史记录。文末逐文件清单由 `tools/porting_inventory.py` 生成，包含所有旧任务、配置和核心模块；资源转换不等于玩法移植。

| 来源 / 子流程 | 最终状态 | 实现及未覆盖行为 |
|---|---|---|
| 一键每日 / getDailyRestartState / goNextDailyFlow | ported+offline-only | `daily.py` 普通 App handle 顺序队列、TOML 开关/顺序、逐项持久化结果、中国日期恢复；完成项不重复。中断的资源流程保守停止待核对，不能保证远端恰好执行一次。 |
| 每日一签/签到 | ported+offline-only（子集）；独立入口 not ported | `flows/claims.py` 精确 OCR 免费行与同行按钮；召唤/喂养/集体任务行被拒绝。没有可证明的独立签到入口和完整抽签交互；未见到目标行会跳过。 |
| 领取邮箱 | ported+live-verified（无可领取分支）；领取链 ported+offline-only | `flows/claims.py` 领取、确认、奖励、返回；从不已读或删除，不启用插画设置。新 mail close ROI 实机通过。 |
| 庭院事务 | 完整批量流程 not ported（已禁用）；已有奖励关闭 ported+live-verified | `flows/agency.py` 检查/关闭现有摘要。旧 完成 标志不足以证明免费安全，事故后完全禁止一键完成；其他免费行待逐项识别，不能将事故中自动签到视作验收。 |
| 庭院加成补给/永久勾玉卡 | ported+offline-only（免费行子集） | `FreeRowFlow` 独立任务；精确行名白名单，无 buff 切换。未识别时跳过。 |
| 分享蓝票/截图分享 | ported+offline-only | `flows/rewards.py` 图鉴→绘卷→游戏内微信二维码、关闭、奖励、返回；不发送给联系人。已显示截图分享由奖励脚本关闭。 |
| 羁绊提升 | ported+offline-only（已有弹窗） | 独立 `bond` 任务；只处理已有奖励弹窗。 |
| 吉闻祝福 | not ported | 旧流程填写并提交文字；no-chat 边界下未实现发送逻辑，返回明确 skipped。 |
| 插画/下载/启用 | 已有奖励弹窗 ported+offline-only；下载/启用 not ported | `illustration` 只处理已有截图分享/奖励，启用会改设置故不点击；下载与引导弹窗无新证据。 |
| 花合战 | ported+offline-only | 独立任务页与全部领取，只处理免费任务奖励，不买花札。 |
| 商店购买 / shopGift | ported+offline-only | 源是免费登录礼包；只读不按即时领取，非只读领奖流程已实现；无实机商店证据。 |
| 每周商店 | ported+offline-only | 特殊/勋章/友情/功勋产品顺序，明确货币按钮、全买、购买、结果；确认前日志，结果不明不重买；只读弹窗取消有 fake-App 测试。 |
| 每日调用探索 | ported+offline-only（队列集成）；探索小怪 ported+live-verified | 复用原注册任务。R1 删除私有 navigator，使用同一 `app.navigator`；R2 追加两次尝试/一胜，未见 BOSS/宝箱，未放宽上限。未入战退出修复仅离线回归。 |
| 每日调用地域鬼王 | not ported（明确排除） | 独立 `digui` stub，默认关闭；启用会记录 not ported。 |
| 悬赏发现/已持有目标/选址/领奖 | ported+offline-only | `flows/bounty.py` 多结果卡片/进度关联、碎片优先秘闻、上下滚动；`flows/bounty.py` 原生观察。实际入口未到达。 |
| 悬赏战斗/每日调用 | ported+offline-only | `flows/bounty.py` 四状态，`flows/bounty.py` 复用准备/自动/结算，碎片每目标 2、秘闻 6，另受整个运行总进攻 cap 限制；实机 0 战。 |
| 新悬赏接受、现世/未解锁线索、完整跨视口追踪 | not ported | 只有免费接受的纯策略谓词，无运行时接受按钮路径；`owned_only=false` 被拒绝。现世/线索停止，不猜退出；当前以视口+x位置记目标，不宣称旧完整追踪等价。 |
| 寄养好友选择/放入 | ported+offline-only | `flows/foster.py` 好友/跨区列表、有界扫描、源排序和直接高收益命中、重定位并复核卡片；只读确认前取消，普通模式 intent 在确认前持久化。候补/成功分支未实机验证。 |
| 寄养失效卡/失败重新扫描 | not ported | 当前确认失败即停止；源失效卡重试尚未实现，避免重复未知结果。 |
| 识别寄养时间 | ported+offline-only | `JOCR` 原生模型，两读严格解析/差值检查；合成中文图原生识别测试通过，无实机倒计时图。 |
| fosterScheduler | ported+offline-only | `handle.at()` / `after()` 和 `.maaplus/state/foster.json` UTC 截止时间；重启保留，进程运行期间调度，无自建线程/系统计划任务。 |

MaaPlus 支持这些普通任务、队列和 timer，不需要巨型 handler 或框架修改。所有内部退出/重定位使用 App 的共享 GraphNavigator。`Flow` 对绑定的生成器方法调用原生 `script(self.run)`，保留原生等待、超时、guards 与 tick 图像缓存。小纯决策模块离线测试，购买/寄养确认和日程有持久化回归。所有旧引用项目保持只读；无提交。

## Round 2 — 2026-11-12

第二轮已登记 `personal`、`guild`、`exploration`，与第一轮共用 guards、原生识别、结算、准备和 GraphNavigator。以下为当前状态；后面的第一轮记录保留历史背景，数量与范围冲突以本节为准。实机结果为个突 1 胜、寮突 1 胜、第二十八章困难 3 场小怪胜利后达到预算退出，未完成章节。详见 [LIVE_TEST Round 2](LIVE_TEST.md#round-2--2026-11-12)。

| Auto.js 来源 | 新模块与行为 |
|---|---|
| `个突新.js`、`个人突破.json` | `handlers/raid.py` 纯九格策略；`handlers/raid.py` 按格限定识别 ROI；`handlers/raid.py` 只执行选敌、战斗、结算、刷新。每目标普通失败三次跳过，重复结算不多计。 |
| 个突刷新 / 保级 / 降级 | `state.py` 把五分钟刷新截止时间原子写入 `.maaplus/state/personal.json`，确认刷新前写入，进程中断最多造成保守多等；不写配置。策略 `auto/off/keep/drop`，默认 auto（同旧版「是否保级」默认开启）：每个棋盘用 jb55–jb60 模板计数，≥4 个同级才算，优先级 57/58→keep、56/55→普通、59/60→drop、都不足→普通；刷新或九胜自动换盘后重新识别（旧版只在手动刷新后重识别，此处有意放宽）。keep 剩第九格时先故意输四次，再正式攻击，正式失败六次刷新；drop 故意输九次后刷新。 |
| `寮突.js` | 同一执行器复用战斗/结算；独立八格视口策略：失败立即跳过、扫描到已破则结束、全失败则滑动，最多四次滑动；没有个人刷新、保级或降级。 |
| `进入突破界面.js` | GraphNavigator：Explore → 结界突破 → 个人 / 阴阳寮标签，两个突破页均可返回 Explore。旧代码中的阴阳寮是突破页标签；没有猜测庭院寮大厅捷径。 |
| `探索新.js`、`探索核心.js` | `handlers/exploration.py` 编排；`exploration/state.py` 章节入口，`search.py` 找怪/滑动，`battle.py` 准备/自动/计数，`chest.py` 奖励，`exit.py` 退出决策；实际跨场景动作由 GraphNavigator 执行。 |
| `探索添加狗粮.js` | `exploration/fodder.py` 分阶段选择 N 卡 / 素材、原生多结果按卡片区域长按 900ms、候选满则确认；十轮候选或滑动耗尽则关闭并重新锁队伍。默认关闭，只有离线验证，live-check 拒绝开启。 |
| `探索贪吃鬼.js` | `exploration/glutton.py` 移植进食核心，独立枚举、上下文限定确认、关闭小屋后检测覆盖按钮消失。仅离线 helper，未登记任务；御魂页进出图导航和御魂满自动触发尚未接入。普通探索御魂满仍停止。 |
| `从探索回庭院` | 复用 Explore → Courtyard 已验证边；章节地图退出经确认框、章节页、列表，不盲按 Android BACK。 |

有意差异：需要刷新但冷却未到时返回原因而不阻塞五分钟。普通进攻按目标胜场运行，失败和主动认输不消耗目标胜场。探索 `times` 按 BOSS 胜利计章，已取消 `max_battles` 和 `max_entries` 两项额外次数上限；提前结束时报告实际完成章数及原因。章节配置目前支持源模板中的 1 / 28，已打开的章节页或地图沿用当前章节及难度，不擅自切换普通/困难。宝箱奖励不计战斗胜利，找怪四次滑动后小退，未达到目标时重新进入章节。

五个新登记场景（个人、寮突、章节挑战页、章节地图、退出确认）均有实机截图证据；没有为未见过的贪吃鬼入口添加场景。具体场景优先于共用 Explore buff 标志。个突对手弹窗遮挡达摩标识导致首次 SELECT 超时，现由明确 SELECT 状态和进攻按钮识别驱动，未调宽阈值，重试通过。

纯决策枚举状态穷举、失败计数/策略边界、原生矩阵各格识别、三个带导航和守卫的 fake-device 端到端流程，以及真实截图识别均通过。个人失败图使用源寮突失败印章，真实个人失败正例尚缺；保级/降级、刷新、寮突不可用/翻页、探索 BOSS/宝箱/滑动/换粮只经离线测试。血条标记、预设队伍仍未移植，YOLO/探索达摩明确排除。没有把这些限制记成框架缺陷。

Fixture 原 140 PNG / 172.49 MiB 降为 30 张实际断言的标注 PNG / 16.80 MiB，包含本轮新证据；原始材料归档至忽略的 `.maaplus/captures/`。区域断言保留原点并转换 ROI/box，场景及跨场景负例保留全图。`config.live.toml` 保留在版本管理范围，README 给出使用方式。本轮未提交。

## 2026-11-12 实机复核更新

本次是第一轮任务的实机验收与审查修复，不是第二轮新玩法开发。MuMu 腾讯渠道服 `com.tencent.tmgp.yys.zqb`，1280×720；单人觉醒（火麒麟十层）1 次、单人副本（同一觉醒页）1 次、业原火痴之阵 1 次、御灵暗白藏主三层 3 次全部完成。庭院/探索及三条选择、挑战、返回路线验证；最终停在庭院。详见 [LIVE_TEST](LIVE_TEST.md)。

- 有 serial 时跳过 Toolkit discovery，使用配置/PATH 的 adb 和 `maa.define` 默认方法掩码；只有无地址时发现设备，错误提示说明别名可能属于同一模拟器。空包名只读检测前台，明确支持腾讯渠道。
- `BattleHandler.__call__` 只负责恢复状态、期限、结算拦截和阶段分派；每阶段小方法保持计数语义。增加全包 literal locator/任务 key tuple 静态测试。
- `yys capture` 保存原生截图；`inspect` 支持实机和纯 PNG、可看 `LiveUI` 手工覆写；`goto` 每次只发一个 GraphNavigator 动作并保存前后图。live 命令有 OS 进程互斥锁。
- 旧返回庭院模板命中相邻控件，实机覆写为限定 ROI 的返回箭头。业原火改用独有标题代替共用且可能被遮挡的式神录；御灵场景使用标题与挑战按钮联合确认；觉醒标题先于通用按钮。业原火返回边实际直达探索。
- 御灵三层旧图色模板漏检（设置成功但 CONFIGURE 超时，未开战）；换为已选三层标签模板，之后 1+2 场通过。新模板独立存 `resource/image/live/`，覆写位于 `yys/ui/live.py` / `yys/ui/__init__.py`，生成文件和迁移可重现输出不改。
- 单人副本不请求虚构的 SOLO 导航：已经在受支持的具体挑战页即可执行；不在页时显式失败。仍无自动入场/跨任务恢复能力。
- 增加特定“狮歌粤韵”推广页的标题+关闭按钮双重确认，仅能关闭该已观察弹窗，没有泛用红叉策略。
- 26 张人工标注 FixtureSet PNG、256 个 hit/box 期望经真实 MaaFramework 验证。140 张原始阶段/转场截图留作证据；只有标注集合视为稳定 golden cases。

觉醒十层、痴之阵的实际选中在本次截图人工确认，运行时代码仍仅确认页面；尚未加入这两种选中状态 locator。准备按钮（已锁队伍自动进入）、御灵其他层/御灵、其他单人页、其他庭院主题、恢复/登录/被顶/网络/邀请/加成未做 live 验证；离线结果不能替代这些场景验收。下面的旧迁移表保留第一轮离线实现背景，冲突处以上述实机更新为准。


第一轮完成基础设施及单人战斗链。所有旧 JSON 和图片先迁移，**有 locator 不代表有对应玩法**。第二轮是个人突破、寮突、探索；第三轮是一键每日及子流程、悬赏封印、寄养；YOLO、六道、契灵、狭间暗域、活动等不在三轮范围内。

## 按 MaaPlus 设计重新划分

| 旧设计 | 本轮实现与语义 |
|---|---|
| findImg/JSON | `UI` 子类命名 `JTemplateMatch`，`[x1,y1,x2,y2] → (x,y,w,h)`，默认全屏 1280×720；图片相对 resource/image。 |
| clickRegion | 同模块 `CLICK_AREAS` 保存转换后的矩形；`yys.ui.click` 先 match，再 `tick.click_area`，禁止直接点识别标志代替按钮。 |
| isColor | `LegacyColorTemplate` 原生 custom locator，先 TemplateMatch，再按旧 game.js 复核模板首像素在命中点 10×10 范围内是否出现，或网格采样达到 colorMatchRatio。不是整个 ROI 的颜色存在判断，因此未使用不等价的固定 JAnd/JColorMatch。原生模板匹配算法和 Auto.js 分数分布仍可能不同。 |
| findMCs / matchMCs | `LegacyMultiColor`；RGB 参数转 BGR 比较，逐通道容差，允许负偏移但不允许 NumPy 负索引绕回。find 返回原项目 25×25 anchor box；带 max/macMax 的配置复制截图、做旧式黑遮罩并返回原生多结果。模板名在此只是日志标签。 |
| ocrFind | 转换器支持原生 `JOCR`，转义文本作包含匹配；该函数旧 region **已经是 xywh**，不二次转换。44 个 JSON 没有 OCR locator。运行时动态 OCR（寄养时间等）留第三轮；没有打包 OCR 模型。阈值和 ML Kit/Paddle 文字结果不等价。 |
| extends | 递归合并同一 JSON 中父定义，检查循环；保留原始 DATA。 |
| 结算 v2 | 解析 defaults、profiles、imageTemplates、colorPatterns、aliases、groups。47 种结算动作逐一测试。失败优先，每 tick 只点一个区域；exitGuards 同屏时暂停结算点击。 |
| while/sleep 战斗循环 | `BattleHandler` 显式 Phase 和分阶段方法；setup/buffs 是独立 `@script`。准备/自动战斗为带稳定时间的组合 step。使用任务总超时、阶段超时和脚本 timeout；不在 handler 内 sleep。 |
| 各任务顶部异常检查 | `register_guards` 一次注册，优先级：尺寸 2000、致命 1000、恢复 900、协作 800、普通弹窗 700。modal guard cadence/cooldown=0 是有意的：不能在它跳过检查期间把遮挡页交给任务；交互延时和 max_consecutive 限制重复点击。长时间恢复由脚本和 recovery_timeout 限制。 |
| monitor/login/restart | 没有监控线程。瞬时联网屏 HANDLED；回原战斗 HANDLED；恢复庭院 INVALIDATE 并清理未完成场次状态，再导航；被顶默认 ABORT。 |
| 分散返回庭院/入场代码 | `GraphNavigator` 9 个已登记稳定场景；庭院↔探索，再到御魂选择/业原火、御灵选择/挑战、觉醒塔/挑战。更具体标识先检测。战斗、准备、结算不是导航场景。其余 enum 是 TODO，未注册任何猜测路线。 |
| Android storage/taskConfig | 严格 dataclass/TOML，未知字段、错误类型、非法范围直接报错。默认低次数，不沿用 520 次；times=0 不再静默跳过，而是配置错误。 |
| taskRegistry/fosterScheduler | `yys.tasks.REGISTRY` 同时供 list/run 和 app 注册，当前只 submit 用户选定任务。第二/三轮复用优先级、submit/every/at，未提前实现寄养。 |
| 人性化动作 | point.random、timing.random；自定义小弯曲贝塞尔 + smoothstep，取旧 actions.js 的方向与幅度设计，端点精确。没有旧随机长按/微滑，以免点错控件；disableGesture 已保留在 METADATA，所有点击均短按。 |

## 有意差异及尚未实现

- **单人副本是手动入场任务**：旧 单人战斗.js 明说“只负责循环挑战和结算”。没有任意副本的自动入场依据，Scene.SOLO 无自动入口/出口，也不返回 YIELD；强制恢复到庭院后它将明确导航失败，不能假装回到原副本。
- 业原火、御灵、觉醒结束停在确认过的挑战页，下一任务通过导航图退回枢纽；不在 handler 尾部额外跑退出循环。可抢占点仅在已清完结算的挑战页，下次恢复会重新配置并确认锁队伍。
- 每局只在成功结算后**再次看到挑战页**时加一；旧单人副本在第一个最终结算退出时加一。现在不会把残留/孤立奖励、多次重复结算、失败后的达摩页当新胜利。未见最终成功的场次不猜胜利。
- 失去挑战点击或没有门票时，不重复发起五次挑战并猜测“门票没了”；STARTING 到期以识别/跳转超时失败。
- 御灵仍选白藏主，层数使用原 JSON 的多点选中颜色作确认。旧 JS 快速点击两次后直接假定成功；本轮也点两次，但要求选中标志出现。
- 觉醒两次滑动后点击层数，业原火点击阵法；旧数据缺少对应选中标识，因此只能确认仍在目标页。这两项尚不能可靠证明选中了正确选项。
- 本轮用当前队伍，**预设阵容应用未启用**，保留识别资源并列第二轮共用流程。御魂满默认停止而非自动清理；不会奉纳/删除御魂。自动清理策略留后续明确需求，不能归为已移植。
- 普通弹窗只处理有业务依据的自选御魂关闭、藏品获得、网络结算失败确认、不再提醒。没有“见到任何红叉就点”的全局策略。未知弹窗交给超时，禁止吞掉业务失败结算。
- 维护守卫遵循旧源函数的中国时间周三 07:00..09:00 + 服务器断开条件（旧日志写 07:30，与函数不一致，以函数为准）。窗口外的维护界面无模板，不能声称能自动识别所有维护。
- 失败结算的关加成路径已验证；硬 ABORT/失去设备/进程终止不保证关闭，见 FRAMEWORK_GAPS。腾讯渠道包名已实机检测；关闭/启动 API 的渠道服行为仍仅离线验证。

## 早期 MaaYYS 参考核对

参考只读目录中的 UI、multi_color.py、recognition.py、navigation 和 swipes；不复制其 handler/恢复结构。以下以 Auto.js 当前文件为准：

| 项目 | 早期 MaaYYS | 当前来源 / 本轮决定 |
|---|---|---|
| 通用胜利 ROI | battle_result.VICTORY=(292,42,736,396) | 结算.json profile=(40,18,1206,486)，并保留 isColor；不沿用旧 ROI。 |
| 单人统计 ROI | STATS=(7,1,448,711) | 单人副本结算=(20,21,435,646)；探索统计另有自己的 ROI，不能混用。 |
| 御灵选中层 | 单一 JColorMatch 颜色范围 | 原 JSON 的 firstColor + 10 个偏移点，全部保留为 custom locator。 |
| 图色命中 | helper match_locator，绕开 tick 缓存 | 注册到 Resource，经 tick.match，原生测试验证命名、缓存、多结果。 |
| 业原火挑战 | CHALLENGE_AREA=(1051,590,97,83) | 与原 clickRegion 转换一致，作为迁移复核，不直接借用代码。 |
| 御灵白藏主/层数 | BAIZANGZHU_AREA=(412,107,208,307)，三层区域 | 与原配置一致；navigation/setup 读取生成数据。 |
| 滑动拟合 | 专门的 MuMu 手势拟合参数 | 不是 Auto.js 的参数，未照搬；使用当前 actions.js 的小幅曲线设计。 |

## 迁移和验证证据

输入实际为 **656 BMP + 8 PNG**，不是只有 656 个文件。所有 664 张图片转/存为 PNG，44 JSON 生成 982 locators（785 TemplateMatch、75 颜色复核 Custom、122 MultiColor Custom）。原键和源文件可由生成模块/报告追溯，源资源 SHA-256 在 MIGRATION_REPORT.json。9 条缺图引用、region0 警告和非图片项均在报告中。

`副本组队/最近好友位1,2` 经调用点核对只是随机点击区域，保存在 CLICK_AREAS/DATA；不是缺图，不伪造 recognition。转换器对未知 template/region 形状报错并列 skip；其他非识别参数保留 DATA 并列 data_entries，不静默丢弃。

测试既包含真实 MaaPlus scheduler + 脚本化 fake device，也包含真实 MaaFramework + 自定义内存 controller 的模板/颜色识别。所有连接到 AdbController/Toolkit.find_adb_devices 的意外路径会被测试禁止。每个 fake tick 最多一个动作、动作后不能继续取新识别，重复 locator 只调用一次 runtime。

**不能离线验证**：真实游戏模板误检/漏检率、主题/缩放/遮挡/动画变化、截图色彩与亮度、真实游戏资源版本、选中层数和阵法的语义、加成剩余时间耗尽、网络对话跳转、无标识的登录后页面、恢复后回到原战斗、所有庭院皮肤的灯笼、手游渠道包 app lifecycle、御灵/觉醒各难度实际可挑战性。合成截图证明调用和算法边界，不代表游戏验收。

## 逐文件映射

下表由 `uv run python tools/porting_inventory.py` 从只读源目录逐文件枚举，手工维护规则；未实现的玩法没有被 import 或注册。config 表的“资源已迁移”仅指识别资产。

<!-- inventory -->

| 旧文件 | 新模块 / 计划 |
|---|---|
| `src/yys/LBS现世.js` | ported+offline-only: round5/* + handlers/activities.py；边界见Round 5 Deviations |
| `src/yys/一键每日.js` | ported+offline-only: yys/daily.py + flows/*；普通 App 任务顺序队列、逐项结果、恢复；各子流程限制见 Round 3 表 |
| `src/yys/一键绘卷.js` | ported+offline-only: scroll.py，复用探索/个突/寮突 App tasks；YOLO/自动贪吃鬼/被顶重放未移植 |
| `src/yys/业原火.js` | ported+live-verified（有限路径）: yys/handlers/battle.py + yys/steps/setup.py (sougenbi) |
| `src/yys/个突新.js` | ported+live-verified（有限路径）: yys/handlers/raid.py + handlers/raid.py + handlers/raid.py + state.py |
| `src/yys/六道椒图.js` | ported+live-verified（5局「极」）：yys/liudao/* + handlers/liudao.py + decisions/liudao.py；未验证分支见LIVE_TEST |
| `src/yys/六道觉.js` | ported+offline-only: decisions/liudao_jue.py + liudao/jue_{state,screens}.py + handlers/liudao_jue.py；实际金币/技能读数失败停止；寄养/卡住重启未移植 |
| `src/yys/单人战斗.js` | ported+live-verified（有限路径）: yys/handlers/battle.py + yys/tasks.py (solo) |
| `src/yys/地域鬼王.js` | ported+offline-only: flows/digui.py + steps/digui_selection.py + ui/digui.py；daily 默认启用，边界见 Deviations |
| `src/yys/契灵.js` | ported+offline-only: flows/qiling.py + flows/qiling.py + qiling_team.py；单人/队长/队友、召唤、捕获；插队未移植 |
| `src/yys/寮突.js` | ported+live-verified（有限路径）: yys/handlers/raid.py:guild + handlers/raid.py（独立八格视口） |
| `src/yys/对弈竞猜.js` | not ported (external network + betting; user decision) |
| `src/yys/御灵.js` | ported+live-verified（有限路径）: yys/handlers/battle.py + yys/steps/setup.py (spirit) |
| `src/yys/探查.js` | ported+offline-only: round5/* + handlers/activities.py；边界见Round 5 Deviations |
| `src/yys/探索新.js` | ported+live-verified（有限路径）: yys/handlers/exploration.py + exploration/* |
| `src/yys/探索核心.js` | ported+live-verified（有限路径）: yys/exploration/{search,battle,chest,exit,entry}.py + handlers/exploration.py |
| `src/yys/探索达摩.js` | not ported（YOLO/探索达摩明确排除） |
| `src/yys/斗技.js` | ported+offline-only: round5/* + handlers/activities.py；边界见Round 5 Deviations |
| `src/yys/活动.js` | ported+offline-only: round5/* + handlers/activities.py；边界见Round 5 Deviations |
| `src/yys/活动二阶段.js` | ported+offline-only: round5/*；disabled by default，活动专用/可能过期，旧首领资源缺失 |
| `src/yys/测试.js` | not ported（旧临时调试入口不迁移） |
| `src/yys/狭间暗域.js` | ported+offline-only: handlers/dark_domain.py（规则、状态和执行）；默认12实际进攻预算，6/4/2配额和可选蛇魔 |
| `src/yys/百鬼夜行.js` | ported+offline-only: round5/* + handlers/activities.py；边界见Round 5 Deviations |
| `src/yys/秘闻副本.js` | ported+offline-only: flows/dungeon.py + dungeon_hooks.py；挑战、剧情、标记、预设、可选分享 |
| `src/yys/组队战斗.js` | ported+offline-only: flows/team.py + routes/team.py + flows/team.py + team_guards.py；清理御魂未移植 |
| `src/yys/自动道馆.js` | ported+offline-only: round5/* + handlers/activities.py；边界见Round 5 Deviations |
| `src/yys/英杰技能本.js` | ported+offline-only: flows/dungeon.py + dungeon_hooks.py；升级/重置默认开启；清理御魂未移植 |
| `src/yys/英杰经验本.js` | ported+offline-only: flows/dungeon.py + dungeon_hooks.py；清理御魂、寄养插队未移植 |
| `src/yys/觉醒副本.js` | ported+live-verified（有限路径）: yys/handlers/battle.py + yys/steps/setup.py (awakening) |
| `src/yys/超鬼王.js` | ported+offline-only: round5/* + handlers/activities.py；边界见Round 5 Deviations |
| `src/yys/黄金之河.js` | ported+offline-only: round5/*；disabled by default，活动专用/可能过期 |
| `src/tasks/从探索回庭院.js` | ported+live-verified（有限路径）: yys/navigation.py |
| `src/tasks/准备.js` | ported+offline-only: yys/steps/common.py:prepare_step |
| `src/tasks/刷新庭院位置.js` | not ported（源借进出寮刷新位置；尚无必要证据，不盲目导航） |
| `src/tasks/加成开关.js` | ported+offline-only: yys/steps/buffs.py |
| `src/tasks/加成管理.js` | ported+offline-only: yys/steps/buffs.py |
| `src/tasks/商店购买.js` | ported+offline-only: flows/shop.py:GiftFlow（源是登录礼包）；运行时直接领取免费礼包；未进入实机商店 |
| `src/tasks/奉纳御魂.js` | not ported（消耗资产的清理流程未实现） |
| `src/tasks/寄养.js` | ported+offline-only: flows/foster.py + flows/foster.py；好友/跨区扫描、排序、放入、持久化；失效卡重扫未移植，实机未进入 |
| `src/tasks/庭院事务.js` | not ported（完整批量完成被禁用：Round 3 导致禁止的召唤/喂养）；检查/关闭现有奖励已 live-verified，独立免费行只 offline-only |
| `src/tasks/御魂副本清御魂.js` | not ported（同上；不执行奉纳） |
| `src/tasks/悬赏协作.js` | ported+offline-only: yys/guards.py:invitation_guard（无推送） |
| `src/tasks/悬赏封印.js` | ported+offline-only（已持有勾玉悬赏发现/选址/碎片和秘闻战斗子集）：flows/bounty.py（发现、选址和执行）；新接受/现世/线索未移植 |
| `src/tasks/手动清理御魂.js` | not ported（独立清理玩法不在三轮范围） |
| `src/tasks/抽厕纸.js` | not ported（召唤不在授权范围） |
| `src/tasks/探索添加狗粮.js` | ported+offline-only（核心 helper）: yys/exploration/fodder.py（默认关闭，仅离线测试） |
| `src/tasks/探索贪吃鬼.js` | ported+offline-only（核心 helper）: yys/exploration/glutton.py（进食核心离线 helper；无自动入口/清仓触发） |
| `src/tasks/检测在庭院.js` | ported+live-verified（有限路径）: yys/navigation.py（灯笼识别） |
| `src/tasks/每周商店.js` | ported+offline-only: flows/shop.py:WeeklyShopFlow + flows/shop.py；购买意图日志防重复；未实机打开弹窗 |
| `src/tasks/清理御魂.js` | not ported（本轮御魂满停止；自动清理不在三轮玩法范围内，需独立策略） |
| `src/tasks/监听游戏异常.js` | ported+offline-only: yys/guards.py + yys/recovery.py（去除通知推送） |
| `src/tasks/结算.js` | ported+live-verified（有限路径）: yys/steps/settlement.py |
| `src/tasks/自动战斗.js` | ported+offline-only: yys/steps/common.py:auto_battle_step |
| `src/tasks/血条标记.js` | ported+offline-only: decisions/marking.py + steps/marking.py；三次有界尝试、稳定坐标后点击 |
| `src/tasks/识别寄养时间.js` | ported+offline-only: ui/ocr.py + flows/foster.py（原生 OCR 两读、差值检查、+1 分钟、最多 6 小时） |
| `src/tasks/进入突破界面.js` | ported+live-verified（有限路径）: yys/navigation.py（探索入口及个人/阴阳寮标签） |
| `src/tasks/退出战斗界面.js` | not ported（通用旧入口未移植；个突故意失败 helper 仅 offline-only） |
| `src/tasks/退出粉色叉界面.js` | not ported（不采用无上下文泛用关闭；已知弹窗有具名图导航） |
| `src/tasks/重启游戏.js` | ported+offline-only: yys/recovery.py（仅原生 controller，不移植 root/系统设置 UI） |
| `src/tasks/预设阵容.js` | ported+offline-only: steps/preset.py；动态锚点、预设御魂确认、出战；默认关闭 |
| `src/tasks/领取邮箱.js` | ported+live-verified（无可领取时返回）；领取/确认/奖励分支 offline-only；删除/已读明确不移植 |
| `src/config/LBS现世.json` | [battle](../yys/ui/screens/battle/battle.py)、[lbs_create](../yys/ui/screens/team/lbs_create.py)、[lbs_limit_dialog](../yys/ui/screens/team/lbs_limit_dialog.py)、[lbs_room](../yys/ui/screens/team/lbs_room.py)（按画面拆分；玩法范围不变） |
| `src/config/一键每日.json` | [blessing_dialog](../yys/ui/screens/daily/blessing_dialog.py)、[bond_dialog](../yys/ui/screens/common/bond_dialog.py)、[boss_scroll](../yys/ui/screens/daily/boss_scroll.py)、[courtyard](../yys/ui/screens/courtyard/courtyard.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[flower](../yys/ui/screens/daily/flower.py)、[friends](../yys/ui/screens/daily/friends.py)、[gallery](../yys/ui/screens/daily/gallery.py)、[illustration_download_dialog](../yys/ui/screens/daily/illustration_download_dialog.py)、[jiwen](../yys/ui/screens/daily/jiwen.py)、[reward_dialog](../yys/ui/screens/common/reward_dialog.py)、[share](../yys/ui/screens/daily/share.py)、[wechat_qr](../yys/ui/screens/daily/wechat_qr.py)（按画面拆分；玩法范围不变） |
| `src/config/业原火.json` | [explore](../yys/ui/screens/courtyard/explore.py)、[sougenbi_challenge](../yys/ui/screens/soul/sougenbi_challenge.py)、[soul_full_dialog](../yys/ui/screens/inventory/soul_full_dialog.py)、[soul_selection](../yys/ui/screens/soul/soul_selection.py)（按画面拆分；玩法范围不变） |
| `src/config/个人突破.json` | [battle](../yys/ui/screens/battle/battle.py)、[battle_prepare](../yys/ui/screens/battle/battle_prepare.py)、[battle_retry_dialog](../yys/ui/screens/battle/battle_retry_dialog.py)、[personal_board](../yys/ui/screens/raid/personal_board.py)、[personal_no_ticket_dialog](../yys/ui/screens/raid/personal_no_ticket_dialog.py)、[personal_refresh_dialog](../yys/ui/screens/raid/personal_refresh_dialog.py)、[raid_target_dialog](../yys/ui/screens/raid/raid_target_dialog.py)、[team_invitation_dialog](../yys/ui/screens/team/team_invitation_dialog.py)（按画面拆分；玩法范围不变） |
| `src/config/六道椒图.json` | [explore](../yys/ui/screens/courtyard/explore.py)、[liudao_abandon](../yys/ui/screens/liudao/liudao_abandon.py)、[liudao_abandon_confirm](../yys/ui/screens/liudao/liudao_abandon_confirm.py)、[liudao_blessing_purchase](../yys/ui/screens/liudao/liudao_blessing_purchase.py)、[liudao_boss](../yys/ui/screens/liudao/liudao_boss.py)、[liudao_coin_reward](../yys/ui/screens/liudao/liudao_coin_reward.py)、[liudao_double_chest](../yys/ui/screens/liudao/liudao_double_chest.py)、[liudao_entry](../yys/ui/screens/liudao/liudao_entry.py)、[liudao_island](../yys/ui/screens/liudao/liudao_island.py)、[liudao_map](../yys/ui/screens/liudao/liudao_map.py)、[liudao_mystic](../yys/ui/screens/liudao/liudao_mystic.py)、[liudao_opening](../yys/ui/screens/liudao/liudao_opening.py)、[liudao_prepare](../yys/ui/screens/liudao/liudao_prepare.py)、[liudao_result](../yys/ui/screens/liudao/liudao_result.py)、[liudao_reward](../yys/ui/screens/liudao/liudao_reward.py)、[liudao_shop](../yys/ui/screens/liudao/liudao_shop.py)、[liudao_shop_purchase](../yys/ui/screens/liudao/liudao_shop_purchase.py)、[liudao_soul_missing](../yys/ui/screens/liudao/liudao_soul_missing.py)、[liudao_start_confirm](../yys/ui/screens/liudao/liudao_start_confirm.py)、[liudao_summon](../yys/ui/screens/liudao/liudao_summon.py)、[six_paths_selection](../yys/ui/screens/liudao/six_paths_selection.py)、[soul_full_dialog](../yys/ui/screens/inventory/soul_full_dialog.py)（按画面拆分；玩法范围不变） |
| `src/config/六道觉.json` | [explore](../yys/ui/screens/courtyard/explore.py)、[jue_abandon](../yys/ui/screens/liudao_jue/jue_abandon.py)、[jue_abandon_confirm](../yys/ui/screens/liudao_jue/jue_abandon_confirm.py)、[jue_blessing_purchase](../yys/ui/screens/liudao_jue/jue_blessing_purchase.py)、[jue_boss](../yys/ui/screens/liudao_jue/jue_boss.py)、[jue_coin_reward](../yys/ui/screens/liudao_jue/jue_coin_reward.py)、[jue_double_chest](../yys/ui/screens/liudao_jue/jue_double_chest.py)、[jue_entry](../yys/ui/screens/liudao_jue/jue_entry.py)、[jue_island](../yys/ui/screens/liudao_jue/jue_island.py)、[jue_map](../yys/ui/screens/liudao_jue/jue_map.py)、[jue_opening](../yys/ui/screens/liudao_jue/jue_opening.py)、[jue_prepare](../yys/ui/screens/liudao_jue/jue_prepare.py)、[jue_result](../yys/ui/screens/liudao_jue/jue_result.py)、[jue_reward](../yys/ui/screens/liudao_jue/jue_reward.py)、[jue_shop](../yys/ui/screens/liudao_jue/jue_shop.py)、[jue_start_confirm](../yys/ui/screens/liudao_jue/jue_start_confirm.py)、[jue_summon](../yys/ui/screens/liudao_jue/jue_summon.py)、[reward_dialog](../yys/ui/screens/common/reward_dialog.py)、[six_paths_selection](../yys/ui/screens/liudao/six_paths_selection.py)（按画面拆分；玩法范围不变） |
| `src/config/准备.json` | [battle](../yys/ui/screens/battle/battle.py)、[battle_prepare](../yys/ui/screens/battle/battle_prepare.py)、[hyakki_bet](../yys/ui/screens/hyakki/hyakki_bet.py)、[hyakki_entry](../yys/ui/screens/hyakki/hyakki_entry.py)、[hyakki_result](../yys/ui/screens/hyakki/hyakki_result.py)、[hyakki_throw](../yys/ui/screens/hyakki/hyakki_throw.py)（按画面拆分；玩法范围不变） |
| `src/config/副本组队.json` | [battle](../yys/ui/screens/battle/battle.py)、[courtyard](../yys/ui/screens/courtyard/courtyard.py)、[courtyard_bonus](../yys/ui/screens/courtyard/courtyard_bonus.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[soul_choice_dialog](../yys/ui/screens/inventory/soul_choice_dialog.py)、[soul_full_dialog](../yys/ui/screens/inventory/soul_full_dialog.py)、[soul_inventory](../yys/ui/screens/inventory/soul_inventory.py)、[team_auto_invite_dialog](../yys/ui/screens/team/team_auto_invite_dialog.py)、[team_create_dialog](../yys/ui/screens/team/team_create_dialog.py)、[team_exit_dialog](../yys/ui/screens/team/team_exit_dialog.py)、[team_friend_invite](../yys/ui/screens/team/team_friend_invite.py)、[team_invitation_dialog](../yys/ui/screens/team/team_invitation_dialog.py)、[team_room](../yys/ui/screens/team/team_room.py)、[team_selection](../yys/ui/screens/team/team_selection.py)（按画面拆分；玩法范围不变） |
| `src/config/加成管理.json` | [battle](../yys/ui/screens/battle/battle.py)、[buff_panel](../yys/ui/screens/battle/buff_panel.py)、[courtyard](../yys/ui/screens/courtyard/courtyard.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[solo_challenge](../yys/ui/screens/soul/solo_challenge.py)、[team_room](../yys/ui/screens/team/team_room.py)（按画面拆分；玩法范围不变） |
| `src/config/单人挑战.json` | [battle_prepare](../yys/ui/screens/battle/battle_prepare.py)、[battle_reminder_dialog](../yys/ui/screens/battle/battle_reminder_dialog.py)、[higan_challenge](../yys/ui/screens/dungeons/higan_challenge.py)、[illusion_challenge](../yys/ui/screens/dungeons/illusion_challenge.py)、[shikigami_challenge](../yys/ui/screens/dungeons/shikigami_challenge.py)、[solo_challenge](../yys/ui/screens/soul/solo_challenge.py)、[soul_choice_dialog](../yys/ui/screens/inventory/soul_choice_dialog.py)、[soul_full_dialog](../yys/ui/screens/inventory/soul_full_dialog.py)、[spirit_dye_challenge](../yys/ui/screens/dungeons/spirit_dye_challenge.py)（按画面拆分；玩法范围不变） |
| `src/config/商店购买.json` | [courtyard](../yys/ui/screens/courtyard/courtyard.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[reward_dialog](../yys/ui/screens/common/reward_dialog.py)、[shop_gifts](../yys/ui/screens/shop/shop_gifts.py)（按画面拆分；玩法范围不变） |
| `src/config/地域鬼王.json` | [courtyard](../yys/ui/screens/courtyard/courtyard.py)、[digui_challenge](../yys/ui/screens/digui/digui_challenge.py)、[digui_filter](../yys/ui/screens/digui/digui_filter.py)、[digui_hot_list](../yys/ui/screens/digui/digui_hot_list.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[reward_dialog](../yys/ui/screens/common/reward_dialog.py)、[share](../yys/ui/screens/daily/share.py)、[wechat_qr](../yys/ui/screens/daily/wechat_qr.py)（按画面拆分；玩法范围不变） |
| `src/config/契灵.json` | [battle_reminder_dialog](../yys/ui/screens/battle/battle_reminder_dialog.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[qiling_caught](../yys/ui/screens/qiling/qiling_caught.py)、[qiling_challenge](../yys/ui/screens/qiling/qiling_challenge.py)、[qiling_compass](../yys/ui/screens/qiling/qiling_compass.py)、[qiling_friend_invite](../yys/ui/screens/qiling/qiling_friend_invite.py)、[qiling_invitation_dialog](../yys/ui/screens/qiling/qiling_invitation_dialog.py)、[qiling_map](../yys/ui/screens/qiling/qiling_map.py)、[qiling_stone_dialog](../yys/ui/screens/qiling/qiling_stone_dialog.py)、[qiling_summon](../yys/ui/screens/qiling/qiling_summon.py)、[qiling_team_create](../yys/ui/screens/qiling/qiling_team_create.py)、[qiling_team_room](../yys/ui/screens/qiling/qiling_team_room.py)（按画面拆分；玩法范围不变） |
| `src/config/寄养.json` | [barrier](../yys/ui/screens/guild/barrier.py)、[barrier_ranking](../yys/ui/screens/guild/barrier_ranking.py)、[courtyard](../yys/ui/screens/courtyard/courtyard.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[foster_card](../yys/ui/screens/foster/foster_card.py)、[foster_countdown](../yys/ui/screens/foster/foster_countdown.py)、[foster_friends](../yys/ui/screens/foster/foster_friends.py)、[foster_placement](../yys/ui/screens/foster/foster_placement.py)、[foster_success](../yys/ui/screens/foster/foster_success.py)、[foster_wait_confirm](../yys/ui/screens/foster/foster_wait_confirm.py)、[friend_barrier](../yys/ui/screens/foster/friend_barrier.py)、[guild](../yys/ui/screens/guild/guild.py)、[reward_dialog](../yys/ui/screens/common/reward_dialog.py)、[stamina_box](../yys/ui/screens/guild/stamina_box.py)（按画面拆分；玩法范围不变） |
| `src/config/寮突.json` | [battle](../yys/ui/screens/battle/battle.py)、[battle_prepare](../yys/ui/screens/battle/battle_prepare.py)、[dojo_challenge](../yys/ui/screens/dungeons/dojo_challenge.py)、[guild_board](../yys/ui/screens/raid/guild_board.py)、[guild_select](../yys/ui/screens/raid/guild_select.py)、[raid_target_dialog](../yys/ui/screens/raid/raid_target_dialog.py)（按画面拆分；玩法范围不变） |
| `src/config/对弈竞猜.json` | [bet_selection](../yys/ui/screens/activities/bet_selection.py)、[bet_success](../yys/ui/screens/activities/bet_success.py)、[courtyard](../yys/ui/screens/courtyard/courtyard.py)（按画面拆分；玩法范围不变） |
| `src/config/庭院事务.json` | [agency](../yys/ui/screens/daily/agency.py)、[agency_confirm](../yys/ui/screens/daily/agency_confirm.py)、[courtyard](../yys/ui/screens/courtyard/courtyard.py)、[guild](../yys/ui/screens/guild/guild.py)、[reward_dialog](../yys/ui/screens/common/reward_dialog.py)、[signin](../yys/ui/screens/daily/signin.py)（按画面拆分；玩法范围不变） |
| `src/config/庭院灯笼.json` | [courtyard](../yys/ui/screens/courtyard/courtyard.py)（按画面拆分；玩法范围不变） |
| `src/config/御灵.json` | [explore](../yys/ui/screens/courtyard/explore.py)、[soul_full_dialog](../yys/ui/screens/inventory/soul_full_dialog.py)、[spirit_challenge](../yys/ui/screens/spirit/spirit_challenge.py)、[spirit_failure](../yys/ui/screens/spirit/spirit_failure.py)、[spirit_result](../yys/ui/screens/spirit/spirit_result.py)、[spirit_selection](../yys/ui/screens/spirit/spirit_selection.py)（按画面拆分；玩法范围不变） |
| `src/config/悬赏协作.json` | [bounty_invitation](../yys/ui/screens/bounty/bounty_invitation.py)、[network_dialog](../yys/ui/screens/common/network_dialog.py)（按画面拆分；玩法范围不变） |
| `src/config/悬赏封印.json` | [bounty_list](../yys/ui/screens/bounty/bounty_list.py)、[bounty_locations](../yys/ui/screens/bounty/bounty_locations.py)、[courtyard](../yys/ui/screens/courtyard/courtyard.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[fragment_challenge](../yys/ui/screens/dungeons/fragment_challenge.py)、[reward_dialog](../yys/ui/screens/common/reward_dialog.py)（按画面拆分；玩法范围不变） |
| `src/config/抽厕纸.json` | [summon](../yys/ui/screens/inventory/summon.py)、[summon_result](../yys/ui/screens/inventory/summon_result.py)（按画面拆分；玩法范围不变） |
| `src/config/探查.json` | [battle_reminder_dialog](../yys/ui/screens/battle/battle_reminder_dialog.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[qiling_map](../yys/ui/screens/qiling/qiling_map.py)（按画面拆分；玩法范围不变） |
| `src/config/探索.json` | [battle](../yys/ui/screens/battle/battle.py)、[battle_prepare](../yys/ui/screens/battle/battle_prepare.py)、[courtyard](../yys/ui/screens/courtyard/courtyard.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[explore_chapter](../yys/ui/screens/exploration/explore_chapter.py)、[explore_exit_dialog](../yys/ui/screens/exploration/explore_exit_dialog.py)、[explore_fodder](../yys/ui/screens/exploration/explore_fodder.py)、[explore_map](../yys/ui/screens/exploration/explore_map.py)、[explore_rotation](../yys/ui/screens/exploration/explore_rotation.py)、[login](../yys/ui/screens/common/login.py)、[raid_ticket_full_dialog](../yys/ui/screens/raid/raid_ticket_full_dialog.py)、[soul_full_dialog](../yys/ui/screens/inventory/soul_full_dialog.py)、[yokai_seal](../yys/ui/screens/team/yokai_seal.py)（按画面拆分；玩法范围不变） |
| `src/config/斗技.json` | [battle](../yys/ui/screens/battle/battle.py)、[duel_match](../yys/ui/screens/duel/duel_match.py)、[duel_prepare](../yys/ui/screens/duel/duel_prepare.py)、[duel_promotion](../yys/ui/screens/duel/duel_promotion.py)（按画面拆分；玩法范围不变） |
| `src/config/每周商店.json` | [courtyard](../yys/ui/screens/courtyard/courtyard.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[guild](../yys/ui/screens/guild/guild.py)、[guild_info](../yys/ui/screens/guild/guild_info.py)、[merit_shop](../yys/ui/screens/shop/merit_shop.py)、[reward_dialog](../yys/ui/screens/common/reward_dialog.py)、[shop_purchase_dialog](../yys/ui/screens/shop/shop_purchase_dialog.py)、[shrine](../yys/ui/screens/guild/shrine.py)、[weekly_shop](../yys/ui/screens/shop/weekly_shop.py)（按画面拆分；玩法范围不变） |
| `src/config/活动.json` | [battle](../yys/ui/screens/battle/battle.py)、[monthly_challenge_1](../yys/ui/screens/activities/monthly_challenge_1.py)、[monthly_challenge_2](../yys/ui/screens/activities/monthly_challenge_2.py)、[monthly_challenge_3](../yys/ui/screens/activities/monthly_challenge_3.py)、[purchase_limit_dialog](../yys/ui/screens/activities/purchase_limit_dialog.py)、[soul_full_dialog](../yys/ui/screens/inventory/soul_full_dialog.py)（按画面拆分；玩法范围不变） |
| `src/config/活动二.json` | [courtyard](../yys/ui/screens/courtyard/courtyard.py)、[event_map](../yys/ui/screens/activities/event_map.py)、[event_phase2_challenge_1](../yys/ui/screens/activities/event_phase2_challenge_1.py)、[event_phase2_challenge_2](../yys/ui/screens/activities/event_phase2_challenge_2.py)、[event_phase2_challenge_3](../yys/ui/screens/activities/event_phase2_challenge_3.py)、[event_story](../yys/ui/screens/activities/event_story.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[purchase_limit_dialog](../yys/ui/screens/activities/purchase_limit_dialog.py)、[soul_full_dialog](../yys/ui/screens/inventory/soul_full_dialog.py)、[story_skip_dialog](../yys/ui/screens/common/story_skip_dialog.py)、[summon_result](../yys/ui/screens/inventory/summon_result.py)（按画面拆分；玩法范围不变） |
| `src/config/测试.json` | [battle](../yys/ui/screens/battle/battle.py)、[lbs_create](../yys/ui/screens/team/lbs_create.py)、[lbs_limit_dialog](../yys/ui/screens/team/lbs_limit_dialog.py)、[lbs_room](../yys/ui/screens/team/lbs_room.py)（按画面拆分；玩法范围不变） |
| `src/config/清理御魂.json` | [battle](../yys/ui/screens/battle/battle.py)、[courtyard](../yys/ui/screens/courtyard/courtyard.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[glutton](../yys/ui/screens/inventory/glutton.py)、[glutton_confirm](../yys/ui/screens/inventory/glutton_confirm.py)、[guide_dialog](../yys/ui/screens/common/guide_dialog.py)、[personal_board](../yys/ui/screens/raid/personal_board.py)、[reward_dialog](../yys/ui/screens/common/reward_dialog.py)、[shikigami_list](../yys/ui/screens/inventory/shikigami_list.py)、[soul_discard_confirm](../yys/ui/screens/inventory/soul_discard_confirm.py)、[soul_full_dialog](../yys/ui/screens/inventory/soul_full_dialog.py)、[soul_inventory](../yys/ui/screens/inventory/soul_inventory.py)、[soul_offer_confirm](../yys/ui/screens/inventory/soul_offer_confirm.py)（按画面拆分；玩法范围不变） |
| `src/config/狭间暗域.json` | [battle](../yys/ui/screens/battle/battle.py)、[courtyard](../yys/ui/screens/courtyard/courtyard.py)、[dark_map](../yys/ui/screens/dark_domain/dark_map.py)、[dark_report](../yys/ui/screens/dark_domain/dark_report.py)、[dark_reward_limit](../yys/ui/screens/dark_domain/dark_reward_limit.py)、[dark_target](../yys/ui/screens/dark_domain/dark_target.py)、[reward_dialog](../yys/ui/screens/common/reward_dialog.py)（按画面拆分；玩法范围不变） |
| `src/config/监听游戏异常.json` | [account_kicked_dialog](../yys/ui/screens/common/account_kicked_dialog.py)、[battle_reconnect_dialog](../yys/ui/screens/battle/battle_reconnect_dialog.py)、[collection_reward](../yys/ui/screens/activities/collection_reward.py)、[courtyard](../yys/ui/screens/courtyard/courtyard.py)、[loading_illustration](../yys/ui/screens/common/loading_illustration.py)、[login](../yys/ui/screens/common/login.py)、[network_dialog](../yys/ui/screens/common/network_dialog.py)、[server_disconnected_dialog](../yys/ui/screens/common/server_disconnected_dialog.py)、[settlement_error_dialog](../yys/ui/screens/battle/settlement_error_dialog.py)、[stamina_empty_dialog](../yys/ui/screens/common/stamina_empty_dialog.py)（按画面拆分；玩法范围不变） |
| `src/config/秘闻副本.json` | [battle](../yys/ui/screens/battle/battle.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[reward_dialog](../yys/ui/screens/common/reward_dialog.py)、[secret_challenge](../yys/ui/screens/secret/secret_challenge.py)、[secret_selection](../yys/ui/screens/secret/secret_selection.py)、[secret_story](../yys/ui/screens/secret/secret_story.py)、[share](../yys/ui/screens/daily/share.py)、[wechat_qr](../yys/ui/screens/daily/wechat_qr.py)（按画面拆分；玩法范围不变） |
| `src/config/结算.json` | [bonus_result](../yys/ui/screens/battle/bonus_result.py)、[bounty_invitation](../yys/ui/screens/bounty/bounty_invitation.py)、[cloud_result](../yys/ui/screens/activities/cloud_result.py)、[damage_result](../yys/ui/screens/battle/damage_result.py)、[dark_result](../yys/ui/screens/dark_domain/dark_result.py)、[daruma_result](../yys/ui/screens/battle/daruma_result.py)、[duel_result](../yys/ui/screens/duel/duel_result.py)、[event_result](../yys/ui/screens/activities/event_result.py)、[event_scales_result](../yys/ui/screens/activities/event_scales_result.py)、[exploration_result](../yys/ui/screens/exploration/exploration_result.py)、[failure_result](../yys/ui/screens/battle/failure_result.py)、[fortune_result](../yys/ui/screens/activities/fortune_result.py)、[fox_wish_result](../yys/ui/screens/activities/fox_wish_result.py)、[golden_failure](../yys/ui/screens/activities/golden_failure.py)、[golden_victory](../yys/ui/screens/activities/golden_victory.py)、[hero_skill_result](../yys/ui/screens/hero/hero_skill_result.py)、[ibara_result](../yys/ui/screens/activities/ibara_result.py)、[jue_result](../yys/ui/screens/liudao_jue/jue_result.py)、[liudao_result](../yys/ui/screens/liudao/liudao_result.py)、[reward_dialog](../yys/ui/screens/common/reward_dialog.py)、[secret_race_result](../yys/ui/screens/secret/secret_race_result.py)、[secret_story](../yys/ui/screens/secret/secret_story.py)、[share](../yys/ui/screens/daily/share.py)、[sougenbi_failure](../yys/ui/screens/soul/sougenbi_failure.py)、[sougenbi_result](../yys/ui/screens/soul/sougenbi_result.py)、[soul_choice_dialog](../yys/ui/screens/inventory/soul_choice_dialog.py)、[soul_full_dialog](../yys/ui/screens/inventory/soul_full_dialog.py)、[spirit_failure](../yys/ui/screens/spirit/spirit_failure.py)、[spirit_result](../yys/ui/screens/spirit/spirit_result.py)、[team_auto_invite_dialog](../yys/ui/screens/team/team_auto_invite_dialog.py)、[team_result](../yys/ui/screens/team/team_result.py)、[time_result](../yys/ui/screens/battle/time_result.py)、[ultra_ticket_full](../yys/ui/screens/activities/ultra_ticket_full.py)、[victory_result](../yys/ui/screens/battle/victory_result.py)（按画面拆分；玩法范围不变） |
| `src/config/自动战斗.json` | [battle](../yys/ui/screens/battle/battle.py)（按画面拆分；玩法范围不变） |
| `src/config/英杰技能本.json` | [explore](../yys/ui/screens/courtyard/explore.py)、[hero_selection](../yys/ui/screens/hero/hero_selection.py)、[hero_skill_challenge](../yys/ui/screens/hero/hero_skill_challenge.py)、[hero_skill_reset](../yys/ui/screens/hero/hero_skill_reset.py)、[hero_skill_upgrade](../yys/ui/screens/hero/hero_skill_upgrade.py)、[hero_ticket_empty](../yys/ui/screens/hero/hero_ticket_empty.py)、[soul_full_dialog](../yys/ui/screens/inventory/soul_full_dialog.py)（按画面拆分；玩法范围不变） |
| `src/config/英杰经验本.json` | [explore](../yys/ui/screens/courtyard/explore.py)、[hero_boost_reminder](../yys/ui/screens/hero/hero_boost_reminder.py)、[hero_experience_challenge](../yys/ui/screens/hero/hero_experience_challenge.py)、[hero_max_level](../yys/ui/screens/hero/hero_max_level.py)、[hero_selection](../yys/ui/screens/hero/hero_selection.py)、[soul_full_dialog](../yys/ui/screens/inventory/soul_full_dialog.py)（按画面拆分；玩法范围不变） |
| `src/config/觉醒副本.json` | [awakening_challenge](../yys/ui/screens/awakening/awakening_challenge.py)、[awakening_tower](../yys/ui/screens/awakening/awakening_tower.py)、[explore](../yys/ui/screens/courtyard/explore.py)（按画面拆分；玩法范围不变） |
| `src/config/超鬼王.json` | [ultra_challenge](../yys/ui/screens/activities/ultra_challenge.py)、[ultra_fatigue](../yys/ui/screens/activities/ultra_fatigue.py)、[ultra_result](../yys/ui/screens/activities/ultra_result.py)（按画面拆分；玩法范围不变） |
| `src/config/返回.json` | [battle_exit_dialog](../yys/ui/screens/battle/battle_exit_dialog.py)、[battle_exit_menu](../yys/ui/screens/battle/battle_exit_menu.py)、[courtyard](../yys/ui/screens/courtyard/courtyard.py)、[courtyard_return](../yys/ui/screens/common/courtyard_return.py)、[failure_result](../yys/ui/screens/battle/failure_result.py)（按画面拆分；玩法范围不变） |
| `src/config/进入突破界面.json` | [courtyard](../yys/ui/screens/courtyard/courtyard.py)、[explore](../yys/ui/screens/courtyard/explore.py)、[personal_board](../yys/ui/screens/raid/personal_board.py)、[yokai_seal](../yys/ui/screens/team/yokai_seal.py)（按画面拆分；玩法范围不变） |
| `src/config/退出探索界面.js` | ported+live-verified（有限路径）: yys/navigation.py + exploration/state.py |
| `src/config/退出突破界面.json` | [battle_exit_menu](../yys/ui/screens/battle/battle_exit_menu.py)（按画面拆分；玩法范围不变） |
| `src/config/预设阵容.json` | [digui_challenge](../yys/ui/screens/digui/digui_challenge.py)、[monthly_challenge_1](../yys/ui/screens/activities/monthly_challenge_1.py)、[preset](../yys/ui/screens/battle/preset.py)、[preset_confirm](../yys/ui/screens/battle/preset_confirm.py)、[qiling_challenge](../yys/ui/screens/qiling/qiling_challenge.py)、[raid_target_dialog](../yys/ui/screens/raid/raid_target_dialog.py)、[solo_challenge](../yys/ui/screens/soul/solo_challenge.py)、[spirit_challenge](../yys/ui/screens/spirit/spirit_challenge.py)（按画面拆分；玩法范围不变） |
| `src/config/领取邮箱.json` | [courtyard](../yys/ui/screens/courtyard/courtyard.py)、[illustration_enable](../yys/ui/screens/daily/illustration_enable.py)、[mail](../yys/ui/screens/mail/mail.py)、[mail_claim_confirm](../yys/ui/screens/mail/mail_claim_confirm.py)、[mail_delete_confirm](../yys/ui/screens/mail/mail_delete_confirm.py)、[reward_dialog](../yys/ui/screens/common/reward_dialog.py)、[share](../yys/ui/screens/daily/share.py)（按画面拆分；玩法范围不变） |
| `src/core/actions.js` | yys/interaction.py + 原生 Tick actions |
| `src/core/appLauncher.js` | yys/recovery.py（原生 app lifecycle） |
| `src/core/fosterScheduler.js` | ported+offline-only: flows/foster.py:schedule，handle.at()/after() + persistence.FosterDeadline |
| `src/core/game.js` | 原生 locators + yys/recognition.py |
| `src/core/gameRecovery.js` | yys/guards.py + recovery.py / INVALIDATE |
| `src/core/kickState.js` | RecoveryGuard + settings |
| `src/core/monitorManager.js` | MaaPlus global guards |
| `src/core/pause.js` | MaaPlus pause/resume |
| `src/core/permissionBootstrap.js` | not ported（root/权限引导禁止移植） |
| `src/core/rootCompat.js` | not ported（root/权限引导禁止移植） |
| `src/core/runtimeLog.js` | Python logging + TraceSession |
| `src/core/stop.js` | MaaPlus stop / GuardResult.ABORT / 异常 |
| `src/core/stuckTracker.js` | MaaPlus timeout/max_consecutive + BattleRun 阶段期限 |
| `src/core/taskConfig.js` | yys/settings.py |
| `src/core/taskManifest.js` | yys/tasks.py |
| `src/core/taskProgress.js` | BattleRun.completed + logging |
| `src/core/taskRegistry.js` | yys/tasks.py |
| `src/core/taskResult.js` | MaaPlus TaskStatus / TaskFailedError |
| `src/core/utils.js` | 部分随机行为进 interaction；通知等 not ported（PC 项目不需要） |
| `src/core/wait.js` | MaaPlus Script.wait / wait_gone + timeout |
| `main.js / start.js / src/ui/** / float/**` | not ported（Android UI shell，不属于 PC 应用） |
| `src/utils/lanzou.js / versionCheck*` | not ported（版本检查、下载代码不迁移） |
| `activation / licence（相关代码）` | not ported（激活/授权代码明确排除） |
| `src/yolo/**` | not ported（YOLO 检测明确不在三轮范围） |
| `notification/push（相关代码）` | not ported（通知推送明确排除） |
