# 验证记录（2026-11-12）

## Round 5 — 2026-11-14（完全离线）

本轮使用现有锁文件/环境，没有选择或升级版本。所有 Python/pytest 命令由 `uv run` 执行；设置 `PYTHONDONTWRITEBYTECODE=1`，不在只读 MaaPlus 写字节码；最终回归使用 `UV_OFFLINE=1`。无 adb、设备发现、设备连接或 live run/goto/capture/inspect；无提交，未改 Auto.js/MaaPlus。

`tests/test_activities.py` 覆盖：六道觉规则组合枚举、暗域四种次序/所有主区域组合/蛇魔跳过条件、小任务计数全组合；每个新增任务至少一个真实 App + guards + FakeDevice 端到端；稳定box/3秒冷却/重试上限；实际技能复核/金币OCR/万相取消/宝箱取消/连续低评分；暗域3次已击破确认/奖励满取消/蛇魔不计时；超鬼王同只两战才击杀；百鬼无豆零输入；跳过最终奖励/重复奖励、探索入口未生效重试；危险开关关闭零输入、显式live配置及禁用活动连接前拒绝。原有真实 `剩余时间:5小时54分钟28秒999999` OCR回归保留。

locator审计覆盖新步骤的间接hit/press/transact调用、动态六道技能/岛屿键、每任务spec结算profile和暗域派生ROI的生成源。未新增、改写或伪造live fixtures，原生截图回归仍属于历史样本。新标题和金币OCR没有live正例；只读资源被成功引用不等于游戏语义正确。

