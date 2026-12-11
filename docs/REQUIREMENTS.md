# YYS-MaaPlus 全量工程与产品需求规格书（Wave 1 已归档 + Wave 2–4 推进中 + Wave 5 实机副本巡检与代码深审新增）

- **更新日期**：2026-12-10（Wave 5 新增 20 项深审/实机/演进需求，总计 164 项）
- **代码基线**：`322e971` + Wave 1（71/71 `[x]`）+ Wave 2（22/33 `[x]`）+ Wave 3（19/22 `[x]`）+ Wave 4（12/18 `[x]`）+ **二轮实机 ADB 深度巡检基线**（2026-12-10 在 MuMu 15 `YYS-001-应用宝` `127.0.0.1:16384` 上只读巡检 14 组探索子副本实屏：`结界突破/寮突`、`秘闻副本(含竞速弹窗)`、`2026 妖气探索`、`地域鬼王`、`六道之门`、`契灵之境`、`英杰试炼`、`第二十八章` + `MuMuManager.exe info` 句柄实测 + Wave 4 逐行代码深审）
- **文档定位**：面向 Codex 与 Claude 的主需求池与并行排期规格书。
  - **Wave 5（Track AB–AF，20 项最新待办）**：直接结合 **Wave 4 新代码三路对抗深审** 与 **14 屏探索子副本实机 MaaFW 识别实测** 提出，聚焦：**8 项 P0 致命止血**（预防性清魂状态机 4 连崩、`soul_cleanup` 绕过星级毁 6★ / `guild_daily` OCR 绕过币种守卫与勋章误标功勋 / `pack_format` 验签前 ZIP 炸弹 / 飞书明文密钥、恢复链 7 处断档含 `emulator_power` 覆盖硬件身份与 MuMu 15 `main_wnd` 十六进制解析、`otherworld_demon` 永久 `pending` 死锁与全注册表漂移、`capture_tour` 调 `monkey` 违背只读与 `LiveRecorder` 破坏真机测试库、以及 2026 实机新抓出的 **`英杰试炼` 误点空地与漏检 / `妖气探索` 6 卡大厅改版 / `秘闻` 每周竞速拦截弹窗 / `寮突` 全新棋盘误报失败 / `地域鬼王` 跑马灯与感叹号误报**）、**Wave 4 前端/遥控/MCP/打包缺陷收口**、**拟人化防风控（`REQ-O2`）+ 500+ 逢魔密信题库 + 庭院/寮真写入闭环 + 道馆馆主 + 寄养整点抢坑 + 实机御魂赌胚**，以及 **CI 静态门禁实装、超 600 行巨石再拆分、寮管理官套件与跨主机多机集群协同**。
  - **Wave 4（Track X–AA，12/18 项已验收）**：剩余 6 项实机尾项（`REQ-X3`/`X5`/`X6`/`Z1`/`Z2`/`Z3`）与 Wave 5 联动收口。
  - **Wave 3（Track R–W，19/22 项已离线验收）**：剩余 3 项（`REQ-R5`/`V3`/`V4`）已与 Wave 5 `REQ-AE3`/`AF1` 对接。
  - **Wave 2（Track L–Q，22/33 项已离线验收）**：11 项待补（`REQ-O2`/`M4`/`O3`/`O4`/`M3`/`M5`/`Q3` 均在 Wave 5 给出明确破局路径）。
  - **Wave 1（Track A–K，71/71 项已离线验收）**：保留作为追溯基线。

---

## Wave 5 总览：Track AB–AF 分工与优先级矩阵（最新待办，二轮实机+三路深审驱动）

5 个低冲突 Track 按代码域解耦，可并行推进：

| Track | 模块范围 | 需求编号 | P0 | P1 | P2 | 建议并行边界 |
| --- | --- | --- | :-: | :-: | :-: | --- |
| **Track AB** | Wave 4 核心运行时、安全防线、恢复链、注册表与采录工具 P0 紧急止血 | `REQ-AB1` ~ `REQ-AB5` | 5 | 0 | 0 | `yys/console/{workers/{execution,run_loop,soul_capacity},services/{completions,queue_edits},models,service,safety,plans,arbitration,tour_api,recorder,audit_log}.py`, `yys/{guards,viewport_recovery,game_maintenance,emulator_power,emulators,pack_format,vault,pending_journals,capture_tour,fixture_promotion,cli,tasks}.py`, `yys/handlers/{soul_cleanup,guild_daily,demon_encounter,otherworld_demon,account_switch}.py`, `tools/promote_fixture.py`, `console/web/src/views/{LiveRecorder,PendingJournals}.tsx` |
| **Track AC** | 2026 探索子副本二轮实机巡检 P0/P1 紧急校准（英杰/妖气探索/秘闻竞速弹窗/寮突/探索新标/地鬼/契灵/遥测/町中） | `REQ-AC1` ~ `REQ-AC4` | 3 | 1 | 0 | `yys/ui/screens/{hero/hero_selection,team/yokai_seal,secret/secret_selection,raid/guild_board,courtyard/{explore,town},digui/{digui_filter,digui_challenge},qiling/qiling_map}.py`, `yys/handlers/{hero_experience,hero_skill,yokai_seal,secret,digui,qiling,investigation}.py`, `yys/{dungeon_choices,telemetry,routes}.py`, `tests/fixtures/live/**` |
| **Track AD** | Wave 4 前端视图交互、Bot/MCP/健康诊断、业务 Handler 断层与发布打包闭环修复 | `REQ-AD1` ~ `REQ-AD4` | 0 | 4 | 0 | `console/web/src/views/{StudioView,AdvancedPreferences,CaptureTourReview,EmulatorCenter}.tsx`, `console/web/src/utils/safetyLabels.ts`, `yys/console/{studio_devices,routes_devices,studio_tools,remote_frames,mcp_api,recorder_api,pack_api}.py`, `yys/{remote_bot,mcp_server,health_monitor,doctor,frame_stability,demon_routing,version_info}.py`, `yys/handlers/{delegation,shrine_return,courtyard_sweep}.py`, `tools/release/portable.ps1`, `.github/workflows/release.yml` |
| **Track AE** | 高价值玩法与防风控突破（拟人化引擎、500+ 密信题库、纯 OCR 清零、真写入日常/道馆馆主/寄养抢坑、实机御魂赌胚与斗技 BP） | `REQ-AE1` ~ `REQ-AE4` | 0 | 3 | 1 | `yys/humanization.py`(新), `yys/data/demon_quiz.json`, `yys/handlers/{mentor,coop_chess,dojo,dark_domain,foster,soul_enhance,duel}.py`, `yys/{soul_scoring,duel_bp}.py`, `yys/ui/screens/**` |
| **Track AF** | 工程质量门禁（CI `ruff`/`pyright`/覆盖率）、超 600 行巨石再拆分、寮管理官套件与跨机多机集群协同 | `REQ-AF1` ~ `REQ-AF3` | 0 | 1 | 2 | `.github/workflows/ci.yml`, `README.md`, `yys/handlers/{exploration,liudao}.py`, `yys/{routes,notifications,tasks,steps,task_runtime}.py`, `yys/console/{backup,scheduler,squad}.py`, `yys/handlers/guild_officer.py`(新), `console/web/src/{styles.css,__tests__/**}` |

### Wave 5 推荐里程碑排期

1. **Wave 5 · Sprint 1（全量 P0 安全/状态机/实机止血）**：`REQ-AB1..AB5`, `REQ-AC1..AC3`（先消灭清魂死循环、毁 6★/绕过币种守卫/ZIP 炸弹、待机唤醒自毁与 MuMu 15 十六进制句柄、彼世逢魔永久死锁、`capture_tour`/`LiveRecorder` 风险，同步修好实机刚抓出的英杰/妖气探索/秘闻弹窗/寮突误报/地鬼跑马灯）。
2. **Wave 5 · Sprint 2（实机微调 + Wave 4 前端/遥控/MCP/Handler/打包收口）**：`REQ-AC4`, `REQ-AD1..AD4`（修复契灵 `+` 误读与遥测斜杠体力、修完 4 大前端视图和 Bot/MCP 并发缺陷、补齐 2/2 双首领与 4 个 Handler 断层、打通 `portable.ps1` + GitHub Release 自更新与社区包消费）。
3. **Wave 5 · Sprint 3（防风控与核心玩法大跃升）**：`REQ-AE1..AE3`, `REQ-AF1`（落地 0% 空白的拟人化引擎、扩容 500+ 逢魔题库并清零 9 个纯 OCR 界面推升覆盖率至 ≥60%、落地庭院/神龛/摸鱼真写入+道馆馆主+寄养整点抢坑、收紧 CI 并拆完超 600 行巨石）。
4. **Wave 5 · Sprint 4（终极玩家自动化与集群生态）**：`REQ-AE4`, `REQ-AF2..AF3`（实机御魂赌胚强化与名仕+ BP 接线、阴阳寮管理官自动化套件、跨主机多机集群协同与全副本 ROI/6★/绘卷归因）。

---

## Wave 5 进度清单（12/20 已离线验收）

### Wave 5 · P0（状态机死循环 / 资产销毁与安全漏洞 / 恢复链断档 / 二轮实机探索副本阻断）
- [x] `REQ-AB1` 根治预防性清魂状态机 4 连崩（`soul_capacity_boundary` 遭脱敏剥离死循环、落入终态污染历史、双倍计次、回滚清零进度与非法 `native+feed` 死锁）
- [x] `REQ-AB2` 根治 4 处资产销毁与安全漏洞（`soul_cleanup` 绕过星级毁 6★、`guild_daily` OCR 绕过币种守卫与勋章误标功勋、逢魔付费宝箱守卫、`pack_format` 验签前 ZIP 炸弹与飞书明文密钥）
- [x] `REQ-AB3` 修复恢复链与设备控制 7 处断档（待机唤醒覆盖硬件身份、切号吞掉 `recovered_to_home`、`ViewportRecovery` 吞异常与掩盖守卫、`team_dialog_guard` 600ms 必崩、维护 5s 误弃、MuMu 15 `main_wnd` 十六进制句柄与重启误判 `boot_completed`）
- [x] `REQ-AB4` 修复 `otherworld_demon` 永久 `pending` 死锁/漏结算/锁阵撞预设，及全注册表（`safety`/`plans`/`arbitration`/`tasks`/`daily_goals`）一致性漂移
- [x] `REQ-AB5` 修复 `capture_tour` 调 `monkey` 违背只读与 `waiting_after_input` 死锁、`LiveRecorder` 未确认活点与破坏真机测试库、`fixture_promotion` 漏筛与缓存泄漏
- [x] `REQ-AC1` 实机 2026 `英杰试炼` 定位器修复（消除 `鬼兵演武` 误点左下空地与 `兵藏秘境` 100% 漏检）+ 2026 多英杰切换适配
- [x] `REQ-AC2` 实机 2026 `妖气探索` 6 卡大厅重构（替代已淘汰的旧版 `妖气封印`）+ `秘闻副本` 每周 `秘闻挑战开启·竞速/百战` 弹窗拦截与 2026 新秘闻补全
- [x] `REQ-AC3` 实机 `寮突` 全新棋盘误报 `寮突失败` 修复 + 探索底栏动态 `新` 绿标防遮挡 + `地域鬼王` 跑马灯误报与 `今日挑战` 误中感叹号修复

### Wave 5 · P1（实机微调 / Wave 4 前端与遥控修补 / 打包发布 / 防风控 / 玩法真写入 / CI 与模块化）
- [ ] `REQ-AC4` 实机 `契灵之境` 空槽 `+` 误读 `'X'` 与五倍/自动控件校准 + `telemetry.py` 体力斜杠/小数修复 + `Scene.TOWN` 备用皮肤锚点修复
- [ ] `REQ-AD1` 修复控制台 4 大视图交互与接线缺陷（`StudioView` 补全 6 项町中/结界皮肤标点、`AdvancedPreferences` 切回 `legacy` 死锁与缺失开关、`CaptureTourReview`、`EmulatorCenter` 串号别名与日历冲突）
- [x] `REQ-AD2` 修复 `RemoteBots`/`RemoteFrames`/`MCP`/`doctor` 并发与协议缺陷（重启用杀线程、事件去重丢失重试、`tick_busy` 废图、MCP `_smoke`/`_enqueue`/SQLite 500/`params: null`、`doctor --device` 越界刷屏）
- [ ] `REQ-AD3` 修复 Wave 4 剩余业务 Handler 断层（`delegation` 残卡崩溃/子页卡死、`soul_cleanup` 未切 `已弃置`、`shrine_return` 非全选失败、`guild_daily` 实机心愿页与折叠侧栏、`demon_encounter` 集结重叠与 2/2 双首领独立预设）
- [x] `REQ-AD4` 修复发布打包与社区包闭环（`portable.ps1` 补 `--extra bots`、`release.yml` 真正发布 GitHub Release + 验签更新、`pack_format` 损坏归档隔离与 `skin`/`souls` 包运行时消费）
- [x] `REQ-AE1` 落地防风控拟人化引擎 `yys/humanization.py`（填补 `REQ-O2` 0% 空白：截断二维高斯点击、费茨定律微抖滑动、疲劳节律、定时抖动与宵禁窗）
- [ ] `REQ-AE2` 逢魔密信题库扩容（`12 → 500+` 题）+ 剩余 9 个纯 OCR 界面实机校准，推进 `REQ-M3`/`REQ-M4`/`REQ-M5` 覆盖率 ≥60%
- [ ] `REQ-AE3` 庭院/神龛/摸鱼「真写入」闭环 + 师徒/协同对弈落地 + 道馆自动进馆打馆主与狭间校准 + 结界寄养整点精准抢高星坑与小号放卡联动
- [ ] `REQ-AF1` CI 静态门禁升级（全规则 `ruff` + 核心 `pyright` + `--cov` + `soak`）+ 15 个超 600 行巨石再拆分 + 前端核心组件单测补齐与 `README` 同步

### Wave 5 · P2（实机赌胚与斗技 BP / 寮管理官 / 跨机集群与全资产归因）
- [ ] `REQ-AE4` 御魂实机视觉解析与自动赌胚强化闭环（`SoulDetailReader` + 刷本自动锁好胚 + 停损强化）与斗技名仕+ 实时 BP 接线
- [x] `REQ-AF2` 阴阳寮管理官自动化套件（定时自动开道馆/狭间/狩猎/宴会、成员活跃度只读审计与双确认每周功勋发放）
- [ ] `REQ-AF3` 跨主机多机集群协同桥接（Cross-Host `SquadCoordinator` + 统一舰队看板）与全副本 ROI / 6★ 掉率 / 绘卷收益归因

### 2026-12-10 Wave 5 离线验收记录

- 逐条核对 AB1–AD4 的审计证据，当前代码均已按改造目标修复，`tests/test_wave5_*.py` 等文件覆盖各项回归。`daily_goals` 未给 `guild_feast` 设固定时段，因为寮宴会时间由寮周历的 `feast_at` 配置；`courtyard_sweep` 全天可做，无需时段。
- AC1–AC3 的实拍整屏均已入库 `tests/fixtures/live/`，并有原生回放用例。尚未在实机重跑全库零碰撞回归与 `yys doctor --device`。
- 仍未勾选的项：AC4 的 `自动探查` 定位器已存在但未接入设置和处理器，且缺少仅文字命中的备用町中皮肤实拍；AD1 缺少 `AdvancedPreferences` 与 `EmulatorCenter` 别名去重的 Vitest，以及真实浏览器截图记录；AD3 的御魂星级仍靠 OCR 读取（误读时安全拒绝），未做 1–5 星图标模板。
- AE1 新增 `yys/humanization.py` 与 `[humanization]` 配置节（`off`/`subtle`/`standard`，可选种子，疲劳起始分钟数）。`off` 保持原有输入路径不变。启用后点击为截断二维高斯分布并带会话级漂移，全部落在原有内缩 70% 安全框内；点击前延迟与滑动时长按费茨定律随距离增长；滑动在贝塞尔路径上叠加首尾归零的细微正弦抖动；连续运行超过设定时长后操作间隔逐步放大，并仅在队列项之间偶发 3–12 秒停顿，不进入战斗等待。定时计划新增 `jitter_minutes`（0–60），按计划与名义时间生成稳定的随机推迟，只推迟不提前以免同一时刻被重复触发，且不越过窗口截止和活跃时段，间隔计划的推迟不超过间隔的一半。宵禁沿用计划已有的活跃时段。控制台在任务配置页提供强度与疲劳设置，在定时编辑器提供随机推迟，已在真实浏览器桌面浅色、深色与手机视口完成保存操作验收。`tests/test_humanization.py` 覆盖 1 万次采样落框与非均匀分布、任意框与种子、可复现、滑动平滑、疲劳节律、计划推迟边界和不重复触发。
- AF2 的 `yys/handlers/guild_officer.py` 已存在，并已接入寮周历与权限检查。

### 2026-12-10 二轮实机 ADB 巡检与三路代码深审摘要（Wave 5 证据来源）

- **二轮实机探索副本巡检**（MuMu 15 `YYS-001-应用宝` `127.0.0.1:16384`，零消耗只读，14 屏实拍经原生 MaaFW 逐屏实测）：
  - `英杰试炼`：`英杰技能本/经验本_鬼兵演武副本` 误中 `(27, 662)` 左下空地，`传承试炼副本`（`兵藏秘境`）100% 漏检；新增左上角多英杰切换钮。
  - `妖气探索`：2026 已彻底改版为 6 卡大厅（`经验妖怪 2/2`/`金币妖怪 2/2`/`石距副本 2/2`/`愤怒的石距`/`守护历练`/`式神碎片`），实机 `Detected scene: None` 且旧 `探索_妖气封印` 100% 漏检。
  - `秘闻副本`：每周首进弹出全屏 `秘闻挑战开启·竞速` 遮罩，却被误判为 `Scene.SECRET_SELECT` 并穿透命中 `进入秘闻`/`花赠我心人`；新增 2025–2026 秘闻未入 `SECRET_CHOICES`。
  - `结界突破/寮突`：全未打 `0.00%` 棋盘误报 `寮突失败@(782, 620)`；探索底栏动态闪烁绿色 `新` 角标覆盖图标右上角。
  - `地域鬼王`：`今日挑战` 误中顶部标题感叹号 `(755, 25)`、`地点标题` 误中顶部抽卡跑马灯 `'临!'@(113, 32)`。
  - `契灵之境`：空槽 `+` 被 `qiling_count_0` 误读为 `'X'`、`当前地域` 漏检；顶栏新增 `鸣契石 0/200` 与 `探查券 1/30`，底栏含 `五倍`/`自动` 切换。
  - `MuMuManager.exe info -v 0` 实测返回十六进制 `"main_wnd": "014A0D58"` 与 `"render_wnd": "1D100E70"`（不含 `window_handle`/`hwnd`），导致 `emulators.py:130` 恒返回 `hwnd=0`。
  - `yys doctor --device 127.0.0.1:16384` 离线依赖检查通过且 `duplicate_locator=0`，但会打印无关设备的 25 条预设告警与错误设备的渲染历史。
- **三路代码深审覆盖**：核心运行时/恢复/遥控/MCP/打包 + 玩法/采录/前端视图 + 全仓注册表/测试覆盖/巨石文件体检，共计核实 40+ 处精确行号缺陷，全部收敛为 Wave 5 的 20 项可执行规格。

---

## Wave 4 总览：Track X–AA 分工与优先级矩阵（12/18 已验收）

4 个低冲突 Track 按代码域解耦，可并行推进：

| Track | 模块范围 | 需求编号 | P0 | P1 | P2 | 建议并行边界 |
| --- | --- | --- | :-: | :-: | :-: | --- |
| **Track X** | 实机真屏 P0 紧急校准与防卡死修复（3D 黑屏 / 町中与结界多皮肤 / 探索三栏钱包 / 2026 逢魔 / 式神委派 / 御魂整理与 `UR` 硬保护） | `REQ-X1` ~ `REQ-X6` | 6 | 0 | 0 | `yys/{navigation,routes,telemetry,profiler,guards}.py`, `yys/ui/{skin_calibration,screens/courtyard/{town,explore},screens/guild/{barrier,shrine},screens/demon_encounter/demon_encounter,screens/exploration/delegation,screens/inventory/{soul_inventory,shikigami_return}}.py`, `yys/handlers/{demon_encounter,delegation,soul_cleanup}.py`, `tests/fixtures/live/**` |
| **Track Y** | Wave 3 代码深审硬伤修复与稳定性收口（CLI 崩溃 / `kirin` 仲裁与 6–23 时段 / 维护重启等待 / Bot&MCP 实时截屏与录制稳帧 / 重复定位器清零） | `REQ-Y1` ~ `REQ-Y5` | 3 | 2 | 0 | `yys/{cli,pack_format,doctor,game_maintenance,remote_bot}.py`, `yys/console/{__init__,arbitration,guild_calendar,task_info,mcp_api,recorder}.py`, `yys/handlers/kirin.py`, `yys/ui/screens/guild/guild_activities.py`, `pyproject.toml` |
| **Track Z** | 2026 新玩法扩展、预防性资产守护与双渠道（应用宝+官服）双开实机生态 | `REQ-Z1` ~ `REQ-Z4` | 0 | 3 | 1 | `yys/handlers/{otherworld_demon,courtyard_sweep,shrine_return,guild_daily,account_switch,solo,mentor,coop_chess}.py`, `yys/console/{squad,worker,safety}.py`, `yys/{tasks,settings/**}.py` |
| **Track AA** | 只读安全实机巡游采录命令 `yys capture-tour`、Studio 批量防碰撞晋升与 MuMu 渲染体检 | `REQ-AA1` ~ `REQ-AA3` | 0 | 2 | 1 | `yys/capture_tour.py`(新), `yys/cli.py`, `yys/doctor.py`, `yys/health_monitor.py`, `yys/console/{studio_api,recorder}.py`, `tools/promote_fixture.py`, `console/web/src/views/StudioView.tsx` |

### Wave 4 推荐里程碑排期

1. **Wave 4 · Sprint 1（全量 P0 实机与崩溃止血）**：`REQ-Y1..Y3`, `REQ-X1..X3`（先消灭 `yys` 全 CLI 缺 `cryptography` 必崩、`kirin` 仲裁拼写错与维护探测 2.8s 必败，再修 MuMu 3D 黑屏死锁、町中误判庭院/结界皮肤漏检、探索三栏顶栏读错币种）。
2. **Wave 4 · Sprint 2（2026 核心玩法真机重构）**：`REQ-X4..X6`, `REQ-Y4..Y5`（重构 2026 逢魔双入口、式神委派、御魂原生筛选批处理与 `方案中`/`UR` 硬保护，补齐 Bot/MCP 实时截屏与录制器过渡稳帧，清零 104 处重复定位器）。
3. **Wave 4 · Sprint 3（自动化实机巡检与 2026 新玩法）**：`REQ-AA1..AA2`, `REQ-Z1..Z3`（落地 `yys capture-tour` 一键全屏只读巡游与防碰撞晋升流水线，上线「彼世逢魔」「摸鱼行动」「庭院小动物/红点」并完成应用宝+官服双开联测，顺势收口 `REQ-R5`/`REQ-V3`/`REQ-V4`/`REQ-M3`/`REQ-M5`）。
4. **Wave 4 · Sprint 4（预防性资产守护与渲染体检）**：`REQ-Z4`, `REQ-AA3`（御魂 `N/7000` 阈值间隙自动清魂、MuMu 图形渲染后端与黑屏率健康体检）。

---

## Wave 4 进度清单（12/18 已验收）

### Wave 4 · P0（实机实测阻断 / 3D 黑屏死锁 / CLI 必崩 / 2026 改版失效）
- [x] `REQ-X1` MuMu 15 3D 视口黑屏自愈（2D HUD 存活但 3D 庭院/町中/结界全黑时的两级自动恢复与异常埋点）
- [x] `REQ-X2` 2026 多皮肤 `Scene.TOWN` 误判为 `Scene.COURTYARD` 根治 + `结界皮肤` 入口漏检校准 + `ShrineUI` 功勋商店定位加固
- [ ] `REQ-X3` `ExploreUI` 三栏顶栏（挑战券/突破券/体力）图标锚定动态钱包 OCR 修复 + `explore/六道之门入口` 实机偏移校准
- [x] `REQ-X4` 2026 `逢魔之时` 实机全链路重构（过场 `跳过`/卑弥呼对话、双入口大厅「彼世/现世」、17:00–23:00、23 处定位器校准与零误报）
- [ ] `REQ-X5` 实机 `式神委派` 场景检测与定位器重构（修复 `Detected scene: None`、消除六星勾玉 `999999` 误匹配）
- [ ] `REQ-X6` 实机 `御魂整理` 定位器重构、原生筛选面板极速批处理、`方案中` 硬保护与 `式神录 UR` 稀有度返魂硬保护
- [x] `REQ-Y1` 修复 `yys` CLI 全命令因 `pack_format.py`/`console/__init__.py` 急切导入 `cryptography` 崩溃 + `doctor --device` ADB 回退与诊断增强
- [x] `REQ-Y2` 修复 `arbitration.py:9` `'kirins'` 拼写错误导致麒麟跌出 P1 + 同步 2026 狩猎战 `周一~周四 6:00–23:00` 全天时段
- [x] `REQ-Y3` 修复 `game_maintenance.py:98-132` 维护探测重启游戏后仅等 2.8s 必失败（扩展至完整重启登录与浮层清理周期）

### Wave 4 · P1（实时遥控与录制稳帧 / 重复定位器清零 / 2026 新玩法 / 双渠道双开 / 自动巡游采录）
- [x] `REQ-Y4` 修复 `remote_bot.py` `/shot` 与 `mcp_api.py` 仅回传过期缓存图（支持按需实时截屏）+ `recorder.py` 点击后动画稳帧等待与自适应模板框
- [x] `REQ-Y5` 清零 `doctor` 遗留 104 处 `duplicate_locator` 告警、修正 `pyproject.toml` 过时描述与 `guild_activities` 主厅祈愿/昵称误报校准
- [ ] `REQ-Z1` 2026 新玩法支持：**彼世逢魔**（`otherworld_demon`，全天开放，接入新版逢魔大厅与阵容上锁）
- [ ] `REQ-Z2` 2026 寮与庭院免费日常补齐：**摸鱼行动**（0/8 周奖）、**庭院宠物后院/小动物**、**地藏像/万华牌红点**与 `REQ-V3` 实机收口
- [ ] `REQ-Z3` 双渠道客户端（**应用宝腾讯服 `YYS-001` + 网易官服 `YYS-002`**）登录/切号校准与双开真机协同组队闭环验收
- [x] `REQ-AA1` 只读安全实机巡游采录命令 `yys capture-tour`（零消耗自动巡游 12+ 界面抓屏并产出真机命中/漏检/误报体检矩阵）
- [x] `REQ-AA2` Studio / `LiveRecorder` 批量采录入库与跨场景零碰撞自动校验晋升流水线

### Wave 4 · P2（预防性资产守护与渲染健康治理）
- [x] `REQ-Z4` 御魂库容预防性守护（基于实拍 `N/7000` 实时读数，达到阈值后在任务间隙自动触发原生批处理清魂防爆仓）
- [x] `REQ-AA3` MuMu 15 / 雷电 9 图形渲染后端只读体检与 3D 黑屏/冻屏历史率告警

### 2026-12-09 实机 ADB 巡检基线摘要（Wave 4 证据来源）

- 巡检环境：MuMu 15 `YYS-001-应用宝`（`127.0.0.1:16384`，`D:\MuMuPlayer\nx_main\adb.exe`，`1280×720`，只读观察零消耗、零进战、零领取）+ 休眠实例 `YYS-002-官服`。
- 实拍并经原生 MaaFW 逐屏实测 12 组真实画面：`探索`、`式神委派`、`庭院`、`町中（樱夜皮肤）`、`逢魔过场与卑弥呼对话`、`2026 逢魔双入口大厅（彼世/现世）`、`逢魔·极开场横幅与现世逢魔地图`、`阴阳寮大厅（含摸鱼行动 0/8）`、`神社（狩猎战 周一~周四 6:00-23:00）`、`结界（粉鲤海滩皮肤）`、`花合战`、`式神录（含 UR 页签）`、`御魂主界面（3615/7000）与御魂整理原生筛选面板（含 方案中 徽标）`，以及返回庭院时当场捕获的 **MuMu 15 3D 视口全黑渲染故障**。

### 2026-12-10 实施验收记录

- X1 使用实际黑屏和正常樱夜夜景复现视口判断，回放验证软恢复、一次授权重启与人工挂起。Y1 在测试进程的 PATH 无 ADB 时自动找到 MuMu 自带 ADB。AA3 在该机器读出 Vulkan、60 FPS 和 6144 MiB。
- X2、X4、Y5 实拍补齐樱夜町中、粉鲤结界、神社、祈愿和新版逢魔过场、双入口、开场横幅与地图。现世通过 `0/4 → 4/4 → 达摩回执` 和 `22:30` 离线回放。`doctor` 无重复定位器告警，355 张已审阅样本通过六种图像条件，无次级场景冲突或胜出误判。未知场景 p95 为 `6.19 ms`，全局守卫 p95 为 `0.77 ms`。
- Y4 在同一台空闲模拟器实测 MCP 和 Bot 截屏处理，两次紧邻请求共用一次实时 ADB 采集，两种输出图片可解码。
- X3 实拍三栏读数为挑战券 `3871`、突破券 `21/30`、体力 `39000`。历史独立实拍含四栏，两栏回放截取实际画面的突破券和体力区域，仍待一张独立两栏实拍。
- X5 实机进入委派列表、详情和选人界面，六星奖励样本没有读出虚假勾玉。选人卡在当前皮肤隐藏了部分名字，不能确认符合条件的阵容时停止，验收操作停在消耗体力的出发键前。
- X6/Z4 实拍 `3615/7000`、四件原生全选和单件奉纳预览，清除选择后库存一致。离线验证库存 `6500/7000` 时经授权可在轮次边界插入批处理，确认 `6499/7000` 后续跑。神龛实际进入 R 卡预览并取消。启用现成方案、贪吃鬼批量喂食与十倍提速仍待验收。
- Z1 实机确认彼世全天开放、挑战需要体力，通关巫女大蛇·悲鸣后开放难度；`60/60` 是双倍掉落加成库存。当前账号未展示难度和消耗价，运行时安全跳过，等待已解锁账号完成挑战与阵容锁定联测。
- Z2 实机确认阴阳寮摸鱼 `0/8` 和福运御守 `14/14`。保存进度会消耗御守，次周实际完成玩法后经邮件发放，真蛇储存奖励还可能额外消耗体力。已接只读诊断和永久勾玉卡的正向回执回放。`courtyard_sweep --live-check` 已自动往返宠物小屋、后院与庭院，读到赠礼被操作牌遮挡、两处选食提示及后院货币 `9`。万华牌本期实拍规则显示玩法奖励、分享和勾玉购买。宠物领礼、地藏像与其他免费纸人仍待正向领取回执。
- Z3 已离线验证双渠道判断、SDK 人工挂起和经显式授权的二维码通知附件。现场仅连接 `YYS-001-应用宝`，双开组队、掉线重连、真蛇、师徒和协同对弈保留为实机待验。
- AA1 在应用宝实例执行一次明确选定的 12 屏巡游，`73.50` 秒完成采集并回庭院，随后生成 HTML 与 JSON。花合战另外完成实拍，现世逢魔当时关闭。过场期间每个路由只发一次导航输入，避免旧画面仍可见时重复点击。
- AA2 在桌面浅色、深色和手机视口中实际加载截图、标注和导出，并实际拖框验证了像素选区和建议 ROI。通用返回箭头被跨场景检查拦截，紧凑大厅标题模板通过 606 张可检验帧。付费战斗与御魂资产提交的验收使用离线回放。
- 统一回归通过 2,832 项非原生 Python 测试、236 项 MaaFW 原生回放和 155 项前端测试，UI 契约与资源引用全部通过。

---

## Wave 3 总览：Track R–W 分工与优先级矩阵（19/22 已离线验收）

6 个低冲突 Track 按代码域解耦，可并行推进：

| Track | 模块范围 | 需求编号 | P0 | P1 | P2 | 建议并行边界 |
| --- | --- | --- | :-: | :-: | :-: | --- |
| **Track R** | Wave 2 深审修复：性能回退根治、崩溃/安全修补与未接线收口 | `REQ-R1` ~ `REQ-R5` | 3 | 2 | 0 | `yys/{navigation,routes,guards,task_runtime,cloud_sync,vault,webhook_transport,metrics,tray,window_manager,emulator_power}.py`, `yys/console/{studio_*,squad}.py`, `console/web/public/sw.js` |
| **Track S** | 超大巨石拆分、配置免停机热重载、7×24 泄漏自检与操作审计 | `REQ-S1` ~ `REQ-S4` | 0 | 3 | 1 | `yys/console/{service,api,worker,audit_log}.py`, `yys/settings.py`, `yys/health_monitor.py`(新), `console/web/src/{App,views/SettingsView,views/TaskPlansView,views/SchedulesView}.tsx`, `tests/test_soak_7x24.py`(新) |
| **Track T** | 周三停服维护自动唤醒、EDF 冲突仲裁器与每日目标进度板 | `REQ-T1` ~ `REQ-T3` | 1 | 2 | 0 | `yys/guards.py`, `yys/console/{scheduler,worker,service}.py`, `yys/telemetry.py`, `console/web/src/views/{SchedulesView,DailyDigest}.tsx` |
| **Track U** | 双向远程 Bot 遥控（Telegram/飞书/钉钉）、本地 `yys mcp` 与快捷指令 Token | `REQ-U1` ~ `REQ-U3` | 0 | 2 | 1 | `yys/remote_bot.py`(新), `yys/mcp_server.py`(新), `yys/cli.py`, `yys/console/{api,auth,service}.py` |
| **Track V** | 副本收益 ROI 预测、预设御魂冲突体检与高价值长尾玩法补齐 | `REQ-V1` ~ `REQ-V4` | 0 | 3 | 1 | `yys/telemetry.py`, `yys/roster_audit.py`(新), `yys/handlers/{solo,roster_catalog,personal,courtyard_sweep,shrine_return,mentor,coop_chess}.py`, `console/web/src/views/{HistoryStatsView,TeamPresetSettings}.tsx` |
| **Track W** | 3 分钟新手引导、实况操作录制器（转活动包/Fixture）与 Ed25519 签名社区包 | `REQ-W1` ~ `REQ-W3` | 0 | 2 | 1 | `console/web/src/views/{OnboardingWizard,StudioView}.tsx`, `yys/console/studio_tools.py`, `yys/pack_format.py`(新), `tools/promote_fixture.py` |

### Wave 3 推荐里程碑排期

1. **Wave 3 · Sprint 1（性能回退根治 + 运行时崩溃与云同步止血 — 全部 P0）**：`REQ-R1..R3`, `REQ-T1`（压回视觉延迟至 `<20ms`/`<1.5ms`、修 `studio_devices` 必崩/`tray` 漏报 `manual_hold`/`squad` 死锁/坚果云弱 ETag/OTLP SSRF、解决周三维护直接 ABORT 杀死全天队列）。
2. **Wave 3 · Sprint 2（架构解耦 + 调度升级 + 控制台补齐 + Wave 2 离线收口）**：`REQ-R4..R5`, `REQ-S1..S3`, `REQ-T2..T3`（拆巨石、热重载、7×24 压测、EDF 时间窗仲裁、待核对账本与寮周历前端接线）。
3. **Wave 3 · Sprint 3（双向远程操控 + AI 生态 + 资产智能 + 极速上手）**：`REQ-U1..U2`, `REQ-V1..V3`, `REQ-W1..W2`（Telegram/飞书/钉钉反向遥控、标准 `yys mcp` Server、副本 ROI 与预设御魂体检、庭院小纸人/单人魂海日轮/神龛返魂、新手引导与实况录制器）。
4. **Wave 3 · Sprint 4（生态闭环与审计治理）**：`REQ-S4`, `REQ-U3`, `REQ-V4`, `REQ-W3`（审计日志、快捷指令作用域 Token、师徒/协同对弈、Ed25519 签名 `.yyspack` 社区包协议）。

---

## Wave 3 进度清单（19/22 项已离线验收）

### Wave 3 · P0（性能回退根治 / 运行时必崩 / 安全加固 / 维护中断止血）
- [x] `REQ-R1` 根治 Wave 2 视觉性能回退：未知场景 `39.46ms → <20ms` & 全局守卫 `5.71ms → <1.5ms`
- [x] `REQ-R2` 修复 `studio_devices:49` 必崩、`studio_tools`、`squad` 永久锁设备、`tray` 漏报 `manual_hold` 与 `emulator_power`/`window_manager` 6 处运行缺陷
- [x] `REQ-R3` 云同步弱 ETag（坚果云/Nextcloud）与自建 S3 兼容、DPAPI 跨机恢复、Webhook 双栈回退与 OTLP SSRF/Flush 加固
- [x] `REQ-T1` 周三停服维护智能感知、安全关加成进入 `maintenance_wait` 与开服自动唤醒续跑

### Wave 3 · P1（模块化重构 / 调度与资产智能 / 双向遥控与 MCP / 零门槛 Studio）
- [x] `REQ-R4` 补齐 Wave 2 剩余未接线前端入口（`pending` 账本核对、寮周历批量安装、`/metrics` 面板）与 `sw.js` 构建版本化清旧缓存
- [ ] `REQ-R5` 收口 Wave 2 剩余 11 项中的全部可离线工程尾项（日挂机上限、真蛇协同、雷电降帧/自动静音/冻屏重启、绘卷掉落闭环、前端单测与 CI 验证）
- [x] `REQ-S1` 核心巨石文件模块化拆分（Backend `service.py` 2899 行/`settings.py`/`worker.py`/`api.py` & Frontend `App.tsx`/`SettingsView`/`TaskPlansView`/`SchedulesView`）
- [x] `REQ-S2` 配置安全热重载（免停机生效）与精细化设备锁定策略
- [x] `REQ-S3` 7×24 长稳运行自检看门狗（内存/句柄/WAL 自治理）与 10,000 轮离线加速混沌压测套件
- [x] `REQ-T2` 截止时间优先（EDF）多任务/多账号/小队调度冲突仲裁器与窗前柔顺排空（Soft Drain）
- [x] `REQ-T3` 游戏自然日「今日目标进度板」（Daily Goal Tracker）与一键补跑未完成日常
- [x] `REQ-U1` 双向聊天机器人遥控引擎（Telegram 长轮询 / 飞书长连接 / 钉钉 Stream：`/status`、`/shot`、`/run`、`/dismiss-hold`）
- [x] `REQ-U2` 标准本地 MCP Server（`yys mcp`）：只读巡检/回放剖析工具与显式授权受控操作工具
- [x] `REQ-V1` 副本每体力/每分钟收益 ROI 分析与绘卷/爬塔/超鬼王达标预测引擎
- [x] `REQ-V2` 离线式神录/御魂预设资产快照与「战前御魂缺失/冲突体检」
- [ ] `REQ-V3` 高价值玩法补齐：庭院小纸人全扫（`courtyard_sweep`）、永生之海/日轮单人模式与安全神龛返魂（`shrine_return`）
- [x] `REQ-W1` 新手 3 分钟交互式引导向导（Onboarding Wizard：扫描模拟器→修分辨率→选画像→校皮肤→跑冒烟）
- [x] `REQ-W2` 实况操作录制器（Live Action Recorder：边点边抽模板+ROI，一键导出声明式活动包草稿或回归 Fixture）

### Wave 3 · P2（审计、快捷触发、长尾社交与签名社区生态）
- [x] `REQ-S4` 控制台管理操作审计日志（Audit Trail）与只读检索导出
- [x] `REQ-U3` iOS 快捷指令 / Android Tasker 最小权限作用域 Token 触发器
- [ ] `REQ-V4` 师徒守护日常（`mentor`）、协同对弈（`coop_chess`）与突破券清票阈值动态联动
- [x] `REQ-W3` Ed25519 签名纯声明式社区资源包协议（`.yyspack`：题库/活动包/皮肤包/御魂评分集安全分发）

### 2026-12-09 离线验收记录

- R1：281 张实拍样本、6 种扰动、100 个场景谓词共 168,600 次判定。胜者误判、次级碰撞、原生异常均为 0。独立原生复测 p95 庭院 6.95 ms、未知场景 6.30 ms、灯笼 0.46 ms、全局守卫 0.67 ms。
- R4、S2、T3、S4、U3：在 Chrome 桌面浅色、桌面深色和手机视口操作检查。双构建切换验证 PWA 清理旧缓存。热重载验证正在执行的御魂任务保留配置、下一任务读取寄养新参数、串号修改被拒。今日目标覆盖北京时间 06:00 重置、完成回执与并发补跑去重。审计覆盖签名篡改检测与筛选导出。快捷令牌覆盖方案限权、仅首次展示、过期和撤销。
- S3：四个模拟设备、八个账号经过虚拟一周的 10,000 轮任务，覆盖 SQLite、并发入队和 WebSocket 重连。
- T1：用离线回放验证 5 场御魂任务在第 2 场后进入维护等待，重启控制台后保留队首，08:58 探测维持等待，09:00 核对庭院后续刷 3 场。
- U2：验证全部 14 个工具的 JSON-RPC 入口、只读工具清单、控制工具显式开启及高风险配置审批。设备工具连接同一工作区的回环控制台。
- R2、R3 的离线验收覆盖 ADB 回退、过期节能记录清理、失效小队解绑、托盘挂起提示、弱 ETag 更新、S3 条件写入、DPAPI 跨用户锁定、Webhook 双栈和 OTLP 批量发送。云接口按协议模拟，实际云账号联测待补。
- T2 用 100 场御魂任务回放验证在第 2 场结算后让出设备，19:00 运行阴界之门并记下第 36 回合，随后继续剩余 98 场。验证了相同截止时间下的账号公平性和过窗记录。
- S1 的八个核心文件及拆出的职责模块均在 600 行以内。原导入路径和 HTTP API 保留。浏览器复验了设置、方案与定时编辑流程。
- U1 的离线验收覆盖全部 11 个命令、白名单、图片回传、飞书与钉钉 SDK 消息及卡片回执、去重、审计，以及高危参数被 403 拒绝。三个平台的真实凭证和消息联测待补。
- V1 在桌面和手机视口检查副本收益、胜率曲线及体力不足时的活动预测。V2 用实拍识别空槽，并用离线样本验证缺魂红标分支和体检提示。缺魂红标正例的游戏整屏采集待补。
- W1、W2、W3 均在 Chrome 桌面浅色、桌面深色和手机视口操作验收。隔离环境走完首次引导，三次标点生成活动包草稿与含六帧的回归目录，签名资源包完成预览、安装及回滚。
- R5 已验收日累计设备及账号上限、已绑定模拟器自动静音和单人副本冻屏恢复。冻屏回放完成前 2 场后在开战前超时，经模拟实例重启，续跑剩余 1 场。节能策略经本机管理员确认，`--live-check` 会在启动前拦截启用模拟器操作的工作区。雷电仅在本机 CLI 明示逐实例降帧且能读回原帧率时生效。九个指定前端组件已有独立测试。真蛇组队、绘卷三档实拍、雷电实机与远端 CI 待补。
- V4 的探索到个突闭环已离线验证 27/30 达阈值后排入清票任务。
- Python 全量回归含原生识别共 2,956 项通过，末轮非原生回归 2,753 项与安全门禁等 64 项复测通过。Vitest 155 项与 Playwright 30 项通过。按 `uv.lock` 安装的独立 Wheel 冒烟通过。离线体检仍报告 104 个重复定位器，模板资源零缺失。

### 2026-12-09 实机验收记录

- MuMu 15 单设备、腾讯渠道客户端、1280×720 和 240 DPI 下，实测庭院往返探索，CPU 与 DirectML 识别同一探索入口。实机运行发现维护探测关闭截图时会传入原生库不接受的策略，已修复并补回归。
- V3 在实机用单人副本任务入口验证永生之海 1–4 层和日轮之陨 1–3 层。脚本逐层核对副本标签、当前选层和独立挑战按钮，验证阵容锁切换及恢复。单场体力按实拍按钮纳入方案预算和副本统计。日轮特殊档「日蚀」用于排除误选。单人实战结算待验。
- V3 构建后在 Chromium 桌面浅色模式逐项选择七个关卡，在桌面深色和手机视口分别选择魂海四层与日轮三层，并确认选择能写入方案草稿。
- V3 已从庭院纸人打开庭院事务，核对日常清单和「暂无特殊事务」状态，结束后回到庭院。勾玉、体力、羁绊与活动纸人的独立领取画面待采集。
- V3 在神龛采集返魂页、R 卡筛选、等级、锁定标记和预览数量。实机选择一张可返魂的 1 级 R 卡进入预览，随后取消，已选数量回到零。原生识别回归覆盖 2 张锁定 R 卡和 8 张锁定 SSR 卡。批量返魂回执待补。
- R5 已采集本期追忆绘卷活动页和三档库存图标。还需采集实际战斗结算里的掉落图标。真蛇双设备联测、雷电实机和远端 CI 待补。
- V4 已核对前辈之守护的游戏入口与当前无后辈状态，以及协同对弈大厅和奖励说明。师徒双方互动、真实匹配和完整对局待联测。
- 本轮通过 2,765 项常规非原生回归、长稳用例与 3 项原生截图回归，模板契约与资源检查通过。

---

## Wave 2 总览：Track L–Q 分工与优先级矩阵（22/33 已离线验收）

6 个新 Track 按代码域解耦，可继续按 Track 并行推进：

| Track | 模块范围 | 需求编号 | P0 | P1 | P2 | 建议并行边界 |
| --- | --- | --- | :-: | :-: | :-: | --- |
| **Track L** | 一期深审：安全、并发、SQLite、缓存与通知硬伤加固 | `REQ-L1` ~ `REQ-L8` | 5 | 3 | 0 | `yys/console/{history_index,backup,api,server,service,safety}.py`, `yys/{adb,bootstrap,task_runtime,resource_pool,ocr_engine,notifications,notification_channels,emulators,maintenance,telemetry,plugins,replay_bundle,bundle_replay,replay_device,narration,failure_images,atomic_io,doctor,config_migrations}.py`, `yys/ui/{skin_calibration,audit}.py` |
| **Track M** | 一期新玩法逻辑修复、17 画面真机视觉校准与逢魔全题库 | `REQ-M1` ~ `REQ-M6` | 4 | 2 | 0 | `yys/handlers/{account_switch,yokai_seal,six_paths_realms,advanced_battle,weekly_boss,event_tower,demon_encounter,true_orochi,soul_cleanup,flower,bet,barrier_synth,guild_*,delegation,stamina_box,experience_box,specialty_shop,weekly_shop}.py`, `yys/{routes,guards,tasks,contract_regions,team_dungeons,team_invites}.py`, `yys/data/demon_quiz.json`, `yys/ui/screens/**`, `tools/calibrate_screen.py`(新), `yys/smoke.py`(新) |
| **Track N** | Web 控制台前端修补 + 嵌入式回放/热力图/ROI Studio/模拟器与多账号中心 | `REQ-N1` ~ `REQ-N7` | 1 | 5 | 1 | `console/web/src/**`, `console/web/public/**`, `yys/console/api.py`（Studio/Matrix/Profile 接口） |
| **Track O** | 高阶玩法与策略：跨设备组队协同、拟人化防风控、御魂赌胚评分、斗技 BP 与绘卷 | `REQ-O1` ~ `REQ-O5` | 0 | 3 | 2 | `yys/console/squad.py`(新), `yys/humanization.py`(新), `yys/soul_scoring.py`(新), `yys/duel_bp.py`(新), `yys/console/{plans,scheduler}.py` |
| **Track P** | Windows 桌面托盘/打包分发、窗口排版节能、DPAPI 密钥金库、加密云同步与指标 | `REQ-P1` ~ `REQ-P4` | 0 | 3 | 1 | `pyproject.toml`, `yys/{tray,window_manager,vault,cloud_sync,metrics}.py`(新), `.github/workflows/release.yml`(新) |
| **Track Q** | 文档全量同步、PBT/混沌/E2E 测试补全、CI 门禁与资产卫生零警告 | `REQ-Q1` ~ `REQ-Q3` | 1 | 2 | 0 | `README.md`, `docs/tasks/**`, `config.example.toml`, `tools/doc_shots/**`, `tests/test_{history_index,resource_pool,ocr_engine,pbt_wave1}.py`(新), `.github/workflows/ci.yml` |

### Wave 2 推荐里程碑排期

1. **Wave 2 · Sprint 1（安全/并发/逻辑止血 — 全部 P0）**：`REQ-L1..L5`, `REQ-M1..M4`, `REQ-N1`, `REQ-Q1`（消灭控制台启动崩溃、SSRF/炸弹、备份丢多账号、ADB 全局锁死、通知丢密钥与断深链、多账号切号/妖气/六道/商店死锁、17 个纯 OCR 假画面与 12 题逢魔桩库、多账号前端断层与 README 断链）。
2. **Wave 2 · Sprint 2（一期尾项收口 + 控制台全功能 Studio 化）**：`REQ-L6..L8`, `REQ-M5..M6`, `REQ-N2..N6`, `REQ-Q2..Q3`（补齐 12 项后端能力的前端 Studio/诊断/控制中心接线，拉高整屏 Fixture 覆盖率至 ≥60%，补齐 PBT/混沌测试与 CI 门禁）。
3. **Wave 2 · Sprint 3（高阶玩家生态 + 桌面级产品化）**：`REQ-O1..O3`, `REQ-P1..P3`（跨设备多开协同组队、防风控拟人化引擎、御魂视觉评分与赌胚强化、Windows 托盘便携打包、模拟器排版静音降帧、DPAPI 密钥金库与加密 WebDAV/S3 云同步）。
4. **Wave 2 · Sprint 4（终极策略与极客扩展）**：`REQ-N7`, `REQ-O4..O5`, `REQ-P4`（`Ctrl+K` 命令面板与实况监控墙、名仕+ 斗技 BP、绘卷肝度调度、Prometheus/OTLP 指标）。

---

## Wave 2 进度清单（33 项）

### Wave 2 · P0（安全漏洞 / 崩溃与死锁 / 数据丢失 / 真机不可用阻断）
- [x] `REQ-L1` SQLite `history.db` 损坏自愈、WAL 锁升级竞态（`BEGIN IMMEDIATE`）与 `sqlite3.Error` 全兜底
- [x] `REQ-L2` 消除多设备 ADB 修复全局锁僵死、`QueueConnectionCache` 失效重连与 `ResourcePool`/`OcrEngine` 线程安全隐患
- [x] `REQ-L3` Webhook SSRF 防护、`replay_bundle` 解压/像素炸弹与越权防护、声明式事件共享 `Resource` 隔离
- [x] `REQ-L4` 备份导入导出多账号（`accounts` + 分账号 `.toml`）与方案步骤策略（`account_id`/`only_if`/`stamina_cost`）零丢失修复
- [x] `REQ-L5` 多渠道推送局部保存保密钥、每日日报免拦截、`server.py` 接线 `lan_deep_links` 与非阻塞异步重试
- [x] `REQ-M1` 修复多账号 `account_switch`、`yokai_seal`、`six_paths_realms` 与 `HONOR`/`CHARM_SHOP` 4 处硬死锁/守卫冲突
- [x] `REQ-M2` 修复 `AdvancedHandler`/`weekly_boss`/`event_tower`/`plans` 预算泄漏、不回庭院与 `TASK_INFO` 等一期玩法缺陷
- [ ] `REQ-M3` 消灭 17 个未校准纯 OCR 占位画面：建立真机视觉校准采集管线并替换为实拍图标/图形识别
- [ ] `REQ-M4` 逢魔密信全量离线题库（12 题 → 450+ 题）与逢魔完整事件/集结倒计时模型
- [x] `REQ-N1` Web 控制台多账号全链路断层、通知 UI 破坏、日志重启 `after_seq` 丢流与全屏缩放冲突修复（20+ 缺陷）
- [x] `REQ-Q1` 全仓文档同步：`README.md` 8 处断链与事实矛盾、17 个新任务文档、15 篇过时文档与 `config.example.toml` 100% 对齐

### Wave 2 · P1（控制台 Studio 化 / 实机覆盖 / 高阶玩法 / 桌面化与安全云同步 / 测试门禁）
- [x] `REQ-L6` 模拟器适配（MuMu 单实例 JSON/嵌套错误/LDPlayer/Android 12 方向）与 `maintenance.py` 真实租约/历史清理修复
- [x] `REQ-L7` 皮肤校准多账号错位与 `'町中'`/`'阴阳寮'` 接线、`telemetry` 去重锁保护及 10 项核心小缺陷清零
- [x] `REQ-L8` 一期安全门禁补齐（`--live-check` 覆盖全部一期高危项、`safety.py` 补全、无根 `config.toml` 预设保存与资源恢复重试边界）
- [ ] `REQ-M5` 实拍整屏 Fixture 覆盖率攻坚（`22.4% → ≥60%` 画面、`20/100 → ≥60/100` 整屏场景）与白名单真机冒烟 `yys smoke`
- [x] `REQ-M6` 委派倒计时自动续排接入 `COUNTDOWN_TASKS` & `pending` 写前账本人工核对消解工具
- [x] `REQ-N2` 嵌入式交互式回放播放器、识别器性能剖析面板与 1280×720 异常点击热力图诊断工作台
- [x] `REQ-N3` 零代码可视化 ROI 标定与声明式月度活动包 Studio（浏览器拖框采样、干跑试匹配、一键打包审批）
- [x] `REQ-N4` 多渠道富媒体推送 Studio（7 大渠道 + 图文测试）与全量一期任务偏好可视化表单
- [x] `REQ-N5` 可视化工作流方案编排器（条件分支/切号分割/预算进度条）、玩家画像导入与一键配置迁移
- [x] `REQ-N6` 模拟器全生命周期控制中心（启/停/重启/隐藏/分辨率修复/诊断）与多账号矩阵/跨账号寄养日历
- [ ] `REQ-O1` 跨设备多开协同组队编排器（`SquadCoordinator`：司机+双打手同步启停、掉线/满魂/寄养插队共停共续）
- [ ] `REQ-O2` 防风控拟人化行为与作息引擎（二维高斯点击离散、费茨定律变速贝塞尔、疲劳微曲线、昼夜作息与随机抖动）
- [ ] `REQ-O3` 深度御魂视觉评分、自动弃置与「赌胚子」(+3/+6/+9/+12/+15) 分档止损强化引擎
- [x] `REQ-P1` Windows 桌面托盘常驻、防休眠电源管理、Wheel 内嵌资源/前端与开箱便携安装包发布流水线
- [ ] `REQ-P2` 模拟器窗口 Win32 自动网格排版、Core Audio 后台静音、空闲降帧节能与异常自动重启升级
- [x] `REQ-P3` Windows DPAPI 密钥金库、口令加密备份（Argon2id/scrypt + AES-256-GCM）与 WebDAV/S3 自动云同步
- [ ] `REQ-Q2` 一期子系统 PBT 形式化不变量（御魂 6★ 安全/方案体力守恒/多账号/迁移/插件）、混沌并发测试与前端/Playwright E2E 补全
- [ ] `REQ-Q3` CI 流水线全面加固（`ruff`、类型检查、`yys doctor`、文档/配置一致性、Wheel 冒烟、原生视觉延迟基准）与资产零警告

### Wave 2 · P2（进阶体验与极客生态）
- [x] `REQ-N7` 操作员效率增强：全局命令面板（`Ctrl+K`）、浏览器通知与分音调告警音效、PWA Service Worker 与 2×2/3×2 实况监控墙
- [ ] `REQ-O4` 斗技进阶：分段阶梯预设、名仕+ 对手识别与 BP 自动翻牌克制引擎、局内战术标记与安全投降
- [ ] `REQ-O5` 绘卷（Memory Scroll）肝度闭环调度器 & 北京时间每周阴阳寮全生命周期统一编排
- [x] `REQ-P4` 可选 Prometheus `/metrics` 与 OpenTelemetry 遥测导出（面向多机农场与长期观测）

### Wave 2 进度说明（2026-12-09）

勾选项已有对应的离线验收。组队、模拟器生命周期和新增画面的实机联测按约定待补。

| 需求 | 当前交付 | 待补验收 |
| --- | --- | --- |
| M3、M5 | 实拍标定与白名单冒烟入口、17 张新增整屏、CPU 与 DirectML 离线庭院往返。审核样本覆盖 69/254 个画面，整屏覆盖 33/100 个场景。 | 余下真实画面与真机冷启动、IPC 及跨场景路径。 |
| M4 | 12 道内置题、授权题库导入、3 分钟集结及未知题与付费弹窗回放。 | 可发布的 450+ 题库、完整逢魔实机画面。 |
| O1 | 多设备启动、账号与好友名单校验、已确认的组队副本和契灵、回合边界等待与关加成。 | 真蛇协作与真实双账号、三账号消耗核对。 |
| O2 | 定时任务可设置固定执行时段，覆盖单次、周期、倒计时续排和跨窗口后补运行。R5 已验收按设备和账号累计的日运行上限，回合结算后停手并保留剩余场次。 | 旧需求中的拟人化行为尚未交付。 |
| O3、O4 | 御魂离线评分及强化止损预演、斗技分段配置及 20 种翻牌离线决策。 | 御魂详情及强化回执、斗技翻牌和局内目标的整屏实拍与输入联测。 |
| O5 | 北京时间寮周历的重叠校验与批量安装。 | 副本内可被动核验的分大小绘卷掉落与资源闭环。 |
| P2 | Win32 排版、按进程静音控制、MuMu 空闲降帧及帧率恢复，另有可选关机和 ADB 无响应重启。R5 已验收启动与接管静音，以及单人副本冻屏后从已确认回合续跑。 | 实际多开操作与雷电版本的逐实例帧率能力。 |
| Q2 | 512 组不变量、代理与存储专项、八个玩法测试文件共 57 项，以及战报、续排、Studio 等组件测试。R5 已覆盖九个指定组件，并跑通三个视口的 30 个浏览器用例。 | 部分旧 handler 的实拍异常分支。 |
| Q3 | 本地 Ruff、Pyright、离线体检、文档与资源契约、Wheel 冒烟。R1 复测 281 个实拍样本的六种图像条件及 100 个谓词，未知场景和全局守卫 p95 已降至 6.30 和 0.67 毫秒。 | GitHub Actions 作业结果。 |

---

## Wave 1 总览（Track A–K，71 项已归档完成）

11 个 Track 按模块与代码边界解耦，均已于 2026-12-09 完成离线验收：

| Track | 模块范围 | 需求编号 | P0 | P1 | P2 | P3 | 建议并行边界 |
| --- | --- | --- | :-: | :-: | :-: | :-: | --- |
| **Track A** | 核心引擎、预设、导航、守卫与加成安全网 | `REQ-A1` ~ `REQ-A10` | 2 | 4 | 3 | 1 | `yys/presets.py`, `routes.py`, `navigation.py`, `guards.py`, `steps.py`, `bootstrap.py`, `decisions.py`, `cli.py`, `handlers/common.py`, `battle.py` |
| **Track B** | 日常、社交、商店、邮箱与式神录预设修复 | `REQ-B1` ~ `REQ-B10` | 3 | 6 | 1 | 0 | `yys/handlers/{yinjie,barrier_card,bounty,foster,weekly_shop,agency,roster_presets,roster_catalog,bond,share,mail}.py` |
| **Track C** | 活动、六道、狭间、百鬼、突破与单人/组队修复 | `REQ-C1` ~ `REQ-C8` | 4 | 2 | 2 | 0 | `yys/handlers/{hyakki,activities,dark_domain,liudao*,six_paths_souls,duel,dojo,ultra,lbs,personal,raid,sougenbi,qiling,dungeon,awakening,solo,secret,team}.py` |
| **Track D** | Web 控制台前后端缺陷、未接线能力、性能与多开/手机体验 | `REQ-D1` ~ `REQ-D7` | 1 | 6 | 0 | 0 | `console/web/src/**`, `yys/console/{api,auth,service,safety,logs,pool,discovery,config_store}.py` |
| **Track E** | 模拟器生命周期管理与 Windows ADB 基础设施 | `REQ-E1` ~ `REQ-E4` | 0 | 3 | 1 | 0 | `yys/emulators.py`(新), `yys/adb.py`(新), `bootstrap.py`, `persistence.py`, `console/paths.py` |
| **Track F** | 视觉识别亚 100ms 提速、OCR 预热、皮肤自适应与回归矩阵 | `REQ-F1` ~ `REQ-F5` | 1 | 3 | 1 | 0 | `yys/recognition.py`, `task_runtime.py`, `ui/skin_calibration.py`(新), `tools/{regression_harness,ui_contract,promote_fixture}.py` |
| **Track G** | 可观测性、交互式离线回放、性能剖析、自诊断与存储治理 | `REQ-G1` ~ `REQ-G4` | 0 | 3 | 1 | 0 | `yys/narration.py`, `failure_images.py`, `maintenance.py`, `profiler.py`(新), `replay_bundle.py`(新), `console/history.py` |
| **Track H** | 多渠道富媒体告警（附截图/HMAC）与每日资源日报 | `REQ-H1` ~ `REQ-H3` | 0 | 2 | 1 | 0 | `yys/notifications.py`, `notification_channels.py`(新), `telemetry.py`(新), `console/completions.py` |
| **Track I** | 配置 `schema_version` 迁移、`tomlkit` 保真、玩家画像与声明式活动插件 | `REQ-I1` ~ `REQ-I3` | 0 | 2 | 1 | 0 | `yys/settings.py`, `config_migrations.py`(新), `profiles.py`(新), `plugins.py`(新), `handlers/declarative_event.py`(新) |
| **Track J** | 阴阳师现有玩法深度自动化升级 | `REQ-J1` ~ `REQ-J8` | 1 | 4 | 3 | 0 | 现有各玩法 handler + `plans.py` + `completions.py` + `dungeon_choices.py` + `shop_choices.py` |
| **Track K** | 阴阳师核心新玩法模块、全局资源编排与多账号生态 | `REQ-K1` ~ `REQ-K9` | 3 | 5 | 1 | 0 | 新建 `handlers/{demon_encounter,kirin,soul_cleanup,flower,delegation,guild_*,event_tower,account_switch,true_orochi,barrier_synth}.py` |

### 推荐里程碑排期

1. **Milestone 1（止血与极速体验）**：全部 P0 项 —— `REQ-A9`, `REQ-A10`, `REQ-B1..B3`, `REQ-C1..C4`, `REQ-D2`, `REQ-F1`（彻底消灭挂死/死循环/错投/烧加成/950ms 导航卡顿/手机遥控阻断）。
2. **Milestone 2（低成本高回报 + 控制台全面焕新）**：`REQ-A1..A4`, `REQ-B4..B8`, `REQ-B10`, `REQ-C5`, `REQ-C8`, `REQ-D1`, `REQ-D3..D5`, `REQ-E1..E3`, `REQ-F2`, `REQ-G1..G3`, `REQ-H1`, `REQ-I1..I2`, `REQ-J1..J3`, `REQ-K3(Phase1 贪吃鬼)`, `REQ-K4(花合战+食盒)`（大量直接复用仓库已建好的 UI 资产与后端 API）。
3. **Milestone 3（核心新玩法 + 多开中控台 + 每日战报）**：`REQ-D6..D7`, `REQ-F3..F4`, `REQ-H2`, `REQ-J4..J5`, `REQ-K1(逢魔)`, `REQ-K2(麒麟)`, `REQ-K5(通用爬塔)`, `REQ-K6(寮退治/宴会/祈愿)`, `REQ-K7(全局体力预算与续行)`。
4. **Milestone 4（多号生态 + 零代码活动平台 + 进阶长尾玩法）**：`REQ-A5..A8`, `REQ-B9`, `REQ-C6..C7`, `REQ-E4`, `REQ-F5`, `REQ-G4`, `REQ-H3`, `REQ-I3`, `REQ-J6..J8`, `REQ-K3(奉纳/规则整理)`, `REQ-K8(多账号自动切换)`, `REQ-K9(真蛇/妖气/合卡/新六道/对弈)`。

---

## 总进度清单

### 2026-12-09 统一离线验收

- A 至 K 共 71 项需求。Python 全量回归 2,210 项通过，前端 135 项测试通过，TypeScript 检查和生产构建通过。控制台已在真实 Chrome 的 1440×900 浅色、深色及 390×844 手机视口完成操作验收。
- 原生视觉回归用 30 张整屏截图和 234 张裁片生成 1,584 个图像变体，逐一检查 100 个场景谓词。已标注场景的胜出错判和次级误命中均为 0。254 个页面定义中，57 个声明了实拍样本。机器空闲时的 P95 延迟分别为庭院 11.55 ms、未知画面 29.45 ms、灯笼未命中 0.91 ms、全局守卫 1.32 ms。[视觉回归工具](../tools/regression_harness.py)
- 双实例组队回放共 12 场战斗、24 次角色结算，覆盖掉线复邀。单设备双账号完成 A → B → A 轮换并核对账本与倒计时隔离。双模拟器组队，以及渠道登录与选角页面，留待实机补验。[组队回放](../tests/test_team_paired_replay.py) · [账号隔离回放](../tests/test_accounts.py)

### P0（严重挂死 / 死循环 / 资金与加成损耗 / 核心体验阻塞 / 核心玩法刚需）
- [x] `REQ-A9` `Handler._phase_step` 裸 `@script` 缺默认超时，导致寄养/秘闻/备战预设卡死 30–60 分钟
- [x] `REQ-A10` 加成防漏关安全网（Buff Safety Net）+ 庭院灯笼关加成与单人副本断线清理修复
- [x] `REQ-B1` 阴界之门：开战后无限挂死 & 起始轮次单帧误跳
- [x] `REQ-B2` 结界卡：单帧漏检「星级降序」误判为「星级升序」导致放错低星卡
- [x] `REQ-B3` 悬赏封印：`fight_owned` 漏协作单、1px 抖动死循环、计次错位与竞速结算
- [x] `REQ-C1` 百鬼夜行：投豆滑块目标表整体错位（1–9 豆全偏多 1 颗）
- [x] `REQ-C2` `ManualHandler`：限时退战无限循环 + 断线回庭院/预设复核/`lock_team`
- [x] `REQ-C3` 狭间暗域：默认限时撤退误中止/卡 60s & 战报页签错乱
- [x] `REQ-C4` 六道觉：`力量强化0` 误映射为 6 级 + 放弃双计数 + 技能检查脏状态
- [x] `REQ-D2` Web 控制台高频阻塞 Bug 修复包（多网卡 QR、手机排序、`manual_hold` 停止、表单吞错、滑出丢手势、限时活动死路）
- [x] `REQ-F1` 亚 100ms 场景检测革命（`950ms -> <80ms`）与全局原生模板批处理/缓存修复
- [x] `REQ-J1` 探索 + 个人突破「清票闭环」、探索经验怪筛选与探索经验加成打通
- [x] `REQ-K1` 新玩法：逢魔之时（现世 4 次 + 密信题库 + 极/普通首领按星期切阵找车）
- [x] `REQ-K2` 新玩法：狩猎战 · 鬼王麒麟（周一至周四 19:00，补全每周 7 天狩猎战）
- [x] `REQ-K3` 新玩法：御魂自动整理 / 贪吃鬼 / 奉纳引擎（接通已有 `GluttonFeed` 与 `inventory/` UI，支持御魂满自动清理续跑）

### P1（高优先级缺陷、性能架构、核心控制台与高价值玩法）
- [x] `REQ-A1` 非紧凑队伍预设锚点脱离移动滑块
- [x] `REQ-A2` `Scene.PRESET` 孤立死路场景补全退出能力
- [x] `REQ-A3` `Scene.SHOP_DIALOG` 支持单件限购弹窗且不误匹配寮突（`322e971` 回退项重设计）
- [x] `REQ-A4` `kick_delay_ms` 与日常任务超时冲突 & 废弃恢复脚本显式关闭
- [x] `REQ-B4` 寄养：`<1h` 倒计时解析、无卡重试透传 `next_due`、同页换槽与 `'伞室内'[:2]`
- [x] `REQ-B5` 每周商店：杂货页余额校验、功勋 OCR/滑动稳健化、空选状态
- [x] `REQ-B6` 庭院事务：无总结弹窗挂死 30s、取消冷却、全列表完成态 ROI
- [x] `REQ-B7` 式神录预设与备战：重复式神二分匹配、命名预设底行截断、归顶检测、多框队名
- [x] `REQ-B8` 式神录预设扫描：相邻同名队伍合并、底部分组重读、触底兜底
- [x] `REQ-B10` 邮箱领取：确认框丢点击不重试 & 断线回庭院后阶段错位
- [x] `REQ-C5` 六道（月之海/孔雀国/换御魂）：双倍宝箱、离岛/神秘之屿重点、锁阵确认、返回重试
- [x] `REQ-C8` 业原火/契灵/英杰状态口径统一 + 觉醒方向/`Solo` 虚无/秘闻让出插队/组队超时/孔雀国步骤/过期文案修复
- [x] `REQ-D1` LAN 局域网操作员（`OPERATOR_WRITES`）`options` 高风险覆盖门禁
- [x] `REQ-D3` Web 控制台一致性、队列防膨胀与 12 项交互体验缺陷修复包
- [x] `REQ-D4` 13 项已就绪后端能力的全面前端接线（队列控制、设备编辑、全屏预览、TOML 编辑器等）
- [x] `REQ-D5` Web 控制台前端性能与带宽优化（根组件 10Hz 重渲染解耦、虚拟日志、JPEG 预览、ADB 提速）
- [x] `REQ-D6` 【产品跃升】多开中控台（Unified Fleet Command Center）与「口袋巡检」手机全屏触控遥控
- [x] `REQ-D7` 【产品跃升】快捷常刷 Dock、倒计时续排雷达、跨设备一键套用方案与多设备战报分析
- [x] `REQ-E1` 多模拟器生命周期管理（MuMu 12 / 雷电 9 自动启停）与显式序列号注入 `EmulatorExtras` 高速 IPC
- [x] `REQ-E2` 启动前分辨率/DPI/横竖屏自检修复 & 桌面态自动拉起游戏包体
- [x] `REQ-E3` Windows 无黑窗 ADB 统一层、有界超时熔断自愈与允许模拟器内置 `adb.exe`
- [x] `REQ-F2` 异步 ONNX OCR 预热（消除 2.8s 冷启动卡顿）与推理后端自动调优
- [x] `REQ-F3` 庭院新皮肤/赛季战斗主题自适应兜底、设备级皮肤校准与 RGBA 感知
- [x] `REQ-F4` 全场景×全真机截图交叉误报混淆矩阵、扰动回归与延迟预算看门狗
- [x] `REQ-G1` 分层证据环形缓冲区与单文件离线 HTML 交互式可视化回放包
- [x] `REQ-G2` 零开销每场景/每识别器性能剖析器、卡死画面自动分类器、异常热力图与等待告警修复
- [x] `REQ-G3` `.maaplus/` 存储瘦身治理（瘦身 >=80%）与 SQLite WAL 索引化历史记录
- [x] `REQ-H1` 多渠道富媒体告警（飞书/钉钉 HMAC、Telegram 传图、Bark、PushPlus、WxPusher）+ 失败截图 + 重试队列
- [x] `REQ-H2` 无感资源增量观测与每日资源/肝度日报（勾玉/体力/突破券/寄养/刷本/商店汇总）
- [x] `REQ-I1` `config.toml` 显式 `schema_version` 迁移管线与 `tomlkit` 注释无损编辑器
- [x] `REQ-I2` 玩家画像一键模板（新手/屯屯鼠/斗技/寮肝帝/安全试运行）并移除硬编码 `16384`
- [x] `REQ-J2` 组队（魂土/魂王/魂海/日轮/觉醒/契灵）司机/打手自动邀请、默认邀请、白名单接邀、预设与标记
- [x] `REQ-J3` 契灵全区打通（逢魔之原 4 只）、结契失败容错、多目标队列与探查联动
- [x] `REQ-J4` 寄养高星抢坑提速（候选顺延、蹲坑降级、白名单）与结界卡定向互寄/食盒酒壶收取
- [x] `REQ-J5` 秘闻每周竞速/百战 1→10 自动连爬、10 层切阵与番外支持
- [x] `REQ-K4` 日常收菜全补齐：花合战领奖（`flower`）、结界食盒/酒壶、式神委派（`delegation`）
- [x] `REQ-K5` 通用爬塔与大型版本活动引擎（升级 `monthly.py` → `event_tower`）
- [x] `REQ-K6` 阴阳寮日常闭环：首领退治（周六）、寮宴会、寮捐献与碎片祈愿
- [x] `REQ-K7` 全局资源预算、体力耗尽智能续行与条件编排方案引擎
- [x] `REQ-K8` 多账号自动切换与账号级状态隔离（大号/小号轮换互寄不串状态）

### P2 / P3（稳定性增强、生态拓展与工程债清理）
- [x] `REQ-A5` [P2] `Scene.SIX_PATHS` 选本弹窗退路拆解
- [x] `REQ-A6` [P2] `common.navigate()` 快速失败与日常任务透传 `wait_timeout_ms`
- [x] `REQ-A7` [P2] 自动发现设备先获取 `device_lease` 再建连接
- [x] `REQ-A8` [P3] `decisions.merge()` 幂等性修复与 CLI 默认数据目录统一
- [x] `REQ-B9` [P2] 羁绊吉闻与绘卷分享的鲁棒性收口
- [x] `REQ-C6` [P2] 斗技/道馆/超鬼王/LBS 现世：尾局计次、状态口径与超鬼王 `page_title`
- [x] `REQ-C7` [P2] 个突防单帧误重置棋盘 & 寮突无印章暗卡处理
- [x] `REQ-E4` [P2] 原生日志与租约工作区隔离、`fsync` 统一原子写与多设备共享 `Resource` 池
- [x] `REQ-F5` [P2] 结构化 `ui_contract.json` 字段级 Diff、UI 资产卫生检查与 `yys doctor --device`
- [x] `REQ-G4` [P2] 失败现场一键离线重放与回归用例生成脚手架（`yys replay-bundle`）
- [x] `REQ-H3` [P2] 告警分级穿透免打扰、相同故障聚合去重与 LAN 手机端深链
- [x] `REQ-I3` [P2] 零代码声明式月度活动规格引擎与默认拒绝安全沙箱插件钩子
- [x] `REQ-J6` [P2] 百鬼夜行飞行 Buff 智能识别、动态豆数砸豆与邀请好友
- [x] `REQ-J7` [P2] 斗技目标积分止盈、荣誉满停、连败止损与速退刷低保模式
- [x] `REQ-J8` [P2] 悬赏全路线与双向协作策略 + 荣誉/魅力/神秘商店扩展 + 地鬼筛选与英杰技能表
- [x] `REQ-K9` [P2] 进阶玩法扩展：真·八岐大蛇、妖气封印/年兽/经验金币妖怪、结界卡合成、新六道与对弈竞猜

---

## Track A：核心引擎、预设、导航、守卫与加成安全网

### `REQ-A1` [P1] 非紧凑队伍预设改为锚定静态边框，消除滚动滑块漂移
- **涉及文件**：[`yys/presets.py`](../yys/presets.py#L415-L478)
- **现状问题**：`choose_numbered_preset()` 对阴界和紧凑预设已改用静态面板边框，但非紧凑预设（探索、突破、地鬼、探查、结契、英杰）仍用动态滚动条滑块 `预设滑块` 计算 `dx, dy = anchor[0] - 924, anchor[1] - 182`。面板打开时若滑块不在顶部，小组/队伍/应用按钮坐标会整体漂移（且突破预设因 `verify_prefix=''` 直接盲点，无校验）。
- **改造目标**：为非紧凑预设改用静态面板边框/角点锚定（或仅在确认滚动归顶且滑块归位后再算坐标，并对无前缀路径补充基本确认），禁止直接用未归位滑块反推面板坐标。
- **验收标准**：模拟滑块初始位于中段/底段时，小组、队伍与应用按钮坐标仍稳定落点；现有预设单元测试与 live fixture 全部通过。

### `REQ-A2` [P1] 解决 `Scene.PRESET` 孤立死路场景
- **涉及文件**：[`yys/routes.py`](../yys/routes.py#L178)、[`yys/navigation.py`](../yys/navigation.py)
- **现状问题**：`Scene.PRESET` 注册顺序早于探索/觉醒/业原火/庭院等场景，且在导航图中 0 入边、0 出边。若上一任务异常残留预设面板，下一任务首帧即报 `NavigationError`。
- **改造目标**：为 `Scene.PRESET` 补全安全关闭边（或纳入导航浮层清理），并补充关闭验证，使导航器可从残留预设面板自动收敛回下层场景。
- **验收标准**：从 `Scene.PRESET` 启动任意路由任务可自动退出预设面板并完成导航；不影响 `presets.py` 正常打开与操作预设面板。

### `REQ-A3` [P1] `Scene.SHOP_DIALOG` 支持单件限购弹窗且不误匹配寮突（`322e971` 回退项重设计）
- **涉及文件**：[`yys/routes.py`](../yys/routes.py#L458-L461)
- **现状问题**：当前 `Scene.SHOP_DIALOG` 强制要求存在 `全买` 按钮且注册在 `Scene.WEEKLY_SHOP` 之后，导致 `limit == 1` 无「全买」按钮的购买弹窗无法识别，异常恢复时无法退出弹窗。`f7ba1af` 中曾放宽为 `商品标题`，但误匹配了寮突棋盘，因此被 `322e971` 回退。
- **改造目标**：使用购买弹窗专属特征（例如购买确认框关闭按钮/弹窗边框 + 货币按钮等强特征）识别无「全买」弹窗，并将其置于 `Scene.WEEKLY_SHOP` 之前。
- **验收标准**：`limit == 1` 购买弹窗命中 `Scene.SHOP_DIALOG`；在全套 `guild_board` 等 live fixture 上零误报。

### `REQ-A4` [P1] 修复 `kick_delay_ms` 与日常任务超时冲突，并显式关闭废弃恢复脚本
- **涉及文件**：[`yys/guards.py`](../yys/guards.py#L121-L147)、[`yys/settings/__init__.py`](../yys/settings/__init__.py)
- **现状问题**：
  1. `GuardSettings.kick_delay_ms` 默认 `300_000`（5 分钟），大于日常任务默认的 `timeout_ms = 180_000`（3 分钟）；调度器在守卫 tick 后检查超时，开启 `auto_confirm_kicked=True` 的日常任务在等待期必然先触发 `TaskTimeoutError`。
  2. `RecoveryGuard` 在 `yys/guards.py:145` 执行 `state.pop('script', None)` 丢弃运行中的 `_ScriptRun` 时未关闭底层生成器。
- **改造目标**：协调被顶重连等待与任务超时计时（如守卫等待期间补偿/暂停任务超时，或合理调整超时边界与配置校验）；丢弃恢复脚本时显式 `close()` 释放资源。
- **验收标准**：日常任务遇账号被顶且开启自动重登时，可完整等待 `kick_delay_ms` 并完成重登，不提前超时。

### `REQ-A5` [P2] 拆解 `Scene.SIX_PATHS` 选本弹窗退路
- **涉及文件**：[`yys/routes.py`](../yys/routes.py#L199-L256)、[`yys/navigation.py`](../yys/navigation.py)
- **现状问题**：`Scene.SIX_PATHS` 同时覆盖主界面与 `SixPathsPickerUI.更替标题` 弹窗，但 `six_paths_back_link` 仅点 `左上角返回`。若插队任务在选本弹窗开启时离开六道，点击会被弹窗阻挡。
- **改造目标**：将选本弹窗建模为独立子场景（先关弹窗回 `SIX_PATHS` 再退探索），或在 `six_paths_back_link` 中优先关闭选本弹窗。
- **验收标准**：选本弹窗打开时触发离开六道导航，可先关弹窗再顺利返回探索/庭院。

### `REQ-A6` [P2] `common.navigate()` 快速失败与日常任务透传 `wait_timeout_ms`
- **涉及文件**：[`yys/handlers/common.py`](../yys/handlers/common.py#L117-L128)，以及 [`yys/handlers/foster.py`](../yys/handlers/foster.py#L350)、[`yys/handlers/bounty.py`](../yys/handlers/bounty.py#L314)、[`yys/handlers/bond.py`](../yys/handlers/bond.py#L50)、[`yys/handlers/weekly_shop.py`](../yys/handlers/weekly_shop.py#L206) 等调用点
- **现状问题**：`common.navigate()` 忽略 `NavigationState.FAILED`，遇不可达场景空转完 30s 超时；多个日常 handler 未传入 `self.settings.wait_timeout_ms`。
- **改造目标**：`NavigationState.FAILED` 时快速抛出明确错误（保留必要浮层清理逻辑）；统一透传 `self.settings.wait_timeout_ms`。
- **验收标准**：导航器返回 `FAILED` 时立刻失败不再白等 30s；调小 `wait_timeout_ms` 在日常各任务中均生效。

### `REQ-A7` [P2] 自动发现设备前先获取 `device_lease`
- **涉及文件**：[`yys/bootstrap.py`](../yys/bootstrap.py#L348-L357)
- **现状问题**：未指定 `serial` 时先调用 `_build_app()` 连接并初始化 ADB，之后才基于 `resolved_address` 申请 `device_lease(identity)`，存在并发争抢同一设备的窗口。
- **改造目标**：先只读发现单一目标设备地址与 `identity` 并获取 `device_lease(identity)`，持锁后再执行 `_build_app()` 建立连接。
- **验收标准**：并发两个未指定 `serial` 的 CLI 进程指向同一设备时，后发起者在建立 ADB 连接前即被租约互斥拦截。

### `REQ-A8` [P3] `decisions.merge()` 幂等性修复与 CLI 默认数据目录统一
- **涉及文件**：[`yys/decisions.py`](../yys/decisions.py#L122-L141)、[`yys/cli.py`](../yys/cli.py#L71-L85)、[`yys/cli.py`](../yys/cli.py#L232-L260)
- **现状问题**：`decisions.merge()` 对传递邻接 3 条血条不幂等（`tests/test_invariants_formal.py` Witness W2）；未传 `--config-dir` 时 `yys run` 与 `clean`/`console` 的默认数据目录口径不一致（`Path.cwd()` vs `ROOT`）。
- **改造目标**：`merge()` 合并至不动点（或并查集聚类）保证幂等；统一无 `--config-dir` 时 CLI 子命令默认数据目录口径。
- **验收标准**：W2 反例与 PBT 幂等性质测试通过；CLI 默认目录行为一致。

### `REQ-A9` [P0] 修复 `Handler._phase_step` 裸 `@script` 缺超时导致的 30–60 分钟卡死
- **涉及文件**：[`yys/handlers/common.py`](../yys/handlers/common.py#L82-L94)、[`yys/handlers/foster.py`](../yys/handlers/foster.py#L370-L373)、[`yys/handlers/secret.py`](../yys/handlers/secret.py#L221-L225)、[`yys/handlers/roster_presets.py`](../yys/handlers/roster_presets.py#L291-L327)
- **现状问题**：`Handler._phase_step` 使用裸 `@script`（无 `default_timeout`），而 `foster.py:370,373`（等 `候补确定`/`寄养成功_友`）、`secret.py:221,225`、`roster_presets.py:291,305,324,327` 的 `s.wait()`/`s.wait_any()` 均未传 `timeout=`。实战中寄养坑位被抢走、不弹成功提示时，任务会硬卡整整 **30 分钟**（秘闻 **60 分钟**）直至任务总超时！
- **改造目标**：`Handler._phase_step` 默认注入 `default_timeout=self.settings.wait_timeout_ms`（并显式透传上述所有 `s.wait()`/`s.wait_any()` 超时），同时在 `foster.settlement()` 中增加“坑位已被占/退回好友列表”检测以便秒级切换候选。
- **验收标准**：寄养点确认后未弹成功框在 `wait_timeout_ms` 内及时退出或触发候选切换，不再冻结设备 30 分钟。

### `REQ-A10` [P0] 加成防漏关安全网（Buff Safety Net）+ 庭院灯笼关加成修复
- **涉及文件**：[`yys/steps.py`](../yys/steps.py#L557)、[`yys/handlers/battle.py`](../yys/handlers/battle.py#L90-L105)、[`yys/handlers/battle.py`](../yys/handlers/battle.py#L270-L279)、[`yys/tasks.py`](../yys/tasks.py#L654)、[`yys/console/worker.py`](../yys/console/worker.py)、[`yys/ui/screens/courtyard/courtyard_bonus.py`](../yys/ui/screens/courtyard/courtyard_bonus.py)
- **现状问题**：
  1. `steps.py:557` 的 `BUFF_ENTRIES` 缺少庭院灯笼加成入口（`courtyard/庭院灯笼_加成`），导致单人副本（`solo` 等 `context=None`）在断线重登回庭院后，`BattleHandler._cleanup()` 死等 `spec.on_page(tick)` 必超时 30s 且无法关闭已开的加成。
  2. 当前任务因 `fatal_guard`（无体力/御魂满）、超时或用户点停止中止时完全不关加成，玩家挂机一旦异常会白白耗光御魂/觉醒/经验加成时间。
- **改造目标**：
  1. `BUFF_ENTRIES` 兼容庭院灯笼加成入口（复用 `courtyard_bonus.py` 现有资源），`BattleHandler._cleanup()` 在 `recovered_to_home` 后允许在庭院直接关加成收尾。
  2. 运行期记录当前任务实际开启的 `active_buffs`；新增配置 `close_buffs_on_abort = true`（默认开启），在 `fatal_guard` / 任务超时 / 用户点击「安全停止」退出前尝试一次有界（如 15s）收尾关闭残留加成，失败仅记录告警不掩盖原错误。
- **验收标准**：在庭院画面可直接执行 `switch_buffs(..., enabled=False)` 关闭加成；模拟刷魂土途中触发「无体力」或「御魂满」中止时，自动先关闭已开御魂加成再结束任务。

---

## Track B：日常、社交、商店、邮箱与式神录预设修复

### `REQ-B1` [P0] 阴界之门：修复开战后无限挂死与起始轮次单帧误跳
- **涉及文件**：[`yys/handlers/yinjie.py`](../yys/handlers/yinjie.py#L49-L53)、[`yys/handlers/yinjie.py`](../yys/handlers/yinjie.py#L81-L150)、[`yys/tasks.py`](../yys/tasks.py#L728-L730)
- **现状问题**：`tasks.py:729` 注册 `timeout=None`、`_wait_for_return()` 仅在 `if not battle_seen:` 检查 `deadline`、第 123–127 行吞掉 `_settle_battle` 超时，导致开战后卡住永久锁死设备；第 49–52 行单帧低阈值（0.55）OCR 错读轮次会误跳过整周阴界窗口；且缺 `auto_battle_step` 与 `通用达摩奖励` 结算。
- **改造目标**：开战后增设有界 `battle_timeout_ms` 上限、不再吞不可恢复超时；起始轮次非 36 须连续两帧一致再跳过；补全 `auto_battle_step` 与 `通用达摩奖励`。
- **验收标准**：模拟战斗卡死能在超时后退出；单帧 OCR 错读不跳过；36 轮全流程通过。

### `REQ-B2` [P0] 结界卡放置：禁止单帧漏检「星级降序」误判为「星级升序」
- **涉及文件**：[`yys/handlers/barrier_card.py`](../yys/handlers/barrier_card.py#L264-L317)
- **现状问题**：`inventory(tick)` 在 `星级降序` 未匹配时无条件返回 `'星级升序'`，且 `stock_agrees()` 未核对 `previous.control == current.control`，单帧漏检会跳过排序回顶重置并放错中间行低星卡。
- **改造目标**：仅明确匹配到 `星级升序` 才返回 `'星级升序'`，否则返回 `None`；`stock_agrees()` 强制校验 `previous.control == current.control`。
- **验收标准**：模拟 `星级降序` 单帧丢失必完整执行排序回顶再选最高星卡。

### `REQ-B3` [P0] 悬赏封印：修复协作单全漏、像素抖动死循环、计次错位与竞速结算
- **涉及文件**：[`yys/handlers/bounty.py`](../yys/handlers/bounty.py#L20)、[`yys/handlers/bounty.py`](../yys/handlers/bounty.py#L46-L106)、[`yys/handlers/bounty.py`](../yys/handlers/bounty.py#L243-L282)、[`yys/handlers/bounty.py`](../yys/handlers/bounty.py#L303-L401)
- **现状问题**：`owned_cards()` 因协作悬赏含本人（`y≈460`）与好友（`y≈510`）两行进度（见 `bounty-open-7.png`）而跳过全部未完成协单；`discover()` 用原始 `round(x)` 做 `identity` 致 1px 抖动死循环且领奖/战斗后不刷新 `run.skipped`、`<=4` 张卡仍无效右滑；`return_from_battle()` 在回庭院后才 `completed += 1` 且 `BountyHandler` 未覆盖 `completed` 属性；缺 `竞速结算` 与 `SECRET_SELECT`/`SECRET_STORY` 返回场景。
- **改造目标**：按 `y < 495` 隔离本人进度行；`identity` 归一化到列桶/容差匹配并在列表变动后清跳过集；结算确认即递增 `run.completed` 并暴露 `completed`；补齐竞速秘闻结算与返回场景。
- **验收标准**：`bounty-open-7.png` 正确识别未完成协单；1px 抖动不死循环；回庭院超时不丢胜场。

### `REQ-B4` [P1] 寄养：补全不足 1 小时倒计时解析、无卡重试透传与同页选槽误报
- **涉及文件**：[`yys/handlers/foster.py`](../yys/handlers/foster.py#L57-L71)、[`yys/handlers/foster.py`](../yys/handlers/foster.py#L346-L351)、[`yys/handlers/foster.py`](../yys/handlers/foster.py#L429-L473)、[`yys/handlers/foster.py`](../yys/handlers/foster.py#L540-L560)、[`yys/console/completions.py`](../yys/console/completions.py#L96-L115)
- **现状问题**：`_remaining_parts()` 不支持 `< 1h` 倒计时、`HH:MM(:SS)` `fullmatch` 遇尾部 `999999` 崩溃且未拦 `6小时0分钟30秒`；无可用卡未在 `finish()` 返回 `next_due` 导致控制台 `renewal-{device}-foster` 永久停摆；同页同奖励换槽加载遮罩闪过时误报奖励变化；`before[:2]` 把 `'伞室内'` 截断成 `'伞室'` 永不匹配。
- **改造目标**：兼容 `< 1h` 与尾部噪声并严卡 `<= 21600s`；无可用卡透传可信 `next_due` 供 `completions.py` 重排；修复同页等奖励换槽确认与完整卡种解析。
- **验收标准**：覆盖多格式倒计时边界单测；无卡重试后控制台倒计时规则正常排程；同页同奖励槽位切换稳定。

### `REQ-B5` [P1] 每周商店：杂货页余额校验、功勋 OCR 稳健化与边界收口
- **涉及文件**：[`yys/handlers/weekly_shop.py`](../yys/handlers/weekly_shop.py#L131-L154)、[`yys/handlers/weekly_shop.py`](../yys/handlers/weekly_shop.py#L203-L224)、[`yys/handlers/weekly_shop.py`](../yys/handlers/weekly_shop.py#L285-L349)、[`yys/handlers/weekly_shop.py`](../yys/handlers/weekly_shop.py#L385-L453)
- **现状问题**：杂货页无余额校验，部分可买时死等 `全买` 30s 崩溃，买不起 `limit == 1` 时先污染 `purchases.json` 为 `intent: outcome unknown` 再超时；功勋余额/货架/弹窗标题单帧 OCR 脆弱且固定 `±370px` 易震荡；`pages == ()` 且默认全选时误返 `Status.COMPLETED`。
- **改造目标**：杂货页增加余额不足识别并返回 `insufficient_funds`（不污染账本）；功勋 OCR 去空白并短时稳定确认，滑动越界缩步；无选中货架一律返回 `Status.SKIPPED`。
- **验收标准**：部分可买与买不起均优雅跳过不写脏账本；功勋单帧 OCR 空白或越界滑动可自恢复。

### `REQ-B6` [P1] 庭院事务：修复无总结弹窗挂死、取消冷却与全列表完成态 ROI
- **涉及文件**：[`yys/handlers/agency.py`](../yys/handlers/agency.py#L47-L124)、[`yys/ui/screens/daily/agency.py`](../yys/ui/screens/daily/agency.py#L16)
- **现状问题**：`run.submitted == True` 时无总结弹窗即挂死 30s（`'experience extraction cancelled'` 错写在 `else` 分支）；`一键完成取消` 无冷却两帧烧光 `MAX_CANCELS = 2`；弹窗处理未刷新 `started`；`AgencyUI.庭院事务完成` ROI `(938, 126, 180, 100)` 仅扫第 1 行，漏掉 `permanent-jade-claim.png` 等后续行。
- **改造目标**：扩展 `庭院事务完成` ROI 至 `y=114..665`（同步更新 `ui_contract.json`）；取消确认加冷却与退场确认；弹窗刷新 `started` 并允许无总结弹窗时在稳定返回后干净收尾。
- **验收标准**：`permanent-jade-claim.png` 正常触发一键完成；仅经验提取取消或无总结页奖励数秒内正常结束。

### `REQ-B7` [P1] 式神录预设与备战：支持重复式神队伍、修复命名预设底行截断与组归顶检测
- **涉及文件**：[`yys/handlers/roster_presets.py`](../yys/handlers/roster_presets.py#L83-L99)、[`yys/handlers/roster_presets.py`](../yys/handlers/roster_presets.py#L152-L190)、[`yys/handlers/roster_presets.py`](../yys/handlers/roster_presets.py#L236-L241)、[`yys/handlers/roster_presets.py`](../yys/handlers/roster_presets.py#L264-L283)
- **现状问题**：`prepared_team_matcher()` 要求 `candidates.size == 1` 拒绝所有重复式神阵容；`ready_team_label()` 对命名预设（`badge is None`）豁免滚动导致底行头像裁剪越界；`numbered_roster_group()` 的 `7 <= moved < 390` 在长列表/微可滚列表边界失灵；`numbered_roster_team()` 无法拼接多框拆分队名。
- **改造目标**：改用 5×5 最大二分匹配；移除 `not badge` 豁免；改进归顶稳定性判定；合并同行 OCR 框按 `x` 排序。
- **验收标准**：双相同式神通过匹配单测；底行命名预设自动上滚出战；多框队名正确识别。

### `REQ-B8` [P1] 式神录预设目录扫描：修复相邻同名队伍崩溃与侧栏漏重读
- **涉及文件**：[`yys/handlers/roster_catalog.py`](../yys/handlers/roster_catalog.py#L170-L185)、[`yys/handlers/roster_catalog.py`](../yys/handlers/roster_catalog.py#L292-L324)
- **现状问题**：`merge_team_rows()` 遇相邻同名队伍直接抛 `UnconfirmedTeamRange`；`show_group()` 触发底部分组自动滚动后未重读侧栏就大步 `GROUP_SCROLL`；触底仅依赖 `'默认'` 字面匹配。
- **改造目标**：位移/图像特征消歧重叠窗口；`GROUP_SCROLL` 前刷新并合并可见侧栏；增加连续两次滑动画面不变的触底兜底。
- **验收标准**：含相邻同名队伍的分组扫描不崩溃；底部分组不漏扫；`'默认'` 单帧 OCR 误差不超时。

### `REQ-B9` [P2] 羁绊吉闻与绘卷分享的鲁棒性收口
- **涉及文件**：[`yys/handlers/bond.py`](../yys/handlers/bond.py#L28-L51)、[`yys/handlers/bond.py`](../yys/handlers/bond.py#L181-L235)、[`yys/handlers/share.py`](../yys/handlers/share.py#L45-L60)、[`yys/handlers/share.py`](../yys/handlers/share.py#L117-L126)
- **现状问题**：`bond.py` 赠言 OCR 按精确 `(y, x)` 排序受 1px 抖动倒序、`wait_reward()` 弹窗不刷新超时、导航中途不清理 `羁绊提升`、`leave()` 清理失败仍吞错；`share.py` 入口不清残留 `REWARD_OVERLAY` 且回庭院超时覆盖已确认奖励回执。
- **改造目标**：赠言按行容差（`±12px`）分行排序；`wait_reward()` 弹窗刷新超时；清理失败保留已确认回执并显式标记清理状态。
- **验收标准**：1–2px 纵抖动仍正确核对赠言；已确认分享/祝福奖励不因返回庭院超时而丢失。

### `REQ-B10` [P1] 邮箱领取：确认框丢点击重试 & 断线回庭院阶段复位
- **涉及文件**：[`yys/handlers/mail.py`](../yys/handlers/mail.py#L123-L193)
- **现状问题**：`_wait_confirm()` 点下 `CONFIRM_BUTTON` 立即切 `Phase.WAIT_REWARD`，若该点击被弹窗动画吞掉，`_wait_reward()` 看到仍在的 `CONFIRM_BUTTON` 既不补点也不推进，干等 30s 报错；且未消费 `recovered_to_home`，断线重登后卡死在旧阶段。
- **改造目标**：`_wait_reward()` 对滞留的 `CONFIRM_BUTTON` 实施有限退避补点；收到 `recovered_to_home` 将未确认前的阶段复位回 `CHECK_MAIL`。
- **验收标准**：模拟确认框首次点击被吞与领奖中途断线重登均可自动恢复完成领取。

---

## Track C：活动、六道、狭间、百鬼、突破与单人/组队修复

### `REQ-C1` [P0] 修复百鬼夜行投豆滑块目标表整体错位（1–9 豆全偏多 1 颗）
- **涉及文件**：[`yys/ui/screens/hyakki/hyakki_throw.py`](../yys/ui/screens/hyakki/hyakki_throw.py#L35)、[`yys/handlers/hyakki.py`](../yys/handlers/hyakki.py#L255-L256)
- **现状问题**：`BEAN_SLIDER_TARGETS` 按 1-based 下标索引但下标 0 放了 1 豆坐标 `228`，导致 `1..9` 豆全部拖向 `2..10` 豆区间（对照实测 `tests/fixtures/live/hyakki/expected.json`：`1=228`、`5=402`、`10=576`）。
- **改造目标**：修正映射表使 `BEAN_SLIDER_TARGETS[n]` 精确居中落入第 `n` 豆区间并补充单测。
- **验收标准**：`1..10` 豆全部落点校验通过。

### `REQ-C2` [P0] `ManualHandler`：修复限时退战无限循环，补全断线回庭院/预设复核/`lock_team`
- **涉及文件**：[`yys/handlers/activities.py`](../yys/handlers/activities.py#L132-L266)
- **现状问题**：`timed_exit=True` 计划撤退产生 `失败结算通用` 后 `r.failed=True` 导致 `count_result()` 恒为 `False` 陷入无限循环；缺 `recovered_to_home` 处理、`preset_application['last_confirmed_at']` 校验及 `settings.lock_team = False` 尊重。
- **改造目标**：计划内限时退战允许按预期计次（或由子类显式声明）；补齐 `recovered_to_home`、预设确认时间戳与 `lock_team` 判断。
- **验收标准**：`monthly` 开启 `timed_exit=True` 跑满 `times` 次正常结束；`lock_team=False` 不再强点锁阵。

### `REQ-C3` [P0] 狭间暗域：修复默认限时撤退误中止/卡 60s 与战报页签错乱
- **涉及文件**：[`yys/handlers/dark_domain.py`](../yys/handlers/dark_domain.py#L110-L179)、[`yys/handlers/dark_domain.py`](../yys/handlers/dark_domain.py#L231-L255)、[`yys/handlers/dark_domain.py`](../yys/handlers/dark_domain.py#L312-L334)
- **现状问题**：默认 `timed_battle=True` 撤退后遇 `失败结算通用` 直接中止任务，无结算时则死等 60s 且漏计次；`r.current_domain == target.domain` 时不点页签误置 `selected_domain`，且重开战报不重置 `selected_domain`。
- **改造目标**：区分计划限时撤退与意外战败，撤退回地图/战报立即推进并正确计数；战报开闭重置 `selected_domain = None` 并按实际页签切换。
- **验收标准**：默认 `timed_battle=True` 全流程无误中止/无 60s 死等；跨暗域切页签准确。

### `REQ-C4` [P0] 六道觉（孔雀国）：修复 `力量强化0` 误映射为 6 级与放弃双计数
- **涉及文件**：[`yys/handlers/liudao_jue.py`](../yys/handlers/liudao_jue.py#L105)、[`yys/handlers/liudao_jue.py`](../yys/handlers/liudao_jue.py#L263-L286)、[`yys/handlers/liudao_jue.py`](../yys/handlers/liudao_jue.py#L473-L479)
- **现状问题**：`enumerate(POWER, 1)` 将末尾 `'力量强化0'` 映射到 `level = 6`；放弃确认缺 `if not r.abandoned:` 导致重点击双计 `give_ups` 与 `record_low()`；重新技能检测未重置 `prep_reads`/`prep_value`。
- **改造目标**：改用显式 `(key, level)` 映射表使 `力量强化0 -> 0`；放弃确认加防重守卫；新一轮检测清零临时状态。
- **验收标准**：`力量强化0` 正确映射 `0` 级；重点击放弃只计数 1 次。

### `REQ-C5` [P1] 六道（月之海 / 孔雀国 / 御魂预设）：双倍宝箱、离岛重点、锁阵确认与返回重试
- **涉及文件**：[`yys/handlers/liudao.py`](../yys/handlers/liudao.py#L138-L146)、[`yys/handlers/liudao.py`](../yys/handlers/liudao.py#L319-L324)、[`yys/handlers/liudao.py`](../yys/handlers/liudao.py#L567-L576)、[`yys/handlers/liudao.py`](../yys/handlers/liudao.py#L679-L682)、[`yys/handlers/liudao.py`](../yys/handlers/liudao.py#L855-L870)、[`yys/handlers/liudao_jue.py`](../yys/handlers/liudao_jue.py#L228-L231)、[`yys/handlers/six_paths_souls.py`](../yys/handlers/six_paths_souls.py#L62-L68)
- **现状问题**：`chest()` 首帧清 `boss_entering` 致 `liudao_jue` 重试错点取消；`island_exit_pending` 与 `Mystic.CLOSE` 缺重点超时且提前 `r.level += 1`；小怪/精英 `lock()` 未确认 `阵容上锁`；`six_paths_souls.py:64` 单次盲点返回。
- **改造目标**：锁存宝箱 `eligible` 并在点击生效后再清状态；离岛/神秘关闭加有限重点退避并确认关闭后再 `+1`；`lock()` 见上锁再置 `True`；`six_paths_souls.py` 改用 `press(..., timeout)`。
- **验收标准**：双倍宝箱重试准确点使用；离岛/神秘之屿丢点击自动补点恢复。

### `REQ-C6` [P2] 斗技 / 道馆 / 超鬼王 / LBS 现世：尾局计次、状态口径与页面标题修复
- **涉及文件**：[`yys/handlers/duel.py`](../yys/handlers/duel.py#L31-L40)、[`yys/handlers/dojo.py`](../yys/handlers/dojo.py#L34-L38)、[`yys/handlers/dojo.py`](../yys/handlers/dojo.py#L83-L87)、[`yys/handlers/ultra.py`](../yys/handlers/ultra.py#L32-L56)、[`yys/handlers/lbs.py`](../yys/handlers/lbs.py#L48-L71)
- **现状问题**：`overlays()` 抢在 `results()` 前停止丢尾局计数；`dojo`/`ultra`/`lbs` 的 0 攻与已攻状态口径不统一；`ultra.py` 配置 `page_title='祸至无日'` 导航后主界面标题不匹配 `'超鬼王'`。
- **改造目标**：`RESULT` 回大厅先计尾局再响应停止浮层；统一 0 攻 `SKIPPED` / `>=1` 攻 `COMPLETED`；解耦活动导航入口名与超鬼王主界面标题。
- **验收标准**：尾局触发停止浮层胜场准确 +1；`ultra` 自动导航进主界面正常开打。

### `REQ-C7` [P2] 个人突破防单帧误重置棋盘 & 寮突无印章暗卡处理
- **涉及文件**：[`yys/handlers/personal.py`](../yys/handlers/personal.py#L175-L179)、[`yys/handlers/raid.py`](../yys/handlers/raid.py#L101-L114)
- **现状问题**：个突单帧遮挡致 `defeated == 0` 立即 `_reset_board()` 清空保级/降级进度；寮突暗卡未匹配到 `已突破印章` 时永久停在 `Cell.UNKNOWN` 卡滚。
- **改造目标**：个突自动刷新复位须连续两帧确认或校验对手名像素变化；寮突在不破坏 `322e971`“右列缺卡保 `UNKNOWN`”契约的前提下，明确无印章暗卡语义避免卡滚。
- **验收标准**：单帧遮挡不抹掉保级/降级计数；现有突破测试全部通过。

### `REQ-C8` [P1] 业原火/契灵/英杰状态口径统一 + 觉醒/虚无/秘闻/组队/孔雀国 6 项小缺口修复
- **涉及文件**：[`yys/handlers/sougenbi.py`](../yys/handlers/sougenbi.py#L57-L65)、[`yys/handlers/qiling.py`](../yys/handlers/qiling.py#L541-L547)、[`yys/handlers/dungeon.py`](../yys/handlers/dungeon.py#L374-L380)、[`yys/handlers/awakening.py`](../yys/handlers/awakening.py#L125-L170)、[`yys/dungeon_choices.py`](../yys/dungeon_choices.py#L5-L9)、[`yys/handlers/secret.py`](../yys/handlers/secret.py#L384-L394)、[`yys/handlers/team.py`](../yys/handlers/team.py#L140-L145)、[`yys/console/worker.py`](../yys/console/worker.py#L944)、[`yys/console/task_info.py`](../yys/console/task_info.py)、[`config.example.toml`](../config.example.toml#L93)
- **现状问题**：
  1. `sougenbi`/`qiling` 已完成 `>=1` 场后资源耗尽仍返 `SKIPPED`（且业原火 `挑战券不足` 弹窗报 `BattleFailed`）；`HeroSkill`/`HeroExperience` 0 胜提前停仍返 `COMPLETED`。
  2. `awakening.py` 硬编码 `toward_top=difficulty <= 6` 且缺少 `difficulty is None` 防护。
  3. `OROCHI_STAGE_ROWS` 漏了 `'虚无': '虚无'`（`solo.py` 与 UI 已支持）。
  4. `secret.py:384-394` 在默认 `floor=0` 时永不 `yield YIELD`，全程阻塞寄养/结界卡插队。
  5. `team.py:140-145` 队员开打后等队长续开错用 `battle_timeout_ms` 而非 `teammate_wait_seconds`。
  6. `worker.py:944` 仅对 `active.task == 'liudao'` 拉取步骤文本，漏掉 `liudao_jue`；`task_info.py` 与 `config.example.toml` 残留已退役 `mode` 预览/禁用说明。
- **改造目标**：统一 `completed > 0 -> COMPLETED`、`completed == 0 -> SKIPPED`；觉醒改读当前可见行决定滚动方向并加空值防护；补齐 `'虚无'`；`secret` 无论 `floor` 均为每轮边界 `yield YIELD`；队员等开局统一用 `teammate_wait_seconds`；`worker.py` 支持 `('liudao', 'liudao_jue')` 并清理过时文案。
- **验收标准**：6 项均有对应单测覆盖，单人副本可选打「虚无」，孔雀国运行时控制台实时展示步骤。

---

## Track D：Web 控制台前后端缺陷、未接线能力、性能与产品跃升

> **重要约束**：凡修改 `console/web/**`，必须先阅读 [`.claude/rules/astryx-ui.md`](../.claude/rules/astryx-ui.md) 并严格执行 Astryx 组件规范（待保存布尔项用 `CheckboxInput`，即时生效用 `Switch`，纯中文文案，使用 `ResponsiveConfirm`）及 **桌面端浅/深色 (`1440×900`) + 手机端 (`390×844`) 真实浏览器截图视觉验收**。

### `REQ-D1` [P1] 局域网操作员（`OPERATOR_WRITES`）`options` 高风险覆盖门禁
- **涉及文件**：[`yys/console/safety.py`](../yys/console/safety.py)、[`yys/console/api.py`](../yys/console/api.py)、[`yys/console/auth.py`](../yys/console/auth.py)
- **现状问题**：本机管理员可合法通过队列 `options` 临时覆盖 `fodder`/`fivefold`/`strategy`（见 `tests/test_console_queue_management.py:1166-1243`），但 `--lan` 远端配对手机（`OPERATOR_WRITES`）也能注入 `options` 绕过管理员 `config.toml` 审批悄悄打开高风险开关。
- **改造目标**：保留本机/管理员覆盖能力；对非管理员 LAN 操作员提交的队列/预设/定时 `options` 实施风险门禁，凡新激活 `config.toml` 未启用的 `active_safety_warnings()` 项返回 `403`。
- **验收标准**：`test_console_queue_management.py` 全过；新增 LAN 操作员注入高风险 `options` 返回 `403`、普通 `times` 覆盖放行的集成测试。

### `REQ-D2` [P0] Web 控制台高频阻塞 Bug 修复包（7 项）
- **涉及文件**：[`console/web/src/views/SettingsView.tsx`](../console/web/src/views/SettingsView.tsx#L515)、[`SettingsView.tsx:644`](../console/web/src/views/SettingsView.tsx#L644)、[`yys/console/api.py`](../yys/console/api.py#L125-L136)、[`console/web/src/components/QueueCard.tsx`](../console/web/src/components/QueueCard.tsx#L231-L258)、[`console/web/src/views/HomeView.tsx`](../console/web/src/views/HomeView.tsx#L246-L248)、[`console/web/src/components/TaskCustomizeModal.tsx`](../console/web/src/components/TaskCustomizeModal.tsx#L78-L82)、[`console/web/src/components/RunControls.tsx`](../console/web/src/components/RunControls.tsx#L48-L61)、[`yys/console/service.py`](../yys/console/service.py#L1535-L1604)、[`console/web/src/components/ScreenPreviewCard.tsx`](../console/web/src/components/ScreenPreviewCard.tsx#L118-L139)、[`console/web/src/utils/screenInput.ts`](../console/web/src/utils/screenInput.ts#L23)、[`console/web/src/views/BattleDefaultSettings.tsx`](../console/web/src/views/BattleDefaultSettings.tsx#L17-L35)
- **具体缺陷与改造**：
  1. **多网卡 LAN 二维码失灵 & DHCP 换 IP 报 400**：`SettingsView.tsx:644` 硬编码 `urls[0]`（在装有 MuMu/WSL2/Docker/VPN 的 Windows 上常为不可达虚拟网卡 IP），且 `TrustedHostMiddleware` 启动时锁死 IP 列表。改造：当 `urls.length > 1` 时渲染网卡/IP 选择器（优先排 `192.168.*`）动态切换二维码，并在服务端动态校验当前私网 IP/回环 Host。
  2. **手机端队列无法排序**：`QueueCard` 仅依赖触屏不触发的 HTML5 拖拽。改造：在触屏/手机端为队列项提供操作菜单（置顶/上移/下移），直接调用已有 `prioritize_queue_item` 与 `move_queue_item`。
  3. **`TaskCustomizeModal` 入队失败静默关闭并丢失表单**：`HomeView.tsx:246-248` 未检查 `onQuickRun` 返回的布尔值即 `onClose()`。改造：入队失败时保留弹窗并展示内联错误提示。
  4. **`manual_hold` 挂起态「停止」按钮无效且无法强制解除**：挂起时 worker 已是 `idle`，点 `停止` 不清除 `_manual_holds[device_id]`。改造：新增显式放弃/清除挂起接口（如 `POST /api/devices/{id}/manual-hold/dismiss`）并在 UI 提供「放弃挂起」操作。
  5. **预览滑动手势滑出画面边框即被静默丢弃**：`screenInput.ts:23` 越界返回 `undefined`。改造：`onPointerUp` 拖动结束时将坐标钳制（clamp）到 `[0..1279, 0..719]`。
  6. **关闭 `safe_mode` 覆写自定义 `config_file`**：`SettingsView.tsx:515` 硬写 `config_file: 'config.toml'`。改造：仅提交 `{ safe_mode: false }`（或在自定义文件时保留原路径）。
  7. **限时活动（`ultra`/`dojo`/`lbs`/`monthly`）在 Web 端无法开启**：`validate_task_run` 要求 TOML 中 `enabled = true`，但前端无任何开关。改造：在活动默认设置中暴露 `enabled` 开关与 `page_title`。
- **验收标准**：上述 7 项均有单元测试/Vitest + 真实浏览器桌面/手机端实操验证。

### `REQ-D3` [P1] Web 控制台一致性、队列防膨胀与 12 项交互缺陷修复包
- **涉及文件**：[`yys/console/service.py`](../yys/console/service.py#L549-L606)、[`yys/console/api.py`](../yys/console/api.py#L191-L192)、[`yys/console/api.py`](../yys/console/api.py#L723-L739)、[`yys/console/history.py`](../yys/console/history.py#L355)、[`console/web/src/App.tsx`](../console/web/src/App.tsx#L301-L322)、[`App.tsx:442-513`](../console/web/src/App.tsx#L442-L513)、[`console/web/src/components/StatusBar.tsx`](../console/web/src/components/StatusBar.tsx#L95-L154)、[`console/web/src/views/SchedulesView.tsx`](../console/web/src/views/SchedulesView.tsx#L239-L721)、[`console/web/src/components/LogPanel.tsx`](../console/web/src/components/LogPanel.tsx#L56-L164)、[`console/web/src/views/BackupSettings.tsx`](../console/web/src/views/BackupSettings.tsx#L163)、[`console/web/src/views/TeamPresetSettings.tsx`](../console/web/src/views/TeamPresetSettings.tsx#L271-L298)、[`console/web/src/styles.css`](../console/web/src/styles.css#L876-L881)、[`console/web/index.html`](../console/web/index.html)
- **具体缺陷与改造**：
  1. **`queues.json` 终态项无限膨胀**：服务端自动裁剪超出上限（如保留最近 20 条终态项，其余归档历史），`device.queue_length` 仅计未结束项。
  2. **`StatusBar` 掩盖含 `/` 的合法中文错误**：放宽 `hasReadableError` 规则，不再因预设名 `日常/觉醒5s` 或 `3/3` 隐藏报错。
  3. **HTTP 快照回滚较新 WS 状态**：`refreshSnapshot()` 对 `queues` 与 `manual_hold` 同样加入版本/飞行中竞争保护。
  4. **`weekly_shop` 弹窗误默认全选所有商品**：新增任务/定时时默认继承 `taskDefaults` 而不是预填全商店商品。
  5. **编辑定时静默改写规则名**：增加可选名称输入框，默认保留已有名称（包括 `寄养 · 自动续排` 等自动续排规则名）。
  6. **单位与 `times=1` 显示修正**：定时与队列统一使用 `taskProgressUnit()`（章/局/次），对多局战斗任务显式展示 `1 次` 覆盖。
  7. **高危操作补确认 + 触控热区 + 粘贴工具栏**：`QueueCard`「清空」与 `SchedulesView` 删除规则接入 `ResponsiveConfirm`（顺带替换 `BackupSettings.tsx:163` 的原始 `AlertDialog`）；定时行操作加 `touch-target-btn`；`TeamPresetSettings` 搜索栏改 `sticky`；加 iOS `env(safe-area-inset-bottom)` 与 `apple-touch-icon`。
  8. **未保存草稿防误丢**：切换设备或侧边栏导航前检查脏表单并弹窗确认。
  9. **全中文错误映射**：映射 `service.py:878` 等英文错误，不再在 `api.py:191-192` 裸抛 `str(KeyError)`。
  10. **日志搜索与下载口径一致 & 断线不关详情框**：后端 `/logs/download` 兼容中文级别关键词；WS 短暂重连不立即清空已打开的日志/截图详情弹窗。
  11. **多设备 Toast 带设备名 & 被动 WS 续期 LAN 会话**：所有完成/失败/定时 Toast 在多设备时前缀 `[设备名]`；WS `ping` 触发会话滑动续期。
  12. **URL Hash 状态持久化**：将当前页面、总览/设备 ID 同步至 URL hash + `history.pushState`，刷新不丢选中设备，手机手势返回逐级回退。
- **验收标准**：全量 Vitest + 真实浏览器桌面/手机回归无回归。

### `REQ-D4` [P1] 后端已就绪能力的全面前端接线（13 项存量接口激活）
- **涉及文件**：[`yys/console/api.py`](../yys/console/api.py)、[`console/web/src/api/client.ts`](../console/web/src/api/client.ts)、[`console/web/src/views/`](../console/web/src/views/)、[`console/web/src/components/`](../console/web/src/components/)
- **改造目标**（把后端与 `client.ts` 已写好但 UI 未调用的能力一次性盘活）：
  1. **队列进阶控制**：接入 `prioritize_queue_item`（置顶/插到下一个）、`move_queue_item`、`queue_remaining`（失败/中途停止任务一键「续刷剩余 N 次」）、`repeat_queue` & `end_queue_loops`（多轮循环任务支持「跑完本轮后停止」）、`clearQueue(id, true)`（清除已结束条目）。
  2. **全局批量控制**：接入 `/api/global/pause`、`/resume`、`/skip`（目前仅接了 `start`/`stop`）。
  3. **设备编辑弹窗**：接入 `PATCH /api/devices/{id}`，支持修改设备名称、ADB 端口/序列号、安全模式、以及为每台模拟器指定/克隆独立 `config_file`（如 `config-大号.toml`）。
  4. **全屏实况预览**：将 `ScreenPreviewCard` 接入已支持 `capture` 模式的 `ScreenshotFullscreenDialog`。
  5. **定时完整字段与入口**：支持从队列项/方案一键跳转 `ScheduleIntent.create`「设为定时」；弹窗开放 `auto_start` 开关；规则列表显示 `last_run_at` 与 `last_error`。
  6. **日志清空 & 汇总统计 & 通知过滤 & 存储明细**：接通 `DELETE /api/devices/{id}/logs`（`清空日志`）；`HistoryStatsView` 开放「全部模拟器」汇总（`device_id=''`）；通知设置开放 `task_keys` 多选与 `on_preview`；存储维护页展示 `runs`/`native`/`captures` 明细、`last_result`、`dry_run: true` 清理预览及保留策略表单。
  7. **管理员高级 TOML 编辑器**：接入 `GET/POST /api/config`（`raw_toml` + `.bak` 还原），并在普通表单补全 `buffs`、`guards.invitations`、`bond.blessing_text`、`weekly_shop` 默认商品等缺失配置项。
- **验收标准**：上述 13 项后端能力在浏览器中均可完整操作且遵循 Astryx 规范。

### `REQ-D5` [P1] Web 控制台前端性能与带宽深度优化
- **涉及文件**：[`console/web/src/App.tsx`](../console/web/src/App.tsx#L288-L299)、[`console/web/src/hooks/useConsoleLogs.ts`](../console/web/src/hooks/useConsoleLogs.ts)、[`console/web/src/components/LogPanel.tsx`](../console/web/src/components/LogPanel.tsx)、[`console/web/src/components/ScreenPreviewCard.tsx`](../console/web/src/components/ScreenPreviewCard.tsx#L48-L50)、[`console/web/src/api/client.ts`](../console/web/src/api/client.ts#L458-L503)、[`yys/console/api.py`](../yys/console/api.py#L173-L177)、[`yys/console/discovery.py`](../yys/console/discovery.py#L253-L273)
- **现状瓶颈**：
  1. `useConsoleLogs` 状态挂在根组件 `ConsoleShell`，全设备所有 `DEBUG` 日志以 10Hz 触发整颗 React 树重渲染；`LogPanel` 搜索每次按键对 20,000 条记录做 `JSON.stringify` 且硬切 `-300` 无法翻看历史。
  2. 每次 WS 闪断双次清空日志并全量 HTTP 重拉 20,000 条（无 `after_seq` 增量续传）；WS 断线 2s 平铺无限重连不区分前后台。
  3. 桌面/平板内联小预览框每 5s 拉取 1.5–2.5 MB 无损 PNG（仅手机端用 JPEG）；LAN 模式对 Vite 哈希静态资源设置 `Cache-Control: no-store` 导致每次重载全量重下 JS/CSS。
  4. 空闲遥控每次点击串行跑 4 次 ADB 子进程（`wm size` + `dumpsys` + `input` + `screencap`），单次点击延迟 1–2s。
- **改造目标**：
  - 将日志状态抽离为外部 Store（`useSyncExternalStore`），仅 `LogPanel` 订阅；支持 WS 按设备与级别动态订阅（默认只看关键步骤 `step`，按需切开发 `DEBUG`）+ `after_seq` 增量补齐；`LogPanel` 引入虚拟滚动/分页加载 + `useDeferredValue` + 预索引小写搜索串。
  - 桌面/平板内联预览默认用 `?preview=true`（720p JPEG，全屏查看时才拉原图 PNG）；Vite `/assets/*` 哈希静态文件改为 `public, max-age=31536000, immutable`；WS 重连改为指数退避并在 `document.hidden` 时降频。
  - 空闲触控缓存每台设备的屏幕尺寸与方向（异常/切设备时失效），削减 50% ADB 子进程开销。
- **验收标准**：高并发日志流下切换设置/方案页帧率流畅无根组件风暴；LAN 预览单帧流量下降 `>= 90%`；空闲单次点击响应显著提速。

### `REQ-D6` [P1] 【产品跃升】多开中控台（Unified Fleet Command Center）与「口袋巡检」手机全屏遥控
- **涉及文件**：[`console/web/src/views/FleetOverview.tsx`](../console/web/src/views/FleetOverview.tsx)、[`console/web/src/App.tsx`](../console/web/src/App.tsx)、[`console/web/src/components/ScreenshotFullscreenDialog.tsx`](../console/web/src/components/ScreenshotFullscreenDialog.tsx)、[`console/web/src/components/StatusBar.tsx`](../console/web/src/components/StatusBar.tsx)
- **产品需求**：
  1. **多开中控台一等公民化**：多设备时将「全部设备总览」提升为任意页面常驻入口，工作区顶部提供紧凑设备切换药丸栏（绿/黄/红状态点 + 异常/挂起角标计数）；总览页提供全局控制栏（全部开始/暂停/继续/跳过/停止）、单卡停止/跳过、内联最近报错与现场图直达、交错低带宽缩略图刷新、以及 **一键套用方案到选定/全部设备**。
  2. **手机端底部导航栏 + 瘦身顶栏**：`isPhone` 下将主导航移至底部安全区导航栏，彻底解决 `390×844` 顶栏拥挤裁切问题。
  3. **全屏交互式遥控模式**：在 `ScreenshotFullscreenDialog` 内直接支持触屏点击、边界钳制滑动、点击波纹与坐标 HUD、1.5s 快速刷新遥控模式，并在 `manual_hold` 横幅提供直达按钮「去全屏处理」——全屏底栏直接放「处理好了，继续」与「放弃挂起」，手机上 5 秒搞定异常弹窗。
- **验收标准**：在 `1440×900`（浅/深色）与 `390×844` 真实浏览器中全流程实测通过并附视觉验收截图。

### `REQ-D7` [P1] 【产品跃升】快捷常刷 Dock、倒计时续排雷达与多设备战报分析
- **涉及文件**：[`yys/console/ui_config.py`](../yys/console/ui_config.py)、[`console/web/src/views/HomeView.tsx`](../console/web/src/views/HomeView.tsx)、[`console/web/src/views/SchedulesView.tsx`](../console/web/src/views/SchedulesView.tsx)、[`console/web/src/views/HistoryStatsView.tsx`](../console/web/src/views/HistoryStatsView.tsx)、[`console/web/src/views/RunHistoryView.tsx`](../console/web/src/views/RunHistoryView.tsx)
- **产品需求**：
  1. **快捷常刷 Dock**：激活闲置的 `GET/PUT /api/ui-config`（`quick_actions`），在首页队列上方提供可自定义横向快捷条（如一键入队并开跑：探索/个突/寄养/魂土/六道/置顶方案）。
  2. **跨设备倒计时续排雷达**：在总览与定时页顶部高亮展示全设备动态倒计时（寄养、结界卡、寮突 CD、阴界之门等，实时 `还有 X 时 Y 分` 跳动 + 一键「立即执行」），并在定时新建弹窗提供阴阳师常用定时模板（每日一条龙 / 晚间 21:00 寮突 / 周末阴界 / 周一商店）。
  3. **多设备战报与下钻**：配合 `REQ-G3` 移除 500 条全局历史上限，支持全设备/单设备切换、手机端点击柱状图弹出明细浮层、点击 Top 失败原因一键下钻，并在历史详情页提供「再跑一次」与「续刷剩余」。
- **验收标准**：全链路前后端联调通过 + 真实浏览器视觉验收。

---

## Track E：模拟器生命周期管理与 Windows ADB 基础设施

### `REQ-E1` [P1] 多模拟器生命周期管理（MuMu 12 / 雷电 9）与显式序列号注入 `EmulatorExtras` 高速 IPC
- **涉及文件**：新建 `yys/emulators.py`、[`yys/bootstrap.py`](../yys/bootstrap.py#L135-L165)、[`yys/console/discovery.py`](../yys/console/discovery.py#L69-L121)、[`yys/console/models.py`](../yys/console/models.py)、[`yys/console/api.py`](../yys/console/api.py)
- **现状问题**：`connect_device()` 只要传了显式 `serial`（100% 控制台运行及绝大多数 CLI 运行）就给 MaaFW 传 `config=None`，导致永远无法激活 MuMu `external_renderer_ipc.dll` / 雷电共享内存高速截图（5–15ms），被迫退回普通 ADB 截图（60–250ms）；`discovery.py` 仅查单个 HKLM 键且只列已启动 MuMu 实例，完全不支持雷电与启停控制。
- **改造目标**：
  1. 构建 `EmulatorAdapter` 注册表，覆盖 **MuMu 12**（`HKLM`/`HKCU`、`MuMuPlayer`/`MuMuPlayer-12.0`/`MuMuPlayerGlobal-12.0`/`MuMuNxDevice`）与 **雷电 9**（`ldconsole.exe`/`dnconsole.exe`）。
  2. 支持列举未启动+运行中实例、`launch(index, headless=...)`、`shutdown(index)`、`restart(index)`，开启 `device.auto_start_emulator = true` 时在定时任务触发前自动启动模拟器并等待 `sys.boot_completed == 1`。
  3. `connect_device()` 对显式 `serial` 自动反查对应模拟器元数据并注入 MaaFW `config`（`extras.mumu` / `extras.ld`），IPC 不可用或最小化失败时自动回退 `Minicap`/`RawByNetcat`。
- **验收标准**：显式序列号连接 MuMu 12 成功注入 `EmulatorExtras` 配置且单测覆盖回退路径；控制台可展示并一键拉起未启动的模拟器实例。

### `REQ-E2` [P1] 启动前分辨率/DPI/横竖屏自检修复 & 桌面态自动拉起游戏包体
- **涉及文件**：[`yys/bootstrap.py`](../yys/bootstrap.py#L125-L132)、[`yys/bootstrap.py`](../yys/bootstrap.py#L198-L215)、[`yys/guards.py`](../yys/guards.py)、[`yys/settings/__init__.py`](../yys/settings/__init__.py)
- **现状问题**：`resolution_guard` 发现非 `1280×720` 或竖屏只报错不诊断修复；`resolve_package()` 拉取数 MB 的 `dumpsys activity activities` 且在游戏未处前台（如闪退回桌面）时直接中止，导致 `RecoveryGuard` 连重启游戏的机会都没有。
- **改造目标**：
  1. 连接前执行 `check_and_repair_display()`：检查 `wm size`/`wm density`/横竖屏；开启 `device.auto_repair_display = true` 时自动修正为 `1280x720 @ 240dpi` 并验证截图尺寸，未开启时给出明确修复指引。
  2. `resolve_package()` 改用轻量的 `dumpsys activity top` + `pm list packages`（匹配 `com.netease.onmyoji*` / `com.tencent.tmgp.yys.zqb`）；若已装单包体且游戏未在前台且 `guards.auto_login = true`，自动拉起游戏进入恢复流程。
- **验收标准**：桌面态启动任务（`auto_login=true`）可自动拉起阴阳师；异常分辨率可被准确检测并在授权下自动修复。

### `REQ-E3` [P1] Windows 无黑窗 ADB 统一层、有界超时熔断自愈与允许模拟器内置 `adb.exe`
- **涉及文件**：新建 `yys/adb.py`、[`yys/bootstrap.py`](../yys/bootstrap.py#L161-L252)、[`yys/console/paths.py`](../yys/console/paths.py#L16-L23)、[`yys/console/discovery.py`](../yys/console/discovery.py#L94-L244)、[`yys/guards.py`](../yys/guards.py#L251-L295)、[`yys/steps.py`](../yys/steps.py#L219)、[`yys/cli.py`](../yys/cli.py#L221)
- **现状问题**：`post_screencap().wait()`、`post_connection().wait()`、`guards.checked()`、`steps.controller_job()` 均无超时，Windows `adb.exe` 假死永久锁死 `DeviceWorker`；多处 `subprocess.run` 缺 `CREATE_NO_WINDOW` 疯狂闪黑窗；`validate_adb_path()` 拒绝 MuMu/雷电自带 `adb.exe`，系统无全局 `adb` 时设备发现静默返回空列表。
- **改造目标**：
  1. 所有 ADB 子进程收敛到 `yys/adb.py`，强制带 `CREATE_NO_WINDOW`、显式超时与结构化错误码（`ADB_NOT_FOUND`/`DAEMON_HUNG`/`DEVICE_OFFLINE`/`DEVICE_UNAUTHORIZED`）。
  2. 所有控制器作业封装 `wait_job(job, timeout_s=15)` 与熔断自愈：连续 2 次截图/连接超时或 `offline` 时在互斥锁下自动执行 `adb disconnect -> connect -> (kill-server && start-server)`。
  3. `validate_adb_path()` 白名单放行注册表只读发现的合法模拟器内置 `adb.exe`（严验文件存在且名为 `adb.exe`），找不到任何 `adb` 时向控制台返回明确诊断错误而非空数组。
- **验收标准**：全仓无裸无超时 `.wait()` 与无 `CREATE_NO_WINDOW` 的 ADB 调用；模拟 `post_screencap` 挂死在 `timeout_s` 内触发自愈不锁死工作线程；无全局 PATH `adb` 时可直接使用 MuMu 内置 `adb.exe`。

### `REQ-E4` [P2] 原生日志与租约工作区隔离、`fsync` 统一原子写与多设备共享 `Resource` 池
- **涉及文件**：[`yys/persistence.py`](../yys/persistence.py#L16-L71)、[`yys/bootstrap.py`](../yys/bootstrap.py#L82-L123)、[`yys/bootstrap.py`](../yys/bootstrap.py#L263-L376)、[`yys/console/models.py`](../yys/console/models.py#L97-L128)、[`yys/notifications.py`](../yys/notifications.py#L471-L494)、[`yys/console/worker.py`](../yys/console/worker.py#L239-L672)、[`yys/console/pool.py`](../yys/console/pool.py)
- **现状问题**：`Toolkit.init_option` 与 `_lease_path()` 硬编码 `ROOT`，导致 `--config-dir` 泄漏至项目目录且只读安装报错；原子替换在 3 处重复实现且全缺 `os.fsync()`；`QueueResourceCache` 每跑一个队列项重 `stat()` 917 个资源文件且每台设备重复加载 30 MB ONNX 权重。
- **改造目标**：统一 `atomic_write_bytes()`（`flush + fsync + Windows 重试 replace`）；`Toolkit.init_option` 跟随 `workspace_dir` 且默认 `save_on_error=False`，租约放至可写运行目录；资源缓存改目录 mtime/清单校验，并在 MaaFW 允许下跨设备共享线程安全 `Resource` 池。
- **验收标准**：`--config-dir <tmp>` 不向 `ROOT/.maaplus/` 写任何文件；资源校验开销降至 `< 1ms`。

---

## Track F：视觉识别亚 100ms 提速、OCR 预热、皮肤自适应与回归防线

### `REQ-F1` [P0] 亚 100ms 场景检测革命（`950ms -> <80ms`）与全局原生模板批处理/缓存修复
- **涉及文件**：[`yys/navigation.py`](../yys/navigation.py#L122-L124)、[`yys/navigation.py`](../yys/navigation.py#L255-L411)、[`yys/routes.py`](../yys/routes.py#L435)、[`yys/task_runtime.py`](../yys/task_runtime.py#L19-L527)、[`yys/recognition.py`](../yys/recognition.py#L47-L97)、[`yys/recognition.py`](../yys/recognition.py#L538-L676)、[`yys/guards.py`](../yys/guards.py#L50-L245)、[`yys/steps.py`](../yys/steps.py#L348-L518)、[`yys/ui/screens/guild/shrine.py`](../yys/ui/screens/guild/shrine.py#L33)
- **实测基线**：真机截图跑原生 MaaFW 实测——热态 `navigator.detect(courtyard)` 耗时 **949.8 ms**（113 次识别，含全图 DBNet OCR `功勋商店标题`）、未知画面 **556.7 ms**（119 次串行 FFI）；`LANTERNS` 未命中 **357.0 ms**；`RETURNS` 未命中 **91.1 ms**；8 个全局守卫每 tick **40–64 ms**。另有 `_RECOGNITION_CACHE_LIMIT=128` 与 FFT 投影缓存 `maxsize=48` 严重抖动、`_project_preparation_frame` 每次 `image.tobytes()` 拷贝 1.5 MB、`mail/红叉` 标量阈值绕过预筛。
- **改造目标**：
  1. **批处理 + 转移优先场景检测**：将纯 `JTemplateMatch` 场景标记按优先级分组，以 `match_template_groups()` / `JOr` 压缩为 1–3 次原生批调用；加入“优先探测上一帧场景 + 邻接出边场景 + 守卫浮层，未命中再全量批扫”的快路径（严格保持浮层优先于底页的不变量）；`ShrineEntranceUI.功勋商店标题` 前置轻量视觉/颜色预检，避免非神社帧跑 DBNet OCR。
  2. **热点全量批处理**：将 `LANTERNS`（18 皮肤）、`RETURNS`（14 主题）、全局守卫静态模板、`SOLO_CHALLENGES`、结算变体组切换为 `first_template_match()` / `match_template_groups()`。
  3. **缓存与预筛修复**：扩容 `_RECOGNITION_CACHE_LIMIT=512`、`ColorTemplate.template=256`、`_template_prefilter_projection=192`；用帧键/摘要替换 1.5 MB `tobytes()` 拷贝；统一标量 `threshold` 为列表；FFT 预筛改为基于模板/ROI 尺寸的自动策略替代 34 项手工白名单。
- **验收标准**：热态 `navigator.detect(courtyard)` `< 80 ms`、`unknown` `< 120 ms`、`LANTERNS` miss `< 60 ms`、守卫 `< 15 ms`；全量 `test_live_fixtures` / `test_navigation` / `test_replay_sequences` 输出 100% 一致。

### `REQ-F2` [P1] 异步 ONNX OCR 预热与推理执行后端（DirectML/CPU）自动调优
- **涉及文件**：[`yys/bootstrap.py`](../yys/bootstrap.py#L74-L79)、[`yys/settings/__init__.py`](../yys/settings/__init__.py)、[`yys/console/pool.py`](../yys/console/pool.py)
- **实测基线**：`load_resource()`（862 ms）不初始化 ONNX OCR，导致任务运行后首次 `only_rec=True` OCR 卡顿 **1.71 s**、首次 `only_rec=False` OCR 卡顿 **2.83 s**，直接击穿 `prepare_stable_ms=1200` 与动画稳定窗口。
- **改造目标**：在 `load_resource()` 后起后台线程异步跑一次微型合成图 `only_rec=True` 与 `only_rec=False` 预热（与 ADB 握手并行）；新增 `[engine] inference_ep = "auto" | "cpu" | "directml"` 与 `ocr_threads` 配置，接入 MaaFW `use_auto_ep()`/`use_directml()`/`use_cpu()` 并在 GPU 初始化失败时无感回退 CPU。
- **验收标准**：预热后任务首次真实 OCR `< 40 ms`；控制台启动总耗时增幅 `< 100 ms`。

### `REQ-F3` [P1] 庭院新皮肤 / 赛季战斗主题自适应兜底、设备级皮肤校准与 RGBA 感知
- **涉及文件**：[`yys/recognition.py`](../yys/recognition.py#L548)、[`yys/navigation.py`](../yys/navigation.py#L122-L124)、[`yys/steps.py`](../yys/steps.py#L374-L375)、新建 `yys/ui/skin_calibration.py`
- **现状问题**：网易每出新庭院皮肤或赛季战斗主题，硬编码的 18 个 `LANTERNS` 与 14 个 `RETURNS` 就会失效；`LegacyColorTemplate` 对 RGBA 模板调用 `.convert('RGB')` 会把透明像素扁平化为垃圾像素。
- **改造目标**：
  1. **主题无关兜底**：`LANTERNS` 全未命中时，在灯笼带区域做双帧稳定 OCR 兜底识别 `"探索"`/`"町中"`/`"阴阳寮"`；战斗中 `RETURNS` 全未命中时，采用左上角灰度边缘/形状归一化返回箭头兜底并以 `退出确认` 弹窗验证。
  2. **设备级皮肤校准**：提供 `yys calibrate-courtyard`（与控制台按钮）采集当前庭院皮肤的灯笼坐标/小图存至 `.maaplus/state/devices/<id>/skin_profile.json`，免改代码即适配任意新皮肤。
  3. **Alpha 感知 `LegacyColorTemplate`**：加载 RGBA 模板时保留 Alpha 掩码，从采样点与色差校验中排除透明像素（`alpha < 128`）。
- **验收标准**：屏蔽全部 18 个传统灯笼模板仍可通过 OCR 兜底稳定从庭院进探索；RGBA 透明角单测无误拒。

### `REQ-F4` [P1] 全场景×全真机截图交叉误报混淆矩阵、图像扰动回归与延迟预算看门狗
- **涉及文件**：新建 `tools/regression_harness.py`、[`tests/test_live_fixtures.py`](../tests/test_live_fixtures.py)、[`tools/promote_fixture.py`](../tools/promote_fixture.py#L19)、[`tools/render_doc_shots.py`](../tools/render_doc_shots.py#L147)
- **现状问题**：246 个画面中仅 57 个（23.2%）声明了 fixture，且缺少全场景×全截图的交叉误报检测（导致 `SHOP_DIALOG` 误中 `guild_board` 这类回归只能在真机才暴露）。
- **改造目标**：
  1. 构建全场景×全帧 fixture **交叉混淆矩阵测试**：不仅测 `navigator.detect()` 最终胜出场景，还检测所有次级误命中谓词，提前捕获被优先级掩盖的碰撞。
  2. 增加合成扰动测试（JPEG Q85 重编码、±5% 亮度抖动、1–2px 偏移）验证关键阈值余量，以及延迟预算基准检查（`--benchmark`）。
  3. 修复 `tools/promote_fixture.py` 相对路径与新增 `--from-failure <report_dir>` 一键收录失败现场为回归 fixture；修复 `render_doc_shots.py` 跨平台字体回退。
- **验收标准**：`uv run python -m tools.regression_harness --benchmark` 输出混淆矩阵、次级碰撞清单、覆盖率与 p50/p95 延迟表，发生碰撞或越界返回非零退出码。

### `REQ-F5` [P2] 结构化 `ui_contract.json` 字段级 Diff、UI 资产卫生检查与 `yys doctor --device`
- **涉及文件**：新建 `tools/ui_contract.py`、[`tests/test_ui_screens.py`](../tests/test_ui_screens.py#L21-L28)、[`yys/cli.py`](../yys/cli.py#L22-L50)
- **现状问题**：`ui_contract.json` 仅存不透明 SHA-256，报错不知改了哪个字段；仓库存在 19 张未引用 PNG、24 张重复 PNG、128 处重复 locator、2 处标量阈值及残留 `.pyc`；`yys doctor` 检查过于单薄。
- **改造目标**：升级契约工具支持字段级结构化 Diff 与 `--update`；新增静态资产 linter（纳入 `yys doctor` 与 pytest）；扩展 `yys doctor --device [serial]` 只读体检 ADB、模拟器安装、分辨率/DPI、`EmulatorExtras`、OCR 校验和、`.maaplus/` 空间与配置合法性。
- **验收标准**：改动单个 ROI 在 pytest 中直接打印精确字段级 Diff；`yys doctor --device` 输出清晰通过/警告/失败清单且不发送任何游戏输入。

---

## Track G：可观测性、离线可视化回放、自诊断与存储治理

### `REQ-G1` [P1] 分层证据环形缓冲区与单文件离线 HTML 交互式可视化回放包
- **涉及文件**：[`yys/narration.py`](../yys/narration.py#L31-L563)、[`yys/failure_images.py`](../yys/failure_images.py)、[`yys/console/feedback.py`](../yys/console/feedback.py)、新建 `yys/replay_bundle.py`、[`yys/console/api.py`](../yys/console/api.py)
- **现状问题**：`_TaskEvidence.recent` 上限仅 64 条且命中/未命中/输入混装，单次 119 调用的 `navigator.detect()` 瞬间冲毁所有因果链历史；现有反馈包仅是零散文本与 PNG，排障效率低。
- **改造目标**：
  1. 拆分为分层有界环缓冲：`milestones`（阶段/场景/守卫/逻辑/输入/命中：256 条）与 `misses`（未命中摘要：64 条），彻底杜绝场景扫描冲掉前序因果事件。
  2. 新增离线可视化回放包导出（CLI `yys replay export <run_id>` 与控制台 `GET /api/runs/{run_id}/replay-bundle`）：生成零外部依赖单文件 `replay.html`（或 `.zip`），同步展示关键帧时间轴与 SVG 叠加层（虚线 ROI 检索框、实线命中框与分数、点击/滑动箭头轨迹、守卫决策），严格脱敏不含推送密钥。
- **验收标准**：在 119 次 `navigator.detect()` 紧接失败时，`evidence.jsonl` 仍完整保留前 20+ 条命中、输入与阶段转移；离线打开 `replay.html` 可逐帧拖动查看所有标注层。

### `REQ-G2` [P1] 零开销性能剖析器、卡死画面自动分类器、异常热力图与等待告警修复
- **涉及文件**：新建 `yys/profiler.py`、[`yys/logic.py`](../yys/logic.py)、[`yys/narration.py`](../yys/narration.py#L135-L374)、[`yys/task_runtime.py`](../yys/task_runtime.py#L530)、[`yys/console/history_stats.py`](../yys/console/history_stats.py)、[`yys/console/api.py`](../yys/console/api.py)
- **现状问题**：默认精简模式下丢弃了所有 `elapsed_ms` 识别耗时；`StepNarrator._wait()` 每个 phase 仅告警一次（`waits_seen` 跨轮不清零，520 轮长刷后续卡死全静音）且 `current_task` 读锁缺失。
- **改造目标**：
  1. 每次运行落地轻量 `profile.json`（`< 15 KB`），统计各场景/识别器/算法/截图/输入的 p50/p95/调用数、缓存命中率与预筛拒绝率。
  2. 内置 **卡死画面自动分类器**（基于 16×9 感知哈希与像素变化率），自动输出 `SCREEN_FROZEN_NO_INPUT` / `INPUT_INEFFECTIVE` / `LOADING_OR_NETWORK` / `UNRECOGNIZED_SCENE_OR_POPUP` / `PHASE_LOOP_OSCILLATION`。
  3. 修复 `StepNarrator._wait()` 在胜场推进或重新进入阶段时重置静默状态，并给 `current_task` 加锁；新增 `GET /api/stats/anomalies` 聚合近期无效点击坐标与未识别场景热力图。
- **验收标准**：每次运行产出 `< 15 KB` `profile.json`；合成卡死回放准确输出分类事件；第 100 轮卡住仍正常触发等待告警。

### `REQ-G3` [P1] `.maaplus/` 存储瘦身治理（瘦身 >=80%）与 SQLite WAL 索引化历史记录
- **涉及文件**：[`yys/failure_images.py`](../yys/failure_images.py)、[`yys/narration.py`](../yys/narration.py#L515-L623)、[`yys/maintenance.py`](../yys/maintenance.py)、[`yys/console/logs.py`](../yys/console/logs.py#L27-L519)、[`yys/console/cleanup.py`](../yys/console/cleanup.py)、[`yys/console/history.py`](../yys/console/history.py)、[`yys/diagnostics.py`](../yys/diagnostics.py#L54)
- **实测痛点**：当前工作区 `.maaplus/` 已膨胀至 **882 MB**（原生日志 546 MB、失败/常规跳过截图 170 MB、未压缩 `developer-log.json` 104 MB、重复双写 PNG 57 MB）；`feedback/`、`captures/`、`leases/`、`*.corrupt-*` 从不清理；`GET /api/maintenance` 每次全盘 `scandir`；`history.json` 全量重写 + 500 条截断 + `runs/` 全目录扫描。
- **改造目标**：
  1. `FailureFrames` 直接落入失败目录（或 move 而非 copy）消除 2× 双写；截图默认改用高画质 WebP（1.2 MB -> ~150 KB，保留无损 PNG 选项）；常规跳过拆分到 `skips/` 并设短周期（3 天）；开发日志改 `developer-log.json.gz`（~15× 压缩）且默认仅失败/显式调试归档。
  2. `maintenance.py` 全覆盖 `native*/debug/`、`feedback/`、`captures/`、`skips/`、过期 `leases/`、`*.corrupt-*`；关闭 `diagnostics.py` 和测试中的 `save_on_error`；`CleanupManager.status()` 增加 60s TTL 缓存。
  3. 用追加式 **SQLite WAL 索引**（`.maaplus/console/history.db`，自动迁移旧 `history.json`）替代 500 条全局数组与全目录扫描，支撑多设备 `近 30 天` 及以上的高效分页查询与统计。
- **验收标准**：250 次典型运行磁盘占用下降 `>= 80%`；1,000 个运行目录下 `GET /api/history?limit=50` `< 10 ms`。

### `REQ-G4` [P2] 失败现场一键离线重放与回归用例生成脚手架（`yys replay-bundle`）
- **涉及文件**：[`tests/replay.py`](../tests/replay.py)、新建 `tools/bundle_to_replay.py`、[`yys/cli.py`](../yys/cli.py)
- **改造目标**：新增 `yys replay-bundle <failure_dir_or_zip>` 离线加载失败帧与 `evidence.jsonl` 灌入 `ReplayDevice`，用当前代码重跑识别器/导航/守卫并打印“原失败 vs 当前代码”逐帧差异；支持 `--emit-test` 一键生成最小 pytest 回归用例骨架。
- **验收标准**：完全离线（零 ADB 依赖）即可重放任意失败报告并打印场景/命中变化 Diff。

---

## Track H：富媒体多渠道通知与每日资源日报

### `REQ-H1` [P1] 多渠道告警路由器、富媒体失败截图、HMAC 签名与指数退避重试
- **涉及文件**：[`yys/notifications.py`](../yys/notifications.py)、新建 `yys/notification_channels.py`、[`yys/console/completions.py`](../yys/console/completions.py#L76-L94)、[`yys/console/api.py`](../yys/console/api.py)、[`yys/cli.py`](../yys/cli.py#L266-L272)
- **现状问题**：仅支持单渠道纯文本；失败推送写死 `reason=''` 无故障分类无截图；无重试队列遇网络波动直接丢消息；`public_view()` 对非 webhook 漏掉 `quiet_hours`；`QuietHours(start == end)`（`test_invariants_formal.py` Witness W4）静默生效 0 分钟未校验。
- **改造目标**：
  1. 修复 `QuietHours(start == end)` 校验与全渠道 `public_view()` 返回 `quiet_hours`。
  2. 支持多通道命名配置与按严重级别/任务/日报路由，内置一线适配器：**飞书**（HMAC-SHA256 签名 + 交互卡片）、**钉钉**（HMAC-SHA256 + Markdown）、**Telegram**（`sendPhoto` `multipart/form-data` 直传失败截图，免图床）、**Bark**（iOS `timeSensitive` 强提醒 + 分组）、**PushPlus / WxPusher**（富文本模板 + 压缩附图）、增强通用 **Webhook**（新增 `{error_category}`/`{stuck_class}`/`{scene}`/`{phase}`/`{image_base64}` 与 multipart 模式）。
  3. 失败通知携带严格脱敏的结构化故障类别（体力不足/御魂已满/账号被顶/网络断开/导航超时/画面卡死等）与压缩失败终帧（`<= 200 KB` JPEG/WebP），并配备后台异步指数退避重试队列（5s -> 30s -> 120s，最多 3 次）。
- **验收标准**：离线单测覆盖全渠道报文格式、HMAC 签名、multipart 附图与密钥零泄漏红线。

### `REQ-H2` [P1] 无感资源增量观测与每日肝度日报（Daily Resource Digest）
- **涉及文件**：新建 `yys/telemetry.py`、[`yys/persistence.py`](../yys/persistence.py)、[`yys/console/scheduler.py`](../yys/console/scheduler.py)、[`yys/notifications.py`](../yys/notifications.py)、[`yys/console/api.py`](../yys/console/api.py)
- **改造目标**：
  1. **零额外导航被动观测**：当任务自然经过庭院、探索、个突、寄养、功勋商店时，用批处理 `only_rec=True` OCR 被动采集顶栏 `体力`/`勾玉`/`突破券`/`金币`/`勋章`/`功勋`（双帧一致+合理范围校验，识别失败静默跳过绝不影响任务），按设备与游戏自然日（`06:00 UTC+8` 切日）记入 `daily_metrics.json`。
  2. **每日产出账本**：汇总各任务刷本次数与胜率、寄养卡种与预估勾玉/体力收益、商店购入与消耗、总挂机时长与 Top 故障。
  3. **每日定时战报**：内置可选 `daily_digest`（如每晚 `22:30`）推送结构化日报（`勾玉 +180 | 体力 -620 | 突破券 18→30 | 寄养 太鼓×2 (+156勾) | 总计 142 场 胜率 98.6%`），并暴露 `GET /api/stats/daily-digest` 供控制台展示。
- **验收标准**：在实机庭院/探索/个突截图上准确解析资源数值且零额外导航；日报在全通知渠道格式清晰且严格按设备隔离。

### `REQ-H3` [P2] 告警分级穿透免打扰、相同故障聚合去重与 LAN 手机端深链
- **涉及文件**：[`yys/notifications.py`](../yys/notifications.py)、[`yys/console/service.py`](../yys/console/service.py)
- **改造目标**：将通知分为 `INFO`/`ACTION_REQUIRED`/`CRITICAL`，支持仅后两者穿透 `QuietHours`；同 `(device, task, error_category)` 在 15 分钟冷却窗内折叠聚合防轰炸；`--lan` 开启时可选附带直达深链（`http://<lan_ip>:<port>/#/device/<id>?run=<run_id>`）。
- **验收标准**：循环队列连报 5 次相同故障仅推 1 次即时告警 + 1 次汇总，不刷屏。

---

## Track I：配置版本演进、玩家画像模板与声明式插件扩展

### `REQ-I1` [P1] `config.toml` 显式 `schema_version` 迁移管线与 `tomlkit` 注释无损编辑器
- **涉及文件**：[`yys/settings/loader.py`](../yys/settings/loader.py)、新建 `yys/config_migrations.py`、[`yys/console/config_store.py`](../yys/console/config_store.py#L254-L260)、[`yys/persistence.py`](../yys/persistence.py#L57-L71)、[`pyproject.toml`](../pyproject.toml)
- **现状问题**：`config.toml` 与 `Journal` 均无版本字段，退役字段被静默丢弃；控制台任意表单保存（乃至空 patch 审批）用 `tomllib` + `dump_toml()` 重写文件，瞬间抹除全部 `#` 注释。
- **改造目标**：引入顶层 `schema_version = 1`（缺省视作 `0`）与纯函数确定性迁移管线 `migrate_config_dict()`（产出结构化 `MigrationReport` 列出所有改名/弃用项，未来高版本安全拒载）；新增 `yys config migrate [--dry-run]` 与控制台升级提示；通过 `uv` 引入 `tomlkit` 重写 `render_form_patch()`，100% 保留用户注释与排版。
- **验收标准**：`config.example.toml` 经 `render_form_patch()` 往返后所有 `#` 注释字节级保留；v0 迁移与高版本拒载单测通过。

### `REQ-I2` [P1] 玩家画像一键模板（新手/屯屯鼠/斗技/寮肝帝/安全试运行）并移除硬编码 `16384`
- **涉及文件**：新建 `yys/profiles.py`、[`yys/cli.py`](../yys/cli.py)、[`yys/diagnostics.py`](../yys/diagnostics.py#L148-L150)、[`yys/console/config_store.py`](../yys/console/config_store.py)、[`yys/console/service.py`](../yys/console/service.py#L83)、[`yys/console/api.py`](../yys/console/api.py)
- **现状问题**：`config.example.toml` 长达 286 行且默认 `times = 520` / `auto_summon = true` 易触发高危警告；`DEFAULT_PRESETS = []` 开箱空白；`validate_live_settings()` 硬编码 `127.0.0.1:16384` 阻断多开实例与雷电的 `--live-check`/`safe_mode`。
- **改造目标**：内置 5 套经验证的画像模板（同时含 `config.toml` 参数 + 推荐队列组合方案 + 推荐定时计划）：`starter`（新手开荒零高危）、`hoarder`（屯屯鼠零耗勾）、`duelist`（斗技冲分）、`guild_grinder`（寮肝帝全勤）、`safe_probe`（安全试运行，以可配置白名单替换硬编码 `16384`）；开放 `yys init --profile <name>` 与控制台 `GET /api/config/profiles` / `POST /api/config/apply-profile`（保留现有 `[device]` 配置、展示 Diff 与安全警告预览、自动 `.bak` 备份）。
- **验收标准**：全部内置模板在 CI 中通过 `parse_toml()` 校验；应用模板绝不覆盖用户的 `device.serial`/`adb_path`。

### `REQ-I3` [P2] 零代码声明式月度活动规格引擎与默认拒绝安全沙箱插件钩子
- **涉及文件**：新建 `yys/plugins.py`、新建 `yys/handlers/declarative_event.py`、[`yys/tasks.py`](../yys/tasks.py)、[`yys/guards.py`](../yys/guards.py)、[`yys/console/safety.py`](../yys/console/safety.py)
- **现状问题**：阴阳师每 3–4 周换一期大型活动，目前新增活动需改动 6+ 个核心 Python 文件。
- **改造目标**：
  1. **声明式活动规格**（`.maaplus/events/<event_id>.toml`）：纯数据声明入口标题/OCR、挑战按钮模板/OCR、锁阵标记、预设名、结算与停止条件（无票/上限/疲劳）、限时退战时长，由通用 `DeclarativeEventHandler`（复用 `ManualHandler` + `InputGate` + 全局守卫）执行。
  2. **显式授权插件钩子**（`plugins.enabled = true` + 本机管理员审批）：开放 `register_task`、`register_notification_adapter`、`on_task_finished`、`on_failure_report`；**安全红线**：自定义/插件任务默认划入 `OWN_CONFIRM_TASKS`（默认拒绝通用确认，强制保留 `purchase_prompt_guard` 与 `fatal_guard`），LAN 操作员禁止上传或启用插件（`403`）。
- **验收标准**：仅用 1 份 `.toml` + 2 张模板 PNG 即可在 `ReplayDevice` 跑通完整活动闭环（零核心 `.py` 改动），且无法绕过购买拦截与配置审批。

---

## Track J：阴阳师现有玩法深度自动化升级

### `REQ-J1` [P0] 探索 + 个人突破「清票闭环」、探索经验怪筛选与探索经验加成打通
- **涉及文件**：[`yys/settings/battle.py`](../yys/settings/battle.py)、[`yys/handlers/exploration.py`](../yys/handlers/exploration.py#L647-L684)、[`yys/ui/screens/exploration/explore_map.py`](../yys/ui/screens/exploration/explore_map.py)、[`yys/handlers/personal.py`](../yys/handlers/personal.py#L343-L344)、[`yys/console/completions.py`](../yys/console/completions.py#L17)、[`yys/console/plans.py`](../yys/console/plans.py)
- **现状痛点**：探索被硬禁 `buffs` 无法自动开关经验加成；无法专打经验 UP 怪；探索满突破券后与个突未闭环，个突遇 5 分钟刷新冷却不会延迟续跑，导致循环方案秒退空转烧光轮次。
- **改造目标**：
  1. 开放 `ExplorationSettings.buffs`（复用 `steps.switch_buffs` + 探索主界面/局内加成 + `REQ-A10` 加成安全网）。
  2. 在 `explore_map.py` 增补小怪头顶 `经验UP / 掉落UP / 金币UP` 识别与 `monster_filter = 'all' | 'exp_only' | 'exp_then_all'`。
  3. 将个突 5 分钟冷却透传为 `next_due` 并接入 `completions.py` + `plans.py`，支持方案级 **「探索满券 → 自动插跑个突清票 → 遇冷却延迟等待/穿插其他任务 → 自动回探索刷满目标章数」** 闭环。
- **验收标准**：`exp_only` 仅挑经验怪并在刷完后退本；探索+个突闭环遇 5 分钟冷却能自动挂起等待并继续清票回探索。

### `REQ-J2` [P1] 组队（魂土/魂王/魂海/日轮/觉醒/契灵）全自动司机/打手邀请、预设与标记
- **涉及文件**：[`yys/settings/battle.py`](../yys/settings/battle.py)、[`yys/handlers/team.py`](../yys/handlers/team.py)、[`yys/handlers/qiling.py`](../yys/handlers/qiling.py)、[`yys/guards.py`](../yys/guards.py#L326)、[`yys/dungeon_choices.py`](../yys/dungeon_choices.py)、[`yys/routes.py`](../yys/routes.py)（直接复用已有 [`team_friend_invite.py`](../yys/ui/screens/team/team_friend_invite.py)、[`team_auto_invite_dialog.py`](../yys/ui/screens/team/team_auto_invite_dialog.py)、[`team_invitation_dialog.py`](../yys/ui/screens/team/team_invitation_dialog.py)、[`qiling_friend_invite.py`](../yys/ui/screens/qiling/qiling_friend_invite.py)）
- **现状痛点**：邀请开关沦为死字段，`team_dialog_guard` 甚至见「默认邀请」直接 ABORT；禁止组队切预设和绿标；缺少永生之海（魂海）、日轮之陨、觉醒建房路线。
- **改造目标**：恢复队长侧 `auto_invite`（默认邀请 + 掉线自动按白名单/最近好友重拉）与队员侧 `accept_invites = 'manual' | 'auto_trusted'`（仅接受白名单好友昵称，纳入安全审批）；开放组队 `preset_enabled` 与 `mark`；补齐永生之海（1–4 层）、日轮之陨（3 层）、觉醒组队建房与进房路线。
- **验收标准**：双开模拟器可无人值守自动建房→默认邀请→接邀→切阵绿标→连刷魂王/魂海/日轮/契灵。
- 本轮按约定完成离线联测。魂王、魂海第 4 层、日轮第 3 层和契灵各建一间房，队长和队员独立调度。另在魂海和契灵首次结算后模拟队员掉线，验证复邀续刷。六组回放共完成 12 场战斗、24 次角色结算。双模拟器实机联测待补。

### `REQ-J3` [P1] 契灵全区打通（逢魔之原 4 只）、结契失败容错与多目标优先级联动
- **涉及文件**：[`yys/handlers/qiling.py`](../yys/handlers/qiling.py#L332-L335)、[`yys/handlers/qiling.py`](../yys/handlers/qiling.py#L639-L647)、[`yys/handlers/investigation.py`](../yys/handlers/investigation.py)、[`yys/routes.py`](../yys/routes.py)
- **改造目标**：接通仓库已有的 `Scene.CONTRACT_REGIONS`（平安京 ↔ 逢魔之原），支持全部 8 只契灵（含 `针女/薙魂/月魔兔/狐火`）；新增 `targets: tuple[str, ...]` 多目标优先级扫描（图上有任意目标优先结契、全空再探查）、倍率切换联动（`search_mode`）、`stop_on_capture_fail: bool = False`（允许正常未捕获继续消耗盘子）及 `intermediate_compass` 连续多只结契。
- **验收标准**：逢魔之原 4 只契灵可自动切区探查与结契；低/中级式盘未捕获不再误判 `Status.FAILED` 中断整轮。

### `REQ-J4` [P1] 寄养高星抢坑提速（候选顺延/蹲坑降级/白名单）与结界卡定向互寄/食盒收取
- **涉及文件**：[`yys/handlers/foster.py`](../yys/handlers/foster.py#L352-L560)、[`yys/handlers/barrier_card.py`](../yys/handlers/barrier_card.py#L332)（复用仓库已有 [`barrier_invites.py`](../yys/ui/screens/guild/barrier_invites.py)、[`barrier_invite_edit.py`](../yys/ui/screens/guild/barrier_invite_edit.py)、[`stamina_box.py`](../yys/ui/screens/guild/stamina_box.py)）
- **改造目标**：
  1. `foster.py`：保留 Top-N 候选列表，第 1 候选被抢坑或收益变化自动顺延尝试后续候选；新增 `min_reward` 蹲坑阈值 + 窗口临近降级放宽策略、互寄白名单好友置顶、列表行预筛跳过低星杂卡以在整点抢坑提速。
  2. `barrier_card.py`：支持 `visibility = 'public' | 'friends' | 'invite_only'`（对接已有 `BarrierInvitesUI` 定向自动邀请互寄小号）；可选进入结界时顺手收取体力食盒（`stamina_box.py`）与经验酒壶。
- **验收标准**：第 1 候选被占时自动顺延第 2 候选成功寄养；可配置定向互寄结界卡并顺手领食盒。

### `REQ-J5` [P1] 秘闻副本每周竞速/百战 1→10 自动连爬、10 层切阵与番外支持
- **涉及文件**：[`yys/handlers/secret.py`](../yys/handlers/secret.py#L136-L162)、[`yys/settings/__init__.py`](../yys/settings/__init__.py)、[`yys/routes.py`](../yys/routes.py)
- **改造目标**：新增 `SECRET_CURRENT_BAIZHAN = '本期百战'` 识别与路线（覆盖每周竞速/百战轮换）；`SecretSettings` 新增 `stop_after_floor_10: bool = True`（通关 10 层自动停，防烧体力）、`boss_floor_preset`（1–9 层快攻队 + 第 9/10 层自动切机制队）、可选 `番外`（第 11 格）挑战与阶段首通奖励领取。
- **验收标准**：`floor=0` 从 1 层连爬至 10 层自动在第 10 层切预设，通关后自动停止并领奖。

### `REQ-J6` [P2] 百鬼夜行飞行 Buff 智能识别、动态豆数砸豆与邀请好友
- **涉及文件**：[`yys/handlers/hyakki.py`](../yys/handlers/hyakki.py#L215-L236)、[`yys/ui/screens/hyakki/hyakki_throw.py`](../yys/ui/screens/hyakki/hyakki_throw.py)
- **改造目标**：识别飞行 Buff（冻结、概率 UP、豆子获取、好友概率 UP）优先点击；支持动态豆数策略（平时低豆省豆，触发概率 UP 或命中押中鬼王/指定高稀有度目标时自动拉满 10 豆连砸）；入场前支持可选 `invite_friend` 邀请最近好友同行。
- **验收标准**：检测到冻结/概率 UP 飞行气泡优先点击并按策略切换投豆档位。

### `REQ-J7` [P2] 斗技目标积分止盈、荣誉满停、连败止损与速退刷低保模式
- **涉及文件**：[`yys/handlers/duel.py`](../yys/handlers/duel.py)、[`yys/settings/__init__.py`](../yys/settings/__init__.py)
- **改造目标**：`DuelSettings` 新增 `target_score`（OCR 读大厅积分，达 1800/2400/3000 自动止盈）、`stop_on_honor_full`（本周荣誉满即停）、`max_loss_streak`（连败止损）、`mode = 'auto_battle' | 'quick_retreat'`（速退刷低保荣誉）及低段位固定预设切换。
- **验收标准**：积分达标、荣誉满或连败达上限均准确停手并输出清晰原因。

### `REQ-J8` [P2] 悬赏全路线与双向协作策略 + 荣誉/魅力/神秘商店扩展 + 地鬼筛选与英杰技能表
- **涉及文件**：[`yys/handlers/bounty.py`](../yys/handlers/bounty.py)、[`yys/guards.py`](../yys/guards.py#L74-L79)、[`yys/handlers/weekly_shop.py`](../yys/handlers/weekly_shop.py)、[`yys/handlers/shop.py`](../yys/handlers/shop.py)、[`yys/handlers/digui.py`](../yys/handlers/digui.py)、[`yys/handlers/hero_skill.py`](../yys/handlers/hero_skill.py)
- **改造目标**：
  1. `bounty.py` 扩展探索/御魂/觉醒悬赏路线；协作守卫支持 `jade_and_stamina` 与好友白名单，己方刷到勾协/体协支持先邀白名单好友再打。
  2. `weekly_shop.py` 新增荣誉商店、魅力商店、秘魂屋/神秘商店（周三/周六免费刷新与折扣筛选）；`shop.py` 扩展扫描礼包屋其他页签免费礼包。
  3. `digui.py` 开放 `mark` 并支持筛选/收藏极速地鬼（避开反伤/魅妖词条）；`hero_skill.py` 支持按技能名优先级表 OCR 选择三选一技能卡。
- **验收标准**：各扩展模块均有独立配置开关与单测覆盖，默认保持向后兼容。

---

## Track K：阴阳师核心新玩法模块、全局资源编排与多账号生态

### `REQ-K1` [P0] 新玩法：逢魔之时（`demon_encounter`）
- **涉及文件**：新建 `yys/handlers/demon_encounter.py`、新建 `yys/ui/screens/demon_encounter/`、`yys/data/demon_quiz.json`（离线静态密信题库）、[`yys/routes.py`](../yys/routes.py)、[`yys/tasks.py`](../yys/tasks.py)、[`yys/settings/__init__.py`](../yys/settings/__init__.py)
- **玩法范围**：复用已有 `Scene.TOWN`、`封魔界面加成` 资产，完整实现每日 17:00–22:00 逢魔流程：
  1. 现世逢魔点 4 次 → 自动处理逢魔密信答题（内置静态题库零联网）、开免费宝箱、按配置挑战/忽略发现鬼王 → 领取 4 次达摩奖励。
  2. 识别当日逢魔首领（土蜘蛛/胧车/荒骷髅/地震鲶/蜃气楼/鬼灵歌伎，支持普通/极·逢魔模式切换）→ 按人数阈值筛选集结车（防进死车）→ 按星期几自动切换对应首领队伍预设 → 局内绿标/红标与结算领奖 → 自动回庭院。
  3. 纳入 `CUT_IN_KEYS` 与默认 17:05 定时模板。
- **验收标准**：支持回放测试覆盖现世 4 次、密信答题、按星期选预设、找车参战、结算领奖与退回庭院。

### `REQ-K2` [P0] 新玩法：狩猎战 · 鬼王麒麟（`kirin`）
- **涉及文件**：新建 `yys/handlers/kirin.py`、新建 `yys/ui/screens/guild/kirin_*.py`、[`yys/routes.py`](../yys/routes.py)、[`yys/tasks.py`](../yys/tasks.py)、[`yys/settings/__init__.py`](../yys/settings/__init__.py)
- **玩法范围**：与现有 **阴界之门（`yinjie.py`，周五–周日 19:00）** 互补，补齐周一至周四 19:00–21:00 狩猎战：复用 `Scene.GUILD -> GuildTodoUI -> Scene.YINJIE_MAP` 导航链路，按星期一~四自动应用火/风/水/雷麒麟预设、开战绿标主力输出 + 红标大/小麒麟、结算归庭院；纳入 `CUT_IN_KEYS` 与周一~四 19:00 定时模板。
- **验收标准**：与阴界之门共用狩猎战入口且不冲突，周一至周日 19:00 狩猎战全自动覆盖。

### `REQ-K3` [P0] 新玩法：御魂自动整理 / 贪吃鬼 / 奉纳引擎（`soul_cleanup`）
- **涉及文件**：新建 `yys/handlers/soul_cleanup.py`、[`yys/handlers/exploration.py`](../yys/handlers/exploration.py#L561-L627)（复用已写好的 `GluttonFeed` 状态机）、[`yys/navigation.py`](../yys/navigation.py#L89)（已有 `Scene.SOUL_CLEANUP`）、[`yys/ui/screens/inventory/`](../yys/ui/screens/inventory/)（仓库已有 7 个完整 UI 文件）、[`yys/guards.py`](../yys/guards.py)、[`yys/console/safety.py`](../yys/console/safety.py)
- **分阶段安全落地**（全部强制受 `safety.py` 高危审批门禁保护）：
  1. **Phase 1（立即可接通）**：打通 `Scene.SOUL_CLEANUP` 路由与已有 `GluttonFeed`，自动喂食贪吃鬼（仅喂游戏内已弃置或低星御魂，零误吃 6★ 风险）。
  2. **Phase 2**：自动奉纳 1–5★ / 已弃置御魂换金币与神赐，并在用户显式开启 `auto_cleanup_on_soul_full = true` 时，允许 `fatal_guard` 遇「御魂满」自动插队清理一次后恢复原刷本任务！
  3. **Phase 3**：可配置御魂整理规则（如自动弃置指定主/副属性胚子），带干跑预检与严格星级/锁定白名单保护。
- **验收标准**：严格锁定 6★ 未弃置御魂零误操作单测；「御魂满」自动插队清理并续跑原副本端到端回放通过。

### `REQ-K4` [P1] 日常收菜全补齐：花合战领奖（`flower`）、结界食盒/酒壶、式神委派（`delegation`）
- **涉及文件**：新建 `yys/handlers/flower.py`（直接复用已验证 live fixture 的 [`yys/ui/screens/daily/flower.py`](../yys/ui/screens/daily/flower.py) 与 `Scene.FLOWER`）、新建 `yys/handlers/delegation.py`、[`yys/ui/screens/guild/stamina_box.py`](../yys/ui/screens/guild/stamina_box.py)、[`yys/tasks.py`](../yys/tasks.py)
- **改造目标**：
  1. **`flower`（花合战）**：低成本快速上线——自动领今日/本周/本月花合战经验、领等级奖励、三选一花札礼盒按偏好自动选（`御魂养成`/`货币`/`玩法体力`）。
  2. **结界食盒/酒壶**：可独立运行或随结界任务顺手收取体力食盒与经验酒壶。
  3. **`delegation`（式神委派）**：从探索进委派，自动领已完成委派奖励并按配置优先表（鸟之羽/虫之印/弥助的画/体力/经验/金币）自动派发满星/推荐式神。
- **验收标准**：`flower` 基于仓库已有 `tests/fixtures/live/flower_task_tab/expected.json` 跑通完整验证；`delegation` 与食盒收取纳入「每日一键收菜」方案模板。

### `REQ-K5` [P1] 通用爬塔与大型版本活动引擎（升级 `monthly.py` → `event_tower`）
- **涉及文件**：[`yys/handlers/monthly.py`](../yys/handlers/monthly.py)、新建 `yys/handlers/event_tower.py`、[`yys/settings/__init__.py`](../yys/settings/__init__.py)、[`yys/tasks.py`](../yys/tasks.py)
- **改造目标**：兼容现有 `MonthlyHandler`，抽象阴阳师每月爬塔/大型版本活动通用引擎：支持 **1→10 层自动升层**、**门票预算刷完自动切换体力档位（如 300 次）**、**分阶段自动切预设**（爬层/门票/体力/二阶段 Boss）、可选超时限时退战、并可与 `REQ-I3` 声明式活动规格联动，大幅降低每月适配开发量。
- **验收标准**：模拟“1→10 升层 → 门票耗尽自动切体力继续刷满目标次数”全流程回放通过。

### `REQ-K6` [P1] 阴阳寮日常闭环：首领退治 / 寮宴会 / 寮捐献与碎片祈愿
- **涉及文件**：新建 `yys/handlers/guild_boss.py`、`yys/handlers/guild_feast.py`、`yys/handlers/guild_daily.py`，复用 `Scene.GUILD` / `Scene.GUILD_INFO` / `Scene.SHRINE`
- **改造目标**：
  1. **首领退治**（周六 10:00–23:00）：神社入口自动打铁鼠+年兽并领奖，配周六定时模板。
  2. **阴阳寮宴会**：定时进宴会厅优先吃高级料理（黑蛋/蓝蛋/体力/经验）并支持持续至结束。
  3. **寮每日捐献与祈愿**：自动发布预设 SSR/SP 碎片祈愿、按配置向好友/全寮赠予多余碎片、觉醒材料/勋章/勾玉捐献拿功勋（高消耗项受 `safety.py` 管控）。
- **验收标准**：各模块独立可配置并可编排进寮肝帝方案模板。

### `REQ-K7` [P1] 全局资源预算、体力耗尽智能续行与条件编排方案引擎
- **涉及文件**：[`yys/guards.py`](../yys/guards.py)、[`yys/console/plans.py`](../yys/console/plans.py)、[`yys/console/service.py`](../yys/console/service.py#L83)、[`yys/console/models.py`](../yys/console/models.py)
- **改造目标**：
  1. **无体力智能续行**：提供 `on_no_stamina = 'stop' | 'skip_stamina_tasks' | 'refill_from_stamina_box'`——耗尽体力时可自动跳过剩余耗体副本而继续完成零体力的寄养/结界卡/邮箱/商店/斗技/百鬼/突破，或先去结界取一次体力食盒再续跑！
  2. **方案条件边与全局预算**：`QueuePreset` / `plans.py` 支持 `max_stamina_budget`（绘卷/爬塔肝度上限）、`on_task_failed = 'stop' | 'continue'`、`only_if` 条件触发（如仅当探索满突破券时才触发个突清票）。
  3. **内置开箱组合方案**：替换 `service.py:83` 空 `DEFAULT_PRESETS = []`，内置一键可导入的推荐方案。
- **验收标准**：模拟刷魂土触发无体力且 `on_no_stamina='skip_stamina_tasks'` 时，自动跳过后续探索并继续执行邮箱/寄养/个突。
- 方案预算以体力点数计。探索、觉醒和秘闻的单场默认值来自挑战画面，分别为 3、6 和 3 点。其他耗体副本可填单场消耗上限。爬塔在单价未知时仍可使用纯门票，委派按详情页实际体力扣额，结束后将已确认未用的余额留给后续任务。

### `REQ-K8` [P1] 多账号自动切换与账号级状态隔离（Multi-Account Engine）
- **涉及文件**：[`yys/persistence.py`](../yys/persistence.py#L74)、[`yys/console/models.py`](../yys/console/models.py#L131)、[`yys/console/service.py`](../yys/console/service.py)、[`yys/guards.py`](../yys/guards.py)、新建 `yys/handlers/account_switch.py`
- **现状痛点**：同一模拟器轮换大号与供卡/司机小号时，`device_state_root` 仅按设备 ADB `identity` 隔离，导致不同账号的 `foster.json`/`barrier_card.json`/`purchases.json`/`roster_catalog.json` 互相覆盖。
- **改造目标**：
  1. 引入 `AccountConfig`（账号别名、渠道/登录标识、服务器区服、角色名、独立 `config_file`），状态目录平滑演进为 `.maaplus/state/devices/<device>/accounts/<account_id>/`（单账号设备保持 100% 向后兼容）。
  2. 新增 `account_switch` 任务与 `QueueItem.account_id`：支持同一模拟器编排 `[账号A: 日常+放结界卡] → [切至账号B] → [账号B: 寄养账号A+日常]`，自动完成用户中心切号/选区/进庭院，且 `RecoveryGuard` 自动维持当前活动账号上下文。
- **验收标准**：单设备双账号轮跑时两账号所有持久账本、倒计时与预设目录完全隔离不互串。
- 已从控制台工作队列回放 A → B → A 并核对四类账本、两组倒计时和庭院角色识别。渠道登录页和选角页的实机画面验证待补。

### `REQ-K9` [P2] 进阶玩法扩展：真·八岐大蛇、妖气封印/年兽、结界卡合成、新六道与对弈竞猜
- **涉及文件**：新建 `yys/handlers/{true_orochi,yokai_seal,barrier_synth,bet}.py`，复用仓库已有 [`yokai_seal.py`](../yys/ui/screens/team/yokai_seal.py)、[`bet_selection.py`](../yys/ui/screens/activities/bet_selection.py)、[`bet_success.py`](../yys/ui/screens/activities/bet_success.py) 及六道框架
- **改造目标**：
  - **真·八岐大蛇**：每周 2 次，支持单人/双人预设大名单与 10 层自动锁阵标记；
  - **妖气封印 / 经验金币妖怪 / 年兽 / 石距**：自动挤车或匹配刷碎片与经验金币；
  - **结界卡自动合成**：支持“1 高星太阴 + 2 低星太阴”与“3 低星变异洗星”批量合卡策略；
  - **六道新副本扩展**：补齐香行域 / 净佛刹 / 错季森；
  - **对弈竞猜**：活动期按配置档位（受 `safety.py` 管控）自动下注与领奖。
- **验收标准**：各模块独立开关注册，不侵入现有默认任务流，配备离线回放单测。

---

# Wave 2 详细需求规格（Track L–Q）

---

## Track L：一期落地深审 — 安全、并发、SQLite、缓存与通知硬伤加固

### `REQ-L1` [P0] SQLite `history.db` 损坏自愈、WAL 锁升级竞态与 `sqlite3.Error` 全兜底
- **涉及文件**：[`yys/console/history_index.py`](../yys/console/history_index.py#L44-L143)、[`yys/console/service.py`](../yys/console/service.py#L168-L170)、[`yys/console/service.py`](../yys/console/service.py#L349-L811)、[`yys/console/api.py`](../yys/console/api.py#L236)
- **现状问题**：
  1. `ConsoleService.__init__` 无条件调用 `initialize_history_index()`，而 `history_index.py:44-76` 无任何 `sqlite3.DatabaseError` 隔离重建逻辑——`history.db` 或 `-wal`/`-shm` 损坏即直接导致控制台无法启动（违背既有损坏自愈不变量）。
  2. `sqlite3.Error` 不继承自 `OSError`/`ValueError`，`service.py:349, 640, 811` 与 `api.py:236` 全部漏捕，瞬时锁冲突会回滚队列完成态并返回 HTTP 500。
  3. `seed_runs()`（`history_index.py:132-142`）在默认事务中先 `SELECT` 后 `INSERT`/`DELETE`，并发读升写会绕过 `timeout=10` 立即报 `SQLITE_BUSY`；且仅扫 `dirs.keys() - known`，进程异常退出时运行中目录会被永久缓存为残缺行；`p.resolve().parent == root` 缺少 Windows `\\?\` 前缀归一化。
- **改造目标**：
  1. 封装 SQLite 打开/迁移逻辑：遇 `sqlite3.DatabaseError`/`OperationalError`（损坏）自动将 `history.db` 及 `-wal`/`-shm` 隔离重命名为 `history.db.corrupt-<ts>` 并重建表结构+重索引 `.maaplus/runs/`；跨进程安全初始化 WAL。
  2. 所有写事务（含 `seed_runs()`）显式使用 `BEGIN IMMEDIATE` 并配合短暂退避重试；未完成态（`outcome == 'recorded'` 或缺少结束标记）的运行目录在下一次扫描时允许刷新覆盖；统一捕获 `sqlite3.Error` 映射为可恢复日志/错误响应；使用 `yys/paths.py` 归一化路径比较。
- **验收标准**：向 `history.db` / `-wal` 写入随机损坏字节后 `ConsoleService` 仍可零报错启动并重建索引；8 线程并发 `put`/`seed_runs`/`select`/`anomaly_counts` 压测零 `SQLITE_BUSY`。

### `REQ-L2` [P0] 消除多设备 ADB 修复全局锁僵死、`QueueConnectionCache` 失效重连与 `ResourcePool`/`OcrEngine` 线程安全隐患
- **涉及文件**：[`yys/adb.py`](../yys/adb.py#L92-L125)、[`yys/bootstrap.py`](../yys/bootstrap.py#L90-L241)、[`yys/task_runtime.py`](../yys/task_runtime.py#L168-L200)、[`yys/task_runtime.py`](../yys/task_runtime.py#L514-L563)、[`yys/resource_pool.py`](../yys/resource_pool.py#L11-L102)、[`yys/ocr_engine.py`](../yys/ocr_engine.py#L14-L81)、[`yys/console/worker.py`](../yys/console/worker.py#L914)
- **现状问题**：
  1. **全车队冻结 35s & 误杀**：健康设备每次截图调用 `transport_ok()` 都要抢全局 `_repair_lock`（`adb.py:124`），单台离线设备触发 `repair_transport()` 持锁长达 35s 卡死全部健康设备，且 `kill-server` 直接杀掉所有设备的共享 ADB 守护进程。
  2. **连接缓存永不命中**：`connect_device()` 自动选用厂商 `adb.exe` 后，`QueueConnectionCache.__call__`（`bootstrap.py:227`）拿 `'adb'` 解析值与厂商路径比对恒为 `False`，每个队列项都重连控制器；`LiveRuntime.screenshot()` 回退 `software_capture()` 时未关旧控制器、未走 `run_transport()`、未更新缓存。
  3. **`ResourcePool` & `OcrEngine` 并发与生命周期缺陷**：DirectML 回退产生的新 CPU `Resource` 未回写 `Bundle.resource`（持续污染后续任务）；预热期间 `_warm(resource)` 与主线程并发访问同一 `Resource`；`LiveRuntime/TaskRuntime.match` 仅拦截顶层 `type(locator) is JOCR`，`JAnd`/`JOr` 内嵌套的 OCR 绕过门控；`_capacity` 按 `ocr_threads` 建独立信号量失效且仅不同 `ocr_threads`/`failure_image_format` 就重复加载 30MB ONNX；`worker.py:914` 因 ADB 失败调用 `resources.clear()` 误清跨设备共享缓存；`_WindowsChanges` 缺显式 `close()` 与防重关保护泄漏目录句柄；`ocr_engine.py:40` 的 `ImageFont.load_default(size=30)` 在 Pillow `<10.1` 抛 `TypeError` 未被捕获。
- **改造目标**：
  - `adb.py` 改为按设备端点分片锁（per-endpoint lock），仅在同 `adb_path` 无其他健康活跃设备时才允许升级 `kill-server`。
  - `QueueConnectionCache` 以规范化目标序列号与实际已解析连接键对比，回退软件截图时同步关闭旧控制器并刷新缓存。
  - `ResourcePool` + `OcrEngine` 保证预热完成后再交付（或以状态锁隔离），DirectML 降级永久更新 `Bundle` 且失败 `Future` 不永久缓存；全局统一 OCR 信号量并把资源池键收窄到真正影响资源加载的字段；`JAnd`/`JOr` 递归检测 `JOCR`；ADB 错误不清空全局共享资源；`_WindowsChanges` 提供确定性 `close()` 清理；兼容 Pillow 默认字体 API（并在 `pyproject.toml` 显式约束 `pillow>=10.1`）。
- **验收标准**：1 台模拟设备断线修复期间其他健康设备截图延迟 `< 50ms`；同一设备连续跑 2 个队列项 100% 复用连接；`ResourcePool`/`OcrEngine` 多线程与降级单测通过。

### `REQ-L3` [P0] Webhook SSRF 防护、`replay_bundle` 炸弹/越权防护与声明式事件共享 `Resource` 隔离
- **涉及文件**：[`yys/notifications.py`](../yys/notifications.py#L95-L134)、[`yys/notifications.py`](../yys/notifications.py#L435-L464)、[`yys/console/backup.py`](../yys/console/backup.py#L528)、[`yys/replay_bundle.py`](../yys/replay_bundle.py#L78-L166)、[`yys/console/api.py`](../yys/console/api.py#L361-L369)、[`yys/plugins.py`](../yys/plugins.py#L205-L267)、[`yys/handlers/declarative_event.py`](../yys/handlers/declarative_event.py#L104-L110)
- **现状问题**：
  1. **Webhook SSRF + 本机管理提权**：`_webhook_url()` 不校验解析后的目标 IP，且 `_send_webhook()` 从 `127.0.0.1` 发出且无 `Origin` 头——指向 `http://127.0.0.1:<port>/api/...`（甚至经含密钥备份导入）即可绕过 `require_admin` 自调管理接口！且 `_validate_headers()` 未禁 `Host`/`Cookie`/`Transfer-Encoding`。
  2. **`replay_bundle.py` 内存炸弹 & LAN 越权**：`read_frames()` 轻信 ZIP 头 `file_size` 做无界 `archive.read()`、无总帧数与目录文件大小上限、无 Pillow `width * height` 解压炸弹限制；`GET /api/runs/{run_id}/replay-bundle` 同步阻塞事件循环且未校验 `_owns_run`、无 CSP/`nosniff` 响应头。
  3. **插件共享资源污染与残留**：`declarative_event.py:104-110` 直接调用全局共享 `Bundle.resource.override_image()` 跨设备并发修改 C++ 状态；重装事件包不清理被删 PNG、不作废旧 `.approval`；`.maaplus/plugin-notifications/*.jsonl` 无限增长。
- **改造目标**：
  - Webhook 发送前解析 DNS 并拒绝回环、链路本地（`169.254.0.0/16`）、多播、未指定 IP（私有 LAN IP 默认拒绝，仅允许显式本机配置 `allow_private_webhook = true`），禁止敏感请求头，备份导入含新 Webhook URL 须二次确认。
  - `replay_bundle.py` 改为流式限字节读 ZIP + 帧数上限（如 100 帧）+ 图像像素上限（`<= 8_000_000`），内嵌严格 `<meta http-equiv="Content-Security-Policy">`，API 校验归属/权限、加 `X-Content-Type-Options: nosniff` 并移入 `asyncio.to_thread`。
  - 声明式事件使用独立克隆/任务级覆盖或隔离 `Resource` 实例不污染共享池；重装事件包先清理旧目录与旧 `.approval`；插件通知 JSONL 纳入 `maintenance.py` 轮转清理。
- **验收标准**：指向 `127.0.0.1`/`169.254.169.254` 的 Webhook 被拒绝；伪造高压缩比 ZIP 与超大尺寸 PNG 在 `replay_bundle` 中安全拦截不 OOM；多设备同时运行声明式事件与常规任务零互相污染。

### `REQ-L4` [P0] 备份导入导出多账号与方案策略零丢失修复
- **涉及文件**：[`yys/console/backup.py`](../yys/console/backup.py#L45-L48)、[`yys/console/backup.py`](../yys/console/backup.py#L108-L110)、[`yys/console/backup.py`](../yys/console/backup.py#L305-L485)
- **现状问题**：`DEVICE_FIELDS` 漏掉 `accounts`，`_plan_task_configs` 只打包 `device.config_file`，导出再还原直接**静默丢失全部多账号配置与分账号 `.toml`**；`preset.items` 导出硬编码仅留 `('task', 'times', 'options')`，**静默剥离 `account_id`、`only_if`、`stamina_cost`**；`_validate_schedule()` 未校验 `account_id` 类型与所属设备的账号存在性。
- **改造目标**：`backup.py` 完整导出、校验、还原 `device.accounts` 及其所有分账号 `.toml` 配置文件；完整保留 `preset.items` 的 `account_id`/`only_if`/`stamina_cost`；严格校验 `ScheduleRule.account_id` 并拒绝悬空引用。
- **验收标准**：多账号设备 + 条件/预算/切号组合方案 + 分账号定时规则执行 `export -> import(replace/merge)` 往返后 100% 字节/语义无损。

### `REQ-L5` [P0] 多渠道推送局部保存保密钥、每日日报免拦截、`lan_deep_links` 接线与异步非阻塞重试
- **涉及文件**：[`yys/notifications.py`](../yys/notifications.py#L268-L293)、[`yys/notifications.py`](../yys/notifications.py#L523-L757)、[`yys/notification_channels.py`](../yys/notification_channels.py#L48-L52)、[`yys/console/server.py`](../yys/console/server.py#L37-L45)、[`yys/console/api.py`](../yys/console/api.py#L138-L157)、[`yys/console/service.py`](../yys/console/service.py#L215)、[`yys/console/service.py`](../yys/console/service.py#L2580-L2608)
- **现状问题**：
  1. `public_view()` 脱敏了每个通道的 `token`/`signing_secret`/`url`/`headers`，但 `save()` 直接浅覆盖 `channels` 字典，局部编辑任意渠道都会清空或拒收其他渠道密钥。
  2. `_send_daily_digests()` 发 `status='done', task_key='daily_digest'`，一旦用户关掉 `on_success`、过滤了 `task_keys` 或遇免打扰，日报即被 `includes()` 静默丢弃；且未等发送成功就先写 `digest_sent`，单台设备 `digest_sent.json` 损坏会中断全车队日报。
  3. `server.py:39-45` 启动 `--lan` 时忘了把 `lan_ips` 传给 `create_app()`，导致生产环境 `lan_base_url` 永远为空，手机端深链彻底失效。
  4. 单线程执行器同步 `sleep(5+30+120=155s)` 造成全渠道队头阻塞；关闭控制台时 `close(flush=False)` 丢弃折叠告警；`channels` 全禁用时 `test()` 仍返 `accepted: True`；Webhook 网络异常未标 `retryable=True`；`failure_context()` 白名单过滤掉了 `battle.BATTLE` 等复合阶段名。
- **改造目标**：`save()` 按通道名深度合并保留未改动密钥；`daily_digest` 作为一等通知类型豁免 `on_success`/`task_keys` 拦截，送达后再落盘并隔离单设备异常；`server.py` 正确传入 `lan_ips`；重试改用独立定时/延时调度不阻塞主发送队列；关闭时 `flush=True`；支持按通道名测试与图文测试；修正 Webhook 重试判定与复合阶段提取。
- **验收标准**：局部更新渠道 A 不影响渠道 B 已存密钥；`on_success=False` 时每日日报仍准时送达；`yys console --lan` 发出的通知携带可点击的私网深链。

### `REQ-L6` [P1] 模拟器适配、Display 修复与 `maintenance.py` 真实租约/历史清理修复
- **涉及文件**：[`yys/emulators.py`](../yys/emulators.py#L39-L197)、[`yys/adb.py`](../yys/adb.py#L39-L162)、[`yys/maintenance.py`](../yys/maintenance.py#L295-L312)、[`yys/console/discovery.py`](../yys/console/discovery.py#L96-L97)
- **现状问题**：
  1. MuMu 12 单实例扁平 JSON `{"index": 0, ...}` 被 `str(key).isdigit()` 全部跳过返回 `[]`；`control()` 漏检嵌套 `{"0": {"errcode": -1}}`；`hide_window` 启动后无窗口轮询；`command()` 未捕 `TimeoutExpired` 且单适配器失败拖垮全 `inventory()`；`wait_for_boot()` 遇瞬时 `error: closed`/`authorizing` 立即报错；LDPlayer `list2` `lstrip('-').isdigit()` 对 `"--1"` 崩 `int()`；`check_and_repair_display()` 在 Android 12 方向读取和竖屏原生模拟器上误翻转。
  2. `maintenance.py:299` 清理 `<workspace>/.maaplus/leases`，但 `bootstrap.py:319` 实际把租约写在 `%LOCALAPPDATA%\yys-maaplus\leases`；另未清理 `history.db` 过期队列行/WAL checkpoint、`backup-before-import-*` 与 `plugin-notifications/*.jsonl`；`rglob('*.corrupt-*')` 越界扫描 `state/`/`configs/`。
- **改造目标**：全面兼容 MuMu 单/多实例 JSON 与嵌套错误码、补全 `hide_window` 轮询、隔离单适配器异常并重试瞬时 boot 错误、改用 `dumpsys window displays` 读取方向；修正 `maintenance.py` 真实租约目录、限定清理白名单目录并纳入 `history.db` 裁剪/WAL checkpoint 与临时备份/插件通知清理。
- **验收标准**：MuMu 单实例与雷电畸形行解析单测通过；`yys clean` 正确清理 `%LOCALAPPDATA%\yys-maaplus\leases` 过期锁并收缩 `history.db`。

### `REQ-L7` [P1] 皮肤校准多账号错位、`telemetry` 去重锁保护与 10 项核心小缺陷清零
- **涉及文件**：[`yys/ui/skin_calibration.py`](../yys/ui/skin_calibration.py#L16-L163)、[`yys/console/worker.py`](../yys/console/worker.py#L663-L674)、[`yys/routes.py`](../yys/routes.py)、[`yys/telemetry.py`](../yys/telemetry.py#L58-L162)、[`yys/task_runtime.py`](../yys/task_runtime.py#L276-L363)、[`yys/failure_images.py`](../yys/failure_images.py#L62-L63)、[`yys/narration.py`](../yys/narration.py#L628-L703)、[`yys/atomic_io.py`](../yys/atomic_io.py#L20-L27)、[`yys/doctor.py`](../yys/doctor.py#L19-L66)、[`yys/config_migrations.py`](../yys/config_migrations.py#L76-L104)、[`yys/console/config_store.py`](../yys/console/config_store.py#L211)、[`yys/replay_device.py`](../yys/replay_device.py#L31-L32)、[`yys/bundle_replay.py`](../yys/bundle_replay.py#L92)、[`yys/ui/audit.py`](../yys/ui/audit.py#L76)
- **具体修复清单**：
  1. `skin_calibration`：按 `account_id` 写入对应账号 `state_root`（支持无账号回退设备根）；内存缓存已解码的皮肤模板与框，避免每 tick 读盘/解码 PNG；`click_battle_arrow()` 增加超时自动解除 `await_shape_exit_dialog` 防永久锁死；将已校准的 `'町中'`/`'阴阳寮'` 真正接入 `routes.py`；CLI 允许合法的自定义 `adb_path` 并复用资源缓存。
  2. `telemetry.py`：去重重复图标（`体力`/`突破券`），战斗中跳过 9 模板轮询，`daily_digest()` 纳入全部战斗/秘闻/六道/活动任务且区分探索章数与战斗胜场，`Journal('daily_metrics')` 加线程锁保护。
  3. 核心细项清零：`_template_checks` 区分预筛拒绝与原生详检结果，不再因单次未命中永久关闭 `fixed_search`；`_TaskFrames.remember()` 校验只读或帧摘要防原地写脏数组；`narration.py` 摘要文件改用 `atomic_io` 写入并将 `atomic_io` Windows 重试窗延至 `~1.5s`；`doctor.py` 离线模式同样校验 OCR SHA-256/磁盘/`--config` 并防 `PackageNotFoundError`；`config_migrations.patch_document` 降为 `O(N)` 且容忍 `None`，`dump_toml` 补写 `schema_version = 1`；`replay_bundle` 过滤 `NaN`/`Inf` 并保留结算/动态标签；`bundle_replay` 兼容跨盘符路径；`replay_device` 用 `with Image.open()` 关句柄且移除 `assert` 校验；`audit.py` git 调用加超时与 `CREATE_NO_WINDOW`。
- **验收标准**：每项均有回归单测覆盖，多账号设备庭院皮肤校准生效。

### `REQ-L8` [P1] 一期安全门禁补齐（`--live-check` & `safety.py`）与无根配置预设边界修复
- **涉及文件**：[`yys/diagnostics.py`](../yys/diagnostics.py#L152-L203)、[`yys/console/safety.py`](../yys/console/safety.py#L28-L90)、[`yys/console/service.py`](../yys/console/service.py#L1134-L1144)、[`yys/console/service.py`](../yys/console/service.py#L1285-L1319)、[`yys/console/service.py`](../yys/console/service.py#L1748-L1753)、[`yys/console/worker.py`](../yys/console/worker.py#L1075-L1083)
- **现状问题**：`validate_live_settings()` 漏审全部一期高危开关（`soul_cleanup.dry_run=False`、`barrier_synth.enabled`、`bet.enabled`、`guild_daily` 捐献赠予、`delegation.dispatch_missions`、`event_tower` 预算、`mystery_allow_jade`、`guards.on_no_stamina`/`auto_cleanup_on_soul_full`、`duel.quick_retreat`、`demon_encounter.join_boss`）；`safety.py` 漏报 `device.auto_repair_display`/`device.auto_start_emulator`/`guild_daily.wish_name` 且残留死字段；当设备全用独立 `.toml` 且无根 `config.toml` 时，LAN 操作员保存预设报 `FileNotFoundError -> 400`；`soul_storage`/`refill_from_stamina_box` 自动重排边界存在 `times` 多算 1 次或误覆写动态目标。
- **改造目标**：补全 `validate_live_settings` 与 `active_safety_warnings` 全量覆盖并清死字段；LAN 预设校验按目标设备或默认基础配置降级而非硬读缺失的根 `config.toml`；补齐资源恢复重排的 `times`/`completed` 边界保护。
- **验收标准**：`--live-check` 拦截全部一期破坏性开关；无根 `config.toml` 时 LAN 操作员可正常保存合规预设；资源恢复重排不超打次数。

---

## Track M：一期新玩法逻辑修复、17 画面真机视觉校准与逢魔全题库

### `REQ-M1` [P0] 修复多账号 `account_switch`、`yokai_seal`、`six_paths_realms` 与 `HONOR`/`CHARM_SHOP` 4 处路由/守卫死锁
- **涉及文件**：[`yys/handlers/account_switch.py`](../yys/handlers/account_switch.py#L32-L77)、[`yys/handlers/yokai_seal.py`](../yys/handlers/yokai_seal.py#L38-L84)、[`yys/handlers/six_paths_realms.py`](../yys/handlers/six_paths_realms.py)、[`yys/routes.py`](../yys/routes.py#L70-L82)、[`yys/routes.py`](../yys/routes.py#L755-L779)、[`yys/guards.py`](../yys/guards.py#L49-L53)
- **具体缺陷与改造**：
  1. **`account_switch`**：从任何非庭院场景（如上一任务停在 `Scene.EXPLORE`）启动时自动调用 `self.navigator.ensure(Scene.COURTYARD, tick)` 归位；按阶段（退登/切号/选区加载/回庭院）分设独立超时并扣除 `network_resumed_from`；清理 `SkinPromotionUI` 等登录浮层。
  2. **`yokai_seal`**：脱离对 `settings.team.create_room=True` 的隐式依赖（增加独立的 `COURTYARD -> TEAM_SELECT` 入口判断）；兼容战后回到 `TEAM_ROOM`/`TEAM_EXIT`；接入 `auto_battle_step` 与 `join` 模式列表刷新/分类滚动。
  3. **`six_paths_realms`**：将 `'六道进阶试炼'` 加入 `PURCHASE_PROMPTS` 授权集合避免被 `purchase_prompt_guard` 立即中止；补齐双倍宝箱、`equip_six_paths_souls` 御魂预设、`极` 评分/连低终止、首领超时放弃、宁息之屿商店与神秘之屿核心流程，消除缺确认按钮与 `intermediate=()` 漏结算问题。
  4. **`HONOR_SHOP` / `CHARM_SHOP`**：退出边自动上滑复位右侧分类栏再点 `分类_特殊`，每次进入重置滚动计数 `('specialty-shop-scroll', scene)`。
- **验收标准**：多账号队列从探索结束后无缝切换账号 B；默认配置可运行 `yokai_seal`；`six_paths_realms` 遇到万相赐福弹窗不再被守卫中止；荣誉/魅力商店进出往返不死锁。

### `REQ-M2` [P0] 修复 `AdvancedHandler`、`weekly_boss`、`event_tower`、`plans` 预算泄漏与一期玩法残留缺陷
- **涉及文件**：[`yys/handlers/advanced_battle.py`](../yys/handlers/advanced_battle.py#L73-L92)、[`yys/handlers/weekly_boss.py`](../yys/handlers/weekly_boss.py#L16-L71)、[`yys/handlers/event_tower.py`](../yys/handlers/event_tower.py#L32-L147)、[`yys/handlers/true_orochi.py`](../yys/handlers/true_orochi.py#L73-L175)、[`yys/handlers/bet.py`](../yys/handlers/bet.py)、[`yys/handlers/barrier_synth.py`](../yys/handlers/barrier_synth.py)、[`yys/handlers/soul_cleanup.py`](../yys/handlers/soul_cleanup.py)、[`yys/handlers/guild_daily.py`](../yys/handlers/guild_daily.py)、[`yys/handlers/guild_boss.py`](../yys/handlers/guild_boss.py)、[`yys/handlers/guild_feast.py`](../yys/handlers/guild_feast.py)、[`yys/handlers/flower.py`](../yys/handlers/flower.py)、[`yys/handlers/specialty_shop.py`](../yys/handlers/specialty_shop.py)、[`yys/handlers/weekly_shop.py`](../yys/handlers/weekly_shop.py#L329-L337)、[`yys/contract_regions.py`](../yys/contract_regions.py)、[`yys/team_dungeons.py`](../yys/team_dungeons.py)、[`yys/team_invites.py`](../yys/team_invites.py)、[`yys/console/plans.py`](../yys/console/plans.py#L225-L255)、[`yys/console/task_info.py`](../yys/console/task_info.py)、[`yys/tasks.py`](../yys/tasks.py#L158-L511)
- **具体修复清单**：
  1. `AdvancedHandler` & `weekly_boss`：完整消费 `recovered_to_home`、`network_resumed_from`，接入 `auto_battle_step`、`settings.buffs` 与 `prepare_stable_ms`；移除 `weekly_boss` 对 3D 战斗名称 OCR 及硬编码 `'小麒麟'`（改为 `BloodUI.bars` 坐标/阵位标记）；按目标界面适配集结/狩猎战预设应用。
  2. `event_tower`：预算计数器仅在**确认入战/结算**时递增（不再每次重点击扣减）；自动识别当前已处第 10 层进入 `ticket`/`stamina` 阶段且支持 `壹-拾`；插件模式使用声明式事件自身的预设入口而非硬编码 `monthly_challenge_1/活动预设`。
  3. `plans.py:225-255`：`delegation` 等动态耗体任务失败或取消时归还预留的 `max_stamina_budget`，彻底杜绝后续任务预算饿死。
  4. 收尾回庭院：`bet`、`barrier_synth`（含选材失败复位）、`soul_cleanup(dry_run=True)`、`guild_daily(pending)`、`advanced_battle` 退出前统一安全归庭院/探索；`bet` 领完上轮奖后继续本轮下注并给庭院入口加双帧稳定；`barrier_synth` 记录已选槽位防重复反选；`flower` 增加 `花合战跳过` 动画关闭与礼盒连领过渡等待；`weekly_shop` 修正周三/周六免费刷新归属神秘商店；`specialty_shop` 兼容纯数字数量框。
  5. `GuildBossHandler`/`GuildFeastHandler` 改继承 `CountedHandler` 正确上报多局完成数；`guild_feast` 轮询节流（2–3s 一次）避免 30 分钟跑 6,000 次全屏 OCR；`true_orochi` 缓存周次账本免每 tick 读盘、按每位式神独立重置滑动计数并对齐实际 10 式神连战流程；`guild_daily` 补全列表滚动与步进数量调整。
  6. 助手模块：`contract_regions` 验证真实区域且允许从逢魔之原切回平安京；`team_dungeons` 确认层数高亮再点建房并放宽 `target_confirmed` 正则；`team_invites` 扩展完整好友列表滚动/多页签切换、拆行解析邀请卡片并将重邀冷却按 `teammate_wait_seconds` 自适应。
  7. 元数据补齐：`TASK_INFO` 补全 `stamina_box`/`account_switch`/`barrier_synth`/`bet`；`TASK_DEVICE_OPTIONS` 补全 `event_tower`/`true_orochi`/`yokai_seal`/`six_paths_realms`/`barrier_synth`/`bet`；`TEAM_PRESET_KEYS` 补全 `event_tower`/`kirin`/`demon_encounter`/`guild_boss`/`six_paths_realms`。
- **验收标准**：全部对应模块补齐回归测试，`plans` 委派中途失败后剩余预算 100% 归还，`event_tower` 重点击 3 次仅扣 1 次预算。

### `REQ-M3` [P0] 消灭 17 个未校准纯 OCR 占位画面：建立真机视觉校准采集管线与实拍模板替换
- **涉及文件**：[`yys/ui/screens/inventory/soul_inventory.py`](../yys/ui/screens/inventory/soul_inventory.py)、[`yys/ui/screens/demon_encounter/demon_encounter.py`](../yys/ui/screens/demon_encounter/demon_encounter.py)、[`yys/ui/screens/exploration/delegation.py`](../yys/ui/screens/exploration/delegation.py)、[`yys/ui/screens/guild/guild_activities.py`](../yys/ui/screens/guild/guild_activities.py)、[`yys/ui/screens/guild/kirin_challenge.py`](../yys/ui/screens/guild/kirin_challenge.py)、[`yys/ui/screens/shop/specialty_shop.py`](../yys/ui/screens/shop/specialty_shop.py)、[`yys/ui/screens/activities/event_tower.py`](../yys/ui/screens/activities/event_tower.py)、[`yys/ui/screens/liudao/six_paths_realm.py`](../yys/ui/screens/liudao/six_paths_realm.py)、[`yys/ui/screens/dungeons/true_orochi.py`](../yys/ui/screens/dungeons/true_orochi.py)、[`yys/ui/screens/guild/barrier.py`](../yys/ui/screens/guild/barrier.py)、[`yys/ui/screens/daily/flower.py`](../yys/ui/screens/daily/flower.py)、[`yys/ui/screens/activities/bet_selection.py`](../yys/ui/screens/activities/bet_selection.py)、[`yys/ui/screens/common/login.py`](../yys/ui/screens/common/login.py)、新建 `tools/calibrate_screen.py`、[`yys/tasks.py`](../yys/tasks.py#L83-L86)
- **现状问题**：一期新增的 17+ 画面完全没有实拍截图，用虚构的全屏 `JOCR` 占位（如 `^返回$`/`^关闭$` 替代箭头/红叉图标、`"珍珠 5星 未锁定 已弃置"` 替代御魂格星级/锁/弃置图标、`"金币30万"` 替代金币图标、`^经验酒壶$` 替代立体道具、3D 战斗名称 OCR），在真实游戏客户端 100% 失效。
- **改造目标**：
  1. 提供 `yys calibrate-screen <screen_id>` 采集引导工具：从连接设备截取 1280×720 原图、交互式裁剪图标模板（返回箭头、红叉、货币图标、星级/锁/弃置标记、结界酒壶/食盒道具、活动页签高亮）并自动生成 `tests/fixtures/live/<screen>/expected.json` 与契约更新。
  2. 将上述 17 个未校准画面逐一替换为**实拍模板 + 紧凑 ROI OCR**（禁止全屏 `^返回$`/`^关闭$` 文本假定与单行虚构文本）；更新 `routes.py` 中 `GUILD_FEAST`/`GUILD_DONATION` 等真实入口路径。
  3. 为每个任务元数据增加 `live_verified: bool` 标注：未完成实拍校准的新任务默认不得进入无人值守 `CUT_IN_KEYS`（除非用户显式确认），防止未校准插队把宿主任物卡死在未知页面。
- **验收标准**：上述全部画面均具备至少 1 张真实 1280×720 fixture 并通过 `tools/regression_harness.py` 零碰撞校验；仓库中不再存在虚构的 `^(?:返回|关闭)$` 全屏 OCR 导航边。

### `REQ-M4` [P0] 逢魔密信全量离线题库（450+ 题）与逢魔完整事件/集结模型
- **涉及文件**：[`yys/data/demon_quiz.json`](../yys/data/demon_quiz.json)、[`yys/handlers/demon_encounter.py`](../yys/handlers/demon_encounter.py)
- **现状问题**：`demon_quiz.json` 仅有 12 道题，遇未知题直接 `RuntimeError` 崩掉整轮逢魔（实机约 97% 失败率）；`resolve_event()` 无法处理 50 勾玉付费宝箱、普通小怪遇敌与非 6 大首领鬼王；集结大厅是 1–3 分钟自动开战倒计时而非 `挑战` 按钮，且首领集结于 **21:00**（非 22:00）截止。
- **改造目标**：
  1. 扩充 `yys/data/demon_quiz.json` 至完整的 450+ 官方逢魔密信问答库，支持标点归一化 + 1–2 字 OCR 误差模糊匹配（设高置信阈值，未命中时按配置 `on_unknown_quiz = 'skip' | 'manual_hold'` 安全处理而非直接崩溃）。
  2. `resolve_event()` 完整覆盖：免费宝箱（开）、付费 50 勾宝箱（默认取消不花勾玉）、普通遇怪战斗、非 6 大首领鬼王（按配置挑战或退出）。
  3. 集结大厅适配真实 1–3 分钟等待自动开战流程（独立 `assembly_wait_ms = 240_000`），并按 21:00 截止口径控制入车。
- **验收标准**：题库含 ≥450 条校验问答且单测覆盖 1–2 字 OCR 错别字模糊匹配；付费宝箱、未知题、3 分钟集结自动开战回放全过。

### `REQ-M5` [P1] 实拍整屏 Fixture 覆盖率攻坚（`22.4% → ≥60%`）与真机冒烟套件（`yys smoke`）
- **涉及文件**：[`tests/fixtures/live/`](../tests/fixtures/live/)、[`tools/regression_harness.py`](../tools/regression_harness.py#L159)、新建 `yys/smoke.py`、[`yys/cli.py`](../yys/cli.py)
- **改造目标**：
  1. 系统性补采整屏 `1280×720` 真机样本，将画面覆盖率从 `57/254 (22.4%)` 提至 `≥60%`、整屏场景覆盖率从 `20/100` 提至 `≥60/100`（优先清零 `team`、`inventory`、`activities`、`duel`、`dark_domain`、`demon_encounter` 的 0% 空白区）。
  2. 增强 `regression_harness.py`，对 `scene: null` 裁片也单独汇总误命中报告；支持与上次基线延迟对比报警。
  3. 新增白名单安全真机冒烟命令 `yys smoke --serial <allowed>`：只读 + 最小无害探测，一键验真机冷启、`EmulatorExtras` 耗时、分辨率检查、OCR 预热与 DirectML/CPU 一致性、庭院↔探索往返导航、`ResourceObserver` 读数与 `profile.json` 延迟基线。
- **验收标准**：`regression_harness` 报告整屏场景覆盖率 ≥60%、0 碰撞；`yys smoke` 在离线模拟与真机均产出结构化体检报告。

### `REQ-M6` [P1] 委派倒计时自动续排 & `pending` 写前账本人工核对消解工具
- **涉及文件**：[`yys/handlers/delegation.py`](../yys/handlers/delegation.py)、[`yys/console/completions.py`](../yys/console/completions.py#L18)、[`yys/persistence.py`](../yys/persistence.py)、[`yys/console/api.py`](../yys/console/api.py)、[`yys/cli.py`](../yys/cli.py)
- **改造目标**：
  1. `delegation.py` 读取已派发委派的 1h–8h 倒计时并透传可信 `next_due`，将 `'delegation'` 接入 `COUNTDOWN_TASKS` 实现到期自动收菜并重派。
  2. 为 `barrier_synth` / `bet` / `guild_daily` / `weekly_shop` 的 `pending` / `intent: outcome unknown` 写前账本提供 `yys journal list/resolve` 与控制台 `GET/POST /api/devices/{id}/journals/pending`（支持核对后标记为 `confirmed` 或 `cleared`），消除永久锁死痛点。
- **验收标准**：委派派发后自动创建续排倒计时；卡在 `pending` 的商店/合成/捐献账本可在控制台或 CLI 经二次确认后安全消解。

---

## Track N：下一代 Web 控制台工作台与一期前端全面修补

> **强制规范**：所有 `console/web/**` 变更须严守 [`.claude/rules/astryx-ui.md`](../.claude/rules/astryx-ui.md) 并在**真实浏览器**完成 `1440×900`（浅/深色）与 `390×844`（手机）实拍截图视觉验收。

### `REQ-N1` [P0] Web 控制台一期前端缺陷清零包（多账号断层、日志重启丢流、全屏缩放冲突等 20+ 项）
- **涉及文件**：[`console/web/src/App.tsx`](../console/web/src/App.tsx)、[`console/web/src/api/client.ts`](../console/web/src/api/client.ts)、[`console/web/src/hooks/useConsoleLogs.ts`](../console/web/src/hooks/useConsoleLogs.ts#L31-L130)、[`console/web/src/hooks/useScreenGestureInput.ts`](../console/web/src/hooks/useScreenGestureInput.ts#L27-L39)、[`console/web/src/components/ScreenshotFullscreenDialog.tsx`](../console/web/src/components/ScreenshotFullscreenDialog.tsx#L67-L153)、[`console/web/src/components/LogPanel.tsx`](../console/web/src/components/LogPanel.tsx#L282)、[`console/web/src/components/QueueCard.tsx`](../console/web/src/components/QueueCard.tsx#L354)、[`console/web/src/components/RawConfigEditor.tsx`](../console/web/src/components/RawConfigEditor.tsx#L44-L48)、[`console/web/src/components/DeviceEditor.tsx`](../console/web/src/components/DeviceEditor.tsx#L37-L70)、[`console/web/src/components/TaskCustomizeModal.tsx`](../console/web/src/components/TaskCustomizeModal.tsx#L139)、[`console/web/src/views/DailyDigest.tsx`](../console/web/src/views/DailyDigest.tsx)、[`console/web/src/views/SettingsView.tsx`](../console/web/src/views/SettingsView.tsx)、[`console/web/src/views/BattleDefaultSettings.tsx`](../console/web/src/views/BattleDefaultSettings.tsx#L44)、[`console/web/src/views/RunHistoryView.tsx`](../console/web/src/views/RunHistoryView.tsx#L195-L272)、[`console/web/src/views/SchedulesView.tsx`](../console/web/src/views/SchedulesView.tsx#L239-L788)、[`console/web/src/views/TaskPlansView.tsx`](../console/web/src/views/TaskPlansView.tsx#L344-L435)、[`console/web/src/views/StorageDetails.tsx`](../console/web/src/views/StorageDetails.tsx#L21-L46)、[`console/web/src/views/FleetOverview.tsx`](../console/web/src/views/FleetOverview.tsx#L64-L89)
- **具体修复清单**：
  1. **打通 6 处多账号前端断层**：`DailyDigest` 加 `AccountSelector` 并透传 `account_id`；`RunHistoryView` `onReplay` 透传 `item.account_id`；`onRunRosterSync` 透传 `accountId`；`handleApproveConfig` 审批失败任务所属账号的 `config_file`；`SettingsView`（`prefs`/`roster`/`RawConfigEditor`）补全 `AccountSelector`；`FleetOverview`/`CountdownRadar`/`StatusBar`/`RunHistoryView` 展示当前账号标识，批量套用方案支持选账号。
  2. **修复日志流断层**：服务端在 WS `snapshot` 中附带 `server_boot_id`（或 `max_seq`），客户端检测到服务端重启/序号回绕时自动清零 `cursors` 避免 `after_seq` 永久返回空数组；修复 `scopes` 导致切 `runId` 抢跑 `archive=true`；解除 `LogPanel` 聚焦运行时锁死日志模式下拉框的问题。
  3. **修复全屏放大与遥控手势冲突**：放大（原始尺寸）模式下明确区分「浏览平移」与「远程触控」模式，点击波纹叠加 `stage.scrollLeft`/`scrollTop`，给 `useScreenGestureInput` 补全 `useEffect` 依赖数组避免每次渲染重绑全局监听器。
  4. **修复状态同步与表单体验缺陷**：监听 `ui_config_updated` 同步 `QuickActions`；`onShowAllLogRuns` 清空 URL hash `run=`；`BattleDefaultSettings` 深比较数组解决撤销后永脏；`RunHistoryView` 全局刷新按钮绑定 `globalStatus` 且兼容已删设备详情查看；`SchedulesView` `draftSignature` 纳入 `accountId`、修复「每日一条龙」模板映射到 `'daily-collection'`；`TaskPlansView` `footerHint` 显示折叠区内的预算报错；`TaskCustomizeModal` 展示 `default_stamina_cost`；`QueueCard` 轮次 `NumberInput` 加 `isIntegerOnly`；`RawConfigEditor` 允许保存新默认模板并将确认框英文键名映射为纯中文；`DeviceEditor` 支持编辑 `adb_path` 并 trim 比较；`StorageDetails` 同步外部策略变更与整数取整；`FleetOverview` `Selector` 补 `isPhone` 与 `bottom-sheet`。
- **验收标准**：全量 Vitest + 真实浏览器（桌面浅/深 + 手机）逐项操作验证通过。

### `REQ-N2` [P1] 嵌入式交互式回放播放器、性能剖析面板与 1280×720 异常点击热力图诊断工作台
- **涉及文件**：[`yys/console/api.py`](../yys/console/api.py#L361-L385)、[`yys/console/history.py`](../yys/console/history.py#L409)、[`yys/console/feedback.py`](../yys/console/feedback.py#L175-L204)、[`console/web/src/views/RunHistoryView.tsx`](../console/web/src/views/RunHistoryView.tsx)、[`console/web/src/views/HistoryStatsView.tsx`](../console/web/src/views/HistoryStatsView.tsx)
- **改造目标**：
  - 后端新增 `GET /api/runs/{run_id}/replay-frames`（JSON 帧与事件列表）、`/replay-frame/{index}`（WebP 帧流）与 `GET /api/runs/{run_id}/profile`（服务 `profile.json`，同时移除 15KB 硬截断与 `null` anomalies 崩溃，`feedback.py` 打包进 `profile.json` 与 `.jpg`/`.jpeg` 失败图）。
  - 前端在 `RunDetail` 内嵌可视化回放播放器（SVG 叠加 ROI 虚线框、命中实线与分数、点击圆点/滑动箭头、时间轴滑块、播放/暂停、`←`/`→`/`Space` 快捷键 + 同步事件列表 + 「下载离线回放 HTML」按钮）与识别器 p50/p95 性能剖析表（含缓存命中率与预筛拒绝率 KPI）。
  - 前端在 `HistoryStatsView` 接入 `GET /api/stats/anomalies`，在 1280×720 等比底图上叠加 80×80 无效点击热力格与悬浮统计，并列展示卡死类型分布与 Top 未识别场景清单。
- **验收标准**：在浏览器中可直接回放失败运行、查看识别耗时 Top 榜与异常点击热力图，手机端与桌面端布局不溢出。

### `REQ-N3` [P1] 零代码可视化 ROI 标定与声明式月度活动包 Studio
- **涉及文件**：[`yys/console/api.py`](../yys/console/api.py#L543-L688)、新建 `console/web/src/views/StudioView.tsx`、[`console/web/src/api/client.ts`](../console/web/src/api/client.ts)
- **改造目标**：
  - 后端开放 `GET/PUT/DELETE /api/devices/{id}/skin-profile?account_id=...`、`GET /api/plugins/events`、`DELETE /api/plugins/events/{event_id}` 与只读干跑接口 `POST /api/plugins/events/{event_id}/test-frame`（对当前画面跑模板/OCR 匹配返回命中框与分数，绝不发游戏点击）。
  - 前端提供交互式 **ROI 画布标定工具**：在实况截图上直接鼠标拖拽/调整 `[x, y, w, h]` 框选（显示实时裁剪缩略图与阈值滑块 `0.70–1.00`），一键执行「在当前画面测试匹配」直观看到 HIT/MISS 框；一套工具同时服务 **庭院皮肤手动/自动校准** 与 **声明式月度活动包可视化打包、SHA-256 预览与本机审批**。
- **验收标准**：不写一行 Python 也不手改 TOML，纯浏览器拖框即可完成庭院皮肤校准或创建、测试、审批一个声明式活动包。

### `REQ-N4` [P1] 多渠道富媒体推送 Studio 与全量一期任务偏好可视化表单
- **涉及文件**：[`console/web/src/api/types.ts`](../console/web/src/api/types.ts#L454-L488)、[`console/web/src/views/SettingsView.tsx`](../console/web/src/views/SettingsView.tsx)、[`console/web/src/views/NotificationFields.tsx`](../console/web/src/views/NotificationFields.tsx)、[`console/web/src/views/TaskPreferencesForm.tsx`](../console/web/src/views/TaskPreferencesForm.tsx)、[`console/web/src/views/BattleDefaultSettings.tsx`](../console/web/src/views/BattleDefaultSettings.tsx)
- **改造目标**：
  1. **推送 Studio**：完整支持 7 大渠道（飞书/钉钉/Telegram/Bark/WxPusher/PushPlus/Webhook）多通道增删改查、各渠道专属字段（`signing_secret`/`chat_id`/`multipart/form-data`）、放行 12 个占位符、按严重级别与任务路由、免打扰、`lan_deep_links`、`daily_digest_at` 时间选择，以及单通道「发送图文测试」。
  2. **全量任务表单**：按 Astryx `Section` + `FormLayout` 清晰分组暴露 `guards.on_no_stamina`/`auto_cleanup_on_soul_full`/`invitations(jade_and_stamina)`/`bounty_trusted_friends`，以及一期新增全部任务（`soul_cleanup`、`demon_encounter`、`kirin`、`flower`、`guild_boss`/`feast`/`daily`、`delegation`、`barrier_synth`、`bet`、`event_tower`、`true_orochi`、`yokai_seal`、`six_paths_realms`、`device.auto_repair_display`/`auto_start_emulator`、`engine.*`），彻底消除必须打开原始 TOML 才能启用/调整参数的断点。
- **验收标准**：7 种通知渠道与全部一期任务均可在 Web 表单中完成配置保存并经真实浏览器视觉验收。

### `REQ-N5` [P1] 可视化工作流方案编排器、玩家画像导入与一键配置迁移
- **涉及文件**：[`yys/console/api.py`](../yys/console/api.py#L698-L707)、[`yys/profiles.py`](../yys/profiles.py)、[`console/web/src/views/TaskPlansView.tsx`](../console/web/src/views/TaskPlansView.tsx)、[`console/web/src/views/SettingsView.tsx`](../console/web/src/views/SettingsView.tsx)
- **改造目标**：
  1. 升级 `TaskPlansView` 为带流向连线的可视化流水线：清晰标识条件分支胶囊（`仅当探索满券`/`仅当上步成功`/`仅当上步失败`）、账号切换分隔条（`切号：大号 → 小号`）、实时体力预算消耗条（聚合 `stamina_cost ?? default_stamina_cost` 对比 `max_stamina_budget`）与折叠区外的策略摘要标签。
  2. 接线 `GET/POST /api/config/profiles`（提供「套用玩家画像」弹窗：预览 TOML Diff、安全警告汇总，并同步导入配套方案与定时规则模板）。
  3. 新增 `POST /api/config/migrate` 并在配置页过旧 `schema_version` 提示横幅中提供「预览迁移差异并一键升级」（不再让用户切终端跑 CLI）。
- **验收标准**：浏览器内可可视化编排多账号+条件+预算方案，可一键导入玩家画像并一键迁移旧版 `config.toml`。

### `REQ-N6` [P1] 模拟器全生命周期控制中心 & 多账号矩阵与跨账号寄养日历
- **涉及文件**：[`yys/console/api.py`](../yys/console/api.py#L310-L324)、[`console/web/src/views/SettingsView.tsx`](../console/web/src/views/SettingsView.tsx)、[`console/web/src/views/FleetOverview.tsx`](../console/web/src/views/FleetOverview.tsx)、[`console/web/src/views/SchedulesView.tsx`](../console/web/src/views/SchedulesView.tsx)、[`console/web/src/components/CountdownRadar.tsx`](../console/web/src/components/CountdownRadar.tsx)
- **改造目标**：
  1. 后端补齐 `POST /api/emulators/{vendor}/{index}/{stop|restart|hide}`（`launch` 透传 `headless`）、`POST /api/devices/{id}/{repair-display|repair-adb}`、`GET /api/devices/{id}/diagnostics`（PID/CPU/内存/IPC 延迟 ms/`EmulatorExtras` 状态/分辨率健康）与 `GET /api/accounts/matrix`。
  2. 前端升级模拟器列表为全控制中心（自动加载全部已安装实例、状态徽标、一键启动/后台启动/重启/关闭/隐藏/修复分辨率/接入控制台），并新增 **多账号矩阵视图** 与 **跨账号寄养/结界卡/活动倒计时日历**（同模拟器多账号插队冲突高亮提示）。
- **验收标准**：在浏览器内完成“拉起已停止模拟器 → 修复分辨率 → 一键接入 → 查看多账号矩阵与冲突日历”闭环。

### `REQ-N7` [P2] 操作员效率增强：全局命令面板 (`Ctrl+K`)、浏览器强提醒音效、PWA Service Worker 与多机实况墙
- **涉及文件**：[`console/web/src/App.tsx`](../console/web/src/App.tsx)、[`console/web/src/views/FleetOverview.tsx`](../console/web/src/views/FleetOverview.tsx)、[`console/web/public/manifest.webmanifest`](../console/web/public/manifest.webmanifest)、新建 `console/web/public/sw.js`
- **改造目标**：
  - 全局 `Ctrl+K` / `Cmd+K` Astryx `Dialog` 模糊命令面板（快速切设备/账号/页面、入队任务/方案、暂停/停止/截屏）。
  - 可选浏览器 `Notification` + Web Audio API 区分音调提醒（挂起/失败/完成三音调，支持静音与音量控制）。
  - 补全 `192×192`/`512×512` PNG 图标并注册仅缓存静态壳、**绝不缓存 `/api/*`** 的网络优先 Service Worker。
  - `FleetOverview` 新增 2×2 / 3×2 多机并排实况监控墙模式（1.5s–5s 刷新档位、内联暂停/停止、挂起高亮聚焦遥控）。
- **验收标准**：离线静态壳可安装 PWA 且 `/api/*` 零缓存泄漏；`Ctrl+K` 全键盘操作流畅；多机实况墙桌面端与手机端验收通过。

---

## Track O：阴阳师高阶策略、跨设备协同与防风控拟人化引擎

### `REQ-O1` [P1] 跨设备多开协同组队编排器（`SquadCoordinator`）
- **涉及文件**：新建 `yys/console/squad.py`、[`yys/console/pool.py`](../yys/console/pool.py)、[`yys/console/service.py`](../yys/console/service.py)、[`yys/console/api.py`](../yys/console/api.py)、[`console/web/src/views/TaskPlansView.tsx`](../console/web/src/views/TaskPlansView.tsx)
- **现状痛点**：多台模拟器跑组队（魂土/魂王/魂海/日轮/契灵/真蛇）目前各跑各的独立线程与超时，打手断线、触发寄养插队、无体力或御魂满时，司机仍在盲等直至超时报错。
- **改造目标**：
  1. 新增 `SquadCoordinator` 与 `POST /api/squads/launch`：把 1 台司机设备+账号与 1–2 台打手设备+账号绑定为协同小队，启动前校验副本/目标/白名单好友一致性，必要时自动拉起模拟器并设同步就位屏障（rendezvous barrier）。
  2. 共享状态机协调建房→邀请→入房，彻底替代盲等 60s 重邀冷却。
  3. **全队协同暂停/恢复协议（`SQUAD_HOLD`）**：任意成员触发断线重登、寄养/结界卡插队、无体力取食盒或御魂满自动清理时，自动通知队长在当前回合边界暂停（超阈值自动关加成），待该成员恢复归队后自动同步续刷；若任意成员发生不可恢复中止，自动安全解散全队并关闭全队加成。
- **验收标准**：双开与三开协同回放测试覆盖“打手触发寄养插队 → 队长回合边界等待并关加成 → 打手归队自动续刷”以及“队员不可恢复失败 → 全队安全散队”。

### `REQ-O2` [P1] 防风控拟人化行为与作息引擎（`HumanizationProfile`）
- **涉及文件**：新建 `yys/humanization.py`、[`yys/bootstrap.py`](../yys/bootstrap.py#L37-L69)、[`yys/console/scheduler.py`](../yys/console/scheduler.py)、[`yys/settings/__init__.py`](../yys/settings/__init__.py)
- **现状痛点**：当前点击为盒内均匀分布、滑动为固定 40 采样平滑贝塞尔、定时任务每天精确到秒 `08:00:00` 触发且可 24 小时无间断运行，机械指纹明显。
- **改造目标**：新增可配置拟人化引擎 `[humanization]`（支持 `off` / `standard` / `conservative` 三档）：
  1. **二维高斯点击离散**：每会话生成轻微中心偏移（模拟手指习惯），落点服从截断二维正态分布（严格钳制在安全 hitbox 内，拒绝命中正中心或机械边缘）。
  2. **费茨定律变速微扰动贝塞尔滑动**：时长随滑动距离与目标宽度自适应缩放，不对称控制点 + 微抖动 + 偶发自然过冲回调。
  3. **高斯反应延迟与长挂疲劳微曲线**：结算/切页附带截断正态微停顿，连续挂机超 1 小时操作节奏轻微放缓，支持独立任务与方案共享的随机短歇（micro/macro breaks）。
  4. **昼夜作息宵禁与定时随机抖动**：`ScheduleManager` 支持按设备/账号配置活跃时段（如 `07:30–23:30`）、每日触发随机抖动（如 `±8 分钟`）与单日总挂机时长上限。
- **验收标准**：统计分布单测验证点击落点 100% 在安全框内且通过正态离散与非零方差检验；定时任务带抖动触发且宵禁时段自动推迟。

### `REQ-O3` [P1] 深度御魂视觉评分、自动弃置与「赌胚子」(+3/+6/+9/+12/+15) 分档止损强化引擎
- **涉及文件**：新建 `yys/soul_scoring.py`、[`yys/handlers/soul_cleanup.py`](../yys/handlers/soul_cleanup.py)、[`yys/ui/screens/inventory/soul_inventory.py`](../yys/ui/screens/inventory/soul_inventory.py)、[`yys/console/safety.py`](../yys/console/safety.py)
- **改造目标**：
  1. **真机图形御魂检视器**（建立在 `REQ-M3` 实拍校准上）：基于图形模板/色块识别 1–6★ 星级、锁定/弃置标、1–6 号位与套装图标，配合定向窄 ROI OCR 读取主属性与数值副属性（如 `速度 +2.7`、`暴击 +2.8%`、`暴击伤害 +3.6%`）。
  2. **可配置加权评分规则引擎**：内置主流规则 preset（如 6★ 4 条腿带速/暴/爆/攻%/命中自动锁定；2 号位速度/4 号位命中抵抗/6 号位暴击爆伤强保护；固定主属性且无速度/2 腿废胚自动批量弃置或奉纳）。
  3. **分档「赌胚子」强化止损（受高危安全审批 + 金币/狗粮写前预算硬顶保护）**：对候选胚子自动试强 +3/+6/+9/+12/+15，每档重读副属性收益，未中目标词条（如 +3/+6 歪掉未加一次速度/暴击）立即止损并按规则标弃置，支持纯干跑评分报告（`dry_run=true`）。
- **验收标准**：6★ 满腿/速度/双暴胚子零误弃置 PBT 形式化证明通过；金币/狗粮预算硬顶与 +3/+6 止损回放测试通过。

### `REQ-O4` [P2] 斗技进阶：分段阶梯预设、名仕+ BP 自动翻牌克制引擎与局内战术控制
- **涉及文件**：新建 `yys/duel_bp.py`、[`yys/handlers/duel.py`](../yys/handlers/duel.py)、[`yys/settings/__init__.py`](../yys/settings/__init__.py)
- **改造目标**：
  1. **分段阶梯预设**：按实测 OCR 积分段（如 `<1600`、`1600–2400`、`2400–3000`、`3000+`）自动切不同出战预设与节奏策略。
  2. **名仕+ BP 翻牌引擎**：识别对手 1–5 手式神头像/名称，执行可配置自动 Ban 优先级表、固定前 3 手核心阵容 + 基于规则表的 4/5 手克制变阵翻牌，严格遵守翻牌倒计时安全提交。
  3. **局内战术微操**：基于 `BloodUI.bars` 绿标我方核心 + 红标敌方威胁位、按配置切换单名式神普攻/妖术、并在核心全灭等必败条件触发时安全投降节省时间。
- **验收标准**：BP 规则引擎离线模拟 20 种对手阵容翻牌/Ban 决策 100% 符合配置规则，不因超时漏翻。

### `REQ-O5` [P2] 绘卷（Memory Scroll）肝度闭环调度器 & 北京时间每周阴阳寮全生命周期编排
- **涉及文件**：[`yys/console/plans.py`](../yys/console/plans.py)、[`yys/telemetry.py`](../yys/telemetry.py)、[`yys/console/scheduler.py`](../yys/console/scheduler.py)
- **改造目标**：
  1. **绘卷活动闭环调度器**：打通「探索 28 章 ↔ 个突满券自动清票 ↔ 御魂/觉醒/御灵」全自动肝卷循环，被动统计小/中/大绘卷掉落速率、剩余体力与突破券消耗，支持按目标碎片数/体力底线自动停手。
  2. **每周阴阳寮统一编排**：基于北京时间（UTC+8）统一编排周一–周四 19:00 麒麟、周五–周日 19:00 阴界、周六首领退治（支持未开本轮询等待管理开启）、寮宴会、每日寮突/祈愿/捐献，防止时段重叠冲突。
- **验收标准**：绘卷调度器在体力触达下限或目标达标时优雅停手并输出肝卷收益统计；周一至周日 7 天寮日程零冲突。

---

## Track P：Windows 桌面化、模拟器节能排版、密钥金库与加密云同步

### `REQ-P1` [P1] Windows 桌面托盘常驻、防休眠电源管理、Wheel 内嵌资源与开箱便携打包分发
- **涉及文件**：[`pyproject.toml`](../pyproject.toml)、[`yys/bootstrap.py`](../yys/bootstrap.py#L73-L74)、[`yys/console/api.py`](../yys/console/api.py#L98-L99)、新建 `yys/tray.py`、新建 `.github/workflows/release.yml`
- **现状问题**：`pyproject.toml` 漏声明直接依赖 `pillow`/`numpy`、把 `maaplus[dev]` 当运行时依赖、Wheel 打包漏掉 `resource/` 和 `console/web/dist/` 导致脱离源码目录即不可用；普通玩家仍需手开 PowerShell 维护黑窗进程。
- **改造目标**：
  1. 修复 `pyproject.toml` 依赖与 Hatch `force-include` 打包规则，`bootstrap.py`/`api.py` 支持从安装态包资源或环境变量定位 `resource/` 与 `console/web/dist/`。
  2. 新增 Windows 系统托盘常驻入口（`yys tray`）：单实例命名互斥锁（防止双开抢占 8765 端口）、零黑窗后台运行、托盘右键菜单（打开控制台、全部开始/暂停/停止、隐藏/显示模拟器、安全退出前自动 flush 告警并关加成）、原生 Windows Toast 紧急提醒、运行期 `SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)` 防止挂机中途休眠（空闲释放）及可选开机自启。
  3. 新增 `.github/workflows/release.yml` 自动产出 Windows 便携解压包 / Inno Setup 安装器 + SHA-256 校验和 + `CHANGELOG.md` + 控制台非侵入式版本更新检查。
- **验收标准**：`uv build` 产出的 Wheel 安装到干净隔离虚拟环境后可完整加载资源并启动 Web 控制台；托盘模式双开拉起自动聚焦已有控制台不报端口冲突。

### `REQ-P2` [P1] 模拟器窗口 Win32 自动排版、后台静音与空闲降帧节能编排
- **涉及文件**：[`yys/emulators.py`](../yys/emulators.py)、新建 `yys/window_manager.py`、[`yys/console/api.py`](../yys/console/api.py)、[`yys/console/worker.py`](../yys/console/worker.py)
- **改造目标**：
  1. **多开窗口排版**：基于 Win32 `EnumWindows`/`SetWindowPos` 绑定真实模拟器 PID/HWND，提供一键网格排版（2×2、右侧堆叠、副屏停靠、全部最小化/恢复）。
  2. **后台自动静音**：通过 Windows Core Audio（`IAudioSessionControl`）自动静音被托管的模拟器进程音频，不干扰电脑其他声音。
  3. **空闲降帧节能 & 黑屏自愈重启**：任务空闲超过宽限时间自动通过 MuMu/雷电 CLI 降低模拟器帧率（如降至 15 FPS）或可选自动关闭空闲模拟器；当任务连续检测到 `SCREEN_FROZEN_NO_INPUT` 或持久 `DAEMON_HUNG` 且 ADB 修复无效时，按配置自动升级为重启模拟器并恢复任务。
- **验收标准**：多开模拟器可一键整齐排版并静音；空闲态自动降帧、开跑前自动恢复帧率。

### `REQ-P3` [P1] Windows DPAPI 密钥金库、口令加密备份与 WebDAV/S3 自动云同步
- **涉及文件**：新建 `yys/vault.py`、新建 `yys/cloud_sync.py`、[`yys/notifications.py`](../yys/notifications.py)、[`yys/console/backup.py`](../yys/console/backup.py)、[`yys/console/api.py`](../yys/console/api.py)
- **改造目标**：
  1. **OS 密钥金库**：在 Windows 上使用 `CryptProtectData` / `CryptUnprotectData`（当前用户作用域 DPAPI）加密存储 `.maaplus/notifications.json` 中的推送 Token、Webhook 鉴权头与 HMAC 密钥（自动平滑迁移现有明文文件，非 Windows 提供清晰降级提示）。
  2. **口令加密备份信封**：`include_secrets=true` 导出时强制/默认使用口令派生（Argon2id/scrypt）+ AES-256-GCM 加密封装（`.yysbak`），杜绝明文敏感 ZIP 泄漏。
  3. **自动加密云同步**：支持配置自有 WebDAV（坚果云/Nextcloud）或 S3/R2 存储桶定时加密同步配置、方案、定时规则、皮肤校准与每日摘要，恢复时复用 `backup.py` 的事务性校验与冲突预览。
- **验收标准**：保存推送配置后磁盘文件不再包含明文 Token；错误口令无法解密加密备份；WebDAV/S3 同步适配器离线 mock 往返与冲突检测全过。

### `REQ-P4` [P2] 可选 Prometheus `/metrics` 与 OpenTelemetry 遥测导出
- **涉及文件**：新建 `yys/metrics.py`、[`yys/console/api.py`](../yys/console/api.py)、[`yys/profiler.py`](../yys/profiler.py)
- **改造目标**：面向多机玩家/运维提供可开关的 `/metrics`（默认仅本机或显式开启暴露，遵循 Prometheus 文本格式），导出 `yys_ticks_total`、`yys_recognition_latency_ms`、`yys_capture_latency_ms`、`yys_ocr_queue_wait_ms`、`yys_task_outcomes_total`、`yys_guard_triggers_total`、`yys_adb_repairs_total` 与 `yys_resource_balance` Gauge，并支持可选 OTLP 链路导出。
- **验收标准**：开启后 `/metrics` 输出合法 Prometheus 指标格式，关闭时零性能开销且返回 404。

---

## Track Q：文档全量同步、测试质量攻坚与 CI 门禁

### `REQ-Q1` [P0] 全仓文档对齐修复：`README.md` 8 处断链、17 个新任务文档与 `config.example.toml` 同步
- **涉及文件**：[`README.md`](../README.md)、[`docs/tasks/`](../docs/tasks/)、[`config.example.toml`](../config.example.toml)、[`tools/doc_shots/`](../tools/doc_shots/)、[`examples/`](../examples/)、新建 `tests/test_docs_and_config_parity.py`
- **现状问题**：`README.md` 有 8 处指向已删除旧文档的断链及 5 处与一期代码矛盾的描述（仍宣称 3 页导航、`config.example.toml` 零警告、不会奉纳御魂、漏掉 10 个新 CLI 命令）；`docs/tasks/` 缺失 17 个一期新任务、15 篇旧文档过时（`阴界之门.md` 直接与 `REQ-B1` 矛盾）；`tools/doc_shots/` 有 39 处引用不可复现的 `.maaplus/runs/`（9 个文件已不存在）；`config.example.toml` 缺 `[delegation]` 及 12+ 个一期新字段且仍引用已删 `docs/LIVE_TEST.md`。
- **改造目标**：
  1. 修复 `README.md` 全部断链、重写目录树/CLI 速查/5 页控制台/多渠道推送/安全边界说明。
  2. 为缺失的 17 个一期任务补写 `docs/tasks/*.md` 并更新 `docs/tasks/README.md` 与 15 篇过时任务文档；将 `tools/doc_shots/` 的 39 处 `.maaplus/` 依赖迁入受版本控制的 `tests/fixtures/live/`。
  3. 同步补齐 `config.example.toml` 的 `[delegation]` 与全部一期字段、修正格式与默认值注释，并补充多账号/条件方案示例至 `examples/`。
  4. 新增自动化门禁测试 `tests/test_docs_and_config_parity.py`：校验全仓 Markdown 零断链、51 个 `ALL_TASKS` 均在 `docs/tasks/` 有对应文档、以及 `config.example.toml` 覆盖 `Settings` 100% 配置段与字段。
- **验收标准**：`tests/test_docs_and_config_parity.py` 全绿；`tools/render_doc_shots.py` 可 100% 离线复现不缺图。

### `REQ-Q2` [P1] 一期子系统 PBT 形式化不变量、混沌并发测试与前端/Playwright E2E 补全
- **涉及文件**：新建 `tests/test_history_index.py`、新建 `tests/test_resource_pool.py`、新建 `tests/test_ocr_engine.py`、新建 `tests/test_pbt_wave1.py`、扩充 `tests/test_{weekly_bosses,soul_cleanup,secret_weekly_progress,foster_fallback,emulator_runtime,duel_limits,hyakki_strategy,team_paired_replay}.py`、[`console/web/src/__tests__/`](../console/web/src/__tests__/)
- **改造目标**：
  1. 填补零测试模块空白：为 `history_index.py`（损坏/WAL 并发）、`resource_pool.py`（Windows 监听句柄与线程竞争）、`ocr_engine.py`（预热/降级/并发上限）、`contract_regions.py` 补全专项测试；为 `emulators.py`/`adb.py` 补混沌超时、GB18030、多实例歧义与 3 次升级自愈测试。
  2. 新增 `tests/test_pbt_wave1.py` 形式化不变量与 Fuzz 测试：`soul_cleanup` 6★ 未弃置/锁定绝对安全不变量与 TOCTOU 校验、`plans` 体力预算守恒（`0 <= reserved <= max`）与多账号状态隔离、`accounts` 名称与目录越界 Fuzz、`config_migrations` 幂等性与注释/CRLF 字节保真、`plugins` 恶意包/路径逃逸/摘要绑定 Fuzz、`notification_channels` SSRF/签名/密钥零泄漏 Fuzz。
  3. 升级 7 个过浅一期 handler 测试（移除对核心流程的过度 `monkeypatch`，补齐异常分支与实拍帧回放）。
  4. 为全部 11 个一期新增前端视图/组件补齐 Vitest 单测，并新增无头 Playwright E2E 冒烟回归（覆盖浅/深色桌面端 + 手机端核心操作链路）。
- **验收标准**：新增测试全部纳入常规测试集稳定通过，核心安全与守恒不变量在 500+ 随机种子下零反例。

### `REQ-Q3` [P1] CI 流水线全面加固与资产卫生零警告
- **涉及文件**：[`.github/workflows/ci.yml`](../.github/workflows/ci.yml)、[`pyproject.toml`](../pyproject.toml)、[`resource/image/`](../resource/image/)、[`tests/test_ui_screens.py`](../tests/test_ui_screens.py#L22-L25)
- **改造目标**：
  1. 在 `ci.yml` 中新增门禁：`ruff check`、Python 静态类型检查（`pyright`/`mypy`）、`yys doctor` 离线体检、`tools/ui_contract.py` 契约校验、`test_docs_and_config_parity.py`、`uv build` Wheel 孤立安装冒烟测试、以及定时/PR 标签触发的 `tools/regression_harness.py --perturb --benchmark` 原生视觉延迟看门狗。
  2. 清理 `resource/image/` 中已查明的 19 张未引用 PNG 与 20 组重复 PNG（合并引用），并将资产卫生告警纳入 CI 防止回退。
- **验收标准**：CI 全绿、`audit_assets()` 0 Error 且未引用/重复 PNG 归零。

---

# Wave 3 详细需求规格（Track R–W）

---

## Track R：Wave 2 深审修复 — 性能回退根治、运行时崩溃与安全加固

### `REQ-R1` [P0] 根治 Wave 2 视觉性能回退：未知场景 `39.46ms → <20ms` & 全局守卫 `5.71ms → <1.5ms`
- **涉及文件**：[`yys/navigation.py`](../yys/navigation.py#L284-L311)、[`yys/routes.py`](../yys/routes.py)、[`yys/guards.py`](../yys/guards.py#L64-L86)、[`yys/guards.py`](../yys/guards.py#L147-L174)、[`yys/guards.py`](../yys/guards.py#L456-L512)、[`yys/task_runtime.py`](../yys/task_runtime.py)
- **实测根因**（见 Wave 2 验收记录第 88 行：未知画面 p95 `29.45ms → 39.46ms`、全局守卫 p95 `1.32ms → 5.71ms`）：
  1. `navigation.py:296-310` 仅将裸 `JTemplateMatch` 或带 `.templates` 属性的场景谓词打入 `match_template_groups()` 批调用；Wave 1/Wave 2 新增的 ~15 个 `lambda tick: ...` 场景谓词未附带 `.templates` 前置模板，在未知画面上全部绕过批处理串行执行（并夹带 OCR 调用）。
  2. `guards.py:148, 153`（`popup_guard` 的 `clear_navigation_overlays`/`藏品获得`）与 `guards.py:456-508`（`team_dialog_guard` 的 `TEAM_INVITATION_KEYS` / `组队确认` / `qiling_stock_warning`）未并入 `_STATIC_POPUPS` 单批 `static_presence()`，每 tick 产生大量散碎 FFI 调用。
- **改造目标**：
  1. 为所有复合场景谓词（含 `routes.py` 全部新场景）提供声明式 `.templates` / 廉价像素前置闸门，未知帧严禁触发任何无前置保护的 OCR 谓词；合并场景模板与守卫静态模板批查询缓存，避免同一帧重复扫图。
  2. 将 `popup_guard` 固定模板与 `team_dialog_guard` 的邀请/确认静态模板并入 `_STATIC_POPUPS`（按任务过滤或零开销复用同帧 `static_presence` 结果）；去除 `guards.py:187, 457` 每 tick 内联 `from .console import squad` 导入开销。
- **验收标准**：`tools/regression_harness.py --benchmark` 复测达标：庭院 p95 `< 12ms`、未知画面 p95 `< 20ms`、灯笼未命中 `< 1.5ms`、全局守卫 p95 `< 1.5ms`；全部 281+ 样本 0 误判。

### `REQ-R2` [P0] 修复 `studio_devices:49` 必崩、`studio_tools`、`squad`、`tray` 与 `emulator_power`/`window_manager` 6 处运行缺陷
- **涉及文件**：[`yys/console/studio_devices.py`](../yys/console/studio_devices.py#L43-L53)、[`yys/console/studio_devices.py`](../yys/console/studio_devices.py#L127-L147)、[`yys/console/studio_tools.py`](../yys/console/studio_tools.py#L92-L168)、[`yys/console/studio_api.py`](../yys/console/studio_api.py#L121-L133)、[`yys/console/squad.py`](../yys/console/squad.py#L41-L122)、[`yys/tray.py`](../yys/tray.py#L74-L200)、[`yys/emulator_power.py`](../yys/emulator_power.py#L91-L167)、[`yys/window_manager.py`](../yys/window_manager.py#L50-L159)
- **具体缺陷与改造**：
  1. **`studio_devices.py:49` 必崩 Bug**：`adapter.adb_path` 是方法而非属性，`str(adapter.adb_path)` 得到 `"<bound method ...>"` 导致 `POST /api/emulators/{vendor}/{index}/repair-display` 100% 崩溃。改为 `str(adapter.adb_path() or 'adb')`；同时将 `diagnose()` 的 `sleep(.10)` 与 ADB 检查放入可控异步/短锁路径，避免与运行中 worker 冲突。
  2. **`studio_tools.py:107, 153` 缺陷**：无 `device_id` 却传 `account_id` 时引用未绑定变量 `device` 报 `UnboundLocalError`；`test_event()` 每次点击新建 `QueueResourceCache()` 重载 30MB ONNX。改为校验参数并复用全局/池化资源缓存。
  3. **`studio_api.py:121-133` 性能与路径**：`replay_frame(index)` 每次请求都 `read_frames(directory)` 重读整目录全部帧（`O(N^2)` I/O），改用轻量按索引读取或短 TTL LRU 缓存；`path.resolve().parent != directory.resolve()` 改用 `yys/paths.py` 兼容 Windows `\\?\` 路径。
  4. **`squad.py:41-54, 108-118` 永久锁设备**：`create()` 计算 `active` 时未清理已超过 `deadline` 或长期无心跳（worker 异常退出漏调 `finish`/`abort`）的僵尸小队，会永久阻断设备加入新队。增加基于时钟的超时收割与 `worker` `finally` 强制兜底释放。
  5. **`tray.py:74-187` 3 项严重体验缺陷**：
     - `_watch_workers` 只查 `value.get('state') in ('manual_hold', 'error')`，但挂起态 worker 的 `state` 为 `'idle'`（`manual_hold` 存放在 `service._manual_holds`），导致 **`manual_hold` 永远不弹托盘提醒**！改为联合检查 `service.list_devices()` 中的 `manual_hold` 与 `error` 并带上具体设备名；
     - 托盘右键 `全部开始`/`暂停`/`停止` 直接跑在 Win32 消息泵线程且无异常捕获，遇到模拟器启动等待会冻结托盘图标——移入后台线程并安全捕获记录异常；
     - `yys tray` 增加 `--lan` 参数支持，托盘模式下也可手机扫码遥控。
  6. **`emulator_power.py` & `window_manager.py`**：`_sleep()` 改在外部降帧/关机成功后再落盘（或失败回滚），为已改端口的陈旧 standby 状态提供清理 API/按钮；`window_manager.py:59` `EnumWindows` 过滤 `IsWindowVisible` 与排除工具/IME 隐藏窗，`mute_processes()` 兼容已处于 MTA 模式的 COM 线程（忽略 `RPC_E_CHANGED_MODE`）。
- **验收标准**：6 处均有精准单测复现原 Bug 并验证修复通过。

### `REQ-R3` [P0] 云同步弱 ETag（坚果云/Nextcloud）与自建 S3 兼容、DPAPI 跨机恢复、Webhook 双栈回退与 OTLP SSRF 加固
- **涉及文件**：[`yys/cloud_sync.py`](../yys/cloud_sync.py#L32-L283)、[`yys/vault.py`](../yys/vault.py#L60-L75)、[`yys/webhook_transport.py`](../yys/webhook_transport.py#L26-L75)、[`yys/metrics.py`](../yys/metrics.py#L16-L107)
- **具体缺陷与改造**：
  1. **`cloud_sync.py` 实用性修复**：
     - `_etag()` 拒绝弱 ETag（`W/"..."`），直接导致 **坚果云 / Nextcloud / OwnCloud / Nginx WebDAV** 无法同步！改为兼容弱 ETag 规范化比对（或按内容 SHA-256 条件校验兜底）；
     - 放开 `provider='s3'` 对标准 HTTPS S3 兼容端点（MinIO、阿里云 OSS、腾讯云 COS、Backblaze B2 等）的支持，并强制执行 `webhook_transport.validate_host` SSRF 校验；
     - `configure()` 对前端传来的空串密钥字段保留已存密钥（不误清空），对损坏的 `cloud-sync.json`/`cloud-sync-state.json` 自动隔离恢复；`view()` 暴露 `last_sync_at`、`last_error`、`syncing` 状态供前端展示。
  2. **`vault.py` 跨机/换用户自愈**：当用户复制 `.maaplus/` 到新电脑或切换 Windows 用户导致 DPAPI `CryptUnprotectData` 失败时，捕获 `OSError` 并返回结构化状态 `vault_locked: true`（在控制台提示「原机密钥无法解密，请重新输入凭据或重置」而非直接崩溃）。
  3. **`webhook_transport.py` 双栈与边界**：`exchange()` 在 `getaddrinfo` 返回多地址（如 IPv6 不可达 + IPv4 可达）时依次尝试所有已验合法地址而非只连 `addresses[0]`；拒绝带 `%zone` 的 IPv6 字面量绕过，避免用户自定义头覆盖 `Host`。
  4. **`metrics.py` 安全与完整收尾**：`otlp_tracing()` 接入 `webhook_transport.validate_host` 拦截非法 SSRF 目标；`ConsoleService.close()` 调用 `traces.shutdown()` 刷出末尾 spans；校验 Prometheus 标签键符合 `[a-zA-Z_][a-zA-Z0-9_]*` 并支持按 `device_id` 维度观测耗时。
- **验收标准**：坚果云/Nextcloud 弱 ETag 与 MinIO/OSS 模拟测试全过；双栈首地址连接失败自动回退次地址；跨机 DPAPI 损坏状态可干净重置。

### `REQ-R4` [P1] 补齐 Wave 2 剩余未接线前端入口与 PWA Service Worker 版本化清旧缓存
- **涉及文件**：[`console/web/src/api/client.ts`](../console/web/src/api/client.ts)、[`console/web/src/views/SettingsView.tsx`](../console/web/src/views/SettingsView.tsx)、[`console/web/src/views/SchedulesView.tsx`](../console/web/src/views/SchedulesView.tsx)、[`console/web/src/views/HomeView.tsx`](../console/web/src/views/HomeView.tsx)、[`console/web/public/sw.js`](../console/web/public/sw.js#L1-L54)、[`console/web/vite.config.ts`](../console/web/vite.config.ts)
- **现状问题**：后端已完成 3 组高价值接口但在 `console/web/src/` 中仍是 0 调用——`/api/devices/{id}/journals/pending`（挂起消费账本核对）、`/api/schedules/guild-week`（北京时间寮周历冲突校验批量安装）、`/metrics`（可观测性状态面板）；另 `sw.js` 硬编码 `CACHE = 'yys-console-shell-v1'`，每次前端发版旧哈希 JS/CSS 永久滞留 CacheStorage。
- **改造目标**：
  1. 在设备详情/首页告警区与设置页接入 **待核对账本中心**（展示卡住的商店/合卡/对弈/寮捐献 `pending` 记录，提示游戏内核对后提供「已生效(confirmed)」与「未生效(cleared)」二次确认消解）。
  2. 在 `SchedulesView` 新增「一键安装北京时间寮周历」弹窗（选退治/宴会/寮突/捐献时间，直接对接 `/api/schedules/guild-week` 并展示冲突提示）。
  3. 在设置页展示 Prometheus `/metrics` 启用状态、抓取地址与关键计数摘要（并补充 `cloud_sync` 的 `last_sync_at`/`last_error` 展示）。
  4. 构建期向 `sw.js` 注入构建版本指纹（如 `yys-console-shell-<build_hash>`），并在 `activate` 与 `fetch` 后清理非当前清单的过期静态资源。
- **验收标准**：上述 3 个入口全部经真实浏览器（1440×900 浅/深 + 390×844 手机）实操截图验收；重新构建前端后旧版本缓存被自动清理。

### `REQ-R5` [P1] 收口 Wave 2 剩余 11 项中的全部可离线工程尾项
- **涉及文件**：[`yys/console/scheduler.py`](../yys/console/scheduler.py)、[`yys/console/squad.py`](../yys/console/squad.py)、[`yys/handlers/true_orochi.py`](../yys/handlers/true_orochi.py)、[`yys/emulator_power.py`](../yys/emulator_power.py)、[`yys/window_manager.py`](../yys/window_manager.py)、[`yys/telemetry.py`](../yys/telemetry.py)、[`console/web/src/__tests__/`](../console/web/src/__tests__/)、[`.github/workflows/ci.yml`](../.github/workflows/ci.yml)
- **改造目标**（把 Wave 2 进度表第 78–89 行中不依赖真机硬件、可立即离线闭环的部分彻底收清）：
  1. **合法作息保护（`O2` 尾项）**：落地按设备/账号的 **日累计运行时间上限（`daily_runtime_limit_minutes`）** 与达到上限后温和收尾（在回合边界停手并推送提醒）。
  2. **真蛇协同（`O1` 尾项）**：将 `true_orochi` 接入 `SquadCoordinator` 协同状态机，补齐双人/三人真蛇组队离线回放测试。
  3. **模拟器节能闭环（`P2` 尾项）**：补齐雷电 9 单实例降帧支持（`ldconsole modify --fps`）、启动/接管模拟器时的可选自动静音策略（`auto_mute_on_start`），以及当 `profiler.py` 连续报 `SCREEN_FROZEN_NO_INPUT` 时升级调用 `EmulatorPower` 重启模拟器并恢复任务。
  4. **绘卷掉落闭环（`O5` 尾项）**：在探索/突破/御魂结算帧上补全小/中/大绘卷掉落识别钩子并接入绘卷预算停止条件与日报展示。
  5. **前端逐组件覆盖与 CI 实跑（`Q2`/`Q3` 尾项）**：补全 `StudioView`、`SquadLaunch`、`EmulatorCenter`、`CloudBackupSettings`、`ChannelManager`、`RunInspection`、`PlanFlow`、`CommandPalette`、`BrowserAlerts` 的独立 Vitest 覆盖，并确保 PR 推送后 GitHub Actions 全作业绿灯。
- **验收标准**：上述 5 项尾项全部补齐离线回归单测并在 `Wave 2 进度说明` 中同步更新状态。

---

## Track S：超大巨石拆分、配置免停机热重载与 7×24 长稳运行工程

### `REQ-S1` [P1] 核心巨石文件模块化拆分（Backend + Frontend）
- **涉及文件**（实测行数）：[`yys/console/service.py`](../yys/console/service.py)（2,899 行）、[`yys/settings/__init__.py`](../yys/settings/__init__.py)（1,466 行）、[`yys/console/worker.py`](../yys/console/worker.py)（1,331 行）、[`yys/console/api.py`](../yys/console/api.py)（1,078 行）、[`console/web/src/App.tsx`](../console/web/src/App.tsx)（1,546 行）、[`console/web/src/views/SettingsView.tsx`](../console/web/src/views/SettingsView.tsx)（1,485 行）、[`console/web/src/views/TaskPlansView.tsx`](../console/web/src/views/TaskPlansView.tsx)（1,226 行）、[`console/web/src/views/SchedulesView.tsx`](../console/web/src/views/SchedulesView.tsx)（1,101 行）
- **现状痛点**：8 个核心文件全部超过 1,000 行（`service.py` 近 2,900 行），单文件耦合十余个职责，任何微小改动都易引发回归冲突并拉慢人工与 AI 协作理解成本。
- **改造目标**（纯结构重构，严格保持对外导入路径与 API 100% 兼容）：
  - `yys/console/service.py` 拆为 `yys/console/services/` 子包（`devices.py`、`queues.py`、`presets.py`、`schedules.py`、`configs.py`、`lifecycle.py`），`service.py` 保留组合门面 `ConsoleService`；
  - `yys/console/api.py` 按领域拆为 FastAPI `APIRouter`（`routes_auth.py`、`routes_devices.py`、`routes_queue.py`、`routes_schedules.py`、`routes_config.py`、`routes_backup.py`、`routes_ws.py`）；
  - `yys/settings.py` 拆为 `yys/settings/` 子包（`base.py`、`battle.py`、`daily.py`、`activities.py`、`loader.py`），`yys/settings/__init__.py` 重导出全部公开符号；
  - `console/web/src/App.tsx` 抽离 `useConsoleSocket`、`useHashNavigation`、`useFleetActions`、`TopNavBar`、`MobileBottomNav`；`SettingsView.tsx` 按 6 子页拆为独立组件文件。
- **验收标准**：目标文件均瘦身至 `< 600` 行；现有 2,200+ Python 测试与全部前端测试零修改直接通过。

### `REQ-S2` [P1] 配置安全热重载（免停机生效）与精细化设备锁定
- **涉及文件**：[`yys/console/service.py`](../yys/console/service.py)、[`yys/console/worker.py`](../yys/console/worker.py)、[`yys/console/api.py`](../yys/console/api.py)、[`console/web/src/views/SettingsView.tsx`](../console/web/src/views/SettingsView.tsx)
- **现状痛点**：当前设备只要正在运行（例如刷 50 场魂土），用户修改设备显示名称、编辑队列中**下一项**任务的默认配置、或调整非当前任务的 TOML 参数，都会被 `'Stop the device before changing its configuration'` 硬拦截，极其打断挂机流。
- **改造目标**：
  1. 区分 **运行中不可变硬件字段**（`serial`、`adb_path`、`safe_mode`、`enabled=False` — 仍须停机修改）与 **可热更新字段**（设备 `name`、未运行账号的 `config_file`、队列后续项配置、`config.toml` 非当前运行中任务段落）。
  2. `DeviceWorker` 在每个队列项启动前原子重读最新 `config.toml` 快照（运行中任务始终使用启动时冻结的不可变 `Settings` 快照，绝不撕裂状态）；保存热更新后 UI 显示「已保存，将在下一项任务生效」提示。
- **验收标准**：设备运行魂土期间可无中断改设备名、调整后续寄养/每周商店配置，下一项任务自动载入新配置，修改 `serial` 仍正确拒绝。

### `REQ-S3` [P1] 7×24 长稳运行自检看门狗与 10,000 轮离线加速混沌压测套件
- **涉及文件**：新建 `yys/health_monitor.py`、[`yys/console/service.py`](../yys/console/service.py)、[`yys/console/api.py`](../yys/console/api.py)、新建 `tests/test_soak_7x24.py`
- **改造目标**：
  1. 新增轻量后台自检器 `HealthMonitor`（每 5 分钟采样一次）：监测本进程 RSS 内存、打开文件/Win32 句柄数、`history.db-wal` 体积、活跃线程数、日志缓冲条目与队列尺寸；当 WAL 超阈值（如 `> 32 MB`）自动执行 `PRAGMA wal_checkpoint(TRUNCATE)`，内存异常持续增长或出现僵尸线程时记录结构化警告并暴露于 `GET /api/health` 与 `/metrics`。
  2. 新增离线加速版 7×24 等效浸泡压测 `tests/test_soak_7x24.py`（可用 `-m soak` 运行）：在虚拟时钟下模拟 4 台设备 × 2 账号连续跑 10,000 次队列完成、频繁 WS 断连重连、并发插队、定时触发、备份导出与配置热保存，断言：峰值内存增幅受控（无单调泄漏）、线程数归位、文件句柄数稳定、SQLite 零锁死。
- **验收标准**：`uv run pytest -m soak` 稳定通过并输出资源趋势报告；`GET /api/health` 返回实时健康指标。

### `REQ-S4` [P2] 控制台管理操作审计日志（Audit Trail）与只读检索导出
- **涉及文件**：新建 `yys/console/audit_log.py`、[`yys/console/api.py`](../yys/console/api.py)、[`yys/console/service.py`](../yys/console/service.py)、[`console/web/src/views/SettingsView.tsx`](../console/web/src/views/SettingsView.tsx)
- **改造目标**：以追加式 JSONL（纳入 `maintenance.py` 按 90 天轮转，严格不含密钥明文）记录全部高敏管理与遥控操作：时间戳、来源（`loopback` / `lan:<session_id>` / `bot:<user_id>` / `mcp`）、动作类型（修改配置、审批高危开关、导入备份、审批/删除插件、消解 `pending` 账本、删除设备、清空队列、启停模拟器）、目标对象与摘要；提供 `GET /api/audit` 分页筛选与前端只读查看页。
- **验收标准**：每次关键写操作均留下不可伪造的脱敏审计记录，可按来源与时间筛选导出。

---

## Track T：周三停服维护智能感知与多任务时间窗冲突仲裁器

### `REQ-T1` [P0] 周三停服维护智能感知、安全挂起与开服自动唤醒续跑
- **涉及文件**：[`yys/guards.py`](../yys/guards.py#L19-L21)、[`yys/guards.py`](../yys/guards.py#L251-L253)、[`yys/console/worker.py`](../yys/console/worker.py)、[`yys/console/service.py`](../yys/console/service.py)、[`yys/console/scheduler.py`](../yys/console/scheduler.py)、[`yys/console/api.py`](../yys/console/api.py)
- **现状痛点**：阴阳师每周三 07:30–09:00 固定停服维护。目前 `guards.py:252-253` 只要在周三 07:00–09:00 遇到 `断开游戏服务器`，直接返回 `GuardResult.ABORT`，导致任务失败、队列停摆，玩家必须 09:00 后手动重登并重排当日全部任务。
- **改造目标**：
  1. **维护态智能识别**：除周三 07:00–09:00（UTC+8）时段外，同时识别游戏内维护弹窗文本（可选 OCR 抽取预计开服时间 `HH:MM`，支持临时加长维护自动顺延）。
  2. **优雅进入 `maintenance_wait` 挂起态**：触发维护时先尝试关闭残留加成（复用 `close_active_buffs`），将当前未完成任务安全保留在队首（**不记失败、不扣重试次数**），设备进入 `maintenance_wait` 状态并向控制台/通知推送一条简洁提示（`检测到周三例行维护，预计 09:00 自动重连续跑`）；挂起期间 `ScheduleManager` 到点任务暂缓入队不误报漏跑。
  3. **轻量探活与开服自动唤醒**：临近预计开服时间（如 08:58 起）按退避间隔（2m → 5m）轻量重连探测；一旦确认开服可进庭院，自动重启登录、完成账号校验并无缝接续原队列。
- **验收标准**：离线模拟“周三 07:35 魂土中途遇维护断线 → 自动挂起等待至 09:00 → 探活开服 → 自动续刷剩余场次”全链路回放通过。

### `REQ-T2` [P1] 截止时间优先（EDF）多任务/多账号/小队调度冲突仲裁器与窗前柔顺排空
- **涉及文件**：[`yys/console/scheduler.py`](../yys/console/scheduler.py)、[`yys/console/worker.py`](../yys/console/worker.py)、[`yys/console/service.py`](../yys/console/service.py)、[`console/web/src/views/SchedulesView.tsx`](../console/web/src/views/SchedulesView.tsx)
- **现状痛点**：同一台模拟器同时配置了 17:00 逢魔、19:00 麒麟/阴界、21:00 寮突、6h 寄养续排、结界卡到期、多账号轮换与长刷探索/魂土时，仅靠简单 FIFO 或单一 `cut_in` 标志容易出现：低优长刷一直不让出导致错过 19:00 窗口、或两账号同时切号互抢饿死。
- **改造目标**：
  1. 为定时规则与任务引入可选 **时间窗截止（`window_end_hhmm` / `deadline_minutes`）** 与 **优先级层级**（`P1 限时团本/逢魔/麒麟/阴界` > `P2 寄养/结界卡/委派倒计时` > `P3 常规日常` > `P4 长刷挂机`）。
  2. **窗前柔顺排空（Soft Drain）**：当距离高优限时窗（如 19:00 阴界）不足可配置缓冲分钟（默认 3 分钟）时，自动通知正在运行的低优长刷在当前回合边界提前停手、关加成并把剩余次数自动留存队列尾，确保 19:00 准点无缝切入。
  3. **冲突仲裁与可视建议**：多账号同设备撞车时按 EDF（最早截止优先）+ 账号公平轮换排队，超出时间窗的任务自动标记 `window_missed` 避免过期空跑，并在前端日程页用色块提示冲突与自动顺延方案。
- **验收标准**：模拟 18:55 正在跑 100 场魂土、19:00 安排阴界之门（含 3 分钟 Soft Drain），魂土在 18:57 回合边界优雅让出并留存剩余次数，19:00 准时完成阴界后自动续跑剩余魂土。

### `REQ-T3` [P1] 游戏自然日「今日目标进度板」（Daily Goal Tracker）与一键补跑未完成日常
- **涉及文件**：[`yys/telemetry.py`](../yys/telemetry.py)、[`yys/console/service.py`](../yys/console/service.py)、[`yys/console/api.py`](../yys/console/api.py)、[`console/web/src/views/DailyDigest.tsx`](../console/web/src/views/DailyDigest.tsx)、[`console/web/src/views/HomeView.tsx`](../console/web/src/views/HomeView.tsx)
- **改造目标**：按游戏 06:00（UTC+8）自然日为每个设备/账号维护可自定义的「每日必做清单」（默认：邮箱、每日礼包、庭院事务、花合战、吉闻祝福、分享蓝票、悬赏封印、地域鬼王、逢魔之时、当日 19:00 麒麟/阴界、寄养、结界卡、寮突）；根据当日 `done` 记录自动打勾状态，暴露 `GET /api/stats/daily-goals` 与 `POST /api/devices/{id}/queue/catch-up`——用户一键点击 **「补跑今日未完成」** 即可自动把今天尚未完成且当前在开放窗口内的日常批量入队，绝不重复已完成的任务。
- **验收标准**：已完成的任务自动勾选并在一键补跑时自动跳过；跨 06:00 自然日自动重置进度板。

---

## Track U：双向远程 Bot 遥控与标准本地 MCP Server

### `REQ-U1` [P1] 双向聊天机器人遥控引擎（Telegram 长轮询 / 飞书长连接 / 钉钉 Stream）
- **涉及文件**：新建 `yys/remote_bot.py`、[`yys/console/service.py`](../yys/console/service.py)、[`yys/notifications.py`](../yys/notifications.py)、[`yys/console/api.py`](../yys/console/api.py)
- **现状痛点**：出门在外离开局域网 Wi-Fi 后，现有 `--lan` 控制台无法访问，收到失败/挂起通知只能干瞪眼，无法在手机上查截图、暂停或继续任务。
- **改造目标**：
  1. 零公网 IP / 零端口映射架构：通过出站长连接实现双向遥控——**Telegram Bot（`getUpdates` 长轮询）**、**飞书开放平台长连接事件回调**、**钉钉 Stream 模式**（所有令牌入 `vault.py` DPAPI 加密存储）。
  2. 支持严格白名单用户 ID（`allowed_chat_ids` / `allowed_user_ids`）在聊天内执行指令与卡片按钮回调：
     - 只读巡检：`/status`（全设备状态与进度）、`/shot <设备>`（回传当前压缩实况图）、`/queue <设备>`、`/digest`（立即生成今日战报）、`/pending`（查看挂起账本）；
     - 受控操作：`/pause`、`/resume`、`/skip`、`/stop`、`/run <任务> [次数]`、`/dismiss-hold <设备>`（解除挂起）。
  3. **不可突破的安全红线**：Bot 通道权限严格等同或低于 `OPERATOR_WRITES`——**绝对禁止**通过聊天指令修改 `config.toml`、新启用高危开关、安装/审批插件或导出含密钥备份，每次 Bot 指令强制写入 `REQ-S4` 审计日志。
- **验收标准**：离线模拟测试覆盖白名单鉴权拒绝、全部指令解析、`/shot` 图片回传以及高危参数注入被 403 拦截。

### `REQ-U2` [P1] 标准本地 MCP Server（`yys mcp`）——AI 助手安全接入本机控制台
- **涉及文件**：新建 `yys/mcp_server.py`、[`yys/cli.py`](../yys/cli.py)、[`pyproject.toml`](../pyproject.toml)
- **改造目标**：
  1. 提供符合 Model Context Protocol 规范的本地 `stdio` MCP Server（`yys mcp --config-dir <dir>`），默认**纯只读模式**，显式传 `--allow-control` 才暴露受控写工具。
  2. **只读 MCP Tools & Resources**：`get_fleet_status`、`capture_device_frame`（返回元信息+安全截图路径/base64）、`list_run_history`、`get_run_profile`、`get_anomalies`、`get_daily_digest`、`list_pending_journals`、`run_doctor`、`read_requirements_status`。
  3. **受控操作 Tools（需 `--allow-control` 且严守 `require_config_approval`）**：`enqueue_task`、`pause_device`、`resume_device`、`export_replay_bundle`、`trigger_smoke`。
- **验收标准**：MCP JSON-RPC 协议单测覆盖 `initialize` / `tools/list` / `tools/call` 全部只读与受控工具，未开 `--allow-control` 时写工具完全不可见且调用被拒。

### `REQ-U3` [P2] 移动端快捷指令 / Tasker 最小权限作用域 Token 触发器
- **涉及文件**：[`yys/console/auth.py`](../yys/console/auth.py)、[`yys/console/api.py`](../yys/console/api.py)、[`console/web/src/views/SettingsView.tsx`](../console/web/src/views/SettingsView.tsx)
- **改造目标**：支持本机管理员签发带明确作用域（`read_status` / `trigger_preset:<id>` / `pause_all` / `stop_all`）、可设过期时间与单条吊销的轻量 API Token（哈希存储、仅创建时展示一次），并一键生成 iOS 快捷指令 / `curl` 调用模板。
- **验收标准**：限定 `trigger_preset:daily` 的 Token 只能触发该方案，访问其他方案或配置接口一律返回 `403`。

---

## Track V：阴阳师资产全景管家、副本 ROI 智能分析与高价值长尾玩法补齐

### `REQ-V1` [P1] 副本每体力/每分钟收益 ROI 分析与活动达标预测引擎
- **涉及文件**：[`yys/telemetry.py`](../yys/telemetry.py)、[`yys/console/history_stats.py`](../yys/console/history_stats.py)、[`yys/console/api.py`](../yys/console/api.py)、[`console/web/src/views/HistoryStatsView.tsx`](../console/web/src/views/HistoryStatsView.tsx)
- **改造目标**：
  1. 结合运行历史、耗时剖析与被动资源增量，按副本计算真实 **单局均耗时（秒）、每小时场次、每百体力净产出、胜率波动曲线**（横向对比魂土/魂王/魂海/业原火/28 章/契灵/六道），暴露 `GET /api/stats/roi`。
  2. 为 **绘卷 / 活动爬塔 / 超鬼王** 提供实时「达标预测」计算器：根据当前剩余体力、门票、今日实测单局耗时与截止倒计时，预测还需耗时与能否在活动结束前达成目标，并在体力/时间不足时标黄提示。
- **验收标准**：ROI 统计与预测单测覆盖多副本聚合与除零边界，在 `HistoryStatsView` 桌面/手机端清晰展示。

### `REQ-V2` [P1] 离线式神录/御魂预设资产快照与「战前御魂缺失/冲突体检」
- **涉及文件**：新建 `yys/roster_audit.py`、[`yys/handlers/roster_catalog.py`](../yys/handlers/roster_catalog.py)、[`yys/console/api.py`](../yys/console/api.py)、[`console/web/src/views/TeamPresetSettings.tsx`](../console/web/src/views/TeamPresetSettings.tsx)
- **现状痛点**：阴阳师玩家经常临时拆御魂打斗技/超鬼王，导致次日逢魔/麒麟/阴界/秘闻预设里有式神「御魂不全」直接翻车。
- **改造目标**：
  1. 扩展 `roster_catalog` 扫描结果记录每支队伍的完整性信号（如预设界面「御魂不全」红标、空槽位、式神重复或同名冲突、上次同步时间）。
  2. 新增 `roster_audit.py` 交叉比对当前配置/方案/定时中引用的全部 `preset` 名称，输出结构化体检报告（引用失效、重名歧义、疑似御魂不全、超过 14 天未同步），在控制台 `TeamPresetSettings` 与任务开跑前醒目预警。
- **验收标准**：配置引用不存在或标记御魂不全的预设时，控制台与 `yys doctor` 准确标红预警。

### `REQ-V3` [P1] 高价值日常玩法补齐：庭院小纸人全扫、永生之海/日轮单人模式与神龛返魂
- **涉及文件**：新建 `yys/handlers/courtyard_sweep.py`、新建 `yys/handlers/shrine_return.py`、[`yys/handlers/solo.py`](../yys/handlers/solo.py)、[`yys/dungeon_choices.py`](../yys/dungeon_choices.py)、[`yys/routes.py`](../yys/routes.py)、[`yys/tasks.py`](../yys/tasks.py)、[`yys/console/safety.py`](../yys/console/safety.py)
- **改造目标**：
  1. **`courtyard_sweep`（庭院小纸人全扫）**：基于实拍模板一键收割庭院签到纸人、勾玉/体力/羁绊/活动冒泡小纸人并安全清理各类奖励浮层，纳入每日一键收菜。
  2. **单人副本扩展**：为 `solo.py` 补齐 **永生之海（单人 1–4 层）** 与 **日轮之陨（单人 1–3 层）** 路线与选择逻辑（与现有八岐大蛇单人链统一体验）。
  3. **`shrine_return`（神龛批量返魂）**：解决抽卡/百鬼后式神录爆仓痛点；**强制高危安全审批** + 默认仅允许返魂 **未锁定 N 卡 / R 卡**（SR 需显式白名单、SSR/SP 硬编码永不选中），带 `dry_run` 预览与写前账本保护。
- **验收标准**：3 个新能力全部接入 `ALL_TASKS`/`TASK_INFO`/`OWN_CONFIRM_TASKS`/`safety.py` 与 `config.example.toml`；神龛返魂 PBT 不变量证明 SSR/SP 与任何已锁式神 0% 误选。

### `REQ-V4` [P2] 社交与进阶玩法补齐：师徒守护日常、协同对弈与突破券动态清票阈值
- **涉及文件**：新建 `yys/handlers/mentor.py`、新建 `yys/handlers/coop_chess.py`、[`yys/handlers/exploration.py`](../yys/handlers/exploration.py)、[`yys/handlers/personal.py`](../yys/handlers/personal.py)
- **改造目标**：
  1. **`mentor`（师徒守护日常）**：进入好友→师徒页自动领取已完成守护任务与奖励。
  2. **`coop_chess`（周末协同对弈）**：基于实拍界面校准自动组队/选式神开打并领胜场奖励（受高危金币门票审批保护）。
  3. **突破券动态清票阈值**：探索↔个突闭环支持配置 `ticket_trigger_threshold`（如 24–30 可调，不必硬等 30/30 满溢出浪费 1–2 张券）。
- **验收标准**：各模块独立可配置并具备离线回放单测，突破券达到自定义阈值（如 27/30）即触发个突清票。

---

## Track W：零门槛新手引导、实况录制器与 Ed25519 签名社区扩展包生态

### `REQ-W1` [P1] 新手 3 分钟交互式引导向导（Onboarding Wizard）
- **涉及文件**：新建 `console/web/src/views/OnboardingWizard.tsx`、[`console/web/src/App.tsx`](../console/web/src/App.tsx)、[`yys/console/ui_config.py`](../yys/console/ui_config.py)
- **改造目标**：当控制台尚未接入任何设备或首次开启引导（`ui_config.guide_enabled`）时，呈现分步可跳过、可随时重开的 Astryx 向导：
  1. 自动扫描本机 MuMu 12 / 雷电 9 实例（未启动可一键拉起并接入）；
  2. 一键检查并按授权修复 `1280×720 @ 240dpi` 显示与 ADB 延迟；
  3. 卡片式选择玩家画像（新手开荒 / 屯屯鼠 / 斗技冲分 / 寮肝帝），直观展示安全开关摘要；
  4. 自动标定当前庭院皮肤（支持手动框选微调）；
  5. 运行一次无害 `yys smoke` 连通体检并可选扫码绑定手机 LAN 遥控。
- **验收标准**：在空工作区首次打开控制台可全程零命令行完成从接入模拟器到跑通首单任务；支持跳过与从设置页重开，桌面/手机实拍验收通过。

### `REQ-W2` [P1] 实况操作录制器（Live Action Recorder：边点边抽模板+ROI，一键转活动包或 Fixture）
- **涉及文件**：[`console/web/src/views/StudioView.tsx`](../console/web/src/views/StudioView.tsx)、[`yys/console/studio_tools.py`](../yys/console/studio_tools.py)、[`yys/console/studio_api.py`](../yys/console/studio_api.py)、[`tools/promote_fixture.py`](../tools/promote_fixture.py)
- **痛点**：目前给新活动写声明式包或给 17 个未校准画面补真机 fixture，仍需手动截屏、用画图量像素坐标、手裁 PNG、手写 `expected.json`。
- **改造目标**：在 Studio 实况画面中新增 **录制模式（Recorder）**：
  1. 玩家在实况画面上每点一步（或只读标点），后端自动记录点击前后的 1280×720 帧对、围绕点击中心自动建议高纹理区分度的候选模板裁剪框与紧凑 ROI（玩家可微调大小与命名语义如 `title` / `challenge` / `settlement` / `no_tickets`）；
  2. 录制结束支持两种一键导出：
     - **导出为声明式活动包草稿**（直接生成 `.toml + PNG` 进入 Studio 试匹配与审批）；
     - **导出为回归 Fixture 草稿**（按 `tests/fixtures/live/<scene>/` 标准格式落盘 `expected.json + PNG`，极大加速 `REQ-M3`/`REQ-M5` 实拍校准！）。
- **验收标准**：在浏览器中录完 3 步点击即可直接产出通过校验的声明式活动包与标准 Fixture 目录。

### `REQ-W3` [P2] Ed25519 签名纯声明式社区资源包协议（`.yyspack`）
- **涉及文件**：新建 `yys/pack_format.py`、[`yys/cli.py`](../yys/cli.py)、[`yys/console/studio_api.py`](../yys/console/studio_api.py)、[`yys/demon_quiz.py`](../yys/demon_quiz.py)、[`yys/plugins.py`](../yys/plugins.py)
- **改造目标**：定义纯数据、**零代码执行**的统一扩展包格式 `.yyspack`（ZIP + `manifest.json` + SHA-256 文件清单 + Ed25519 签名，支持受信任维护者公钥环 + 本地自签导入显式警告）：
  - 支持 4 类纯声明式资产：**逢魔密信全量题库包**（彻底解决 `REQ-M4` 题库持续更新问题）、**当月版本活动规格包**、**新庭院皮肤校准包**、**御魂评分规则预设包**；
  - 提供 `yys pack verify/preview/install/rollback` 与控制台导入预览弹窗（展示新增/变更清单、验签结果、强制限流防 ZIP 炸弹，严禁包含 `.py`/可执行脚本，LAN 操作员禁止导入返 `403`）。
- **验收标准**：篡改包内任意 1 字节即验签失败拒载；包含 `.py` 或路径穿越条目的包被拒绝；安装与一键回滚端到端单测通过。

---

# Wave 4 详细需求规格（实机 ADB 巡检与 Wave 3 深审驱动，Track X–AA）

> 说明：以下 18 项需求全部源自 2026-12-09 对运行中 MuMu 15 实例 `YYS-001-应用宝`（`127.0.0.1:16384`）的真实 1280×720 画面 + 原生 MaaFW 识别器实测，以及对 Wave 3 已合并代码的逐行深审。所有涉及真实游戏画面的改造必须同步沉淀 1280×720 实拍 Fixture 与跨场景零碰撞测试。

---

## Track X：实机真屏 P0 紧急校准与防卡死修复

### `REQ-X1` [P0] MuMu 15 3D 视口黑屏自愈（2D HUD 存活但 3D 场景全黑死锁根治）
- **实机复现证据**：在 `YYS-001-应用宝` 上从 `花合战`/`式神录` 返回庭院后，MuMu 15 出现真实渲染异常——**中央 3D 庭院场景 100% 纯黑**，但四周 2D HUD（左上 `加成`、顶栏金币/勾玉/体力、底部 `图鉴..式神录` 栏及滚动跑马灯）仍然正常绘制且持续动态刷新。此时 `navigator.detect()` 仍返回 `Scene.COURTYARD`，但 `庭院灯笼` 与 `click_courtyard_label('探索')` 在黑屏 3D 区域 100% 漏检；且因 2D 跑马灯/时间像素在变化，现有 `SCREEN_FROZEN_NO_INPUT` 冻屏检测完全不会触发，导致任务在庭院永久死锁。
- **涉及文件**：[`yys/navigation.py`](../yys/navigation.py)、[`yys/guards.py`](../yys/guards.py)、[`yys/profiler.py`](../yys/profiler.py)、[`yys/health_monitor.py`](../yys/health_monitor.py)、[`yys/ui/skin_calibration.py`](../yys/ui/skin_calibration.py)
- **改造目标**：
  1. 新增 **3D 视口黑屏检测器**：在 `Scene.COURTYARD` / `Scene.TOWN` / `Scene.BARRIER` 上连续 2 帧观测到中央 3D 区域（如 `(220, 120, 840, 420)`）平均亮度 `< 8` 且像素标准差 `< 4`（同时外围 2D HUD 仍存在）时，判定为 `VIEWPORT_3D_BLACK` 而非正常场景。
  2. 两级自愈策略：
     - **一级软恢复**：点击左下/右下 2D 常驻入口（如 `式神录` 或 `图鉴`）进入 2D 全屏界面等待 1.5s 再返回，强制客户端重建 3D 渲染管线并复检中央 3D 区域亮度；
     - **二级硬恢复**：软恢复连续 2 次无效且开启 `restart_on_disconnect` / 进程恢复授权时，走安全关加成 → `post_stop_app`/`post_start_app` 重启游戏 → 恢复队列，否则进入 `manual_hold` 并推送异常截图。
  3. 在 `profiler.py` 与 `history.db` 异常事件中记录 `VIEWPORT_3D_BLACK` 计数，供 `REQ-AA3` 渲染体检聚合。
- **验收标准**：基于实拍黑屏庭院帧 + 正常夜景庭院帧（防误报暗色皮肤）建立正反例单测，准确区分「3D 全黑故障」与「暗色夜景庭院皮肤」；两级自愈回放单测通过且不阻塞正常帧识别耗时（`< 0.5ms`）。

### `REQ-X2` [P0] 2026 多皮肤 `Scene.TOWN` 误判庭院根治 + `结界皮肤` 入口漏检校准 + `ShrineUI` 功勋商店定位加固
- **实机复现证据**：
  1. 在实机樱夜皮肤 `町中` 画面上，`TownUI` 全部 3 个定位器（`百鬼夜行招牌`、`町中返回`、`町中武馆招牌`）**0 命中**；而因町中左上角同样显示 `加成` 图标，`navigator.detect()` 直接跌落到 [`yys/navigation.py`](../yys/navigation.py) 第 501 行，把真实町中 **100% 误判为 `Scene.COURTYARD`**！任何经由 `COURTYARD → TOWN` 的任务（逢魔/斗技/百鬼/协同对弈）都会误以为仍在庭院而死循环。
  2. 在实机粉鲤海滩皮肤 `结界` 画面上，[`yys/ui/screens/guild/barrier.py`](../yys/ui/screens/guild/barrier.py) 的 `体力盒` 与 `经验酒壶` 命中，但 **`结界卡入口`（threshold 0.9）与 `式神育成界面` 全部漏检**，直接阻断 `foster` 与 `barrier_card`。
  3. 在实机 `神社` 画面上，[`yys/ui/screens/guild/shrine.py`](../yys/ui/screens/guild/shrine.py) 的 `ShrineEntranceUI.功勋商店卡片`（`LegacyColorTemplate`）因闪光粒子漏检；而 `ShrineUI.功勋商店` 的 ROI `(1152, 346, 88, 136)` 实际匹配的是右侧 `神社` 页签而非卡片本体（强依赖 `CLICK_AREAS` 覆盖）。
- **涉及文件**：[`yys/ui/screens/courtyard/town.py`](../yys/ui/screens/courtyard/town.py)、[`yys/routes.py`](../yys/routes.py)、[`yys/navigation.py`](../yys/navigation.py)、[`yys/ui/skin_calibration.py`](../yys/ui/skin_calibration.py)、[`yys/ui/screens/guild/barrier.py`](../yys/ui/screens/guild/barrier.py)、[`yys/ui/screens/guild/shrine.py`](../yys/ui/screens/guild/shrine.py)
- **改造目标**：
  1. **町中多皮肤识别**：为 `TownUI` 补齐 2026 町中稳定标识（白色 `庭院` 返回路标 `(1000, 215, 110, 120)`、`秘卷书童`、`达摩武场`、町中灯笼 `逢魔之时`/`狩猎战`/`斗技`/`百鬼夜行`），确保 `Scene.TOWN` 优先于 `Scene.COURTYARD` 命中，同时为 `Scene.COURTYARD` 增加町中特征反证，并在 `skin_calibration.py` 扩展支持 **町中皮肤与结界皮肤坐标标定**。
  2. **结界皮肤容错**：为 `BarrierUI.结界卡入口` 与 `式神育成界面` 增加多皮肤实拍模板 + 紧凑竖排文字 OCR 回退（`结界卡`/`式神育成`），并结合皮肤标定保存自定义点击区。
  3. **神社功勋商店解耦**：以稳定的标题文字与卡片特征替代脆弱的 `LegacyColorTemplate` `功勋商店卡片`，将 `ShrineUI` 的右侧 `神社` 页签与卡片入口语义分离（保持 `LEGACY` 映射兼容）。
- **验收标准**：在实拍樱夜町中、粉鲤结界、神社、庭院四组真实 1280×720 Fixture 上：`Scene.TOWN` 100% 识别为 `TOWN`（0 误判 `COURTYARD`）、结界卡/式神育成/功勋商店均准确命中，全量 `regression_harness` 6 种扰动 0 误判。

### `REQ-X3` [P0] `ExploreUI` 三栏顶栏图标锚定动态钱包 OCR 修复 + `explore/六道之门入口` 偏移校准
- **实机复现证据**：真实 `Scene.EXPLORE` 顶栏同时显示 **3 栏货币** `[挑战券 3871] | [突破券 21/30] | [体力 3.9万]`。而 [`yys/ui/screens/courtyard/explore.py`](../yys/ui/screens/courtyard/explore.py) 第 12–15 行的固定 ROI（按旧版 2 栏硬编码）导致：`顶栏突破券图标` 与 `顶栏体力图标` 双双漏检（`Telemetry sample: {}`），且 `顶栏突破券数值` 读到了 `'3871'`（挑战券）、`顶栏体力数值` 读到了 `'21/30'`（突破券）！同时底栏同时存在 `式神委派`/`妖气探索`/`英杰试炼`/`契灵之境` 导致 `explore/六道之门入口` 在实机上漏检。
- **涉及文件**：[`yys/ui/screens/courtyard/explore.py`](../yys/ui/screens/courtyard/explore.py)、[`yys/telemetry.py`](../yys/telemetry.py)、[`yys/ui/screens/courtyard/courtyard.py`](../yys/ui/screens/courtyard/courtyard.py)
- **改造目标**：
  1. 将 `ExploreUI` 及公共顶栏资产采样升级为 **宽栏图标锚定动态 OCR**：先在顶栏宽带 ROI `(360, 0, 780, 65)` 内定位 `体力`、`突破券`、`挑战券`、`勾玉`、`金币` 各自图标框 `icon.box`，再仅在其右侧紧邻窗口 `(icon.x + icon.w, icon.y - 4, 130, icon.h + 8)` 做 `only_rec=True` 数字/单位 OCR（正确解析 `3.9万`、`21/30`、`3871`）。
  2. 兼容 2 栏、3 栏、4 栏任意顶栏排布（不同探索解锁进度/活动门票加成下互不串栏），并把实测增量接入 `telemetry.py` 资产变化曲线。
  3. 依据实拍探索画面重新校准 `explore/六道之门入口`（更新模板与底栏紧凑 ROI 或补文字 OCR 回退）。
- **验收标准**：在实机 3 栏探索截图与原有 2 栏探索 Fixture 上，`telemetry.sample()` 均 100% 精准读出 `stamina=39000`、`tickets=21/30`（且不串读挑战券 `3871`）；`explore/六道之门入口` 实拍命中。

### `REQ-X4` [P0] 2026 `逢魔之时` 实机全链路重构（过场 `跳过`/双入口大厅/17:00–23:00/23 处定位器校准）
- **实机复现证据**：2026 客户端对 `逢魔之时` 进行了重大改版，实测现网流程为：
  1. 首次/赛季进入播放过场动画（右上 `跳过` `(1185, 50)` + 卑弥呼引导对话「开启『彼世逢魔』」）；
  2. 进入全新 **双入口大厅**：「**`彼世逢魔`（全天开放）**」（左侧 `(530, 200)`）与「**`现世逢魔`（17:00–23:00 开放**，已从 22:00 延长至 23:00！）」（右侧 `(1070, 420)`）；
  3. 进入 `现世逢魔` 弹出 **`成功开启逢魔·极挑战`** 横幅动画（约 3 秒后可点击消散）；
  4. 真实地图 HUD 为：顶部 `今日挑战次数: 2/2` + `阵容助手`；底栏 `首领日历 | 阴阳术 | 式神录 | 逢魔·极 | 首领 | 现世逢魔 0/4`；右侧竖向 4 步进度与达摩奖励（`已领取` 印章）/密信/宝箱/鬼王。
  - 现状缺陷：[`yys/ui/screens/demon_encounter/demon_encounter.py`](../yys/ui/screens/demon_encounter/demon_encounter.py) `FIXTURES = ()`，25 个定位器在真实干净现世逢魔图上 **23 个漏检**（`现世进度` ROI `y=40..665` 截断了底栏 `现世逢魔 0/4`，`探索`/`极` 位置与文案全错），导致 `Scene.DEMON_ENCOUNTER` 返回 `None`；同时无 `expected` 约束的 `题干`/`答案`/`集结列表` 在町中误匹配玩家昵称与过场字幕；[`yys/handlers/demon_encounter.py`](../yys/handlers/demon_encounter.py) 第 63 行与 [`yys/console/task_info.py`](../yys/console/task_info.py) 第 69 行仍硬编码 `17:00–22:00`。
- **涉及文件**：[`yys/ui/screens/demon_encounter/demon_encounter.py`](../yys/ui/screens/demon_encounter/demon_encounter.py)、[`yys/handlers/demon_encounter.py`](../yys/handlers/demon_encounter.py)、[`yys/navigation.py`](../yys/navigation.py)、[`yys/routes.py`](../yys/routes.py)、[`yys/console/task_info.py`](../yys/console/task_info.py)、`tests/fixtures/live/demon_encounter/`
- **改造目标**：
  1. 新增 `Scene.DEMON_HUB`（双入口大厅）与过渡路由：安全处理开场 `跳过`/卑弥呼对话与 `成功开启逢魔·极挑战` 横幅（等待动画落稳再轻点消散），支持从 `DEMON_HUB` 精准路由至 `Scene.DEMON_ENCOUNTER`（`现世逢魔`）或 `Scene.OTHERWORLD_DEMON`（供 `REQ-Z1` 复用）。
  2. 将现世逢魔开放时间更新为 **`17:00–23:00`**（保留首领集结截止判断可配置），并解析顶栏 `今日挑战次数: N/2`（兼容极/普通双次挑战）。
  3. 基于真实 1280×720 截图重构 `EncounterUI` 全部关键定位器（底栏 `现世逢魔 0/4`、`逢魔·极`、`首领`、右侧达摩与 `已领取` 模板），为 `题干`/`答案`/`集结列表` 加上前置弹窗锚点与紧凑 ROI，彻底消除在町中/过场的跨屏误报。
- **验收标准**：实拍过场、双入口大厅、横幅、现世逢魔地图与町中反例全部进入 `tests/fixtures/live/demon_encounter/expected.json`，`Scene.DEMON_HUB` 与 `Scene.DEMON_ENCOUNTER` 100% 识别且町中 0 误报，离线回放覆盖 `0/4 → 4/4 → 达摩领奖 → 22:30 窗口内执行`。

### `REQ-X5` [P0] 实机 `式神委派` 场景检测与定位器重构（修复 `Detected scene: None` 与 `999999` 六星勾玉误匹配）
- **实机复现证据**：实机进入 `式神委派` 后，`navigator.detect()` 返回 `None`；[`yys/ui/screens/exploration/delegation.py`](../yys/ui/screens/exploration/delegation.py) `FIXTURES = ()`，18 个纯 OCR 定位器中 **13 个漏检**：`探索入口` ROI `y=70..660` 漏掉探索底栏 `式神委派` 图标；`任务名称` 扫描左侧 `x=60..553`，而真实 4 卡木牌委派列表位于右侧 `x≈970..1260, y≈120..690`（带绿底 `新` 角标、式神数图标+数字、体力寿司图标+`100`/`200` 及图形奖励图标）；且无 `expected` 约束的 `详情任务名` 误命中顶部标题 `'式神委派'`、`已选式神`/`候选式神` 误把式神卡上的六星勾玉识别为 `'999999'`！
- **涉及文件**：[`yys/ui/screens/exploration/delegation.py`](../yys/ui/screens/exploration/delegation.py)、[`yys/handlers/delegation.py`](../yys/handlers/delegation.py)、[`yys/routes.py`](../yys/routes.py)、`tests/fixtures/live/delegation/`
- **改造目标**：
  1. 基于真实 1280×720 `探索` 与 `式神委派` 截图重构 `DelegationUI`：校准探索底栏 `式神委派` 入口模板、左上角 `<` + `式神委派` 场景双锚点（确保 `Scene.DELEGATION` 稳定命中）、右侧 4 张任务卡分区 ROI、体力寿司图标锚定体力读数、图形奖励图标分类模板（达摩/碎片/金币/体力/经验/御魂）及委派详情页控件。
  2. 为所有详情/候选 OCR 定位器增加紧凑 ROI 与正则过滤，彻底杜绝将 6★ 勾玉图标误识别为 `'999999'` 式神名。
- **验收标准**：实机 `探索`、`式神委派` 列表与详情截图落盘至 `tests/fixtures/live/delegation/`，`Scene.DELEGATION` 命中率 100%，六星勾玉 0 误报，委派任务筛选（按体力上限/奖励优先级）离线回放通过。

### `REQ-X6` [P0] 实机 `御魂整理` 定位器重构、原生筛选面板极速批处理、`方案中` 硬保护与 `式神录 UR` 返魂硬保护
- **实机复现证据**：
  1. 在实机 `御魂` 主页（顶栏显示 `3615/7000`，右侧灯笼 `装配/奉纳/整理/兑换/贪吃鬼`，左下 `御魂堆叠`）及 `御魂整理` 页上，`Scene.SOUL_CLEANUP` 返回 `None`，[`yys/ui/screens/inventory/soul_inventory.py`](../yys/ui/screens/inventory/soul_inventory.py) 21 个定位器中 **18 个漏检**（`整理入口`/`列表`/`弃置按钮`/`选中统计`/`进入奉纳`/`已弃置界面` 全错），`已选详情` 误中 `'6'` 与 `'主属性'`。
  2. 2026 客户端原生 `御魂整理` 页已提供极高效的 **右侧筛选/方案面板**：直接支持点击筛选 `1星..6星`、`0-2..15`、`位置 壹..陆`、`主属性`、`固有属性` 或直接套用玩家自带 **`方案`**，并在左侧 4×4 网格提供 `已弃置/待整理/已锁定` 切换、`全选`、`批量强化`、`弃置`；同时已被预设装备的御魂左上/角标带有 **`方案中`** 徽标（必须与「已锁定」同等硬保护！）。
  3. 实机 `式神录` 顶部稀有度筛选栏现为 `全部 | UR | SP | SSR | SR | R | N | 素材`，新增了 **`UR`** 稀有度！[`yys/ui/screens/inventory/shikigami_return.py`](../yys/ui/screens/inventory/shikigami_return.py) 与神龛返魂逻辑必须将 **`UR`** 纳入与 `SSR`/`SP` 同等的硬编码永不返魂红线。
- **涉及文件**：[`yys/ui/screens/inventory/soul_inventory.py`](../yys/ui/screens/inventory/soul_inventory.py)、[`yys/handlers/soul_cleanup.py`](../yys/handlers/soul_cleanup.py)、[`yys/ui/screens/inventory/shikigami_return.py`](../yys/ui/screens/inventory/shikigami_return.py)、[`yys/routes.py`](../yys/routes.py)、[`yys/console/safety.py`](../yys/console/safety.py)、`tests/fixtures/live/soul_inventory/`
- **改造目标**：
  1. 基于实拍 `御魂` 与 `御魂整理` 截图重构 `SoulInventoryUI`：修复 `Scene.SOUL_CLEANUP` 检测，新增顶栏 `N/7000` 库容读数解析器（供 `REQ-Z4` 复用）、右侧 `装配/奉纳/整理/贪吃鬼` 灯笼定位器与 `御魂整理` 原生筛选面板控件。
  2. 为 `soul_cleanup` 新增 **原生批量筛选模式**：支持按配置勾选原生筛选芯片（如 `1星~5星` + `0-2` 级）或直接调用玩家游戏内预存的 **`方案`** 名 → 校验筛选已激活 → `全选` → 核对选中件数与 `dry_run` 预览 → `弃置` / 切换 `奉纳`/`贪吃鬼` 批量清理，相比旧版逐件扫描提速 10× 以上。
  3. **双重资产硬保护不变量**：
     - 御魂整理识别并 **硬编码永不弃置/奉纳/喂食** 带有 **`方案中`** 或 **`已锁定`** 标记的御魂；
     - 神龛返魂（联动 `REQ-V3`）硬编码永不选中 **`UR`、`SP`、`SSR`** 及任何已锁定/非 1 级式神。
- **验收标准**：实拍 `御魂`、`御魂整理`、`式神录(含 UR)` Fixture 全部纳管通过；PBT 不变量证明 `方案中`/锁定御魂 与 `UR`/`SP`/`SSR` 式神在任意配置下 0% 误选；原生筛选批处理与 `dry_run` 离线回放通过。

---

## Track Y：Wave 3 代码深审硬伤修复与稳定性收口

### `REQ-Y1` [P0] 修复 `yys` CLI 全命令因急切导入 `cryptography` 崩溃 + `doctor --device` ADB 回退与诊断增强
- **代码审计与实机复现证据**：
  1. 在未重装新依赖的现有 `.venv` 中执行 `python -m yys doctor --device 127.0.0.1:16384`，命令尚未解析参数即因 [`yys/cli.py`](../yys/cli.py) 第 175 行 `from .pack_format import register_cli` 触发 [`yys/pack_format.py`](../yys/pack_format.py) 第 18–19 行顶层 `from cryptography...` 直接抛 `ModuleNotFoundError` 崩溃，导致 **`yys` 全部子命令（`doctor`/`smoke`/`console`/`run` 等）均不可用**！
  2. [`yys/console/__init__.py`](../yys/console/__init__.py) 第 9 行急切 `from .service import ConsoleService` 链式导入 `backup -> backup_crypto -> cryptography`，导致 [`yys/doctor.py`](../yys/doctor.py) 第 75 行仅想导入 `discovery` 也会连带崩溃。
  3. [`yys/doctor.py`](../yys/doctor.py) 另有 4 处体验缺陷：第 19 行依赖列表漏检 `cryptography`；第 81–87 行在系统 PATH 无 `adb` 且 `Toolkit.find_adb_devices()` 未命中时，未回退调用 `emulators.installed_adbs()`（如 MuMu 自带 `D:\MuMuPlayer\nx_main\adb.exe`）；第 100–103 行仅用 `dumpsys input` 查 `SurfaceOrientation:`（新版 Android/MuMu 经常为空，应回退 `dumpsys window displays`）；第 42–46 行多设备预设体检输出未标注设备名称，产生重复告警行。
- **涉及文件**：[`yys/pack_format.py`](../yys/pack_format.py)、[`yys/cli.py`](../yys/cli.py)、[`yys/console/__init__.py`](../yys/console/__init__.py)、[`yys/doctor.py`](../yys/doctor.py)
- **改造目标**：
  1. 将 `pack_format.py` 中的 `cryptography` 导入下沉至验签/签名函数内部（`register_cli` 零第三方依赖，真正调用签名/验签且缺少依赖时给出清晰中文 `uv sync` 安装提示）。
  2. 将 `yys/console/__init__.py` 改为模块级 `__getattr__` 按需延迟导出 `ConsoleService`（100% 保持既有导入路径兼容），斩断导入 `yys.console.discovery` 时的重型级联依赖。
  3. 补齐 `doctor.py` 的 `cryptography` 可选/核心状态检查、`emulators.installed_adbs()` 回退、`dumpsys window displays` 方向回退与按设备名去重标注的预设体检输出。
- **验收标准**：在屏蔽 `cryptography` 的单测环境下 `yys --help`、`yys doctor`、`yys smoke --offline`、`yys tasks` 全部正常运行不崩溃；在无系统 PATH `adb` 的 MuMu 实机环境下 `yys doctor --device 127.0.0.1:16384` 自动发现 `D:\MuMuPlayer\nx_main\adb.exe` 并输出完整分辨率/DPI/屏幕方向。

### `REQ-Y2` [P0] 修复 `arbitration.py:9` `'kirins'` 拼写错误导致麒麟跌出 P1 + 同步 2026 狩猎战 `周一~周四 6:00–23:00` 全天时段
- **代码审计与实机复现证据**：
  1. [`yys/console/arbitration.py`](../yys/console/arbitration.py) 第 9 行误写为 `1: {'demon_encounter', 'kirins', 'yinjie', 'guild_boss', 'guild_feast'}`，而 [`yys/tasks.py`](../yys/tasks.py) 第 111 行的真实任务键是单数 **`'kirin'`**！导致麒麟在 EDF 冲突仲裁中落入默认优先级 `P3`，会被 `P2` 寄养/结界卡/委派/寮突压制错过窗口。
  2. 实机 `神社` 画面实拍显示 2026 版本 `狩猎战` 卡片明示开放时间为 **`周一~周四 6:00-23:00`**（全天开放，非旧版晚间 2 小时），但 [`yys/handlers/kirin.py`](../yys/handlers/kirin.py) 第 16 行仍硬编码 `if day >= len(BOSSES) or not 19 <= moment.hour < 21:`，[`yys/console/task_info.py`](../yys/console/task_info.py) 第 67 行与 [`yys/console/guild_calendar.py`](../yys/console/guild_calendar.py) 第 16 行也仍锁死 `19:00–21:00`。
- **涉及文件**：[`yys/console/arbitration.py`](../yys/console/arbitration.py)、[`yys/handlers/kirin.py`](../yys/handlers/kirin.py)、[`yys/console/guild_calendar.py`](../yys/console/guild_calendar.py)、[`yys/console/task_info.py`](../yys/console/task_info.py)、`tests/test_arbitration.py`
- **改造目标**：
  1. 修正 `arbitration.py:9` `'kirins' → 'kirin'`，并新增契约测试 **强校验 `TIERS` 与 `CUT_IN_CANDIDATES` 中的全部键必须 100% 存在于 `ALL_TASKS`**，杜绝同类拼写漂移。
  2. 将 `kirin.py` 开放窗口更新为 **`周一~周四 06:00–23:00`**（同步更新 `task_info.py`、文档说明与 `guild_calendar.py` 截止时间 `window_end_hhmm='23:00'`，允许玩家在日历模板中自由选择白天或晚间触发时间）。
- **验收标准**：`arbitration.tier('kirin') == 1`；全任务键一致性测试通过；周二 10:30 与 21:30 离线时钟下 `KirinHandler` 均正常执行而非 `SKIPPED`，周五 10:30 正确跳过。

### `REQ-Y3` [P0] 修复 `game_maintenance.py:98-132` 维护探测重启游戏后仅等 2.8s 必失败
- **代码审计证据**：[`yys/game_maintenance.py`](../yys/game_maintenance.py) 第 106–131 行 `probe()` 仅循环 `range(8)` × `delay(0.35)` = **2.8 秒总时长**！当第 3 次尝试（1.05s）调用 `post_stop_app` + `post_start_app` 重启阴阳师后，仅剩 1.75 秒便退出探测——而真实客户端冷启加载引擎、腾讯/官服登录态校验、点击 `登录后进入游戏` 及关闭开屏广告/皮肤促销浮层通常需要 **15–45 秒**！且 `probe()` 中未调用 `clear_navigation_overlays` 或 `close_skin_promotion`，也未防御 `REQ-X1` 3D 黑屏。
- **涉及文件**：[`yys/game_maintenance.py`](../yys/game_maintenance.py)、[`yys/navigation.py`](../yys/navigation.py)、[`yys/guards.py`](../yys/guards.py)
- **改造目标**：
  1. 将 `probe()` 拆分为「快速在线探测（约 5s）」与「重启后启动等待期（默认 `restart_grace_seconds=45`，步进观察且实时响应 `stopping()` 取消）」。
  2. 在探测循环中按授权自动处理：断线重连弹窗、`登录后进入游戏`（含 `REQ-Z3` 渠道服登录态检测）、`close_skin_promotion` / `clear_navigation_overlays` 公告浮层，直到连续采集到 2 帧健康（非 `VIEWPORT_3D_BLACK`）庭院画面才交还控制权给 worker；若途中再次检测到停服维护公告则立即提前返回最新开服时间。
- **验收标准**：离线回放模拟「断线 → 重启 → 12 帧黑屏/Logo 加载 → 登录页点击 → 皮肤促销弹窗关闭 → 2 帧庭院稳定」全流程一次唤醒成功；同时验证停服公告提前中止与 `stopping()` 毫秒级中断。

### `REQ-Y4` [P1] 修复 `remote_bot.py` `/shot` 与 `mcp_api.py` 过期缓存图 + `recorder.py` 动画稳帧等待与自适应模板框
- **代码审计证据**：
  1. [`yys/remote_bot.py`](../yys/remote_bot.py) 第 86–99 行 `_shot()` 与 [`yys/console/mcp_api.py`](../yys/console/mcp_api.py) 第 43–49 行 `_capture()` 仅读取内存缓存 `service.get_screenshot_png(id)`，当设备处于空闲或刚发生异常时永远返回数小时前的旧图甚至报错「当前没有可分享的设备截图」；此外 `remote_bot.py:155-160` `_device()` 仅接受精确大小写匹配且不支持序号/模糊别名，`_claim()` 每收一条消息都完整重写 `bot-receipts.json`。
  2. [`yys/console/recorder.py`](../yys/console/recorder.py) 第 133–135 行在 `TapInput` 后**零延迟**立刻抓 `after` 帧——而实机验证阴阳师切屏云层/卷轴动画长达 `1.5–2.5s`，导致 `after` 帧几乎必为过渡动画残影！同时 `suggest()` 固定返回 `48×32` 裁剪框（不适应大按钮/小图标），`export(kind='fixture')` 写死输出到 `workspace_dir / 'tests/fixtures/live'`（控制台运行在独立工作区目录时无法直接导出到仓库目录）。
- **涉及文件**：[`yys/remote_bot.py`](../yys/remote_bot.py)、[`yys/console/mcp_api.py`](../yys/console/mcp_api.py)、[`yys/mcp_server.py`](../yys/mcp_server.py)、[`yys/console/recorder.py`](../yys/console/recorder.py)、[`yys/console/studio_api.py`](../yys/console/studio_api.py)
- **改造目标**：
  1. `/shot` 与 `capture_device_frame` 支持 `fresh: bool = True`（当缓存为空或超过 5 秒时按单设备 3 秒节流自动触发一次只读 `service.capture_screenshot(id)` 再返回最新帧），返回体附带 `age_seconds`；优化 `_device()` 支持不区分大小写与单启用设备默认选中，并将 `bot-receipts.json` 去重集合常驻内存按需刷盘。
  2. `recorder.record()` 新增可配置过渡等待 `settle_ms`（默认 `1800ms`）+ 连续两帧低差异稳帧判定（跳过云层/卷轴过渡），`suggest()` 基于点击邻域梯度/边缘包围盒自适应建议模板尺寸（范围 `32×24` ~ `220×110`），`export(kind='fixture')` 支持导出至 `.maaplus/recordings/<name>/` 或在仓库模式下直接落盘 `tests/fixtures/live/<name>/` 并可打包 ZIP 下载。
- **验收标准**：空闲设备上执行 Bot `/shot` 与 MCP `capture_device_frame` 均可返回实时新帧（5 秒内并发调用命中节流不重复抓屏）；录制器回放验证在云层过渡帧后精准落稳抓取最终目标屏，自适应裁剪框包裹完整目标控件。

### `REQ-Y5` [P1] 清零 `doctor` 遗留 104 处 `duplicate_locator` 告警、修正 `pyproject.toml` 元数据与 `guild_activities` 主厅校准
- **代码审计与实机复现证据**：
  1. `yys doctor` 离线体检仍持续输出 **`[警告] duplicate_locator 104`**，干扰真实视觉配置问题排查；[`pyproject.toml`](../pyproject.toml) 第 4 行仍残留早期过时描述 `"阴阳师 MaaPlus 自动化：离线可验证的单人战斗链"`。
  2. 在实机 `阴阳寮大厅` 画面上，[`yys/ui/screens/guild/guild_activities.py`](../yys/ui/screens/guild/guild_activities.py) 的 `祈愿入口` 在主厅漏检（仅在神社右侧页签命中），且无 `expected` 约束的 `清单` 误中单字 `'战'`、`确认详情` 误中玩家自身昵称 `'梦野重樱'`！
- **涉及文件**：`yys/ui/screens/**`、[`yys/ui/screens/guild/guild_activities.py`](../yys/ui/screens/guild/guild_activities.py)、[`yys/ui/audit.py`](../yys/ui/audit.py)、[`pyproject.toml`](../pyproject.toml)、[`tests/fixtures/ui_contract.json`](../tests/fixtures/ui_contract.json)
- **改造目标**：
  1. 将 104 处跨组/同屏重复定义的定位器收口为共享常量或别名引用（100% 保持 `LEGACY` 映射与 `ui_contract.json` 契约零破坏），使 `yys doctor` 达成 `errors=0, duplicate_locator=0, missing_images=0` 零警告基线，并在 CI 加入 `duplicate_locator == 0` 回归门禁。
  2. 更新 `pyproject.toml` 的 `description` 与 `keywords` 准确反映当前全功能自动化 + Web 控制台 + MCP 形态。
  3. 基于实拍 `阴阳寮大厅` 与 `神社` 画面校准 `guild_activities.py`（补齐主厅底部/右侧 `祈愿`、`结界`、`神社`、`狩猎战` 真实入口，为 `清单`/`确认详情` 加上结构化锚点与严格 `expected` 过滤，彻底消除昵称误报）。
- **验收标准**：`yys doctor` 输出 0 失败 0 警告；实拍阴阳寮大厅与神社 Fixture 上 `guild_activities` 零误报且入口命中率 100%；全部既有 UI 契约与回归测试通过。

---

## Track Z：2026 新玩法扩展、预防性资产守护与双渠道实机生态

### `REQ-Z1` [P1] 2026 新玩法支持：**彼世逢魔**（`otherworld_demon`，全天开放）
- **实机发现背景**：实拍 2026 `逢魔之时` 双入口大厅明确展示了全天开放的核心常驻新玩法 **`彼世逢魔`**，且仓库 [`yys/tasks.py`](../yys/tasks.py) 第 69–70 行已残留 `解锁_彼世逢魔`/`上锁_彼世逢魔` 历史模板，却尚无独立场景、处理器、配置与控制台入口。
- **涉及文件**：新建 `yys/handlers/otherworld_demon.py`、新建 `yys/ui/screens/demon_encounter/otherworld_demon.py`、[`yys/routes.py`](../yys/routes.py)、[`yys/tasks.py`](../yys/tasks.py)、[`yys/settings/daily.py`](../yys/settings/daily.py)、[`yys/console/task_info.py`](../yys/console/task_info.py)、[`config.example.toml`](../config.example.toml)
- **改造目标**：
  1. 复用 `REQ-X4` 的 `Scene.DEMON_HUB`，建立 `Scene.DEMON_HUB → Scene.OTHERWORLD_DEMON` 导航链并采集真实 1280×720 画面模板（入口、挑战按钮、阵容预设/上锁、每日剩余次数、结算与退出）。
  2. 支持配置：每日挑战次数上限、队伍预设、自动锁定阵容、体力/门票下限保护；纳入 `ALL_TASKS`、每日目标进度板（`REQ-T3`）与 ROI 统计（`REQ-V1`）。
- **验收标准**：全链路实拍 Fixture 与离线回放单测通过（覆盖 0 剩余次数安全跳过、战斗结算统计、异常安全退回庭院），前端方案与配置页可正常编辑并经真浏览器验收。

### `REQ-Z2` [P1] 2026 阴阳寮与庭院免费日常补齐：摸鱼行动、庭院宠物后院、地藏像/万华牌红点 & `REQ-V3` 实机收口
- **实机发现背景**：实机巡检发现在 2026 `阴阳寮大厅` 左侧待办栏新增了 **`摸鱼行动（本周已存储奖励 0/8）`**，实机 `庭院` 还有可一键收菜的 **宠物后院/小动物**（`(1015, 430)`）、**地藏像/万华牌**免费每日红点；同时 Wave 3 `REQ-V3` 仍有勾玉/体力/羁绊/活动纸人、魂海/日轮单人实战结算与神龛返魂批量回执等实机尾项待收口。
- **涉及文件**：[`yys/handlers/guild_daily.py`](../yys/handlers/guild_daily.py)、[`yys/handlers/agency.py`](../yys/handlers/agency.py)、[`yys/handlers/solo.py`](../yys/handlers/solo.py)、新建 `yys/handlers/courtyard_sweep.py` / `yys/handlers/shrine_return.py`（若未独立拆分）、[`yys/ui/screens/guild/guild.py`](../yys/ui/screens/guild/guild.py)、[`yys/tasks.py`](../yys/tasks.py)
- **改造目标**：
  1. **摸鱼行动自动领奖**：在 `guild_daily`（或独立开关 `collect_slacking_reward`）检测寮大厅左侧 `摸鱼行动` 红点及 `N/8` 可领状态，自动进入领取已存储周奖励并清理奖励弹窗（零资源消耗）。
  2. **庭院宠物后院与免费红点扫荡**：完善 `courtyard_sweep` 覆盖实机全部免费庭院纸人（签到/勾玉/体力/羁绊/活动）+ 可选进入宠物后院喂食/协战领礼（严控不花勾玉买粮）+ 地藏像每日免费奖励领取，每项独立开关默认安全保守。
  3. **完成 `REQ-V3` 全部实机闭环**：在 `YYS-001` 实机补齐永生之海 1–4 / 日轮之陨 1–3 单人结算验证、各类庭院纸人实拍模板与神龛返魂（含 `REQ-X6` `UR`/`SP`/`SSR` 硬保护）安全预览/回执验证。
- **验收标准**：全部新增日常项有真实 1280×720 Fixture、零勾玉误消耗断言与离线回放测试；`REQ-V3` 达到全量可勾选 `[x]` 标准。

### `REQ-Z3` [P1] 双渠道客户端适配（应用宝腾讯服 `YYS-001` + 网易官服 `YYS-002`）与双开真机协同组队闭环验收
- **实机环境背景**：当前宿主 MuMu 15 真实配置了 **应用宝腾讯渠道**（`YYS-001-应用宝`，`com.tencent.tmgp.yys.zqb`）与 **网易官服**（`YYS-002-官服`，`com.netease.onmyoji*`）双实例，跨渠道客户端在登录 SDK、用户协议/隐私弹窗、重新登录、区服切换与好友跨服组队界面上均存在明显差异；同时 Wave 2–3 遗留的跨设备组队真机联测（`REQ-O1` 协同组队、`REQ-R5` 真蛇双开、`REQ-V4` 师徒/协同对弈）急需在双实例真机闭环。
- **涉及文件**：[`yys/handlers/account_switch.py`](../yys/handlers/account_switch.py)、[`yys/guards.py`](../yys/guards.py)、[`yys/game_maintenance.py`](../yys/game_maintenance.py)、[`yys/console/squad.py`](../yys/console/squad.py)、[`yys/handlers/true_orochi.py`](../yys/handlers/true_orochi.py)、[`yys/settings/base.py`](../yys/settings/base.py)
- **改造目标**：
  1. 在设备/账号配置中显式支持 **`channel = "netease" | "tencent_yingyongbao" | "auto"`**（可依据包名自动推断），分别维护网易官服 SDK 与腾讯应用宝（QQ/微信授权续期、健康系统提示、账号切换）的专属登录态/断线重连模板与安全边界（涉及扫码/二次验证时立即挂起 `manual_hold` 并通过 Bot/通知推送二维码截图）。
  2. 在 `YYS-001` + `YYS-002` 双开 MuMu 实机上完成 **`SquadCoordinator` 跨设备协同闭环实测**：验证魂土/魂王/魂海/契灵/真蛇双人同步开房、自动接受邀请、双端掉线协同重试与防锁死释放，并同步补齐 `REQ-V4` 师徒互动与协同对弈实机画面校准。
- **验收标准**：双渠道登录/断线/重启回放单测通过且二维码挂起可推送实图；输出双开真机联测报告并推进 `REQ-O1`/`REQ-K8`/`REQ-R5`/`REQ-V4` 实机验收收口。

### `REQ-Z4` [P2] 御魂库容预防性守护（基于 `N/7000` 实时读数的任务间隙自动清魂）
- **实机发现背景**：实拍 `御魂` 顶栏清晰展示实时库存 `3615/7000`（上限已扩至 7,000）。高频刷魂土/魂王/魂海/业原火/契灵时，一旦中途满仓弹出「御魂已满」，往往会打断已开启的御魂加成或令跨设备小队断档。
- **涉及文件**：[`yys/telemetry.py`](../yys/telemetry.py)、[`yys/console/worker.py`](../yys/console/worker.py)、[`yys/console/scheduler.py`](../yys/console/scheduler.py)、[`yys/handlers/soul_cleanup.py`](../yys/handlers/soul_cleanup.py)、[`yys/console/safety.py`](../yys/console/safety.py)、[`console/web/src/views/SettingsView.tsx`](../console/web/src/views/SettingsView.tsx)
- **改造目标**：
  1. 复用 `REQ-X6` 的顶栏 `current/max` 御魂库容解析，在每次进出御魂页/整理页时刷新设备级 `soul_capacity` 遥测，并在挂机御魂类副本期间按单局平均掉落数保守估算当前余量。
  2. 新增显式授权配置 **`auto_preemptive_soul_cleanup`**（默认关闭，纳入 `safety.py` 与 `--live-check` 门禁）与阈值 `soul_cleanup_threshold_ratio`（默认 `0.92`，即约 `6440/7000`）：当在 **安全任务间隙（开加成前 / 组队开房前 / 满轮后）** 预计余量不足以支撑下一批副本时，自动插入一次基于 `REQ-X6` 原生筛选方案的快速清魂，清理成功后再无缝续跑原任务。
- **验收标准**：离线回放验证库存达到 `6500/7000` 且已授权时，先安全插入批处理清魂（硬保护 `方案中`/锁定魂）再续跑魂土；未授权时仅在控制台/日报标黄预警「即将爆仓」绝不擅自清理。

---

## Track AA：自动化实机巡游采录与渲染健康体检流水线

### `REQ-AA1` [P1] 只读安全实机巡游采录命令 `yys capture-tour`（一键全界面抓屏 + 实机体检矩阵）
- **痛点与动机**：当前排查 2026 版本改版与多皮肤漂移全靠人工 ADB 逐屏点击截图再写脚本跑识别；现有 `REQ-M3`/`REQ-M5` 仍有大量界面缺乏真实 1280×720 Fixture。
- **涉及文件**：新建 `yys/capture_tour.py`、[`yys/cli.py`](../yys/cli.py)、[`tools/regression_harness.py`](../tools/regression_harness.py)、[`yys/console/api.py`](../yys/console/api.py)
- **改造目标**：
  1. 新增 CLI 子命令 **`yys capture-tour --device <serial> [--scenes all|courtyard,explore,...] [--out <dir>]`**（同步暴露本机管理员只读 API 入口）：
     - **硬性安全不变量**：全程只允许执行白名单只读页面跳转与返回（庭院 ↔ 探索 ↔ 式神委派、庭院 ↔ 町中 ↔ 逢魔大厅/现世逢魔、庭院 ↔ 阴阳寮 ↔ 神社 ↔ 结界、花合战、式神录、御魂/御魂整理、商店），**严禁点击任何挑战/购买/召唤/领取/返魂/弃置按钮**，且每步自动等待画面过渡落稳（复用 `REQ-Y4` 稳帧判定）并集成 `REQ-X1` 3D 黑屏检测。
  2. 每抵达一个界面保存标准 `1280×720` PNG，并自动对整套实拍运行当前原生 `navigator.detect()`、`telemetry.sample()` 与该场景全部定位器 + 跨场景碰撞扫描，最终生成一份直观的 **`tour-report.json` + `tour-report.html` 真机视觉体检矩阵**（一眼标出每个界面的：场景判定正确/误判、定位器命中/漏检清单、跨屏误报清单与单帧耗时）。
- **验收标准**：离线回放验证白名单路径与零消费动作守卫（任何非白名单点击均被拒绝）；在 MuMu 15 实机执行一次 `yys capture-tour` 可在 90 秒内零消耗完成 ≥12 个核心界面采录并返回庭院，输出完整 HTML/JSON 体检报告。

### `REQ-AA2` [P1] Studio / `LiveRecorder` 批量采录入库与跨场景零碰撞自动校验晋升流水线
- **涉及文件**：[`yys/console/studio_api.py`](../yys/console/studio_api.py)、[`yys/console/recorder.py`](../yys/console/recorder.py)、[`tools/promote_fixture.py`](../tools/promote_fixture.py)、[`console/web/src/views/StudioView.tsx`](../console/web/src/views/StudioView.tsx)
- **改造目标**：
  1. 打通 `yys capture-tour`（`REQ-AA1`）→ 控制台 `StudioView` → `promote_fixture.py` 闭环：在 Studio 中可直接加载一次巡游包或录制会话的整批截图，并排高亮显示当前「漏检」与「误报」定位器。
  2. 支持在浏览器内框选/微调新模板与紧凑 ROI，点击 **「跨全库防碰撞校验并导出」** 时，后端在临时沙箱内自动跑 `regression_harness` 跨全部已有 Fixture 检验是否引入任何新误报或超出延迟红线（未知场景 `<20ms`），**零碰撞才允许晋升**生成规范 `tests/fixtures/live/<scene>/expected.json` 与模板 PNG 补丁包。
- **验收标准**：在浏览器桌面浅/深色与手机视口完成加载巡游包 → 标注 1 个漏检定位器 → 自动防碰撞校验（拦截故意构造的宽泛碰撞 ROI、放行紧凑模板）→ 导出标准 Fixture 全流程实拍验收。

### `REQ-AA3` [P2] MuMu 15 / 雷电 9 图形渲染后端只读体检与 3D 黑屏/冻屏历史率告警
- **涉及文件**：[`yys/doctor.py`](../yys/doctor.py)、[`yys/emulators.py`](../yys/emulators.py)、[`yys/health_monitor.py`](../yys/health_monitor.py)、[`console/web/src/views/EmulatorCenter.tsx`](../console/web/src/views/EmulatorCenter.tsx)
- **改造目标**：
  1. 扩展 `emulators.py` 与 `doctor --device` **只读解析**本机模拟器实例图形配置（如 MuMu 15 实例配置文件/CLI 输出中的渲染引擎 Vulkan/DirectX、帧率上限、内存分配），无需修改任何模拟器设置。
  2. 聚合 `history.db` 近 7 天每台设备的 `VIEWPORT_3D_BLACK`（`REQ-X1`）与 `SCREEN_FROZEN_NO_INPUT` 发生频次与恢复成功率，当 24 小时内黑屏/冻屏 ≥ 2 次时，在 `doctor` 与控制台诊断面板标黄告警并给出针对性的模拟器显卡/渲染模式切换建议。
- **验收标准**：覆盖 MuMu 配置解析与缺失/损坏容错单测；在模拟 24 小时内出现 2 次 3D 黑屏历史记录时，`doctor` 与 `EmulatorCenter` 准确弹出渲染稳定性告警（控制台界面经真实浏览器双主题/手机视口视觉验收）。

---

# Wave 5 详细需求规格（二轮实机探索副本巡检与 Wave 4 三路深审驱动，Track AB–AF）

> 说明：以下 20 项需求源自 2026-12-10 对 MuMu 15 `YYS-001-应用宝`（`127.0.0.1:16384`）14 组探索子副本实机画面 + `MuMuManager.exe` / `yys doctor` 实测，以及对 Wave 4 合并代码与全仓工程债的逐行深审。所有真机画面改造须沉淀 1280×720 实拍 Fixture 并通过跨全库零碰撞回归。

---

## Track AB：Wave 4 核心运行时、安全防线、恢复链、注册表与采录工具 P0 紧急止血

### `REQ-AB1` [P0] 根治预防性清魂状态机 4 连崩（`soul_capacity_boundary` 死循环、污染历史、双倍计次、清零进度与非法 `native+feed`）
- **代码审计证据**：
  1. [`yys/console/workers/execution.py`](../yys/console/workers/execution.py) 第 406 行写入 `'soul_capacity_boundary': True`（`bool`），但在 [`yys/console/models.py`](../yys/console/models.py) 第 277 行 `QueueItem.from_dict()` 仅保留 `type(v) is int`（Python 中 `type(True) is int` 为 `False`！），每次 `_notify_item` 序列化即**静默剥离**该字段，导致恢复后 `capacity.can_drain = False` 永远不生效，高库存时每回合无限暂停死循环。
  2. [`yys/console/services/completions.py`](../yys/console/services/completions.py) 第 120–167 行未分支处理 `soul_capacity_boundary`，落入终态完成路径：向 `history.db` 写入虚假的 `status='pending'` 历史、提前推进方案/循环并推送 `task_finished`。
  3. [`yys/console/workers/execution.py`](../yys/console/workers/execution.py) 第 509–537 行 `finally:` 在 `item.status == 'pending'` 时仍读取刚写入的 `resume_checkpoint` 再次叠加 `run` 胜负/体力/场次并复活 `item.result`，造成后续恢复**双倍计次**。
  4. [`yys/console/services/completions.py`](../yys/console/services/completions.py) 第 154–156 行在预防性清魂失败/报错置为 `manual_input_required=True` 时调用 `_reset_queue_attempt`（[`yys/console/services/queue_edits.py`](../yys/console/services/queue_edits.py) 第 18–33 行），将已刷 20 轮的 `completed`、`resume_checkpoint` 与方案预算全部清零！
  5. [`yys/settings/loader.py`](../yys/settings/loader.py) 第 106–109 行放行 `auto_preemptive_soul_cleanup=True` 搭配 `batch_mode='native'` + `mode='feed'`（或 `native_scheme`），但 [`yys/handlers/soul_cleanup.py`](../yys/handlers/soul_cleanup.py) 第 222–230、369–374 行未实现原生贪吃鬼/方案清魂，运行时恒跳过并返回 `cleared=False`，每次打御魂前必死锁 `manual_hold`。
  6. [`yys/console/workers/soul_capacity.py`](../yys/console/workers/soul_capacity.py) 第 13、51–59 行 `self.rounds` 从不随 `self.completed` 逼近 `times` 递减，导致最后 1–2 局前误触发边界暂停。
- **涉及文件**：[`yys/console/workers/execution.py`](../yys/console/workers/execution.py)、[`yys/console/workers/soul_capacity.py`](../yys/console/workers/soul_capacity.py)、[`yys/console/models.py`](../yys/console/models.py)、[`yys/console/services/completions.py`](../yys/console/services/completions.py)、[`yys/console/services/queue_edits.py`](../yys/console/services/queue_edits.py)、[`yys/settings/loader.py`](../yys/settings/loader.py)
- **改造目标**：
  1. 将 `'soul_capacity_boundary'` 改为整数 `1`（或允许白名单 bool 键）确保 `QueueItem.from_dict()` 完整保真；在 `completions.py:120` 拦截 `soul_capacity_boundary` 将未完成项放回队首而不入历史/不推方案。
  2. `execution.py:509` 改为 `if item.status not in ('maintenance_wait', 'pending'):` 彻底消除暂停态双倍计次；`completions.py:154-156` 当 `item.resume_checkpoint` 或 `item.completed` 非空时严禁调用 `_reset_queue_attempt` 抹除进度与预算。
  3. `loader.py:106-109` 严格限制 `auto_preemptive_soul_cleanup` 仅允许已实现真实库存回执的模式（如 `mode == 'offer'` 且无未实现 `native_scheme`），`soul_capacity.py` 按剩余场次 `min(self.rounds, remaining)` 预测。
- **验收标准**：单测覆盖「50 局刷到第 20 局触发清魂暂停 → 序列化反序列化 → 恢复续刷 30 局 → 最终总场次精确为 50（无双倍计次、无虚假历史）」与「清魂失败进人工挂起后恢复仍从第 21 局续跑且预算完整」。

### `REQ-AB2` [P0] 根治 4 处资产销毁与安全漏洞（毁 6★ 御魂、币种守卫被 OCR 过滤绕过、逢魔付费宝箱、ZIP 炸弹与飞书明文密钥）
- **代码审计证据**：
  1. **绕过星级上限毁 6★**：[`yys/handlers/soul_cleanup.py`](../yys/handlers/soul_cleanup.py) 第 61 行 `(not soul.discarded and soul.stars > config.max_stars)` 放行**任意 `已弃置` 的 5★/6★ 御魂**绕过 `max_stars` 上限，且第 74–75 行未用 `stat_label` 归一化主副属性，三腿 6★ 胚子存在被误奉纳/喂食风险。
  2. **币种守卫被 Maa 层 OCR 正则过滤绕过 + 跨日 pending 绕过 + 勋章误标功勋**：[`yys/ui/screens/guild/guild_activities.py`](../yys/ui/screens/guild/guild_activities.py) 第 31、60 行对 `确认详情` 施加严格行首锚定正则 `CURRENCY`，导致真实弹窗文案 `"确认消耗50勾玉进行捐献"` 在 Maa 层直接被过滤丢弃，Python 层的 [`yys/handlers/guild_daily.py`](../yys/handlers/guild_daily.py) 第 109–114 行永远看不到 `"勾玉"` 而放行扣费！同时第 153 行按 `day` 分键导致跨午夜忽略昨日未核对 `pending`；[`console/web/src/views/AdvancedPreferences.tsx`](../console/web/src/views/AdvancedPreferences.tsx) 第 16 行与 [`console/web/src/utils/safetyLabels.ts`](../console/web/src/utils/safetyLabels.ts) 第 14 行把消耗**勋章**的 `donate_medals` 错标为 `'捐献功勋预算'`/`'捐献功勋'`。
  3. **逢魔付费宝箱守卫过窄**：[`yys/ui/screens/demon_encounter/demon_encounter.py`](../yys/ui/screens/demon_encounter/demon_encounter.py) 第 29–30 行 `付费宝箱` 仅匹配字面 `"50 勾玉"`，[`yys/handlers/demon_encounter.py`](../yys/handlers/demon_encounter.py) 第 185–189 行点击前未在当前帧复核 `not tick.match(UI.付费宝箱)` 且忽略 `.click()` 返回值。
  4. **验签前 ZIP 炸弹 OOM + 飞书密钥明文落盘**：[`yys/pack_format.py`](../yys/pack_format.py) 第 93–97、176–185 行仅信任 ZIP 头声明的 `ZipInfo.file_size`，在 Ed25519 验签前调用无界 `archive.read()`（伪造 `file_size=100` 的 <1 MiB 压缩包可解压出 >1 GiB 触发 OOM）；[`yys/vault.py`](../yys/vault.py) 第 11–12 行 `_SECRET_KEYS` 遗漏飞书 `'verification_token'`，单填该字段时明文写入 `remote-bots.json`。
- **涉及文件**：[`yys/handlers/soul_cleanup.py`](../yys/handlers/soul_cleanup.py)、[`yys/ui/screens/guild/guild_activities.py`](../yys/ui/screens/guild/guild_activities.py)、[`yys/handlers/guild_daily.py`](../yys/handlers/guild_daily.py)、[`console/web/src/views/AdvancedPreferences.tsx`](../console/web/src/views/AdvancedPreferences.tsx)、[`console/web/src/utils/safetyLabels.ts`](../console/web/src/utils/safetyLabels.ts)、[`yys/ui/screens/demon_encounter/demon_encounter.py`](../yys/ui/screens/demon_encounter/demon_encounter.py)、[`yys/handlers/demon_encounter.py`](../yys/handlers/demon_encounter.py)、[`yys/pack_format.py`](../yys/pack_format.py)、[`yys/vault.py`](../yys/vault.py)
- **改造目标**：
  1. `soul_cleanup.py:61` 无条件强制 `soul.stars <= config.max_stars` 并统一经 `stat_label`/`stat_row` 匹配。
  2. 放开 `GuildActivitiesUI.确认详情` 文本采集（确保任何含 `勾玉|魂玉|勋章|金币|觉醒材料` 的弹窗文案 100% 到达 `confirmation()` 守卫）；`guild_daily.py:154` 跨所有日期扫描是否存在 `status == 'pending'`；更正前端 `捐献勋章预算`/`捐献勋章` 标签。
  3. 扩充 `EncounterUI.付费宝箱` 匹配任意数字勾玉/魂玉文案与勾玉图标模板，并在点击帧复检 + 校验 `.click()` 与 `ui.click()`。
  4. `pack_format.py` 改为流式有界读取 `stream.read(limit + 1)` 校验真实解压字节数与总上限；`vault.py` 将 `'verification_token'` 加入 `_SECRET_KEYS`。
- **验收标准**：构造 6★ 已弃置三腿御魂、含 `"确认消耗50勾玉进行捐献"` 弹窗、跨日 pending 记录、非 50 勾玉付费宝箱、伪造 `file_size` 的 ZIP 炸弹、单独保存飞书 `verification_token` 的 6 组对抗单测全部安全拦截。

### `REQ-AB3` [P0] 修复恢复链与设备控制 7 处致命断档（待机唤醒自毁、切号吞标记、`ViewportRecovery`、`team_dialog_guard`、维护 5s 误弃与 MuMu 15 句柄）
- **代码审计与实机实测证据**：
  1. **待机唤醒永久自毁**：[`yys/console/workers/run_loop.py`](../yys/console/workers/run_loop.py) 第 28–31 行在 `power.before_start(device)` 拉起已关机模拟器**之前**先调用 [`yys/console/service.py`](../yys/console/service.py) 第 192–205 行 `_resolve_worker_identity`，离线 ADB 探针回退成 `device.serial` 并**覆写 `devices.json` 里的硬件 `identity`**，紧接着 [`yys/emulator_power.py`](../yys/emulator_power.py) 第 200 行校验 `old['identity'] != device.identity` 必抛 `'设备绑定已改变'` 永久卡死。
  2. **切号吞掉 `recovered_to_home`**：多账号/角色设备在恢复回庭院后，[`yys/guards.py`](../yys/guards.py) 第 236–250 行先执行 [`yys/handlers/account_switch.py`](../yys/handlers/account_switch.py) 第 38 行 `tick.state.pop('recovered_to_home', False)`，把标记消耗殆尽，导致宿主 `BattleHandler`/`OtherworldDemonHandler` 误以为仍在战斗内干等 5 分钟超时。
  3. **`ViewportRecovery` 吞异常并掩盖 `RecoveryGuard` + `None(tick)` 崩溃**：[`yys/viewport_recovery.py`](../yys/viewport_recovery.py) 第 55–58 行把 `LoginVerificationRequired`/`MaintenanceDetected` 误包成 `ViewportRecoveryRequired`（压制二维码通知）；优先级 905 在冷启 180s 期间屏蔽优先级 900 的维护/断线守卫；[`yys/console/workers/execution.py`](../yys/console/workers/execution.py) 第 457–481 行未从前置切号/清魂 `TaskFailedError` 解包 `ViewportRecoveryRequired`/`ResourceExhausted`；[`yys/guards.py`](../yys/guards.py) 第 309–312 行当仅有 `generator` 无 `script` 时会调 `None(tick)` 抛 `TypeError`。
  4. **`team_dialog_guard` 600ms 必崩**：[`yys/guards.py`](../yys/guards.py) 第 406、539–552 行未传 `max_consecutive` 继承默认 `3`，点击后等待 3000ms 消散在第 4 帧（~600ms）即触发 `GuardLoopError` 中断组队/契灵！
  5. **登录二次验证仅第 1 帧检测**：[`yys/guards.py`](../yys/guards.py) 第 224–235 行第 1 帧置 `initial_login_checked=True` 后，运行中途弹出遮挡登录页的渠道 SDK/二维码验证框将永不再检测。
  6. **维护探测 5s 误弃 & 永久配置错误无限重试**：[`yys/game_maintenance.py`](../yys/game_maintenance.py) 第 146–179 行点击重连后下一帧 `disconnected=False`，5 秒一到既不等重连完成也不冷启游戏直接失败；[`yys/console/workers/run_loop.py`](../yys/console/workers/run_loop.py) 第 101–123、150–151 行吞掉已删账号/未审批配置的 `ValueError` 在 `maintenance_wait` 无限每 5 分钟空转。
  7. **实机 MuMu 15 `main_wnd` 十六进制解析失败 + 雷电 FPS 崩溃 + 重启误判 `boot_completed`**：2026-12-10 实测 `MuMuManager.exe info -v 0` 返回 `"main_wnd": "014A0D58"`（无 `0x` 的十六进制串）与 `"render_wnd": "1D100E70"`，[`yys/emulators.py`](../yys/emulators.py) 第 130 行仅查 `window_handle`/`hwnd` 且只认十进制，导致 MuMu 15 `instance.hwnd` 恒为 `0`（最小化/隐藏后 [`yys/window_manager.py`](../yys/window_manager.py) 无法找回窗口）；第 54–65 行 `_ld_fps_option` 调无参 `ldconsole` 遇非零退出码抛错；第 344–362 行 `wait_for_boot` 在 `restart` 刚下发时立刻读到重启前旧系统的 `sys.boot_completed == '1'` 提前返回！
- **涉及文件**：[`yys/console/workers/run_loop.py`](../yys/console/workers/run_loop.py)、[`yys/console/service.py`](../yys/console/service.py)、[`yys/emulator_power.py`](../yys/emulator_power.py)、[`yys/guards.py`](../yys/guards.py)、[`yys/viewport_recovery.py`](../yys/viewport_recovery.py)、[`yys/console/workers/execution.py`](../yys/console/workers/execution.py)、[`yys/game_maintenance.py`](../yys/game_maintenance.py)、[`yys/emulators.py`](../yys/emulators.py)、[`yys/window_manager.py`](../yys/window_manager.py)
- **改造目标**：逐项根治上述 7 处断档（保真既有硬件 `identity` 不被离线 `serial` 覆盖；在 `RecoveryGuard` 中保留/回传 `recovered_to_home`；透传 `LoginVerificationRequired`/`MaintenanceDetected` 并在冷启期间检测维护与断线；解包 `ViewportRecoveryRequired`/`ResourceExhausted` 与判空 `recovery`；为 `team_dialog_guard` 设置合理 `max_consecutive`；周期/未知场景复检 SDK 验证；维护探测累计 `saw_disconnect`/`clicked_login` 延长等待并把静态配置校验错误立即置失败；解析 MuMu 15 `main_wnd`/`render_wnd` 十六进制句柄、容错 `_ld_fps_option` 非零退出、通过 `/proc/sys/kernel/random/boot_id` 变化确认真正重启完成）。
- **验收标准**：7 项缺陷各自配独立回归单测（含实测 MuMu 15 JSON 报文解析单测），全部 100% 通过。

### `REQ-AB4` [P0] 修复 `otherworld_demon` 永久 `pending` 死锁与全注册表一致性漂移
- **代码审计证据**：
  1. [`yys/handlers/otherworld_demon.py`](../yys/handlers/otherworld_demon.py) 第 99–100、147–159 行出战前写入 `otherworld_demon.json` `pending=True`，但 [`yys/pending_journals.py`](../yys/pending_journals.py) 第 10–11 行、[`yys/cli.py`](../yys/cli.py) 第 226 行（还漏了 `soul_cleanup` 与 `courtyard_sweep`）和 [`console/web/src/views/PendingJournals.tsx`](../console/web/src/views/PendingJournals.tsx) 第 14–15 行均未登记 `otherworld_demon`，导致一旦出战异常即**当日永久不可解除死锁**！
  2. `otherworld_demon.py:166-203` `battle()` 在未见过 `准备_检测在战斗场景` 前跳过 `settlement()`（快刷/秒灭/跳帧直接超时留 `pending`）且不处理 `network_resumed_from`；[`yys/ui/screens/demon_encounter/otherworld_demon.py`](../yys/ui/screens/demon_encounter/otherworld_demon.py) 第 24–26 行 `阵容解锁`/`阵容上锁` 复用 `roi=(642, 637, 91, 80)` 与实拍 `队伍预设` `(608, 663, 115, 44)` 重叠；第 99–104 行导航前调用 `finish_home()`、第 138/143/145 行部分完成后丢弃 `Status.COMPLETED`。
  3. **全仓注册表漂移**：
     - [`yys/console/safety.py`](../yys/console/safety.py) 第 48 行存在死键 `'guild_feast.buffs'`，却漏掉 `otherworld_demon`/`event_tower`/`true_orochi`/`yokai_seal`/`six_paths_realms`/`plugins` 的 `.enabled` 及 `weekly_shop.free_refresh` 告警；
     - [`yys/console/plans.py`](../yys/console/plans.py) 第 22–24 行 `STAMINA_TASKS` 漏掉 60 体/局的 `liudao`/`liudao_jue`/`six_paths_realms` 与 `digui`/`bounty`；
     - [`yys/console/arbitration.py`](../yys/console/arbitration.py) 第 8–12 行 P1 漏掉限时 `dark_domain`/`dojo`/`duel`/`bet`，P4 漏掉 `liudao`/`qiling`/`hero_*`/`true_orochi`/`otherworld_demon` 等 13 项长挂副本；
     - [`yys/tasks.py`](../yys/tasks.py) 第 36–40 行 `LIVE_VERIFIED_TASKS` 与 [`yys/console/task_info.py`](../yys/console/task_info.py) `verified` 存在 6 处矛盾（`barrier_card`/`bond`/`share`/`shop`/`yinjie`/`duel`），`delegation` 缺席 `CUT_IN_CANDIDATES`，`TEAM_PRESET_KEYS` 缺 5 项；`daily_goals.py` `WINDOWS`/`GOAL_TASKS` 缺 `digui`/`guild_boss`/`guild_feast`/`courtyard_sweep` 且把默认禁用的 `otherworld_demon` 放进补跑池。
- **涉及文件**：[`yys/handlers/otherworld_demon.py`](../yys/handlers/otherworld_demon.py)、[`yys/ui/screens/demon_encounter/otherworld_demon.py`](../yys/ui/screens/demon_encounter/otherworld_demon.py)、[`yys/pending_journals.py`](../yys/pending_journals.py)、[`yys/cli.py`](../yys/cli.py)、[`console/web/src/views/PendingJournals.tsx`](../console/web/src/views/PendingJournals.tsx)、[`yys/console/safety.py`](../yys/console/safety.py)、[`yys/console/plans.py`](../yys/console/plans.py)、[`yys/console/arbitration.py`](../yys/console/arbitration.py)、[`yys/tasks.py`](../yys/tasks.py)、[`yys/console/task_info.py`](../yys/console/task_info.py)
- **改造目标**：修通 `otherworld_demon` 全量 pending 核对/结算/锁定 ROI/返回状态，并将上述全部注册表一致性规则写入自动化契约测试（防止未来新加任务再度漂移）。
- **验收标准**：`otherworld_demon` pending 核对在 CLI 与前端闭环；注册表一致性契约测试覆盖 `pending_journals`、`safety`、`STAMINA_TASKS`、`arbitration.TIERS`、`LIVE_VERIFIED_TASKS == TASK_INFO.verified` 与 `TEAM_PRESET_KEYS`。

### `REQ-AB5` [P0] 修复 `capture_tour` 违背只读与死锁、`LiveRecorder` 未确认活点破坏测试库、`fixture_promotion` 漏筛与缓存泄漏
- **代码审计证据**：
  1. **`capture_tour` 只读违背与死锁**：[`yys/capture_tour.py`](../yys/capture_tour.py) 第 346–350 行未关闭 `guards.auto_login`（默认 `True`），游戏未在前台时会直接执行 `adb shell monkey` 拉起应用；第 88–109 行回退盲点固定坐标且不拦截 `bounty_invitation`/`SKIN_PROMOTION`（优先级 70 低于各菜单）/购买弹窗；第 207、225、293 行 `TimeoutError` 后不重置 `waiting_after_input`/`waiting_for_dock`，导致后续所有页面连环超时；缺 `Scene.SHRINE` 稳帧区；[`yys/console/tour_api.py`](../yys/console/tour_api.py) 第 42–54 行缺少独占锁、`validate_adb_path`、空目录清理与审计记录。
  2. **`LiveRecorder` 风险与破坏回归库**：[`console/web/src/views/LiveRecorder.tsx`](../console/web/src/views/LiveRecorder.tsx) 第 76–82 行任意 `onPointerUp`（含拖拽/滑动）直接发送未确认、未审计（漏 [`yys/console/audit_log.py`](../yys/console/audit_log.py)）的实机点击；第 17 行漏了 `entry_title`/`limit`/`fatigue`/`preset_entry` 4 个角色（导致录 `entry` 必无法导出活动包！）；[`yys/console/recorder.py`](../yys/console/recorder.py) 第 260–281 行 `target='repository'` 写入非法 `"scene": "<slug>"` 到 `tests/fixtures/live/` 直接破坏 `regression_harness.py`！第 188–203 行 `send=False` 在动态界面必超时烧额度，并发刷图会在点击游戏**后**抛 `ValueError` 锁死幂等 token。
  3. **`fixture_promotion` 与 `promote_fixture` 缺陷**：[`yys/fixture_promotion.py`](../yys/fixture_promotion.py) 第 57–58 行隐藏最需要标注的 `'mismatch'` 帧，第 198–221 行忽略 `visible_underlays`、跳过部分重叠裁剪反例、2100 帧不调 `clear_cache()`，第 154–164 行输出路径与 `SCREENS[group].FIXTURES` 不一致；[`tools/promote_fixture.py`](../tools/promote_fixture.py) 第 31–52 行放行 `--scene ""` 且非原子覆盖。
- **涉及文件**：[`yys/capture_tour.py`](../yys/capture_tour.py)、[`yys/console/tour_api.py`](../yys/console/tour_api.py)、[`yys/console/recorder.py`](../yys/console/recorder.py)、[`yys/console/audit_log.py`](../yys/console/audit_log.py)、[`console/web/src/views/LiveRecorder.tsx`](../console/web/src/views/LiveRecorder.tsx)、[`yys/fixture_promotion.py`](../yys/fixture_promotion.py)、[`tools/promote_fixture.py`](../tools/promote_fixture.py)
- **改造目标**：`capture_tour` 强制 `auto_login=False`/零盲点/弹窗硬拦截/超时重置状态/独占锁+审计；`LiveRecorder` 增拖拽阈值+活点二次确认+审计+补齐 12 角色+`send=False` 免稳帧+并发抓帧重试+草稿导出隔离至 `.maaplus/recordings/` 或 `tests/fixtures/drafts/`；`fixture_promotion` 纳入 `'mismatch'`、`visible_underlays`、复用 `RegionalTick`、逐样本 `clear_cache()` 并按规范目录写入。
- **验收标准**：离线与前端测试覆盖上述全部边界（含 `capture_tour` 遇悬赏/促销弹窗立即中止不乱点、`LiveRecorder` 拖拽不误发点击与 `entry+entry_title` 导出通过、`regression_harness` 零污染）。

---

## Track AC：2026 探索子副本二轮实机巡检 P0/P1 紧急校准

### `REQ-AC1` [P0] 实机 2026 `英杰试炼` 定位器完全修复（消除 `鬼兵演武` 误点左下空地与 `兵藏秘境` 漏检）+ 多英杰适配
- **实机复现证据**（2026-12-10 `YYS-001` 实拍 `w5_hero_real.png` + 原生 MaaFW 实测）：
  - `Scene.HERO_TRIAL` 命中，但 [`yys/ui/screens/hero/hero_selection.py`](../yys/ui/screens/hero/hero_selection.py) 中 `英杰技能本_鬼兵演武副本` 与 `英杰经验本_鬼兵演武副本` **双双误中 `(27, 662, 30, 31)`（左下角 `源氏补给` 旁空白墙角！）**，而真实 `鬼兵演武（经验）` 竖匾位于 `x≈110, y≈380`；
  - `英杰技能本_传承试炼副本` 与 `英杰经验本_传承试炼副本`（真实界面为右侧 `兵藏秘境（技能）` `x≈1100, y≈380`）**100% 漏检**！同时 `hero_skill_upgrade.技能卡名称` 在大厅页误命中 `'鬼兵演武'`；
  - 2026 界面左上角新增 **多英杰切换头像钮 `↻`**（`(75, 145)`），用于切换源赖光/新英杰。
- **涉及文件**：[`yys/ui/screens/hero/hero_selection.py`](../yys/ui/screens/hero/hero_selection.py)、[`yys/handlers/hero_experience.py`](../yys/handlers/hero_experience.py)、[`yys/handlers/hero_skill.py`](../yys/handlers/hero_skill.py)、`tests/fixtures/live/hero_trial/`
- **改造目标**：基于真实 1280×720 实拍重构 `hero_selection` 定位器（紧凑 ROI + `鬼兵演武`/`兵藏秘境` 模板与竖排 OCR 双校验），消除 `hero_skill_upgrade` 在大厅的跨屏误报，并在配置中支持目标英杰核对与安全切换。
- **验收标准**：实拍 `英杰试炼` 整屏纳管 Fixture，点击目标精确落在 `鬼兵演武` / `兵藏秘境` 竖匾中心（0 误点 `(27, 662)`），离线与原生回归 0 碰撞。

### `REQ-AC2` [P0] 实机 2026 `妖气探索` 6 卡大厅全链路重构 + `秘闻副本` 每周竞速弹窗拦截与 2026 新秘闻补全
- **实机复现证据**（2026-12-10 实拍 `w5_yokai_seal.png`、`w5_secret.png`、`w5_digui.png`）：
  1. **`妖气探索` 彻底替代旧 `妖气封印`**：探索主界面旧 `探索_妖气封印` 100% 漏检；真实入口为探索底栏 **`妖气探索`**（`(765, 655)`），进入后为全新 6 卡大厅（**`经验妖怪 剩余挑战次数: 2/2`**、**`金币妖怪 2/2`**、**`石距副本 2/2`**、**`愤怒的石距 周六~周日开放`**、**`守护历练`**、**`式神碎片`**）。当前实测 `Detected scene: None`，[`yys/ui/screens/team/yokai_seal.py`](../yys/ui/screens/team/yokai_seal.py) 的 `队伍列表`/`操作` 误中 `'愤怒的石距'`，全部退出/目标定位器漏检。
  2. **`秘闻副本` 每周开屏弹窗阻断**：进入秘闻时弹出全屏 **`秘闻挑战开启 · 竞速`**（或百战）横幅遮罩，但 `navigator.detect()` 仍误判为 `Scene.SECRET_SELECT`，[`yys/ui/screens/secret/secret_selection.py`](../yys/ui/screens/secret/secret_selection.py) 穿透遮罩命中 `进入秘闻` 与 `花赠我心人`（实则第一次点击只会关掉遮罩而非进本！）；此外实拍显示 2025–2026 新秘闻（`棺中奇梦`、`汪道伏魔`、`溯问鲤踪`、`幽幡引魄`、`花赠我心人`、`蚀樱之羽`、`且试新妆`）需补全至 [`yys/dungeon_choices.py`](../yys/dungeon_choices.py) `SECRET_CHOICES`。
- **涉及文件**：[`yys/ui/screens/team/yokai_seal.py`](../yys/ui/screens/team/yokai_seal.py)、[`yys/handlers/yokai_seal.py`](../yys/handlers/yokai_seal.py)、[`yys/ui/screens/courtyard/explore.py`](../yys/ui/screens/courtyard/explore.py)、[`yys/ui/screens/secret/secret_selection.py`](../yys/ui/screens/secret/secret_selection.py)、[`yys/handlers/secret.py`](../yys/handlers/secret.py)、[`yys/dungeon_choices.py`](../yys/dungeon_choices.py)、[`yys/routes.py`](../yys/routes.py)
- **改造目标**：
  1. 校准探索底栏 `妖气探索` 入口与 `Scene.YOKAI_SEAL`（6 卡大厅）真实定位器，支持按配置选择 `经验妖怪`/`金币妖怪`/`石距副本`/`愤怒的石距`/`式神碎片` 并读取各卡 `剩余挑战次数: N/2`（0 次安全跳过）。
  2. 为 `秘闻副本` 新增 `秘闻挑战开启` 弹窗检测与安全消散路由（未消散前严禁判为可点击 `SECRET_SELECT`），补全 2026 全部新秘闻名称。
- **验收标准**：实拍 `妖气探索`、`秘闻竞速弹窗`、`秘闻洁净列表` 全部入库 Fixture，弹窗被准确识别消散、6 卡余次准确解析且全库 0 误报。

### `REQ-AC3` [P0] 实机 `寮突` 全新棋盘误报 `寮突失败` 修复 + 探索底栏动态 `新` 绿标防遮挡 + `地域鬼王` 跑马灯与感叹号误报修复
- **实机复现证据**（2026-12-10 实拍 `w5_raid_guild.png`、`w5_back1.png`、`w5_cy_end.png`、`w5_digui_real.png`、`w5_hero.png`）：
  1. 在 `突破进度 0.00%` 全未攻打的 `寮突` 实拍图上，[`yys/ui/screens/raid/guild_board.py`](../yys/ui/screens/raid/guild_board.py) 误报 **`寮突失败@(782, 620, 14, 28)`**（命中最右下格子底边勋章纹理）！
  2. 探索底栏 `英杰试炼`/`六道之门`/`契灵之境` 图标右上角会动态闪现绿色 **`新`** 角标（对比同屏间隔 10 秒两帧），威胁全图标模板稳定性；同时地图红旗飘过顶栏 `3871` 背景时导致 `挑战券` OCR 偶发漏读。
  3. 在 `地域鬼王` 实拍图上，[`yys/ui/screens/digui/digui_filter.py`](../yys/ui/screens/digui/digui_filter.py) 的 `今日挑战` **误中顶部标题旁 `!` 图标 `(755, 25)`**（真实按钮在左下角 `(70, 410)`！）；[`yys/ui/screens/digui/digui_challenge.py`](../yys/ui/screens/digui/digui_challenge.py) 的 `地点标题` 在纯地图页把顶部全服抽卡跑马灯 `"欧皇降临!..."` 误识别成 **`'临!'@(113, 32, 450, 74)`**！且默认展开右侧 `热门` 抽屉，单点左上角返回会先收抽屉而非退回探索。
- **涉及文件**：[`yys/ui/screens/raid/guild_board.py`](../yys/ui/screens/raid/guild_board.py)、[`yys/ui/screens/courtyard/explore.py`](../yys/ui/screens/courtyard/explore.py)、[`yys/ui/screens/digui/digui_filter.py`](../yys/ui/screens/digui/digui_filter.py)、[`yys/ui/screens/digui/digui_challenge.py`](../yys/ui/screens/digui/digui_challenge.py)、[`yys/handlers/digui.py`](../yys/handlers/digui.py)、[`yys/routes.py`](../yys/routes.py)
- **改造目标**：收紧 `guild_board.寮突失败` 模板阈值/区域与卡槽对齐校验（严守 0% 棋盘零误报）；为探索底栏入口采用避开右上 `新` 角标的中心裁切模板+下方文字 OCR 回退，并为顶栏钱包 OCR 加多帧/对比度兜底；收紧 `digui_filter.今日挑战` 至左下角真实 ROI、为 `digui_challenge.地点标题` 加上挑战弹窗前置锚点避开顶部跑马灯、完善 `地域鬼王` 收抽屉再退回探索的可靠路由。
- **验收标准**：全部 5 张实拍（0% 寮突、带 `新` 标探索、红旗背景探索、地鬼展开抽屉、带跑马灯地鬼地图）进入 Fixture 回归，上述误报全部归零。

### `REQ-AC4` [P1] 实机 `契灵之境` 空槽 `+` 误读 `'X'` 与五倍/自动校准 + `telemetry.py` 体力斜杠修复 + `Scene.TOWN` 备用皮肤锚点修复
- **实机与代码审计证据**：
  1. 实拍 `w5_qiling.png` 显示 2026 `契灵之境` 顶栏为 `鸣契石 0/200`、`探查券 1/30`、`体力 3.9万`，底栏含 `阵容(锁)`、`五倍`、`自动`、`探查 ×6`；但 [`yys/ui/screens/qiling/qiling_map.py`](../yys/ui/screens/qiling/qiling_map.py) 将第 1 个空槽的 `+` 误读为 **`qiling_count_0='X'@(226, 527)`**，且 `qiling_empty_1`/`qiling_empty_3`/`当前地域` 漏检。
  2. [`yys/telemetry.py`](../yys/telemetry.py) 第 70 行拒绝除 `突破券` 外所有带斜杠数值，导致低体力账号 `85/100` 读出 `None`；第 74 行在 OCR 漏字 `"万"` 把 `"1.0万"` 读成 `"1.0"` 时错当成 `1`；第 128–139 行 `勋章`/`金币` 漏进批量 OCR；第 231 行把 `guild_feast` 计入 `battle_keys`。
  3. [`yys/routes.py`](../yys/routes.py) 第 571 行 `Scene.TOWN` 的 `anchors` 遗漏 `TownUI.庭院路标文字`/`百鬼夜行招牌`/`活动灯笼`，导致多皮肤町中回退逻辑沦为死代码。
- **涉及文件**：[`yys/ui/screens/qiling/qiling_map.py`](../yys/ui/screens/qiling/qiling_map.py)、[`yys/handlers/qiling.py`](../yys/handlers/qiling.py)、[`yys/handlers/investigation.py`](../yys/handlers/investigation.py)、[`yys/telemetry.py`](../yys/telemetry.py)、[`yys/routes.py`](../yys/routes.py)、[`yys/ui/screens/courtyard/town.py`](../yys/ui/screens/courtyard/town.py)
- **改造目标**：校准 `qiling_map` 空槽 `+` 与 `×N` 模板/正则区分（绝不把 `+` 读成 `'X'`）、补齐 `鸣契石`/`探查券` 遥测与 `五倍`/`自动` 探查配置支持；修复 `telemetry.py` 4 处解析/统计缺陷；补齐 `Scene.TOWN` 全部回退锚点。
- **验收标准**：实拍 `契灵之境`、`85/100` 体力、`"1.0"` 截断 OCR、无模板命中仅文字命中的备用町中皮肤全部通过单测与原生回归。

---

## Track AD：Wave 4 前端视图交互、Bot/MCP/诊断、Handler 断层与发布打包修复

### `REQ-AD1` [P1] 修复控制台 4 大视图交互与接线缺陷（`StudioView`、`AdvancedPreferences`、`CaptureTourReview`、`EmulatorCenter`）
- **代码审计证据**：
  1. [`console/web/src/views/StudioView.tsx`](../console/web/src/views/StudioView.tsx) 第 24 行写死仅 3 个庭院标签，**缺失全部 6 项 Wave 4 町中/结界皮肤标点**（`庭院`/`百鬼夜行`/`斗技`/`町中武馆`/`结界卡`/`式神育成`）；第 46 行未判 `shot.captured` 导致 `tick_busy` 下存脏时间戳；`imageReady` 未随 `stamp` 重置；多账号设备初始发空 `account_id=` 报 400；[`yys/ui/skin_calibration.py`](../yys/ui/skin_calibration.py) 在 [`yys/console/studio_tools.py`](../yys/console/studio_tools.py) 改写后未清缓存（且第 166 行未判 `hit` 空值）。
  2. [`console/web/src/views/AdvancedPreferences.tsx`](../console/web/src/views/AdvancedPreferences.tsx) 第 48 行在将 `soul_cleanup.batch_mode` 从 `'native'` 切回 `'legacy'` 时隐藏但不清空 `native_filters`/`native_scheme`，导致用户**被永久卡在保存校验报错**；漏接 `courtyard_sweep` 整节、`guild_daily.inspect_slacking_rewards` 与 `demon_encounter.boss_join_until`；`ListField` 仅 `onBlur` 提交，回车提交丢改；数字框无 `min`/`max`。
  3. [`console/web/src/views/CaptureTourReview.tsx`](../console/web/src/views/CaptureTourReview.tsx) 第 89 行裸 `fetch` 缺 `credentials: 'same-origin'` 与非 JSON 5xx 容错、`toValues` 将尾逗号变 `0`/无整数校验、新巡游后不切选中批次、`busy` 期间未锁控件与 SVG 拖拽、点「运行只读巡游」无确认框且不渲染 `roi` 虚线框。
  4. [`console/web/src/views/EmulatorCenter.tsx`](../console/web/src/views/EmulatorCenter.tsx) 第 40 行裸比 `serial === instance.address` 在 ADB 别名下允许重复注册同一模拟器；[`yys/console/routes_devices.py`](../yys/console/routes_devices.py) 第 52–62 行 `launch_emulator` 缺 `_lifecycle_lock`；破坏性确认弹窗在请求结束前提前关闭；「隐藏窗口」错用红色破坏按钮；[`yys/console/studio_devices.py`](../yys/console/studio_devices.py) 第 30–37 行跨账号日历冲突仅检同 1 分钟整桶，漏检 19:00 与 19:05 重叠。
- **涉及文件**：[`console/web/src/views/StudioView.tsx`](../console/web/src/views/StudioView.tsx)、[`console/web/src/views/AdvancedPreferences.tsx`](../console/web/src/views/AdvancedPreferences.tsx)、[`console/web/src/views/CaptureTourReview.tsx`](../console/web/src/views/CaptureTourReview.tsx)、[`console/web/src/views/EmulatorCenter.tsx`](../console/web/src/views/EmulatorCenter.tsx)、[`yys/ui/skin_calibration.py`](../yys/ui/skin_calibration.py)、[`yys/console/studio_tools.py`](../yys/console/studio_tools.py)、[`yys/console/studio_devices.py`](../yys/console/studio_devices.py)、[`yys/console/routes_devices.py`](../yys/console/routes_devices.py)
- **改造目标**：逐项修复上述 4 个前端视图与对应后端 API 缺陷。
- **验收标准**：Vitest 覆盖所有状态切换与表单校验，并在真实 Chromium 桌面浅/深色与手机视口逐页实操截图验收。

### `REQ-AD2` [P1] 修复 `RemoteBots` / `RemoteFrames` / `MCP` / `doctor` 并发与协议缺陷
- **代码审计与实机复现证据**：
  1. [`yys/remote_bot.py`](../yys/remote_bot.py) 第 351–353、403–407 行热重载禁→启竞态会永久杀死已启用 Bot 线程；第 127–136 行 `_claim()` 先写内存再 `flush()`，磁盘瞬时出错会永久丢弃平台重试；第 388–399 行退避 `delay` 稳定运行数小时后永不复位。
  2. [`yys/console/remote_frames.py`](../yys/console/remote_frames.py) 第 48 行未优先传 `use_task_frame=True`，任务运行中触发 `tick_busy` 反而回传旧图并节流 3 秒。
  3. [`yys/console/mcp_api.py`](../yys/console/mcp_api.py) 第 83–84 行 `_smoke` 跳过 `device.adb_path` 与 `validate_adb_path`；第 97–104 行 `_enqueue`（共用 Bot `/run`）漏传 `safe_mode` 与切号字段审批；第 153–161 行未捕获 `sqlite3.Error` 返 500；[`yys/mcp_server.py`](../yys/mcp_server.py) 第 186–188、223 行遇到 `"params": null`/`"arguments": null` 误报 `-32602`，无 `config.toml` 时 `run_doctor` 错检安装包目录而非工作区。
  4. [`yys/console/recorder_api.py`](../yys/console/recorder_api.py) 第 40–44、75–80 行把 404/409/429 全折叠为 400 且 `Content-Disposition` 拼接原始 `name`；[`yys/health_monitor.py`](../yys/health_monitor.py) 第 142–179 行持锁执行阻塞 WAL `TRUNCATE` 且未捕获 `OSError`。
  5. [`yys/doctor.py`](../yys/doctor.py)（实测 `yys doctor --device 127.0.0.1:16384`）：指定 `--device` 时仍全量打印其他无关设备的 25 条预设告警且按未归一 `serial` 错打其他设备渲染历史；第 213–220 行 `adapter.graphics()` 无 `OSError` 保护。
- **涉及文件**：[`yys/remote_bot.py`](../yys/remote_bot.py)、[`yys/console/remote_frames.py`](../yys/console/remote_frames.py)、[`yys/console/mcp_api.py`](../yys/console/mcp_api.py)、[`yys/mcp_server.py`](../yys/mcp_server.py)、[`yys/console/recorder_api.py`](../yys/console/recorder_api.py)、[`yys/health_monitor.py`](../yys/health_monitor.py)、[`yys/doctor.py`](../yys/doctor.py)
- **改造目标**：逐项修复上述并发、协议、安全校验与 `doctor --device` 设备聚焦过滤缺陷。
- **验收标准**：新增针对每项缺陷的并发/协议单测；实机 `yys doctor --device 127.0.0.1:16384` 仅聚焦输出当前目标设备的预设体检与渲染历史。

### `REQ-AD3` [P1] 修复 Wave 4 剩余业务 Handler 断层与逢魔 `2/2` 双首领独立预设支持
- **代码审计证据**：
  1. [`yys/handlers/delegation.py`](../yys/handlers/delegation.py) 第 57–60、225–228、357、380、391 行：滚屏顶边半截任务卡引发整页崩溃；[`yys/ui/screens/exploration/delegation.py`](../yys/ui/screens/exploration/delegation.py) 第 87–92 行 `delegation_page` 误把详情/选人/剧情子页当主页致入口卡死；`modern=True` 时 `response()` 仍读旧 `stamina_cost()`；发车前缺持久化 pending 账本。
  2. [`yys/handlers/soul_cleanup.py`](../yys/handlers/soul_cleanup.py) 第 145–166、232–294 行：`native_offer` 未先切换至 `"已弃置"` 页签导致 30s 超时跳过，遇首位槽位不符直接中止整批而非跳过该格，未处理 `soul_discard_confirm`，早退全部滞留御魂页不回庭院；[`yys/ui/screens/inventory/soul_inventory.py`](../yys/ui/screens/inventory/soul_inventory.py) 依赖 OCR 把星级图标误读为 `'9'` 极度脆弱。
  3. [`yys/handlers/shrine_return.py`](../yys/handlers/shrine_return.py) 第 92–116 行仅认 `全部筛选` 图标（上次留选其他稀有度必超时），早退不回庭院，卡点漏点白等 60s 抛错；[`yys/handlers/courtyard_sweep.py`](../yys/handlers/courtyard_sweep.py) 第 118 行早退滞留 `COURTYARD_AGENCY`。
  4. [`yys/handlers/guild_daily.py`](../yys/handlers/guild_daily.py) 第 61–90、168–178 行：`offer()` 与实拍 Wave 4 `GUILD_WISH`（`发布心愿` + 头像行）完全不兼容；寮侧边栏折叠时 `inspect_slacking()` 无展开逻辑必超时；`slacking.py:17` 不兼容全角 `／`。
  5. [`yys/handlers/demon_encounter.py`](../yys/handlers/demon_encounter.py) 第 50–52、126–144、180 行：`UI.首领` 与 `UI.集结列表` ROI 重叠；未稳帧即判 `automatic=True` 干等 4 分钟；首领备战房无退回路由；事件弹窗打怪误开 `switch_buffs`；[`yys/demon_routing.py`](../yys/demon_routing.py) 第 29–44 行 `dismiss_unlock_banner` 点 1 次即永禁重试、`leave_otherworld` `InputGate` 永不复位；**且当前逢魔仅打 1 个首领，未利用 2026 `今日挑战次数: 2/2`（例如极+普通各 1 次）与分开的 `extreme_weekday_presets` / `normal_weekday_presets`**！
- **涉及文件**：[`yys/handlers/delegation.py`](../yys/handlers/delegation.py)、[`yys/ui/screens/exploration/delegation.py`](../yys/ui/screens/exploration/delegation.py)、[`yys/handlers/soul_cleanup.py`](../yys/handlers/soul_cleanup.py)、[`yys/handlers/shrine_return.py`](../yys/handlers/shrine_return.py)、[`yys/handlers/courtyard_sweep.py`](../yys/handlers/courtyard_sweep.py)、[`yys/handlers/guild_daily.py`](../yys/handlers/guild_daily.py)、[`yys/ui/screens/guild/guild.py`](../yys/ui/screens/guild/guild.py)、[`yys/ui/screens/guild/slacking.py`](../yys/ui/screens/guild/slacking.py)、[`yys/handlers/demon_encounter.py`](../yys/handlers/demon_encounter.py)、[`yys/demon_routing.py`](../yys/demon_routing.py)、[`yys/frame_stability.py`](../yys/frame_stability.py)
- **改造目标**：逐项修补上述 5 组 Handler 断层与 [`yys/frame_stability.py`](../yys/frame_stability.py) 瞬时 `None` 复位/不可中断睡眠问题，并为 `demon_encounter` 补全 `2/2` 双首领循环、极/普通独立周预设与满车自动换车重试。
- **验收标准**：全部 Handler 边界回放单测通过（含早退 100% 归位庭院、逢魔 `2/2` 极+普通连打切换独立预设、委派半截卡安全跳过、奉纳自动切 `已弃置`）。

### `REQ-AD4` [P1] 修复发布打包与社区包闭环（便携包补 Bots、真正发布 GitHub Release + 验签更新、归档隔离与 `skin`/`souls` 包接线）
- **代码审计证据**：
  1. [`tools/release/portable.ps1`](../tools/release/portable.ps1) 第 31 行遗漏 `--extra bots`，导致 Windows 便携包/安装程序中的飞书与钉钉 Bot 必然缺失依赖。
  2. [`.github/workflows/release.yml`](../.github/workflows/release.yml) 仅上传 workflow artifact 从未真正发布 GitHub Release，导致 [`yys/version_info.py`](../yys/version_info.py) 检查更新恒 404，且无内置验签下载更新流程。
  3. [`yys/pack_format.py`](../yys/pack_format.py) 第 310–366 行与 [`yys/console/pack_api.py`](../yys/console/pack_api.py) 第 25–34 行：任一已装 `.yyspack` 归档损坏/被杀软删除即导致 `/api/packs` 整页 400 且无法预览/重装替换；旧归档永不清理；`schema_version` 误放行 `True`；已支持的 `skin`/`souls` 包从未在 [`yys/ui/skin_calibration.py`](../yys/ui/skin_calibration.py) / [`yys/soul_scoring.py`](../yys/soul_scoring.py) 运行时生效。
- **涉及文件**：[`tools/release/portable.ps1`](../tools/release/portable.ps1)、[`.github/workflows/release.yml`](../.github/workflows/release.yml)、[`yys/version_info.py`](../yys/version_info.py)、[`yys/pack_format.py`](../yys/pack_format.py)、[`yys/console/pack_api.py`](../yys/console/pack_api.py)、[`yys/ui/skin_calibration.py`](../yys/ui/skin_calibration.py)、[`yys/soul_scoring.py`](../yys/soul_scoring.py)
- **改造目标**：`portable.ps1` 补齐 `--extra bots` 与版本一致性校验；`release.yml` 补全带 SHA-256 清单与签名的 GitHub Release 发布步骤，并在 `version_info.py` 增加只读校验指引/受控更新包核验；`pack_format` 实现逐包故障隔离、过期归档自动回收、`type(...) is int` 校验，并将已授权的 `skin`/`souls` 社区包正式接入运行时加载链。
- **验收标准**：模拟损坏归档单测不阻断 `/api/packs` 与重装回滚；安装 `skin`/`souls` 包后运行时正确读取新皮肤坐标与评分集；打包脚本静态与干跑校验通过。

---

## Track AE：高价值玩法闭环与核心防风控突破

### `REQ-AE1` [P1] 落地防风控拟人化引擎 `yys/humanization.py`（补齐 `REQ-O2` 0% 空白）
- **现状痛点**：自 Wave 2 起 `REQ-O2` 仅落地了固定时段与日挂机上限，核心防风控模块 `yys/humanization.py` **至今 0% 实现**——当前仍是均匀框内点击、固定步数滑动与整秒定时触发，对多开/长挂账号风险最高且 **100% 可离线落地**。
- **涉及文件**：新建 `yys/humanization.py`、[`yys/steps.py`](../yys/steps.py)、[`yys/console/scheduler.py`](../yys/console/scheduler.py)、[`yys/settings/base.py`](../yys/settings/base.py)、[`console/web/src/views/SettingsView.tsx`](../console/web/src/views/SettingsView.tsx)
- **改造目标**：
  1. 实现可开关、可配置强度（`off` / `subtle` / `standard`）的确定性种子可复测拟人化层：
     - **截断二维高斯点击**（带会话级微小偏移漂移，100% 落在目标安全框内）；
     - **费茨定律（Fitts's Law）自适应耗时 + 三阶贝塞尔微抖滑动**；
     - **长挂疲劳节律**：连续高强度挂机 N 分钟后自动引入微小节奏波动与偶发 3–12 秒自然停顿（绝不破坏战斗内超时）；
     - **定时任务随机抖动（`±N min`）与夜间宵禁窗**（可与 `REQ-T2` 截止窗联动确保抖动绝不越界）。
- **验收标准**：统计分布与 PBT 不变量单测证明 10,000 次采样点 100% 落在安全点击框内、非均匀高斯分布显著、滑动曲线平滑连续、定时抖动绝不突破 `window_end_hhmm`，且在 `off` 模式下零开销。

### `REQ-AE2` [P1] 逢魔密信全量题库扩容（`12 → 500+` 题）+ 9 个纯 OCR 界面实机校准冲刺（覆盖率 ≥60%）
- **现状痛点**：[`yys/data/demon_quiz.json`](../yys/data/demon_quiz.json) 至今仅 12 题（实机约 97% 漏答率）；全仓仍有 **9 个纯 OCR 零模板画面**（`event_tower`、`kirin_challenge`、`true_orochi`、`specialty_shop`、`six_paths_realm`、`bet_selection`、`confirmation_dialog`、`qiling_compass_exchange`、`yinjie_result`）与 180/259 画面缺 Fixture（当前覆盖率仅 30.5% 画面 / 45.5% 场景，距离 `REQ-M5` ≥60% 差距大）。
- **涉及文件**：[`yys/data/demon_quiz.json`](../yys/data/demon_quiz.json)、[`yys/demon_quiz.py`](../yys/demon_quiz.py)、`yys/ui/screens/**`、`tests/fixtures/live/**`
- **改造目标**：
  1. 离线整理并核验 **500+ 条 2016–2026 阴阳师逢魔密信标准题库**写入 `demon_quiz.json`（含 OCR 常见错别字容错单测与 `.yyspack` 题库构建脚本）。
  2. 借助修好后的 `yys capture-tour`（`REQ-AB5`）+ Studio 防碰撞晋升，系统替换上述 9 个纯 OCR 界面的宽屏占位定位器并批量补充实机整屏 Fixture，将有 Fixture 画面与场景覆盖率双双推过 **`≥60%`**，同时推进 `REQ-M3`/`REQ-M4`/`REQ-M5` 收口。
- **验收标准**：`demon_quiz.json` 达 ≥500 条去重有效问答且模糊匹配准确率 ≥98%；纯 OCR 无 Fixture 业务画面清零；`regression_harness` 6 种扰动 0 误判且未知场景 p95 继续 `< 20ms`。

### `REQ-AE3` [P1] 庭院/神龛/摸鱼「真写入」闭环 + 师徒/协同对弈 + 道馆馆主与狭间 + 结界寄养整点抢高星坑
- **现状痛点**：Wave 3–4 的 `shrine_return`（仅预览 1 张 R 卡取消）、`courtyard_sweep`（宠物/地藏像/免费纸人无领取）、`guild_daily` 摸鱼（仅只读查看）均未完成受控真写入；`mentor.py` 与 `coop_chess.py` 仍未创建；[`yys/handlers/dojo.py`](../yys/handlers/dojo.py) 第 35 行遇 `馆主` 直接停机且不能从神社自动进馆；[`yys/handlers/dark_domain.py`](../yys/handlers/dark_domain.py) 0/5 实拍 Fixture；[`yys/handlers/foster.py`](../yys/handlers/foster.py) 仅被动到期补寄，缺少整点抢 6★ 太鼓/斗鱼坑能力。
- **涉及文件**：[`yys/handlers/shrine_return.py`](../yys/handlers/shrine_return.py)、[`yys/handlers/courtyard_sweep.py`](../yys/handlers/courtyard_sweep.py)、[`yys/handlers/guild_daily.py`](../yys/handlers/guild_daily.py)、新建 `yys/handlers/mentor.py`、新建 `yys/handlers/coop_chess.py`、[`yys/handlers/dojo.py`](../yys/handlers/dojo.py)、[`yys/handlers/dark_domain.py`](../yys/handlers/dark_domain.py)、[`yys/handlers/foster.py`](../yys/handlers/foster.py)、[`yys/console/squad.py`](../yys/console/squad.py)
- **改造目标**：
  1. 在 `safety.py` + `pending_journals` 双重审批保护下，补齐：**神龛真实批量返魂提交**（硬编码 `UR`/`SP`/`SSR`/锁定/非 1 级 0% 误选）、**庭院宠物领礼/地藏像/免费纸人真实领取**、**阴阳寮摸鱼行动周奖存储/领取**、以及 **`mentor`（师徒守护）与 `coop_chess`（协同对弈）**完整处理器（直接推动 `REQ-V3`/`REQ-V4`/`REQ-Z2` 全部收口）。
  2. 升级 `dojo.py` 支持从神社自动进入道馆并**继续挑战馆主**（可配馆主独立预设），补齐 `dark_domain` 5 屏实拍校准与自动进入。
  3. 升级 `foster.py` 支持 **整点/半点前 20 秒精准唤醒蹲 6★ 太鼓/斗鱼高星坑** + **好友结界卡星级滚动画像**（自动统计好友出高星卡频次动态优排 `trusted_friends`）+ **`SquadCoordinator` 小号插卡 → 大号秒蹲联动**。
- **验收标准**：全部新增真写入路径有 `dry_run` + `safety.py` + `pending_journals` + PBT 资产不变量单测；道馆馆主、整点抢坑与好友画像离线回放通过。

### `REQ-AE4` [P2] 御魂实机视觉解析与自动赌胚强化闭环 + 斗技名仕+ 实时 BP 接线
- **现状痛点**：[`yys/soul_scoring.py`](../yys/soul_scoring.py)（`REQ-O3`）与 [`yys/duel_bp.py`](../yys/duel_bp.py)（`REQ-O4`）目前仅停留在离线 JSON CLI，尚未接入真实游戏画面与实机 Handler。
- **涉及文件**：[`yys/soul_scoring.py`](../yys/soul_scoring.py)、新建 `yys/handlers/soul_enhance.py`、[`yys/duel_bp.py`](../yys/duel_bp.py)、[`yys/handlers/duel.py`](../yys/handlers/duel.py)、[`yys/console/safety.py`](../yys/console/safety.py)
- **改造目标**：
  1. 构建实拍校准的 **`SoulDetailReader`**（精准解析御魂详情面板：套装、星级、槽位、主属性、4 条副属性及强化等级），支持两种高价值自动化（均受显式授权与金币/狗粮预算硬上限保护）：
     - **刷本后自动锁好胚**：自动锁定 6★ 满腿速度/暴击/爆伤/指定主属性坯子；
     - **阶梯赌胚强化（`+3/+6/+9/+12/+15`）**：逐档强化并调用 `soul_scoring` 复评，歪属性立即停损标记弃置，达标自动锁定，严禁动用 `方案中`/已锁定/超过金币预算的御魂。
  2. 将 `duel_bp.py` 的名仕+ Ban/Pick 选阵与战内集火/标记策略接入实机 [`yys/handlers/duel.py`](../yys/handlers/duel.py)（缺实拍帧时安全回退现有常规自动斗技）。
- **验收标准**：基于实拍御魂详情帧验证 `SoulDetailReader` 字段解析准确率 ≥98%；赌胚强化回放覆盖命中停损、达标上锁、预算触顶中止 3 种路径；斗技 BP 接线离线回放通过。

---

## Track AF：工程质量门禁、巨石再拆分、寮管理官与跨机集群

### `REQ-AF1` [P1] CI 静态门禁全面实装 + 15 个超 600 行巨石再拆分 + 前端单测补齐与 `README` 同步
- **现状痛点**：[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) 第 22–23 行 `ruff` 仅开 4 条语法规则、`pyright` 仅覆盖 **4/227 文件（1.8%）**且无 `--cov` 与 `soak` 门禁；Wave 4 后有 **15 个核心 Python 文件超过 600 行**（含 `exploration.py` 1215、`routes.py` 1025、`liudao.py` 941、`notifications.py` 940、`tasks.py` 928、`backup.py` 873、`scheduler.py` 777、`steps.py` 777、`task_runtime.py` 703 等）以及 [`console/web/src/styles.css`](../console/web/src/styles.css)（1921 行）；49/77 前端 TSX 文件缺少独立组件测试；[`README.md`](../README.md) 仍停留三轮需求且漏记 `capture-tour`/`pack` 等新命令。
- **涉及文件**：[`.github/workflows/ci.yml`](../.github/workflows/ci.yml)、[`README.md`](../README.md)、[`yys/handlers/exploration.py`](../yys/handlers/exploration.py)、[`yys/routes.py`](../yys/routes.py)、[`yys/handlers/liudao.py`](../yys/handlers/liudao.py)、[`yys/notifications.py`](../yys/notifications.py)、[`yys/tasks.py`](../yys/tasks.py)、[`yys/console/backup.py`](../yys/console/backup.py)、[`yys/console/scheduler.py`](../yys/console/scheduler.py)、[`yys/steps.py`](../yys/steps.py)、[`yys/task_runtime.py`](../yys/task_runtime.py)、[`console/web/src/styles.css`](../console/web/src/styles.css)、`console/web/src/__tests__/`
- **改造目标**：
  1. 升级 `ci.yml`：`ruff check` 启用 `E,F,B,UP,SIM,S` 规则集（清理全部既有告警）、`pyright` 覆盖全部核心 `yys/*.py` 与 `yys/console/**/*.py`、加入 `doctor` 零警告（`duplicate_locator == 0`）检查与 `pytest --cov` 覆盖率基线及定时 `-m soak` 任务。
  2. 将超 600 行的核心模块按职责无破坏拆分为清晰子模块（100% 保持原导入路径与公开契约），并将 `styles.css` 按 Astryx 令牌/布局/组件拆分为模块化样式表。
  3. 为 10 个核心 Wave 3–4 前端视图（`CaptureTourReview`、`LiveRecorder`、`OnboardingWizard`、`PackSettings`、`AuditPanel`、`DailyGoalsCard`、`DungeonRoiPanel`、`TeamPresetSettings`、`TaskChallengeFields`、`EmulatorCenter`）补齐独立 Vitest 单测，并同步更新 `README.md`。
- **验收标准**：`ruff`、`pyright`、`yys doctor`、全量 Python/Vitest/Playwright 在本地与 CI 配置中 0 告警通过；拆分后上述目标核心文件全部 `<= 600` 行。

### `REQ-AF2` [P2] 阴阳寮管理官自动化套件（定时开活动、活跃度只读审计与双确认功勋发放）
- **涉及文件**：新建 `yys/handlers/guild_officer.py`、[`yys/console/guild_calendar.py`](../yys/console/guild_calendar.py)、[`yys/console/safety.py`](../yys/console/safety.py)、[`yys/console/audit_log.py`](../yys/console/audit_log.py)
- **改造目标**：面向寮会长/副会长提供高安全边界的寮务自动化：
  1. **定时自动开启寮活动**：按寮周历自动开启道馆 / 狭间暗域 / 狩猎战 / 阴阳寮宴会（受显式管理权限开关保护）。
  2. **成员周活跃度/功勋只读审计**：翻页读取成员列表活跃与功勋数据，导出 CSV/JSON 报表辅助排查不活跃成员（默认纯只读，绝不自动踢人）。
  3. **每周功勋发奖辅助**：仅在显式授权 + `dry_run` 名单预览 + 写前账本下辅助执行每周功勋礼盒发放并记入不可篡改审计日志。
- **验收标准**：全部涉及管理写操作的子开关默认关闭且纳入 `safety.py`/`--live-check` 拦截；离线回放验证只读成员导出与双确认发放流程。

### `REQ-AF3` [P2] 跨主机多机集群协同桥接（Cross-Host `SquadCoordinator`）与全副本 ROI / 6★ / 绘卷收益归因
- **涉及文件**：[`yys/console/squad.py`](../yys/console/squad.py)、[`yys/console/api.py`](../yys/console/api.py)、[`yys/telemetry.py`](../yys/telemetry.py)、[`console/web/src/views/HistoryStatsView.tsx`](../console/web/src/views/HistoryStatsView.tsx)
- **改造目标**：
  1. 将单进程 [`yys/console/squad.py`](../yys/console/squad.py) 扩展支持 **局域网跨主机对等协同协议**（Bearer Token 鉴权 + 严格 LAN/白名单 SSRF 校验 + 心跳租约），允许主机 A 的 `YYS-001` 与主机 B 的 `YYS-002` 跨机协同开房刷魂土/魂王/魂海/契灵/真蛇，并在控制台提供统一只读多机舰队聚合视图。
  2. 扩展 `telemetry.py` `ROI_TASKS` 覆盖全部战斗任务（觉醒/御灵/秘闻/英杰/真蛇/妖气探索/探查/地鬼/彼世逢魔），增加按账号维度的 **6★ 御魂掉率、绘卷碎片掉落与体力/勾玉净收益归因**看板。
- **验收标准**：跨主机双进程回环集成测试验证跨机小队同步开房、对端失联自动超时解绑防死锁与未鉴权请求 `401` 拒绝；全副本 ROI 聚合单测与真浏览器双主题/手机视口视觉验收通过。

---

## 实现与验收红线（Codex & Claude 必读）

1. **严守 `322e971` 已恢复的 7 项测试契约**：
   - `SHOP_DIALOG` 严禁误匹配寮突棋盘；
   - 寮突右列缺卡维持 `Cell.UNKNOWN`；
   - `dungeon.fight()` 先判 `entry_timeout` 再跑 `hook`，且 `Hook.HANDLED` 不重置入战计时器；
   - `wait_for`/`stable`/`stable_row` 先查超时再观测；
   - `switch_buffs` 仅点击一次关闭区域再等待标签全部消失；
   - 个突 `_select` 不主动点结算、`_refresh_return` 立即接受新棋盘；
   - 探索地图阶段不探测结算、第 5 次点怪未入战不扣 `run.attacks`。
2. **Wave 1–2 回归基线、性能红线与安全红线（不可退化）**：
   - 保持全部 Python / 前端 / PBT / Playwright 测试持续通过，`tools/regression_harness.py` 在全量样本 6 种图像扰动下 0 误判；Wave 3 `REQ-R1` 完成后严守性能红线（未知场景 p95 `< 20ms`，全局守卫 p95 `< 1.5ms`）。
   - **禁止再用纯色 PIL 涂白字假截图与全屏 `^(?:返回|关闭)$` 占位 OCR 验收新画面**：涉及游戏界面的新定位器必须基于真实客户端 1280×720 截图建立模板与紧凑 ROI，同步更新 [`tests/fixtures/ui_contract.json`](../tests/fixtures/ui_contract.json)。
   - `tests/test_console_cut_in.py` 使用 `SimpleNamespace` stub 模拟 handler，禁止无条件清空 `handler.__dict__['result']`。
   - 任何涉及消耗勾玉/体力/金币/御魂/返魂/社交/自动切号/自动清理/修改系统显示/拉起外部进程的新开关，必须纳入 [`yys/console/safety.py`](../yys/console/safety.py) 与 `--live-check`（`validate_live_settings`）门禁；严守本机管理员、LAN 操作员、Bot 遥控用户、MCP 客户端与作用域 Token 的最小权限边界；严禁 Webhook/S3/OTLP SSRF、明文敏感备份、ZIP/像素炸弹、任意代码插件执行与跨设备共享资源并发写。
3. **工具链与前端视觉验收规范**：
   - 遵循 [`AGENTS.md`](../AGENTS.md)：Python 统一使用 `uv`（`uv run pytest`），前端依赖统一使用 `pnpm`。
   - 凡改动 `console/web/**`，必须先阅读 [`.claude/rules/astryx-ui.md`](../.claude/rules/astryx-ui.md)，构建后在**真实浏览器**中覆盖桌面端浅/深色（`1440×900`）与手机端（`390×844`）操作并查看实拍截图完成视觉验收（禁止仅凭代码或单测臆断 UI 效果）。
