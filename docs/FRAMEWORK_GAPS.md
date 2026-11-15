# 框架边界与项目内解决方案

## Round 5 — 2026-11-14（离线）

未修改 MaaPlus。普通 App task（不设context）、Tick状态、原生JOCR/locator及既有准备/结算/退出/预设/标记原语足够支持这轮实现。`InputGate` 的两次同box、3秒冷却、有界尝试，以及暗域配额/进攻预算、六道技能/金币复核都是项目业务策略。

金币没有可靠ROI、过期活动缺图/缺键、标题OCR没有live正例、旧源计数/未定义变量错误都属于移植证据或业务缺口，不是框架问题。远端消费仍无法与本地计数原子提交；本轮只在观察到已知下一页面后提交六道奖励，未知结果停止，不承诺跨进程恢复。新任务不自动重启或插队寄养。Debug仍为普通运行on_failure，无逐tick全组OCR；金币只在消费前读取。

## Round 4 — 2026-11-13（离线）

没有发现必须修改 MaaPlus 才能完成本轮已实现路径的新缺口，没有修改其工作树。

- GraphNavigator、`context=`、普通 App handle、绑定生成器 `script(self.run)`、`s.sleep` 足以支持这些副本和绘卷队列。两种英杰副本共享单战生命周期，差异保留在具名 hook；世界弹窗仍由全局 guards 处理。
- 路由本身只做单次动作；项目在图边加入稳定观察/冷却/次数上限。MaaPlus 不应知道“御魂层数已选中”“三人队友到齐”或“罗盘15秒”等业务规则。新增UI未验证、共享退出模板误命中、社交拒绝按钮缺失都属于项目证据缺口。
- 远端操作仍无法与本地计数原子提交。中断的地鬼每日结果拒绝自动重放；绘卷不自动重跑被顶前的整轮。正常结算后清理可验证，硬 ABORT/失联后的UI清理不能由已终止脚本保证，这是沿用的真实边界。
- 原生 sleep 不阻塞 handler，也不需要线程。绘卷休息是普通原生脚本任务，受同一全局守卫控制。这里没有跨进程绘卷断点恢复；这是当前应用未实现的能力，不是 scheduler 缺陷。
- 当前只读 MaaPlus 工作树已经有 `Debug(save="on_failure")`。普通运行保持该默认；本轮没有重新引入每次识别写图。live-check/显式 debug 才保存全部调试图。新增守卫按任务与战斗阶段裁剪检查，血条/罗盘/技能弹窗不加到所有普通tick。

自动奉纳、YOLO、自动进食和副本内寄养插队未移植，详见 PORTING 的 Deviations；不能记为框架问题。