最终完整输出保存于 [ROUND5_TEST_OUTPUT.txt](ROUND5_TEST_OUTPUT.txt)。任务入口、未覆盖资源语义和逐项后续计划见 [LIVE_TEST Round 5](LIVE_TEST.md#round-5-live-test-plan--2026-11-14未执行)；差异见 [PORTING Round 5](PORTING.md#round-5--2026-11-14仅离线)。

```text
uv run pytest -q
.....................................................................    [100%]
357 passed in 18.63s
```

离线 `yys list` 包含39项（11项新增，两个旧活动标记默认禁用）；`yys doctor`：44组、982个生成locator、0个生成图片缺失，保留9条旧资源跳过。新源文件行尾空白检查和 `git diff --check` 无问题。最后补充回归也证明普通战斗tick不扫描页面标题OCR、六道奖励技能槽或金币OCR；只有对应页面候选/消费阶段才读取。两个参考工作树保持只读，所有修改未提交。

## Round 4 — 2026-11-13（完全离线）

没有运行 adb，没有连接设备/模拟器，没有执行任何 live `run/goto/capture/inspect`；只运行 uv 的 Python/pytest、离线 list/doctor 和本地文件工具。依赖及版本未改变；Auto.js/MaaPlus 只读，无提交。

最终完整回归输出见 [ROUND4_TEST_OUTPUT.txt](ROUND4_TEST_OUTPUT.txt)，命令为 `uv run pytest -q`，包含原生 fixture 测试而非只运行 `-m "not native"`。所有测试继续用 autouse fixture 禁止真实 AdbController 和 Toolkit discovery。

```text
uv run pytest -q
...............................................                          [100%]
263 passed in 18.62s
```

离线 `uv run yys list` 列出27个任务；`uv run yys doctor` 返回44个UI组、982个locator、0个生成图片缺失，保留9项旧资源跳过记录。

本轮新增验证：

- 每个新战斗任务通过真实 App + GraphNavigator + 全局守卫 + FakeDevice；包括两种英杰/秘闻入口和退出、地鬼选卡/次数、契灵选择/捕获，以及组队2/3人 leader/member。绘卷真实复用探索、个突、寮突 handle；每日地鬼不再依赖 stub，日志重启不重复执行。
- 组队 readiness 全组合；五张地鬼卡六状态全部组合及悬赏选择；随机休息分段/JS舍入边界；06:00寮突重置；八种契灵地图选择；标记全部角色和排列、去重/缺中间位推算。
- 社会动作关闭零输入、显式 TOML opt-in 检查、建房权限及目标选中、最近好友选择/邀请、Qiling 不公开房间/好友邀请、战后默认邀请的跨帧确认锁；敏感开关未显式配置在连接前拒绝。
- 预设完整脚本、鸣契石不足不买、中级罗盘等待15秒且只点一次、移动列表目标稳定后才点击、未改变挑战重试恰好六次、重复奖励只计一场；挑战点击尝试与实际入战计数分开。
- 保留全部旧探索未入战重试、移动小怪、个突 auto 等级策略及原生棋盘测试。新增共享步骤没有修改这些策略。

原生回归曾发现共享“确认退出”把探索退出页识别为 TEAM_EXIT，已通过先检测已审阅的探索联合标识修复，原夹具断言未削弱。**没有增加新截图、修改旧截图或创建虚构场景 fixture**。Round 4 新场景只有假设备和已有图片的跨场景负例，没有 live positive 覆盖。

资源引用审计覆盖所有任务 spec、字面 locator 和派生卡片/标记源；旧44组/982个生成locator已经包含本轮所需识别项。9项旧缺图仍列于迁移报告；本轮没有用不存在的图片补流程。`config.example.toml`/`config.live.toml` 严格加载及 `yys list`/`doctor` 的离线结果随最终检查记录。

仍需现场验证：全部新入口和选中状态、邀请窗口和收件人、每日剩余槽/悬赏徽记、极难切换、契灵地图方向/召唤/捕获、英雄技能弹窗、预设偏移与实际换队、血条目标和分享QR返回。假设备只能证明软件决策及输入顺序，不证明模板识别或游戏语义正确。下一步计划见 [LIVE_TEST](LIVE_TEST.md#round-4-live-test-plan--2026-11-13未执行)。

## Round 3 — 2026-11-12

**实机验收中止，有禁止操作。** 庭院事务批量完成触发免费召唤、喂养、寮集体任务，已关闭该自动路径。16:18:53–16:34:20 Asia/Bangkok，最后目视确认庭院；之后全部测试离线。不能重复历史轮次的“无禁止操作”结论。完整动作、资源与截图见 [LIVE_TEST](LIVE_TEST.md#round-3--2026-11-12)，最终庭院在 `tests/fixtures/live/round3_courtyard/`。

探索追加 2 次点击尝试 / 1 小怪胜利 / 0 BOSS/宝箱；第二次未入战导致超时，改为保留预算并沿共享图退出的修复只离线验证。邮件无可领取分支成功，未按领取/已读/删除。每日整体、独立签到/分享/免费加成/羁绊/插画/花合战、新悬赏路径和寄养未实机验收。商店/寄养配置只读但没有到达页面，不能写作“只读测试通过”。

Curated fixture：**36 PNG / 22,282,608 bytes（21.25 MiB）**，全树 **22,314,992 bytes**，硬上限 25,000,000 bytes。六张新增通过 promote 工具导入，每张都有人工标注和原生 hit/box 断言；全图继续覆盖跨场景误命中。OCR 模型是独立运行资源，不计截图体积。没有放宽匹配阈值。

本轮回归包括：每日普通队列与断点结果；源寄养排序/候选回退/直接命中；倒计时全边界和两读一致性；实际原生合成 OCR；实机事故页 OCR 拒绝危险行；只读购买取消、正常购买确认前日志和未知结果不重复；寄养确认取消/确认前持久化、已有倒计时及 at/after 计划；悬赏卡片/行关联、优先级、重复结算不重复计胜；探索未入战预算保留与退出；所有 curated fixture 的原生回归。

最终完整 stdout 保存为 [ROUND3_TEST_OUTPUT.txt](ROUND3_TEST_OUTPUT.txt)。测试禁止设备发现/真实 ADB，失败用例修复后重跑；通过不代表未移植分支或未见过的场景已经可靠。MaaPlus、Auto.js、MaaYYS 未修改；没有提交。

```text
uv run pytest -q
........................................................................ [ 34%]
........................................................................ [ 69%]
..............................................................           [100%]
206 passed in 14.40s
```

`uv run yys doctor`：44 UI groups / 982 locators / 0 missing generated images；9 项旧缺图跳过仍在迁移报告，不是新测试失败。`config.example.toml`、`config.live.toml` 均通过严格加载。OCR det/rec/keys 三个 SHA-256 与固定上游 manifest 一致。单步诊断现在也运行全局 guards；已有奖励/连接覆盖层零输入与正常一步返回有回归。未留下离线测试失败；尚未实机通过及未移植行为见 PORTING 表。

## Round 2 — 2026-11-12

最新结果：个人突破 1 次进攻 / 1 胜（票 11→10），寮突 1 次进攻 / 1 胜（次数 6→5），探索第二十八章困难 3 次进攻 / 3 小怪胜利 / 0 章，达到三战预算后退出。探索按显示每战 3 体力推算共 9，取整的总量显示不能提供精确差值。15:43:33–15:59:35 Asia/Bangkok 共约 16 分钟；同一地址、配置和进程锁，命令串行。最终庭院截图 `.maaplus/captures/courtyard/20261112T155935_415019.png` 已目视确认，无禁止操作。完整逐步证据、一次攻击前超时及修复见 [LIVE_TEST](LIVE_TEST.md#round-2--2026-11-12)，控制动作见 [ROUND2_ACTIONS.json](ROUND2_ACTIONS.json)。

Fixture 从 140 PNG / 180,864,057 bytes 缩为 **30 PNG / 17,610,919 bytes（16.80 MiB）**，已包括第二轮新增证据。所有图片均有人工语义标注且被测试断言；支持性截图归档至 `.maaplus/captures/round1/` 或本轮 captures 子目录。区域裁图保存坐标原点、克隆并转换 ROI/box，场景和跨场景负例使用全图。存储测试要求整个 fixture 树小于 20,000,000 bytes，并拒绝未标注 PNG；显式 promotion 的像素一致性也有测试。

新增覆盖：

- 个人九格四种状态的全部组合、失败计数 0..3 的全部组合、策略所有剩余目标位置及边界；寮突八格四种状态的全部组合。纯决策没有屏幕/输入依赖。
- 三次失败跳格、保级/降级区别、五分钟边界与跨实例 JSON 读取、写入前确认策略、非法状态关闭失败、重复奖励只计一次；源失败/已破图在每个矩阵 ROI 的真实 MaaFramework 合成测试。
- 搜索、战斗计数、宝箱、退出、换粮边界，换粮原生多结果和 900ms 长按，贪吃鬼核心所有阶段/观察组合的上下文确认约束。
- 每个新任务使用真实 MaaPlus App、guards、GraphNavigator 和假设备完成端到端流程；探索包括普通怪、BOSS、奖励、返回列表，以及三战但零章的预算分支。
- 所有 gold fixture 的 native hit/box 断言，完整截图的 scene / 新标识负例；popup 无底层 board marker 的个人进攻回归；章节特定 scene 优先于共享 buff 标志。

162 tests passed（详细 stdout 见 [ROUND2_TEST_OUTPUT.txt](ROUND2_TEST_OUTPUT.txt)）。这包括原有第一轮行为测试；fixture 集合按审查要求精简，没有把原始捕获数量当覆盖率。所有离线测试禁止真实 AdbController/discovery，native 测试使用拒绝输入的内存控制器。

尚未实机验证：个人真实失败印章、保级/降级/刷新、寮突不可用/失败/滑动、探索搜索滑动/BOSS/宝箱/换粮/其他章节和难度。贪吃鬼只移植进食核心，未完成御魂页进出导航及自动触发，未注册 live 任务；御魂满仍停止。不能把 fake/native 合成通过写成这些分支已实机验收。依赖版本、MaaPlus 和两个参考源均未改；没有创建提交。以下为第一轮历史记录，旧 fixture 路径应按新归档位置查找。

## 本轮实机复核与回归

用户明确授权操作运行中的 MuMu，本轮已连接 `127.0.0.1:16384`，腾讯包 `com.tencent.tmgp.yys.zqb`，截图 1280×720。指定地址没有调用 Toolkit discovery。live 窗口 15:10:23–15:36:21（Asia/Bangkok，约 26 分钟，含离线诊断暂停），单进程串行。

实机结果：单人觉醒 1/1、单人副本 1/1、业原火 1/1、御灵 1/1 + 2/2。御灵第一次设置三层时旧图色漏检，未开战即超时，修复后通过。庭院↔探索、三条选择/挑战/返回路线及各选择菜单直接返回均通过。最终截图 `tests/fixtures/live/courtyard/20261112T153620_087093.png` 确认留在庭院，无禁止操作。详见 [LIVE_TEST](LIVE_TEST.md) 和 [动作摘录](LIVE_ACTIONS.json)。

最终 `uv run pytest -q`（通过 `tools/uv.ps1` 保持本仓库缓存/禁写外部字节码）：

```text
........................................................................ [ 52%]
.................................................................        [100%]
137 passed in 12.49s
```

完整输出：[LIVE_TEST_OUTPUT.txt](LIVE_TEST_OUTPUT.txt)。新增覆盖直接 serial、默认方法掩码、连接错误与地址别名说明、Tencent/NetEase 前台包名及未知包名、进程互斥、安全 live 配置、AST literal locator 引用、PNG CLI、真实截图回归。26 张人工标注 PNG / 256 个 hit-box 期望采用 MaaPlus FixtureSet `expected.json`，真实 MaaFramework 识别；140 张原始截图保留每个可见转场与关键阶段，六张新模板裁图。没有用 mock 分数替代 native 识别。

原生识别用 `native` 标记，可以 `uv run pytest -q -m "not native"` 跳过，或设置 `YYS_SKIP_NATIVE=1`。该跳过不表示原生验收通过。测试的自动 fixture 仍禁止 Toolkit discovery/AdbController；real PNG 测试只用禁止输入的 memory controller。

本轮没有升级依赖、选择新版本、修改 MaaPlus/打包版/MaaYYS、创建提交。恢复、重新登录、重启、被顶、网络、邀请和 buffs 未做 live 验证；恢复包名传递只在 fake controller 验证。仍有其他主题/层数/单人页、未锁队伍准备、长时间性能等覆盖限制，详见 LIVE_TEST。下面保留最初第一轮完全离线记录，其“没有连接设备”仅指此前那一轮。

## 第一轮离线记录（历史）

所有命令在本项目目录执行，没有连接设备/模拟器，没有执行 ADB、提交或推送。原仓库已有 `.git`，沿用且没有创建提交。

最终验收设置 `UV_OFFLINE=1`（以及仓库内缓存/临时路径、禁写外部字节码），实际运行：

```text
uv run pytest -q
........................................................................ [ 61%]
..............................................                           [100%]
118 passed in 1.33s
```

完整 stdout 保存在 [TEST_OUTPUT.txt](TEST_OUTPUT.txt)。开发环境 Python 3.15.2；独立 `.venv310` 使用 Python 3.10.22 对同一锁文件测试，结果 `118 passed in 1.36s`。3.10 只作为用户要求的兼容下限验证，新环境默认用当前稳定 Python。该分支 NumPy/Pillow/tomli 的兼容依赖由 uv.lock 解析，不提高项目最低版本。

```powershell
$env:UV_PROJECT_ENVIRONMENT = "$PWD\.venv310"
.\tools\uv.ps1 run --python 3.10.22 --locked pytest -q
```

上面的环境变量仅在对应 PowerShell 进程生效；日常主环境仍为 `.venv`。

覆盖内容：

- converter 坐标、OCR 坐标特例、缺图/错误形状、extends 循环、v2 profiles/aliases、生成资源引用和命名。
- 全部 47 个结算条目动作、失败优先、四种 exitGuard 阻断；1/3/7 次单人副本重复结算不多计。
- 三个其他任务各两场循环及有限层数/阵法选择；当前任务重新 submit 的执行计数重置。
- 准备稳定时间、锁队伍 step、加成行识别/开关确认、成功与失败结算的关加成退出；丢失挑战点击时有界失败而非点击风暴。
- 庭院到本轮三条入场路线、返回庭院、未知场景等待、手动副本无虚构入口；可恢复挑战页的 YIELD 边界。
- 被顶/维护/御魂满停止、协作策略、同屏结算标题不覆盖协作策略、普通弹窗重复触发保护、登录恢复 INVALIDATE、原生重启 job 顺序。
- 真实 MaaFramework 的纯模板、模板+颜色复核、多点颜色、原生多结果；使用合成 1280×720 截图和纯内存 CustomController，不发任何输入。
- TOML、CLI 离线诊断、手势几何。

全部测试安装了禁止真实 Toolkit.find_adb_devices/AdbController 构造的自动 fixture。脚本化 fake 还会拒绝同 tick 多动作以及动作后继续进行新的识别调用。实际游戏特征识别仍未验证，测试使用的语义截图/合成模板图不能作为实机准确率证据。

迁移整批重跑（不仅小样例）结果：

```text
Determinism: 711 generated files identical
Input hashes: 708 source files verified
configs=44 images=664 locators=982 skipped=9
```

711 为 45 个生成 Python 模块、664 PNG、2 个迁移报告；708 源文件为 44 JSON + 664 图片。9 条 skip 均为契灵/活动的缺失图片引用，详情在 MIGRATION_OUTPUT.txt。`img/readme.md` 是独立列明的非图片；两条好友位置是经调用点确认的动作数据。

`uv run yys doctor` 成功输出 `UI groups=44 locators=982 missing_generated_images=0`。已执行目录内静态检查和 `git diff --check`；所有交付文件未提交。
