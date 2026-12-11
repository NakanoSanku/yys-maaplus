# 声明式每月活动

将示例目录中的 `moon-trial.toml` 和 `moon-trial/` 一起复制到工作目录的 `.maaplus/events/`。将标题、挑战和结算按钮替换为本期活动实际使用的文字或模板。示例中的“月度试炼”用于离线回放。[示例活动](../examples/events/moon-trial.toml)

每个标记的 `roi = [x, y, w, h]` 位于 1280×720 画面内。用 `text` 匹配整段文字，或用 `template` 引用同名子目录中的 PNG 文件。默认置信度为 0.88。下表列出可用标记。

| 标记 | 用途 |
| --- | --- |
| `title`、`challenge`、`settlement` | 必填。标题和挑战按钮同时出现才可开始，结算返回挑战页后计数。 |
| `entry_title`、`entry` | 从已识别的入口页点击活动，须成对声明。进入活动页后手动启动时可省略。 |
| `locked`、`unlocked` | 等待已锁阵标记，可点击对应的未锁阵标记。 |
| `failure` | 失败结算。 |
| `no_tickets`、`limit`、`fatigue` | 看到对应提示后结束活动并记录原因。 |

`preset` 支持编号如 `"1-1"` 或 `"分组名/队伍名"`。`timed_exit_ms` 为从确认进入战斗起到启动退战的毫秒数，0 表示打到结算。`max_runs` 和本次请求次数中较小的一项是实际目标。

在本机预览包内容，按命令输出的 SHA-256 审批。

```sh
uv run yys plugins inspect moon-trial
uv run yys plugins approve moon-trial --digest <SHA-256>
```

在设备的配置文件中启用活动。

```toml
[plugins]
enabled = true
event_id = "moon-trial"
```

保存并确认配置后，可在控制台队列中添加“每月活动”，或执行 `uv run yys run monthly --times 1`。自定义工作目录时，审批与运行须指定同一个 `--config-dir`。修改 TOML 或任一模板后须重新审批内容摘要。购买和资源不足的全局守卫在活动每次识别前运行。

`[adapters]` 为各适配器命名，值 `"trace"` 写入任务日志，值 `"journal"` 将通知追加至 `.maaplus/plugin-notifications/<活动 ID>.jsonl`。`[hooks]` 下的 `on_task_finished` 和 `on_failure_report` 可列出已注册的适配器名。通知包含活动 ID、适配器名、钩子名、运行 ID 和状态。

本机控制台还提供 `PUT /api/plugins/events/{event_id}` 安装包，请求正文包含 `toml` 字符串与以文件名为键、Base64 内容为值的 `images` 对象。`GET` 同一路径可预览摘要，向 `POST /api/plugins/events/{event_id}/approve` 提交 `{"digest":"…"}` 可审批。局域网操作员访问这些接口会收到 403。
