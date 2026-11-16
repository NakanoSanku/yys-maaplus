# 阴阳师 · MaaPlus

用 MaaPlus（MaaFramework）在 PC 上自动操作阴阳师（MuMu 等安卓模拟器），由旧版 Auto.js 脚本（`D:\UserData\Documents\打包版`）移植而来。日常用法是本地 Web 控制台，也可以用命令行。

## 目录结构

```
yys/                    Python 主程序
├─ tasks.py             任务清单：每个任务的名字、起始页、识别项，以及注册入口
├─ handlers/            状态机写法的任务：探索、个人突破/寮突、单人副本、六道、暗域、活动
├─ flows/               脚本写法的任务：邮箱、签到、庭院事务、花合战、羁绊、商店、寄养、副本、悬赏…
├─ decisions/           跨任务复用的判断规则（副本、标记、六道）；任务专用判断放回任务文件
├─ steps/               共用小步骤：结算、准备、自动战斗、锁阵容、加成、预设
├─ exploration/ liudao/  复杂玩法的辅助模块，按完整职责划分
├─ navigation.py        场景识别与导航图（探索、副本路线）
├─ routes/              导航路线（庭院、邮箱、商店、寄养、好友…；副本）
├─ guards.py            全局守卫：断线、弹窗、意外购买、邀请
├─ logic.py             日志里的【逻辑】说明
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

代码按功能收拢：任务专用的规则、状态和步骤放在对应的 `flows/` 或 `handlers/` 文件里。商店、寄养、悬赏、契灵、突破、暗域等任务不用再往返查找 `decisions/`、`steps/` 和玩法目录。探索的进出场、战斗和宝箱状态集中在 `exploration/state.py`，找怪与换狗粮仍单独保留。

普通模块尽量保持 200～400 行，复杂模块以约 500 行为参考；按职责拆分，不为了行数压缩可读性。只有跨任务复用的能力才放公共模块。UI 仍然坚持一个文件对应一个游戏画面，不把整条任务线合成一个 UI 文件。WebUI 的队列编辑、循环设置与排序集中在 `QueuePanel.tsx`，模板选择集中在 `DeveloperWorkbench.tsx`。

运行时数据都在 `.maaplus/`（不入库）：`console/` 设备与队列、`state/` 寄养到期时间和购买记录、`runs/` 每次运行的记录和失败截图。

## 安装

需要 Python 3.10+、[uv](https://docs.astral.sh/uv/)、Node.js，以及放在同级目录的 MaaPlus 工作树（`../MaaPlus`）。

```powershell
uv sync --extra console
cd console/web; npm install; npm run build; cd ../..
uv run pytest -q
```

## 启动控制台

```powershell
uv run yys console --host 127.0.0.1 --port 8765
```

浏览器打开 http://127.0.0.1:8765 。首页从上到下是：设备状态与运行控制、任务队列、画面预览、定时计划、日志。功能细节见 [docs/CONSOLE.md](docs/CONSOLE.md)。

## 命令行

```powershell
uv run yys list                      # 列出所有任务
uv run yys doctor                    # 只检查安装和资源，不连设备
uv run yys run 业原火 --times 10 --config config.live.toml
uv run yys capture --config config.live.toml          # 截一张图到 .maaplus/captures/
uv run yys inspect --config config.live.toml --scene  # 识别当前画面
uv run yys clean                     # 清理 .maaplus 下旧的调试截图和框架日志（保留失败报告）
```

单人副本需要先手动停在挑战页；业原火、御灵、觉醒、探索、突破等会自己从庭院导航过去。

## 配置与安全确认

- 配置项都在 [config.example.toml](config.example.toml)，有中文说明。未知字段、类型不对都会直接报错，不会悄悄回退默认值。
- 任务按 `times` 目标运行，已取消额外的进攻、战斗、入场和契灵探查次数上限；试运行也不再缩减次数。商店、每周商店和寄养会实际领取、购买或放入。旧配置中的 `max_attacks`、`max_battles`、`max_entries`、`max_searches` 和任务 `read_only` 字段会被忽略。
- **会花资源、会社交、会自动恢复的开关**（例如庭院事务 `one_click`、羁绊 `blessing`、自动登录）打开后，必须确认一次才能运行：在控制台的配置编辑器里确认保存（与文件内容绑定，改了要重新确认），或命令行加 `--confirm-risky`（只对这一次运行有效）。
- 守卫会在没体力、御魂满、出现不属于当前任务的购买弹窗时直接停止任务；**不会自动奉纳御魂**。

## 文档

| 文档                                  | 内容                                                                                                       |
| ------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| [docs/tasks/](docs/tasks/README.md)    | **每个任务的逻辑说明**：步骤、判断规则、结束条件、和旧版的差异、已知问题，链接到代码行。改任务前先读 |
| [docs/CONSOLE.md](docs/CONSOLE.md)     | 控制台功能、接口、手机访问                                                                                 |
| [docs/TODO.md](docs/TODO.md)           | 各任务的实测状态                                                                                           |
| [docs/PORTING.md](docs/PORTING.md)     | 从旧版移植时逐个任务记下的差异                                                                             |
| [docs/LIVE_TEST.md](docs/LIVE_TEST.md) | 历次真机测试记录（含 2026-11-12 庭院事务事故）                                                             |

## 重新生成识别资源

```powershell
uv run python tools/migrate_legacy.py --source "D:\UserData\Documents\打包版"
```

旧版目录只读。会更新 `resource/image/`、`resource/legacy_ui_data.json`、`yys/ui/screens/` 和 `docs/MIGRATION_REPORT.json`。每项资源的画面归属写在 `tools/ui_screen_map.json`；页面文件末尾的人工校正区会保留。可加 `--output .maaplus/ui-import-review` 先审查输出。

UI 的拆分原则、页面文件内容与修改方法见 [docs/UI.md](docs/UI.md)。
