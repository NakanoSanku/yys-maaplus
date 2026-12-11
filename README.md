# 阴阳师 · MaaPlus

用 MaaPlus（MaaFramework）在 PC 上操作阴阳师安卓模拟器，由旧版 Auto.js 脚本移植而来。可以从本机 Web 控制台编排设备和账号，也可以用命令行运行与诊断任务。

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
├─ bootstrap.py         连接设备、加载识别资源、创建任务运行环境
├─ logic.py             任务阶段、决策和结果
├─ narration.py         CLI、控制台和反馈共用的关键日志
├─ settings/            配置项定义、读取和校验
├─ ui/screens/          按任务场景分目录，一个文件一个画面（mail/、raid/、qiling/、battle/ 等）
├─ ui/legacy.py         旧任务分组的兼容索引，只引用页面定义
├─ console/             Web 控制台后端（FastAPI）：队列、组合方案、定时计划、日志、反馈打包
└─ cli.py               命令行入口（yys …）
console/web/            Web 控制台前端（React + Astryx），构建产物在 dist/（不入库）
resource/               识别图片、OCR 模型、MaaFramework 资源
tests/                  测试；fixtures/ 是真机截图与安全配置样本
tools/                  migrate_legacy.py（按明确的画面归属导入旧资源）、promote_fixture.py（截图转测试样本）
docs/                   文档（见下）
config.example.toml     配置样例、默认值和可选字段
```

任务专用规则放在 `handlers/<任务键>.py`。相关任务复用同目录中的战斗生命周期、领奖和活动处理，通用操作与纯判断分别见 `steps.py` 和 `decisions.py`。[任务与文件索引](docs/tasks/README.md)

UI 按游戏画面分文件。WebUI 的队列与「即将到点」在 `console/web/src/components/QueueCard.tsx`，顶栏运行控制在 `RunControls.tsx`，挂机页布局在 `console/web/src/views/HomeView.tsx`。

运行时数据保存在工作区的 `.maaplus/`。设备、队列与 SQLite 历史在 `console/`，账号账本在 `state/`，运行日志和失败截图在 `runs/`。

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

浏览器打开控制台后，可访问「挂机」「任务方案」「定时」「执行记录」「设置」五页。多设备总览可查看各设备和续排时间，手机端采用底部导航。每个设备可保存多个已登录账号，队列与定时任务可指定账号，方案步骤可设置条件及单场体力。 [打开本机控制台](http://127.0.0.1:8765) · [多账号方案示例](examples/multi-account-plan.json)

在「设置 → 消息推送」配置飞书、钉钉、Telegram、Bark、PushPlus、WxPusher 或 Webhook。每个渠道可以分别保存凭证，按任务和告警级别过滤。资源日报按北京时间发送。Windows 使用当前用户的 DPAPI 保存通知凭证，含密钥的便携备份需指定口令。

在信任的局域网使用 `yys console --lan` 时，从电脑端打开一次性配对链接。设备、配置编辑、备份和高风险设置由本机管理员操作。Windows 可安装 `desktop` 可选依赖后运行 `yys tray`。

按 `Ctrl+K` 或 `⌘K` 可搜索命令、设置浏览器提醒和手动检查版本。Windows 发行构建会附带便携 ZIP、安装程序和 SHA-256 校验文件。解压便携版后双击 `Launch.vbs` 打开托盘，数据保存在当前用户目录。 [发行构建](.github/workflows/release.yml)

通过「任务方案 → 协作组队」发起组队副本或契灵。账号配置需要核对关卡、分工和可信好友名单。在「设置 → 模拟器」可排版、静音及设置空闲节能。云备份和加密导入在「设置 → 存储与反馈」中设置。

定时规则接受本机或北京时间，并可指定每天的执行时段。有明确的寮日程时，通过 `/api/schedules/guild-week` 预览一周安排。 `YYS_METRICS=local` 可开启本机的 Prometheus 指标，OTLP 导出可通过 `YYS_OTLP_ENDPOINT` 指定。

### 跨主机协作组队

跨主机队伍支持 `team`（组队御魂）和 `qiling`（契灵）。每台电脑运行 `uv run yys console --lan --port 8765`，各自从本机回环地址配置同伴和启动本机队员。「多机舰队」显示各节点的设备状态、待运行数和本机参与的小队状态。

请仅在可信的局域网使用这组 HTTP 接口。配对填写对端的私网数字 IP 和监听端口，接收端同时校验发送端 IP、节点 ID 和 Bearer 令牌。每对节点使用独立的 32–128 字符 Base64URL 令牌，并通过可信渠道在两端填写相同值。令牌权限限于交换小队心跳和只读设备状态。配对和会话保存在进程内，控制台重启后需要重新配置。

在甲机 `192.168.50.11` 把以下内容保存为 `cluster.json`，将示意令牌换成双方共享的值。

```json
{"node_id":"a","peers":[{"node_id":"b","host":"192.168.50.12","port":8765,"token":"<共享令牌>"}]}
```

在乙机 `192.168.50.12` 保存对称配置。

```json
{"node_id":"b","peers":[{"node_id":"a","host":"192.168.50.11","port":8765,"token":"<共享令牌>"}]}
```

两端使用同一份 `squad.json`。把会话 ID 换成新生成的 32 位小写十六进制 ID，并填入两端实际保存的设备 ID、账号 ID 和游戏昵称。每台主机绑定一个角色，首位为队长。两端账号配置需审批相同目标和可信好友名单，队长创建不公开房间，队员仅自动接受可信队长邀请。

```json
{
  "session": "<32位小写十六进制会话ID>", "task": "team", "times": 10,
  "members": [
    {"node_id":"a","device_id":"device-a","account_id":"main","character_name":"队长昵称"},
    {"node_id":"b","device_id":"device-b","account_id":"main","character_name":"队员昵称"}
  ]
}
```

各自在本机 PowerShell 执行下面两条命令。双方队员就绪后才进入房间协作，失联会使会话租约到期并在任务边界结束组队。

```powershell
Invoke-RestMethod http://127.0.0.1:8765/api/cluster -Method Put -ContentType application/json -InFile cluster.json
Invoke-RestMethod http://127.0.0.1:8765/api/cluster/squads -Method Post -ContentType application/json -InFile squad.json
```

## 命令行

每月活动支持用 TOML 和 PNG 配置入口、锁阵、挑战、结算、停止条件和通知。安装与审批方式见[声明式活动包](docs/EVENTS.md)。

```powershell
uv run yys list                      # 列出所有任务
uv run yys doctor                    # 只检查安装和资源，不连设备
uv run yys run 业原火 --times 10 --config config.live.toml
uv run yys capture --config config.live.toml          # 截一张图到 .maaplus/captures/
uv run yys capture-tour --device 127.0.0.1:16384 --scenes courtyard,explore,shop
uv run yys inspect --config config.live.toml --scene  # 识别当前画面
uv run yys clean --dry-run           # 预览过期记录和调试文件清理
uv run yys config migrate --dry-run  # 预览配置迁移
uv run yys init --profile 新手开荒 --dry-run
uv run yys replay export <运行ID>   # 导出独立的 HTML 回放
uv run yys replay-bundle <报告目录或ZIP>
uv run yys journal list --device-identity <设备标识>
uv run yys journal resolve otherworld_demon --help
uv run yys smoke --offline --config config.example.toml
uv run yys calibrate-screen --help
uv run yys quiz verify <已获授权的密信题库.json>
uv run yys souls read <六星装配御魂详情.png>
uv run yys souls score examples/soul-scoring.json
uv run yys duel-draft replay examples/duel-draft.json
uv run yys guild-officer --help
uv run yys tray --help
uv run yys mcp --config-dir .
```

MCP 客户端可用 `yys mcp --config-dir <工作区>` 作为 stdio 进程。设备、历史和回放工具连接在同一工作区运行的本机控制台，可用 `--port` 指定端口。默认只读巡检，确需操作队列时可加 `--allow-control`，任务仍须满足本机配置审批。

Telegram、飞书和钉钉支持通过聊天查询设备、截图与战报，也可按白名单控制队列。飞书长连接和钉钉 Stream 使用 `uv sync --extra console --extra bots` 安装依赖。本机管理员通过 `PUT /api/bots/{provider}` 保存设置，`GET /api/bots` 查看运行状态。平台名称为 `telegram`、`feishu` 或 `dingtalk`。保存时设置 `enabled`、`allowed_user_ids`，以及 Telegram 的 `token` 或飞书、钉钉的 `app_id` 与 `secret_key`。需要限定会话时再提交 `allowed_chat_ids`。Telegram 私聊可单独使用个人聊天 ID。钉钉单聊使用员工 ID，群聊使用会话 ID。Windows 会加密保存密钥。

钉钉可选填 `card_template_id` 为 `/status` 启用 Stream 卡片。模板显示 `status` 和私有的 `result` 字段，刷新、暂停、继续按钮分别传入 `cardPrivateData.params.command` 的 `/status`、`/pause`、`/resume`。 [钉钉互动卡片示例](https://github.com/open-dingtalk/dingtalk-card-examples)

控制台「设置 → 存储与反馈 → 社区资源包」可预览 `.yyspack` 的签名、资产差异和可回滚版本。命令行也可用 `yys pack verify`、`yys pack preview`、`yys pack install` 和 `yys pack rollback`。维护者公钥环位于 `.maaplus/packs/trusted.json`，使用 64 字符十六进制 Ed25519 公钥作为键、维护者显示名称作为值。未知签名者需要显式确认。安装活动包后，实际运行仍须在 Studio 完成审批。

巡游要求游戏已经在指定设备前台。它保存实拍、识别报告和钱包读数，遇到邀请、购买或推广弹窗会停止。Studio 的「巡游与录制验收」可查看这些截图并校验模板，实况录制器导出的样本先进入草稿目录。

### 校验下载的 Windows 包

下载发布包以及同版的 `SHA256SUMS.txt`、`SHA256SUMS.txt.sig`，使用通过独立渠道核对过的维护者公钥校验，保留发布时的包名。 [GitHub 发布页](https://github.com/NakanoSanku/yys-maaplus/releases)

```powershell
uv run yys verify-release <发布包文件> --public-key <维护者公钥>
```

维护者推送稳定版标签前，将 32 字节十六进制签名私钥登记为 Actions 密钥 `YYS_RELEASE_ED25519_PRIVATE_KEY`，将对应公钥登记为仓库变量 `YYS_RELEASE_ED25519_PUBLIC_KEY`。发行流程检查标签、产物版本和校验和，再上传发布包和签名清单。

导航会优先使用设备或账号的本地皮肤标定，随后尝试已安装的社区皮肤。御魂评分在观察文件省略 `rules` 且工作区只有一个可用评分包时采用该包；装有多套规则时可用 `yys souls score observations.json --pack 包ID` 指定，另可用 `--config-dir` 指向装包的工作区。

`yys guild-officer read-screens members-1.png members-2.png --format csv` 从已保存的寮信息截图读取昵称、职位、本周寮勋和在线状态，保留每条观察的截图页序。完整转录可用 `guild-officer audit snapshot.json` 核对。文件中的 `schema_version` 为整数 `1`，同时提供 `guild_id`、`account_id`、`role`、周一日期 `week_start`、`total_members` 和 `pages`。每页用 `number` 和 `members`，成员行用 `id`、`name`、`weekly_activity`、`merit`。

`guild-officer preview snapshot.json request.json` 打印授权摘要。发奖请求使用 `{"action":"merit_rewards","recipients":["成员ID"]}`，活动请求使用 `{"action":"open_activity","activity":"guild_feast","weekday":5,"time":"19:00"}`，星期一为 0。核对后依次运行 `approve --revision 摘要 --confirm` 和 `reserve --revision 摘要 --approval 审批ID --confirm`，两次均携带同一对输入文件，并在 `[guild_officer]` 开启对应权限。账目由 `reconcile --outcome confirmed|cleared` 记录线下核对结果。

运行任务时，终端默认显示关键日志。任务返回的结构化结果在重定向标准输出时保留，也可以用 `--json` 在终端查看。失败行附现场报告路径。需要逐次核对识别与输入时，加 `--verbose` 将原始事件保存到本次运行的 `run.jsonl`。

单人副本可以从庭院自动进入指定的八岐大蛇关卡、永生之海 1–4 层或日轮之陨 1–3 层。选择「当前挑战页」时，先手动进入支持的单人挑战页。

## 配置与安全确认

- 配置示例附有默认值和可选字段。未知字段和非法值会触发校验，旧配置可使用 `yys config migrate` 预览并迁移。 [config.example.toml](config.example.toml)
- 任务按 `times` 目标运行。个人突破和寮突也可设置 `attack_limit`，0 表示不限，1–30 按实际入战计。试运行使用所填次数。商店、每周商店和寄养会实际领取、购买或放入。旧配置中的 `max_attacks`、`max_battles`、`max_entries`、`max_searches` 和任务 `read_only` 字段可移除。
- **会花资源、会社交、会自动恢复的开关**（例如自动登录）打开后，必须确认一次才能运行：在控制台的配置编辑器里确认保存（与文件内容绑定，改了要重新确认），或命令行加 `--confirm-risky`（只对这一次运行有效）。
- 体力耗尽可以停止或继续零体力任务。自动领食盒、御魂整理实际执行（包括奉纳）和御魂满后的自动整理均需确认。购买守卫只允许当前任务已经核对的购买步骤。

## 文档

| 文档                                  | 内容                                                                                                       |
| ------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| 运行入口、参数、判断与结束条件 | [任务索引](docs/tasks/README.md) |
| 三轮需求与验收记录 | [需求规格](docs/REQUIREMENTS.md) |
| TOML 活动包、模板和审批 | [声明式活动包](docs/EVENTS.md) |
| 桌面和手机的界面规范与验收尺寸 | [Astryx 验收规则](.claude/rules/astryx-ui.md) |

## 重新生成识别资源

```powershell
uv run python tools/migrate_legacy.py --source "D:\UserData\Documents\打包版"
```

旧版目录只读。会更新 `resource/image/`、`resource/legacy_ui_data.json`、`yys/ui/screens/` 和 `docs/MIGRATION_REPORT.json`。每项资源的画面归属写在 `tools/ui_screen_map.json`；页面文件末尾的人工校正区会保留。可加 `--output .maaplus/ui-import-review` 先审查输出。

修改识别模板、坐标或点击区域后，同步更新 UI 契约，并用实拍样本跑场景回归。 [UI 契约工具](tools/ui_contract.py) · [场景回归工具](tools/regression_harness.py)
