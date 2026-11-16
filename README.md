# 阴阳师 · MaaPlus（Round 5，仅离线新增）

> **任务逻辑说明**：每个任务按步骤写清做什么、怎么判断、什么时候结束，并链接到代码行，见 [docs/tasks/README.md](docs/tasks/README.md)。逐个重写任务时先读这里。

2026-11-14 Round 5 新增下列11项任务，**全部只有离线测试，未连接设备**。按旧 manifest/config 保留普通默认：狭间暗域12、LBS40、其余520；验收必须使用小次数安全配置。实现边界、源代码错误修正与所有差异见 [Round 5 / Deviations](docs/PORTING.md#round-5--2026-11-14仅离线)。六道椒图既有5局「极」实测仍属历史记录，不代表六道觉已实测。

| key / 任务 | 启动前停在哪一页 | 本轮内容 |
|---|---|---|
| `liudao_jue` / 六道觉（孔雀国） | 探索页六道之门入口可见，或孔雀国开局/岛图 | 轰雷/力量路线、商店、各岛、首领、极评分、低评分停；购买前读实际金币，读不到停止 |
| `dark_domain` / 狭间暗域 | 人工进入暗域地图，有战报和进攻阶段标志 | 四区/四种目标次序、6/4/2配额、计时、蛇魔、返庭院；times是真实进攻预算 |
| `investigation` / 探查 | 探索页契灵入口可见，或契灵之境探查页 | 锁队/可选预设、探查结算、返回探索 |
| `duel` / 斗技 | 斗技匹配页 | 准备/自动上阵、可选标记、胜负结算计次、名仕/休战停 |
| `hyakki` / 百鬼夜行 | 百鬼夜行进入页 | 随机选鬼王、投豆、无豆等待、结算 |
| `ultra` / 超鬼王 | 超鬼王页面，安全配置需已有鬼王 | 按击杀计数；未死继续打，另受实际进攻预算限制 |
| `dojo` / 自动道馆 | 已加入道馆的挑战页 | 挑战/准备/可选标记、胜利计数、馆主停止 |
| `lbs` / LBS现世 | 现世挑战页；安全配置需已建好队伍 | 建房链可选、标记可选、结算去重、无次数停止 |
| `monthly` / 每月活动 | 当期活动挑战页；先填 `page_title` 为实际标题 | 三种锁/挑战、结算、可选计时退出；满仓/限购停止 |
| `golden` / 黄金之河 | 对应活动故事/挑战页 | 剧情跳过、主支线/遭遇；**默认禁用，可能过期** |
| `event_phase2` / 活动二阶段 | 对应首领挑战页；须核对标题和按钮 | 锁队/挑战/结算；**默认禁用，可能过期，旧首领资源缺失** |

将下列 `TASK` 替换为表中 key 即为每项的启动命令（仅供以后独立验收，本轮未执行）：

```powershell
uv run yys run TASK --times 1 --config config.live.toml --live-check
```

11项都不要求导航 `context=`。不能从庭院直接启动新任务并期待自动选对页面。月活动安全配置标题为空，连接前会拒绝；须先人工核对并填写。两个旧活动还需显式 `enabled=true`，当前安全配置故意保持禁用。完整逐项命令和观察要求在 [Round 5 实测计划](docs/LIVE_TEST.md#round-5-live-test-plan--2026-11-14未执行)。

`ultra.auto_summon=true`、`lbs.create_room=true`、觉的 `shop_buy/summon_shop/double_chest=true` 保留旧普通行为，但 live-check 不能继承这些默认，必须在TOML显式启用。安全配置全部关闭。新任务不购买勾玉补给、不发送好友邀请/文字、不处置御魂；满仓停止。六道单次是整局，可能含多场战斗；其余新任务 live-check 的实际进攻上限为 `--times`，百鬼为一局投豆。对弈竞猜 **not ported (external network + betting; user decision)**，没有网络获取或下注实现。

六道觉局内消费前的金币OCR尚无实机正例；只接受带标签的两次一致余额，图标式余额将停止消费。这是当前最主要的识别限制。任务表中的入口标题OCR也仍须现场验证，不能把假设备测试当作真实识别通过。

## Round 4 历史说明

Round 4 新增组队战斗、地域鬼王、秘闻副本、契灵、英杰经验/技能本、一键绘卷，以及共享预设/血条标记。**全部仅离线验证，本轮未连接设备。** 详细分支、未移植项和每项旧行为差异见 [Round 4 / Deviations](docs/PORTING.md#round-4--2026-11-13仅离线)。历史实机事故与限制继续有效。

| key / 中文任务名 | 本轮内容 |
|---|---|
| `team` / 组队战斗 | 成员或2/3人队长；等待队友、战斗、结算；可选建房/最近好友邀请、战后自动邀请 |
| `digui` / 地域鬼王 | 今日次数、热门选卡、普通一级/极难、失败重试、结算；`[daily].digui` 普通默认恢复 true |
| `secret` / 秘闻副本 | 选择、剧情、锁队、战斗、可选预设/标记/分享 |
| `qiling` / 契灵 | 八种目标、单人/队长/成员、召唤、捕获/罗盘、可选社交队伍 |
| `hero_experience` / 英杰经验本 | 两种试炼入口、御灵满级停止、加成提醒 |
| `hero_skill` / 英杰技能本 | 技能试炼、无票/满级、升级/重置选项 |
| `scroll` / 一键绘卷 | 原探索→个突→可选寮突 App 任务队列，票满切换、冷却、06:00重置、随机休息 |

普通默认复现旧任务卡：组队/契灵/英杰/绘卷为520，地鬼3，秘闻10。**首次验收使用下面的小次数配置，不能省略配置和次数。** 这些是交接后的运行示例，本轮没有执行：

```powershell
uv run yys run team --times 1 --config config.live.toml --live-check
uv run yys run digui --times 1 --config config.live.toml --live-check
uv run yys run secret --times 1 --config config.live.toml --live-check
uv run yys run qiling --times 1 --config config.live.toml --live-check
uv run yys run hero_experience --times 1 --config config.live.toml --live-check
uv run yys run hero_skill --times 1 --config config.live.toml --live-check
uv run yys run scroll --times 1 --config config.live.toml --live-check
```

team 安全配置是成员、禁止接受/发送邀请和建房，须人工提前在已有队伍中；Qiling 自动召唤/中级罗盘关闭，须有现成目标。技能升级关闭后若出现升级/重置弹窗会停止等待人工处理。安全配置所有预设关闭；普通 `preset_enabled=false`，启用时 `preset="组号-队号"`（1-1..8-4）。个突/寮突的预设和标记也供绘卷复用。社交、预设及部分资源/设置动作只有显式写入配置才能通过 live-check，详见 [开关路径表](docs/PORTING.md#social-actions-与显式配置)。

`[scroll]` 默认每轮20章探索、30个突目标、寮突关闭、随机休息开启；实际进攻受对应子任务预算约束，输出实际完成数。普通模式未显式设置探索进攻预算时按每目标100战封顶；live-check 强制一轮最多探索3战/个突1攻/可选寮突1攻。每日 live-check 继续拒绝包含战斗的队列，地域鬼王单独验收。清魂/奉纳、YOLO探索和自动贪吃鬼仍未移植。控制台里寄养到点会在探索、个人突破、寮突、业原火、御灵、觉醒的轮次边界插队执行并回到原任务（见 docs/CONSOLE.md）；一键绘卷内部不插队。

PC 侧 Python 自动化重写。已实现 **单人副本、业原火、御灵、单人觉醒、个人突破、寮突、普通探索**，共用导航、全局守卫、结算与准备。2026-11-12 第二轮 MuMu 验证：个人突破 1 胜、寮突 1 胜、探索第二十八章困难 3 场小怪胜利后按预算退出（未完成章节）。第一轮结果和本轮证据、修复、未验证项见 [LIVE_TEST](docs/LIVE_TEST.md)。

**Round 3 安全事故：庭院事务「一键完成」误触发了禁止的免费召唤，并完成喂养和寮集体任务。** 已无条件禁用批量完成，停止实机验收并返回庭院。本轮不能标记为无禁止操作或整体实机通过。具体动作、资源、不确定项与截图见 [Round 3 记录](docs/LIVE_TEST.md#round-3--2026-11-12)。新流程主要为离线实现；签到、羁绊、插画及悬赏仍有未移植分支。

## 第三轮任务与运行

| task key | 内容 / 当前边界 |
|---|---|
| `daily` / 一键每日 | 普通 App 任务顺序队列；TOML 顺序/开关、逐项结果、断点日志，离线验证 |
| `signin`、`courtyard_bonus` | OCR 精确白名单免费行领取；无 buff 开关；仅离线，独立签到入口未移植 |
| `mail` | 仅领取；实机验证无可领取邮件时关闭，领取链仅离线 |
| `agency` | 仅检查/关闭已有奖励；批量完成禁用 |
| `share`、`flower` | 游戏内二维码分享奖励、花合战免费任务奖励；仅离线 |
| `bond`、`illustration` | 仅已有奖励弹窗子集；不发送吉闻文字、不启用插画设置 |
| `shop`、`weekly_shop` | 源登录礼包、每周货币购买；默认只读，未实机进入 |
| `bounty` | 已持有勾玉奖励悬赏发现、选址、碎片/秘闻战斗；仅离线；不接受新悬赏 |
| `foster` | 好友/跨区结界排序、两次 OCR、放入及定时；默认确认前取消；仅离线 |
| `digui` | Round 4 已替换为真实地域鬼王流程，普通默认开；安全配置关闭 |

以下是使用入口，不是本轮已执行或批准继续实机操作的记录。先审阅配置与 [逐分支状态](docs/PORTING.md#round-3--2026-11-12)。

```powershell
uv run yys run 一键每日 --times 1 --config config.live.toml --live-check
uv run yys run mail --times 1 --config config.live.toml --live-check
uv run yys schedule 寄养 --config config.live.toml --live-check --max-duration 3600
```

`[daily].order` 是 key 列表，每个同名布尔值控制是否执行；普通任务通过 `submit()` 逐个运行。`.maaplus/state/daily.json` 按中国日期记录当前项与每项结果，重启跳过已完成项，重试中断的安全项。中断的探索/悬赏/商店/地域鬼王结果需人工核对，代码拒绝自动重放；同日修改顺序也拒绝静默重置。地域鬼王已安全返回后的失败可按旧每日规则记 skipped 并继续；导航/异常中断不伪装成可安全跳过。

寄养使用 `handle.at()` / `after()`，下一次 UTC 时间戳和 OCR 文本原子保存在 `.maaplus/state/foster.json`。重启同一 `schedule` 命令保留期限；进程必须保持运行，不会创建 Windows 计划任务。已有寄养读取两次剩余时间，取较小值加一分钟（最多六小时）；无法解析/两次相差过大即停止。只读选中候选后取消并结束本次计划；未找到卡片按 `retry_seconds` 重试。非只读放入和商店购买先写 intent，结果不明时拒绝重复确认。当前实机授权始终只读，不能通过修改配置绕过。

商店源 `商店购买.js` 实际是免费登录礼包，可能点击即领取，因此只读不点击礼包；每周商店只打开一件商品弹窗并取消，绝不按全买/购买。删除邮件、发送邀请/吉闻文字、召唤、奉纳、改设置均不属于新任务的自动流程。所有新路径仍需独立实机验收；测试通过不代表这些 UI 操作已被证实安全。

## 安装与离线验证

要求 Python 3.10+、uv，以及同级目录的 MaaPlus 工作树；使用该工作树的当前内容，不下载旧版本。开发环境使用 Python 3.15.2，锁文件保留兼容旧 Python 的依赖分支。

```powershell
uv sync
uv run pytest -q
uv run yys list
uv run yys doctor
```

`doctor` 只检查安装和资源引用，**不发现设备、不调用 ADB**。首次安装需要依赖网络或预填 uv 缓存；安装后测试和资源识别完全离线。测试用内存控制器与合成截图，不将测试通过描述为游戏识别可靠。

本次开发用 `tools/uv.ps1` 将缓存、Python 安装、临时目录全部限定在当前仓库，并设置 `PYTHONDONTWRITEBYTECODE=1`，避免 editable MaaPlus 生成字节码。需要同样的只写本目录约束时，使用：

```powershell
.\tools\uv.ps1 sync
.\tools\uv.ps1 run pytest -q
```

## Web 控制台

本项目内置基于 FastAPI + WebSocket + React (Astryx) 的本地多设备 Web 控制台（默认绑定 `127.0.0.1:8765`）。详细说明与功能说明见 [CONSOLE](docs/CONSOLE.md)。

控制台的离线复核、回归测试、配置确认要求及剩余限制见 [CONSOLE_REVIEW](docs/CONSOLE_REVIEW.md)。

```powershell
# 1. 安装后端可选依赖并构建前端
uv sync --extra console
cd console/web && npm install && npm run build && cd ../..

# 2. 启动控制台（生产托管模式，访问 http://127.0.0.1:8765）
uv run yys console --host 127.0.0.1 --port 8765

# 开发调试时可另开终端在 console/web 目录运行 npm run dev（代理到 8765）
```

## 显式启动任务

`yys run` / `yys schedule` 与控制台使用同一道确认检查：配置里（含省略时继承的默认值）只要有会消耗资源、
进行社交或自动恢复的开关（如 `guards.auto_login`、`qiling.auto_summon`），连接设备前就会被拒绝并列出这些开关。
两种确认方式：在控制台的配置编辑器里确认并保存（确认与文件内容绑定，改动后需重新确认），
或在命令行加 `--confirm-risky`，只确认这一次运行。

```powershell
Copy-Item config.example.toml config.toml
# 修改 config.toml 后启动；实机验收使用 config.live.toml 的安全设置。
uv run yys run solo --times 10 --serial 127.0.0.1:16384 --config config.toml
uv run yys run 业原火 --times 10
uv run yys run 御灵 --times 10
uv run yys run 单人觉醒 --times 10
uv run yys run personal --times 1 --live-check --config config.live.toml
uv run yys run guild --times 1 --live-check --config config.live.toml
uv run yys run exploration --times 1 --live-check --config config.live.toml
```

`run`、`capture`、live `inspect` 和 `goto` 会连接设备。指定 `--serial` 或 `device.serial` 时直接创建 `AdbController`，不调用慢速 Toolkit discovery；只有没有地址时才发现设备。`device.adb_path` 默认从 PATH 查找 `adb`。`device.package` 留空时只读检测前台阴阳师包名，支持 `com.tencent.tmgp.yys.zqb`；无法识别时明确报错。不同地址可能是同一个模拟器的别名，项目用进程锁阻止同时运行两个 live 命令。

游戏需横屏 16:9；截图缩放长边到 1280 后仍必须是 1280×720，否则守卫停止。模拟器和游戏启动前置条件由用户管理，不带权限、root 或 Android UI 引导。

```powershell
uv run yys capture --config config.live.toml
uv run yys inspect --config config.live.toml --group 庭院灯笼 --scene
uv run yys inspect --config config.live.toml --image tests/fixtures/live/courtyard/20261112T151027_589417.png --group LiveUI --scene
uv run yys goto EXPLORE --config config.live.toml # 最多一个图导航动作，然后保存前后截图
uv run yys run spirit --times 1 --live-check --config config.live.toml
```

截图默认位于被忽略的 `.maaplus/captures/<scene>/<timestamp>.png`。人工审阅并提供标注后，用 `uv run python tools/promote_fixture.py <capture> <annotation.json> --scene <name>` 提升到 `tests/fixtures/live/`；区域测试可加 `--crop x y width height`，无损 PNG 保存。`inspect --image` 完全离线、不发现设备；自定义识别没有置信分时输出 `score: null`。`--live-check` 要求显式次数 1..3、拒绝邀请、空 buffs 和关闭恢复，并保存阶段/结算原图；累计场次仍需按会话预算管理。

`config.live.toml` 作为无秘密的安全实机配置保留在版本管理范围内（本次不创建提交）。先用 `inspect --config config.live.toml --scene` 只读确认，再运行带 `--live-check`、显式低次数和同一配置的任务命令。个人偏好写入被忽略的 `config.toml`。

第二轮 `--live-check` 将个突实际进攻数限制为 `--times`（最多 3），寮突最多 2；探索只能 `--times 1`，且最多进入一次、进攻 3 场。每次调用都应先只读确认场景，跨命令累计预算仍由操作者管理。个突 `strategy` 默认 `"auto"`，与旧版「是否保级」一致：按棋盘对手等级自动选择，57/58 级保级、55/56 级普通进攻、59/60 级降级；`"off"` 为始终普通攻击。`--live-check` 允许 `auto`，禁止手动 `keep/drop`；`config.live.toml` 仍为 `off`，实测保级需显式改为 `auto`。`keep` 在剩第九个目标时故意输 4 次，再正式攻打，正式失败 6 次刷新；`drop` 故意输 9 次后刷新。等级识别已在 2026-11-13 实机棋盘确认（57 级 ×7、58 级 ×2 → keep）；第九格故意输、降级流程仍仅离线验证。刷新确认前将五分钟期限原子写入 `.maaplus/state/personal.json`；冷却未结束且需要刷新时返回，不阻塞其他任务。失败目标普通进攻 3 次后跳过。

寮突使用独立的八目标视口，失败格直接跳过、已破格按旧逻辑结束、全失败视口滑动；不套用个突刷新/保级。无次数或未选择目标寮时结束。探索从列表选择配置章节，已打开章节页/地图则沿用当前页面，保持 Auto.js 的恢复行为与当前普通/困难选项。普通探索按 BOSS 胜利计章节数；`max_battles` 限制实际进攻数，达到限制返回列表并报告不足一章。找怪优先 BOSS，连续 4 次滑动无目标则小退；`max_entries` 限制重进次数。`fodder = "off"` 默认不换粮，`n/material` 为离线验证的显式选项。贪吃鬼进食核心仅有离线 helper，未接入自动任务；御魂满仍停止，不执行奉纳、进食或清理。YOLO/探索达摩不在范围内。

单人副本沿用原项目约定：**启动前手动停在目标副本挑战页**。它覆盖旧配置中的多种挑战按钮，不猜测任意副本的自动入口；因此不提供跨任务抢占恢复。业原火、御灵、觉醒可从庭院经探索主界面导航，结束留在已知挑战页，后续任务由导航器接管返回。御灵沿用旧项目的白藏主选择区域。

TOML 中 `times` 必须为正整数；第一轮任务加成默认不操作，选择 `buffs = ["御魂加成"]` 等才会开关；第二轮任务只接受空加成。`formation` 为业原火阵法，`kirin`、`difficulty` 为觉醒目标，御灵层数为 1..3。配置错误、未知字段不会静默退回默认值。默认使用用户当前队伍；Round 4 预设阵容已离线实现，与探索显式换粮独立。

## 安全边界与证据

账号被顶默认停止；自动确认需在配置启用。无体力、御魂满、未实现的默认邀请/部分奖励阻断弹窗停止任务，**不自动奉纳御魂**。悬赏协作可接受、拒绝或只接勾协。服务器断开在中国时间周三 07:00..09:00 按原项目维护窗口停止；这是保守规则，不能替代维护公告识别。

正常完成及失败结算均等待回到挑战页，验证所选加成关闭后才结束。任务超时、守卫中止、设备错误或强制终止不能保证关闭加成；此类异常不会误报关闭成功，需要人工检查。具体原因及框架边界见 [FRAMEWORK_GAPS](docs/FRAMEWORK_GAPS.md)。

实际运行的原生日志和 `TraceSession`、`Debug` 图像写入 `.maaplus/`；测试证据也只写在仓库内。第三轮附带原生 OCR 模型，来源、官方版本依据和哈希见 [OCR 说明](resource/model/ocr/README.md)。第一轮没有 OCR 依赖。

## 重新迁移资源

```powershell
uv run python tools/migrate_legacy.py --source "D:\UserData\Documents\打包版"
```

源目录只读。输出为 `resource/image/` 下的 PNG（保留中文路径）、`yys/ui/generated/` 下的命名原生 locator、[迁移统计](docs/MIGRATION_OUTPUT.txt) 和完整 [迁移报告](docs/MIGRATION_REPORT.json)。44 个配置、656 个 BMP 和 8 个 PNG 已处理；9 个缺图引用明确列出。两个好友位是动作区域，不是缺失模板；`img/readme.md` 单列为非图片。

生成模块含中文属性名、`LOCATORS`、`CLICK_AREAS`、`METADATA`、原始 `DATA` 和来源路径。请勿手改生成文件；手工分组在 `yys/ui/__init__.py`，补充图色定义在 `yys/steps/buffs.py`。所有运行时识别经 `tick.match`，共享同一 tick 的截图、缓存和证据路径。

## 代码入口

| 路径 | 职责 |
|---|---|
| `yys/bootstrap.py` | 原生初始化、资源、trace、debug、全局守卫 |
| `yys/settings.py` | 严格 TOML/dataclass 校验 |
| `yys/navigation.py` | Scene、庭院枢纽、GraphNavigator；未实现场景明确 TODO |
| `yys/tasks.py` | CLI 与 App 共用注册表；优先级、context、超时 |
| `yys/handlers/battle.py` | 小状态机，按每次执行独立存储进度 |
| `yys/steps/` | 结算、准备、锁队伍、自动战斗、加成、层数选择 |
| `yys/guards.py`、`yys/recovery.py` | 中断处理与有限登录/重启脚本 |
| `yys/recognition.py` | 原生注册的图色、多结果、模板颜色复核 |
| `tools/migrate_legacy.py` | 确定性转换与问题清单 |

新任务通过同一 `App.task(context=..., priority=...)` 注册，入口和退出共享 `app.navigator`；`yys/flows/` 是小脚本，`yys/decisions/` 是纯决策，`yys/daily.py` 是宿主队列，`yys/persistence.py` 是原子日志。完整范围、逐文件映射和差异在 [PORTING](docs/PORTING.md)。
