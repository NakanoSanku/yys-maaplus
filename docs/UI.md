# UI 按画面组织

**文件夹按任务场景划分，一个 UI 文件仍只描述一个游戏画面或弹窗。任务负责串起这些画面。**

例如，领取邮箱是一条任务线，但不是一个画面：

```text
庭院 courtyard.py
  → 邮箱列表 mail.py
  → 全部领取确认 mail_claim_confirm.py
  → 获得奖励 reward_dialog.py
  → 邮箱列表 / 庭院
```

觉醒也是一样：`explore.py` → `awakening_tower.py` → `awakening_challenge.py` → `battle_prepare.py` → `battle.py` → 结算画面。

## 文件放在哪里

| 位置                                          | 放什么                                                  |
| --------------------------------------------- | ------------------------------------------------------- |
| `yys/ui/screens/<场景>/<画面>.py`                  | 这个画面的模板、颜色、OCR、点击区域、格子坐标、截图参考 |
| `yys/ui/screens/__init__.py`                | 画面目录 `SCREENS`，不定义识别规则                    |
| `yys/ui/legacy.py`                          | 旧任务名到页面识别项的兼容索引，不创建识别对象          |
| `yys/ui/live.py`、`ocr.py`、`round3.py` | 兼容旧导入的别名；识别定义已移入对应页面                |
| `yys/handlers/raid.py`、`digui.py`              | 读取页面数据的辅助函数；格子识别本身在页面文件中        |
| `yys/handlers/`                          | 点击顺序、重试、计数、状态切换等任务行为                |
| `tools/ui_screen_map.json`                  | 旧 JSON 中每一项属于哪个页面的明确映射                  |
| `resource/legacy_ui_data.json`              | 旧版原始配置存档，供尚使用旧结构的策略参数读取          |

不同任务遇到同一种奖励弹窗，都引用 `reward_dialog.py`。通用返回箭头这类跨页面公共控件可集中复用，但不能把入口、挑战、结算重新拼成一个“任务 UI”。`courtyard_return.py` 是这种公共返回控件。

同一画面的按钮状态可以放在一起，例如“阵容已锁定/未锁定”。进入另一页或打开独立弹窗，就另建文件。UI 文件不负责判断下一步该执行哪个任务。

## 场景目录

```text
yys/ui/screens/
├─ mail/                邮箱
│  ├─ mail.py           邮箱列表
│  ├─ mail_claim_confirm.py
│  └─ mail_delete_confirm.py
├─ exploration/         探索章节、地图、换狗粮
├─ raid/                个人突破与寮突破
├─ qiling/              契灵地图、挑战、组队
├─ liudao/              月之海
├─ liudao_jue/          孔雀国
├─ battle/              公共准备、战斗、结算
├─ common/              通用弹窗、返回、网络提示
└─ __init__.py          统一画面索引 SCREENS
```

共 27 个场景目录、220 个画面文件。完整分类如下：

| 目录 | 场景 |
| --- | --- |
| `common/` | 公共弹窗与系统 |
| `courtyard/` | 庭院与入口 |
| `daily/` | 日常领取与社交 |
| `mail/` | 邮箱 |
| `shop/` | 商店 |
| `guild/` | 阴阳寮与结界 |
| `foster/` | 结界寄养 |
| `bounty/` | 悬赏封印 |
| `battle/` | 公共战斗与结算 |
| `exploration/` | 探索 |
| `awakening/` | 觉醒副本 |
| `soul/` | 御魂与业原火 |
| `spirit/` | 御灵 |
| `raid/` | 个人与寮突破 |
| `digui/` | 地域鬼王 |
| `team/` | 组队与现世 |
| `inventory/` | 式神与御魂整理 |
| `dungeons/` | 其他挑战副本 |
| `activities/` | 活动与竞猜 |
| `liudao/` | 六道之门·月之海 |
| `liudao_jue/` | 六道之门·孔雀国 |
| `qiling/` | 契灵 |
| `dark_domain/` | 狭间暗域 |
| `hero/` | 英杰试炼 |
| `secret/` | 秘闻副本 |
| `duel/` | 斗技 |
| `hyakki/` | 百鬼夜行 |

目录只负责整理文件，不负责串联任务。多个任务共用的画面只保留一份：例如各玩法共享 `battle/` 中的准备与战斗画面，奖励弹窗统一引用 `common/reward_dialog.py`。玩法独有的结算仍放在该玩法目录。

画面 ID 保持不变，例如 `locator('mail', '一键领取')` 仍可使用；直接 Python 导入则使用完整场景路径。

## 怎么使用

### 在 WebUI 中调试

本机打开控制台，进入 **开发工具 → 开发者工作台**。

1. 左侧先按任务场景筛选，再选择一个游戏画面，对应 `yys/ui/screens/<场景>/<画面>.py`。
2. 切换画面时自动加载第一张关联测试截图，并在截图下拉框中显示当前选择。没有关联截图时清空预览；可以手动导入 **1280 × 720** 游戏截图、选择其他测试截图，或获取已配置设备的截图。
3. 右侧选择识别项。在截图上框选识别区、点击区，调整识别阈值、OCR 文字或颜色参数。模板通过「选择模板文件」从电脑导入，或通过「从模板库选择」搜索并预览已有图片；支持多选和逐张移除，也可以直接从截图裁剪。
4. 点击「测试当前项」或「测试整个画面」，查看命中框、分数、文字和耗时。测试使用当前草稿，通过真实 Maa 识别引擎处理静态截图，不执行点击或任务。
5. 确认效果后点击「保存页面配置」。工作台立即使用新参数，**游戏任务需要重启控制台服务后才会加载新配置**。

