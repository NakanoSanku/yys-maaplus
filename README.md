# 阴阳师 · MaaPlus

用 MaaPlus（MaaFramework）在 PC 上自动操作阴阳师（MuMu 等安卓模拟器），由旧版 Auto.js 脚本（`D:\UserData\Documents\打包版`）移植而来。日常用法是本地 Web 控制台，也可以用命令行。

## 目录结构

```
yys/                    Python 主程序
├─ tasks.py             任务清单：每个任务的名字、起始页、识别项，以及注册入口
├─ handlers/            每个任务键对应同名文件
├─ steps.py             各任务共用的小步骤：结算、准备、自动战斗、锁阵容、撤退、标记、加成
├─ presets.py           预设阵容：打开预设面板，按编号或名称选队并应用御魂
├─ decisions.py         跨任务共用的纯判断规则（副本组队/休息、标记位置、探索找怪）
├─ navigation.py        场景识别与导航图
├─ routes.py            导航路线（庭院、邮箱、商店、寄养、好友…；副本；组队房间）
├─ guards.py            全局守卫与卡住恢复：断线、弹窗、意外购买、邀请
├─ persistence.py       任务记录（寄养到期等）与个突刷新冷却
├─ bootstrap.py         连接设备、创建 App、拟人点击参数
├─ logic.py             任务阶段、决策和结果
├─ narration.py         CLI、控制台和反馈共用的关键日志
├─ settings.py          配置项定义与校验
├─ ui/screens/          按任务场景分目录，一个文件一个画面（mail/、raid/、qiling/、battle/ 等）
├─ ui/legacy.py         旧任务分组的兼容索引，只引用页面定义
├─ console/             Web 控制台后端（FastAPI）：队列、组合方案、定时计划、日志、反馈打包
└─ cli.py               命令行入口（yys …）
console/web/            Web 控制台前端（React + Astryx），构建产物在 dist/（不入库）
resource/               识别图片、OCR 模型、MaaFramework 资源
tests/                  测试；fixtures/ 是真机截图与安全配置样本
tools/                  migrate_legacy.py（按明确的画面归属导入旧资源）、promote_fixture.py（截图转测试样本）
docs/                   文档（见下）
config.example.toml     配置模板（所有项及说明，默认最安全）
config.live.toml        这台设备实际使用的配置
```

任务专用规则放在 `handlers/<任务键>.py`。相关任务复用同目录中的战斗生命周期、领奖和活动处理，通用操作与纯判断分别见 `steps.py` 和 `decisions.py`。[任务与文件索引](docs/tasks/README.md)

UI 按游戏画面分文件。WebUI 的队列与「即将到点」在 `console/web/src/components/QueueCard.tsx`，顶栏运行控制在 `RunControls.tsx`，挂机页布局在 `console/web/src/views/HomeView.tsx`。

运行时数据都在 `.maaplus/`（不入库）：`console/` 设备与队列、`state/` 寄养到期时间和购买记录、`runs/` 每次运行的记录和失败截图。

## 安装

需要 Git、Python 3.10+、[uv](https://docs.astral.sh/uv/)、Node.js 24 和 [pnpm](https://pnpm.io/installation)。`uv sync` 会从 [MaaPlus 的 GitHub 仓库](https://github.com/NakanoSanku/MaaPlus) 安装锁定的提交。

```powershell
uv sync --locked --extra console
cd console/web
pnpm install --frozen-lockfile
pnpm build
cd ../..
uv run --locked --no-sync pytest -q
```

## 启动控制台

```powershell
uv run yys console --host 127.0.0.1 --port 8765
```

浏览器打开 http://127.0.0.1:8765 。左侧导航分挂机、定时、设置三页；顶栏是设备切换与运行控制。挂机页上方是当前任务进度，左栏是任务队列和即将到点的定时，右栏是画面预览和日志。功能细节见 [docs/CONSOLE.md](docs/CONSOLE.md)。

在「设置 → 消息推送」配置 WxPusher、pushplus 或 Webhook，即可接收任务结果。可在页面上发送测试消息，或设置免打扰时段，仅保留失败和缺货提醒。 [配置方式](docs/CONSOLE.md#消息推送设置--消息推送)

## 命令行

```powershell
uv run yys list                      # 列出所有任务
uv run yys doctor                    # 只检查安装和资源，不连设备
uv run yys run 业原火 --times 10 --config config.live.toml
uv run yys capture --config config.live.toml          # 截一张图到 .maaplus/captures/
uv run yys inspect --config config.live.toml --scene  # 识别当前画面
uv run yys clean                     # 清理 .maaplus 下旧的调试截图和框架日志（保留失败报告）
```

运行任务时，终端默认显示关键日志。任务返回的结构化结果在重定向标准输出时保留，也可以用 `--json` 在终端查看。失败行附现场报告路径。需要逐次核对识别与输入时，加 `--verbose` 将原始事件保存到本次运行的 `run.jsonl`。

单人副本可以从庭院自动进入指定的八岐大蛇关卡。选择「当前挑战页」时，先手动进入支持的单人挑战页。

## 配置与安全确认

- 配置项都在 [config.example.toml](config.example.toml)，有中文说明。未知字段、类型不对都会直接报错，不会悄悄回退默认值。
- 任务按 `times` 目标运行。个人突破和寮突也可设置 `attack_limit`，0 表示不限，1–30 按实际入战计。试运行使用所填次数。商店、每周商店和寄养会实际领取、购买或放入。旧配置中的 `max_attacks`、`max_battles`、`max_entries`、`max_searches` 和任务 `read_only` 字段可移除。
- **会花资源、会社交、会自动恢复的开关**（例如自动登录）打开后，必须确认一次才能运行：在控制台的配置编辑器里确认保存（与文件内容绑定，改了要重新确认），或命令行加 `--confirm-risky`（只对这一次运行有效）。
- 守卫会在没体力、御魂满、出现不属于当前任务的购买弹窗时直接停止任务；**不会自动奉纳御魂**。

## 文档

| 文档                                  | 内容                                                                                                       |
| ------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| [docs/tasks/](docs/tasks/README.md)    | **每个任务的逻辑说明**：步骤、判断规则、结束条件、和旧版的差异、已知问题，链接到代码行。改任务前先读 |
| [docs/CONSOLE.md](docs/CONSOLE.md)     | 控制台功能、接口、手机访问                                                                                 |
| [docs/PROGRESS.md](docs/PROGRESS.md)   | 持续更新的任务实测、性能对照、配置与双端界面进度                                                           |
| [docs/TODO.md](docs/TODO.md)           | 早期移植待办与当时的实测状态                                                                               |
| [docs/PORTING.md](docs/PORTING.md)     | 从旧版移植时逐个任务记下的差异                                                                             |
| [docs/LIVE_TEST.md](docs/LIVE_TEST.md) | 历次真机测试记录（含 2026-11-12 庭院事务事故）                                                             |

## 重新生成识别资源

```powershell
uv run python tools/migrate_legacy.py --source "D:\UserData\Documents\打包版"
```

旧版目录只读。会更新 `resource/image/`、`resource/legacy_ui_data.json`、`yys/ui/screens/` 和 `docs/MIGRATION_REPORT.json`。每项资源的画面归属写在 `tools/ui_screen_map.json`；页面文件末尾的人工校正区会保留。可加 `--output .maaplus/ui-import-review` 先审查输出。

UI 的拆分原则、页面文件内容与修改方法见 [docs/UI.md](docs/UI.md)。