依据同级 MaaPlus **当前工作树**（1.4.0，包含未提交修改）的 README、CONTEXT、docs/*.md 和 complete_project 编写。没有修改 MaaPlus。下表区分有意的原生 API 边界、框架尚无直接抽象的需求，以及根本不属于框架的问题。

## Round 3 — 2026-11-12

- **无需巨型每日 handler。** 已有 `App.task(context=...)`、`submit()`、可重复 `app.run()` 能执行宿主顺序队列。每个子流程独立普通任务，宿主仅保存顺序/结果和选择下一项。`app.navigator` 是公开共享实例；R1 已移除探索 handler 的第二个 navigator，注释说明内部章节退出也使用它。
- **定时 API 足够，持久化属项目。** `handle.at()` / `after()` 支持寄养下一次运行；App 的进程内排队不会跨进程自动落盘。本项目原子保存 UTC due、OCR 文本与 placement intent，重启重建 timer；不修改 scheduler，不添加轮询线程。
- **远端操作没有事务保证。** 框架不能原子提交游戏购买/放入与本地日志；确认前写 intent、奖励后写 completed，不明结果保留并停止重放。每日安全流程可恢复；中断战斗/商店需要核对。此限制不能用自动重试掩盖。
- **脚本绑定语义。** 原生 `@script` 接收 Script 参数，并非类方法 descriptor；小 Flow 在实例化时用 `script(self.run)` 绑定生成器，避免把 `self` 当 Script。仍是原生脚本，无第二执行引擎。
- **诊断导航的覆盖层风险已离线修复。** 原单步 `goto` 直接调用图导航，Round 3 在奖励覆盖层下尝试返回，未到达悬赏。现在作为受全局 guards 包围的短 App 任务运行，使用 `app.navigator`；已观察的事务摘要/奖励/连接覆盖层优先停止，未知 scene 不输入。假设备回归证明两类覆盖层零输入、全局致命守卫生效。修复未 live 重试，不能证明所有未知覆盖层都能识别，仍需逐截图审阅。

事故原因是本项目误把 generic 完成 模板当作免费证明，**不是框架缺陷**。原生别名错误、邮箱模板漏检、货币按钮跨场景误命中均已项目内修复。新接受悬赏、独立签到交互、吉闻/插画和失效寄养卡未完整移植，未到达的商店/寄养场景是实现/验证缺口，不能转记成 MaaPlus 缺陷。没有修改 MaaPlus。

以下保留第一、二轮边界记录。

| 需求 | 使用位置 | 当前边界 | 本项目处理 |
|---|---|---|---|
| 强停、启动 Android 游戏 | `yys/recovery.py:make_recovery` | Tick 只有点击/滑动等交互，没有 app 生命周期方法 | 经 `tick.runtime.controller.post_stop_app(package)` / `post_start_app(package)`，检查 job 状态；`@script` 在动作间 yield、`s.sleep`，不使用 root/bootstrap。内存 fake 验证调用顺序，未连设备。 |
| 自定义图色及模板命中后的颜色复核 | `yys/recognition.py` | MaaPlus 有意不实现应用识别算法 | 原生 `Resource.register_custom_recognition` + `JCustomRecognition`。颜色模板在 callback 内通过 `Context.run_recognition_direct` 使用同一 image 做 TemplateMatch，再执行源算法采样。已用真实 MaaFramework + 内存控制器验证。不是绕过 `tick.match` 的旁路。 |
| 多点图色多结果 | `MultiColor.analyze` | 普通自定义 callback 默认一个 box；MaaFramework 5.16 支持多结果协议 | 返回原生 `$all` / `$filtered`，通过 `tick.match().boxes` 读取；只改截图副本做旧式黑色遮罩。已离线验证两个命中，原截图不变。 |
| 多小时重复任务中单场卡死不能等待整个任务超时 | `BattleRun.since` / `BattleHandler` | App.task 的 timeout 是整次执行，不能只限制某一个状态 | 除任务总 timeout、脚本 wait timeout、guard max_consecutive 外，增加一个**状态进入时间**。STARTING/SETTLEMENT 等用 wait_timeout，BATTLE 用 battle_timeout。重复识别/重复结算不会刷新它；不另建线程、图像哈希追踪或重复点击计数器。 |
| 失败后多 tick 的 UI 清理 | `Phase.FAILED_SETTLEMENT` / `CLEANUP` | 终止失败或取消后的 generator cleanup 不能执行多 tick UI 操作；框架文档明确 finally 不做 UI 动作 | 可控失败结算先清结算、返回挑战、用脚本确认加成关闭，最后抛 `BattleFailed`。**硬超时、ABORT、断连、Ctrl+C 无法保证关加成**，错误文案明确状态未知，不私自恢复已终止任务。未来若框架提供独立有界终结任务，可再接入。 |
| 多实例隔离 | `create_app`、execution state | 框架已有 InstanceManager，原生 options 是进程全局 | 每次 create_app 创建新 navigator/guards/interaction/trace；任务状态放 tick.state。本轮 CLI 单设备，未封装多设备入口。未来工厂需按 instances.md 将 Toolkit.init_option 提到进程一次性配置。 |
| doctor 完全不触及 ADB | `yys/cli.py:doctor` | MaaPlus doctor 包含 `Toolkit.find_adb_devices()`（只读，但仍超出本轮禁止触及设备要求） | 实现项目内纯离线依赖/资源诊断，不调用 MaaPlus doctor。测试将 Toolkit.find_adb_devices 和 AdbController 构造替换为立即失败。 |

以下不是框架缺陷：单人副本没有可推导的入口；缺失活动图片；觉醒层数/业原火阵法缺少“选中”证据；登录后第二页只有旧点击区域；游戏维护窗口、御魂清理策略需要业务决策。见 PORTING 的限制和差异。没有为了这些问题修改 MaaPlus，也没有虚构场景标识。

当前无需 `post_click_key`：已知返回路径均使用旧模板。未知页等待导航超时，不能把 Android BACK 当成通用恢复。

## 2026-11-12 实机补充（未修改 MaaPlus）

- 指定 serial 的启动不应依赖 discovery。用户提供的先前观测是 `Toolkit.find_adb_devices()` 超过 90 秒未结束，本轮没有重跑该慢路径。本项目直接构造 `AdbController`；方法掩码读取安装的 `maa.define` 默认枚举，显式地址连接实测数秒完成。未修改框架 discovery。
- Toolkit 可能报告 `127.0.0.1:16384` 与 `emulator-5554` 两个地址，它们可能属于同一实例。框架没有提供本项目可依赖的别名去重证明，因此不静默猜测；提示用户选地址。项目级 OS 文件锁避免并发 live 会话绕过别名限制。
- GraphNavigator 的首个 scene 命中优先，共用挑战/式神录/加成图案不是唯一 scene 证据。用项目自己的标题/联合判定解决，不改变框架。手动 solo 的支持页面与 AWAKENING 等具体 scene 重叠，故 solo 不设置自动路由 context，handler 自己拒绝未知入口。
- MaaPlus FixtureSet 的 `expected.json` 接受每张图的任意对象，默认断言只支持一次结果。本项目在对象内存 `scene` 和多 locator 映射，pytest 用同一 Tick 逐个 `assert_expected`。保持原生 ABI 和资源注册；没有引入替代识别后端。
- 默认 Debug 每个 locator 生成图像，本轮有些 tick 达到数秒。保留 TraceSession 和调试证据；长时间运行性能以及未锁阵容的 prepare 稳定时间仍需验证。未为了提速修改框架调试路径。

本轮新 locator/ROI、皮肤弹窗和选中层图色漏检均是项目资源/业务问题，不记作框架缺陷。腾讯包名已检测，app lifecycle 恢复始终未 live 执行。

## Round 2 — 2026-11-12

本轮没有发现需要修改 MaaPlus 的新缺口。九格/八格目标策略、每格 ROI、五分钟期限持久化、探索章节/进攻双计数属于项目业务；使用纯模块、原生 locator 克隆、原子 JSON 和小枚举实现。换粮用现有原生多结果与 Tick 长按接口，未另建识别或控制后端。已验证的章节/突破场景直接加入 GraphNavigator，截图区域回归通过 FixtureSet 元数据转换原点。

个突弹窗遮挡底层达摩标志是本项目 SELECT 的错误前置条件，共用 buff 标志导致章节页重叠是本项目 scene 优先级问题，均已修复并有原生截图/假设备回归。未实机见到的个人失败印章、BOSS/宝箱、换粮和贪吃鬼路由是验证或移植范围限制，不是框架缺陷。原有 Debug 开销仍存在；五场短流程成功不能证明长时间运行性能。