支持新增模板或 OCR 识别项；新增后通过 `locator('画面 ID', '识别项名称')` 引用，任务顺序仍在任务层编写。切换到首页或设置会保留草稿，切换游戏画面或关闭网页时提示未保存修改。

保存写入对应画面的 `SCREEN CUSTOMIZATIONS` 人工校正区中的 `WORKBENCH_CONFIG`，不会覆盖已有手写逻辑，重新运行旧资源导入工具也会保留此区域。同一原生识别对象的不同名字会同步识别参数，点击区域分别保留。源码已被外部修改时会拒绝覆盖，需重新载入页面后调整。

- 原文件备份：`<workspace>/.maaplus/workbench/backups/<画面 ID>/<版本哈希>.py`。
- 测试截图缓存：`<workspace>/.maaplus/workbench/images/`。
- 裁剪模板：`resource/image/workbench/<画面 ID>/`，文件名按内容生成，重复裁剪不会覆盖其他模板。
- 本地导入的模板也保存到上述目录，尺寸不超过 1280 × 720、每张不超过 12 MB、每个识别项最多 32 张。导入后先进入草稿，保存页面配置后才写入识别定义；移除选择不会删除图片文件。

工作台与 `/api/developer/*` 接口仅限本机管理员访问，局域网配对会话不可访问。页面定义仍以项目源码为准，不随控制台 `--config-dir` 移动。

### 在任务代码中引用

直接引用页面类：

```python
from yys.ui.screens.mail.mail import MailUI

hit = tick.match(MailUI.一键领取)
```

需要尊重配置中的点击区域时，使用页面 ID：

```python
from yys.ui import click, locator

tick.match(locator('mail', '一键领取'))
click(tick, 'mail', '一键领取')
click(tick, 'mail_claim_confirm', '全部领取确定')
```

`click` 会先识别，再优先使用 `CLICK_AREAS`，否则点击识别结果。不要把“用标题确认当前页面，然后点另一个位置”的动作改成直接点标题。

旧调用 `locator('领取邮箱', '一键领取')` 仍指向同一个对象。保留它是为了兼容动态任务参数、旧截图标注和测试；新代码优先用页面名。

## 一个页面文件包含什么

- `SCREEN_ID` / `SCREEN_NAME`：文件对应的画面，移动目录不改变 ID。
- `SCENARIO` / `SCENARIO_NAME`：所属任务场景及中文名称，用于工作台筛选。
- `FIXTURES`：已有截图的标注文件；为空表示尚未关联截图，不能据此认定实机验证通过。
- `XxxUI` / `LOCATORS`：页面识别项。
- `CLICK_AREAS`：与识别位置不同的点击区域。
- `DATA`：这个页面的固定坐标、格子和滑动区域。
- `SETTLEMENTS`：该结算画面的点击方式。
- `LEGACY` / `METADATA`：原始项的别名和来源，方便追溯。

同图、不同点击目标的旧识别项暂不合并，避免改变缓存、点击区域和测试中的对象身份。它们已归入同一个页面文件。

## 修改页面与重新导入

页面文件前半段来自旧资源导入，末尾 `# BEGIN SCREEN CUSTOMIZATIONS` 后是人工校正区。实测模板、OCR、派生格子和修正都放在**这个页面自己的校正区**；导入器会保留它。扩展页面类或更新识别项后，同步更新 `LOCATORS`。

如果旧资源里新增识别项，先在 `tools/ui_screen_map.json` 指定页面。没有归属就报错，不会按任务名生成大文件。

可先导入到临时目录比较：

```powershell
uv run python tools/migrate_legacy.py --source "D:\UserData\Documents\打包版" --output .maaplus/ui-import-review
```

确认差异后，省略 `--output` 即可更新本项目。不要修改临时输出作为正式修正：正式校正写在 `yys/ui/screens/` 的对应文件中。

完全新建的页面可直接手写在对应场景目录，填写上述字段。在 `tools/ui_screen_map.json` 的 `screens` 中登记 `title` 和 `scenario`，并加入 `SCREENS`；如果关联旧资源，再补 `owners` 映射。新增场景同时在 `scenarios` 中登记中文名称。不要放回 `ui/live.py` 或新增按“第几轮移植”分组的 UI 文件。

## 如何检查

```powershell
uv run yys doctor
uv run yys inspect --image path/to/screenshot.png --group mail
uv run pytest -q
```

`inspect` 默认按页面输出，`--group` 接受页面 ID，也兼容旧分组名。使用 `--image` 时只读本地截图，不连接设备。

`tests/test_ui_screens.py` 检查唯一页面归属、旧识别与动作的兼容性、重新生成是否保留手工修正，以及业务代码中是否又出现页面识别定义。

### 实机截图的存储预算

全屏 PNG 与标注等附属文件合计须小于 25 MB。单个按钮、确认弹窗或结果提示可以通过 `tools/promote_fixture.py --crop x y width height` 保留原始像素和屏幕坐标。每张区域图都要有人工审阅记录及识别断言，所有区域图合计须小于 9.6 MB。两个预算均按十进制字节计。

2026-11-18 盘点时，全屏图 23 张，共 22.54 MB。区域图从原有的 21 张、1.70 MB 增至 48 张、3.91 MB，平均每张约 82 KB。区域图预算按当时登记的 39 个任务、每个任务平均三张区域图估算，可在任务间调配。尺寸为 1280 × 720 的截图始终计入全屏预算。

本次重构保留了原来的 982 个识别项、点击参数和任务行为。页面归属依据现有流程、旧版资源及已有截图整理；没有截图的活动页仍需实机补证据。归属拆分不代表未验证玩法已经实测通过，功能状态仍看 `TODO.md` 和 `LIVE_TEST.md`。
