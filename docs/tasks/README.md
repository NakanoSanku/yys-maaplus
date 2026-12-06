# 任务逻辑说明（逐个任务重写用）

每篇说明一个任务：**做什么、按什么顺序、每一步的判断规则、什么时候结束、用到哪些识别项、和旧版有什么不同、已知问题**，每一步都链接到对应的代码行。

建议阅读顺序：

1. 先读 [00-公共机制.md](00-公共机制.md)，了解任务调度、阶段、导航、守卫、结算和日志。
2. 再挑要重写的任务，对照说明读代码，对照「旧版」一栏读 `D:\UserData\Documents\打包版\src` 下的 Auto.js 原脚本。

任务入口按键名放在 `yys/handlers/<任务键>.py`。同类任务从共享模块复用战斗、领奖和活动阶段。

## 正在使用的任务

| 任务 | 说明 | 主要代码 | 写法 | 状态（2026-11-16） |
|---|---|---|---|---|
| 探索 | [探索.md](探索.md) | [handlers/exploration.py](../../yys/handlers/exploration.py) | 状态机 | 真机跑过；只认第 1/28 章 |
| 个人突破、寮突 | [突破（个人突破与寮突）.md](突破（个人突破与寮突）.md) | [personal.py](../../yys/handlers/personal.py)、[guild.py](../../yys/handlers/guild.py) | 状态机 | 真机跑过；格子识别有隐患 |
| 业原火、御灵、单人觉醒、单人副本 | [单人副本（业原火、御灵、觉醒）.md](单人副本（业原火、御灵、觉醒）.md) | [sougenbi.py](../../yys/handlers/sougenbi.py)、[spirit.py](../../yys/handlers/spirit.py)、[awakening.py](../../yys/handlers/awakening.py)、[solo.py](../../yys/handlers/solo.py) | 状态机 | 真机跑过 |
| 一键领取邮箱奖励 | [领取邮箱.md](领取邮箱.md) | [mail.py](../../yys/handlers/mail.py) | 显式状态机 | 已实测领取和无可领取附件。领取凭据及超时已回放 |
| 一键完成庭院事务 | [庭院事务.md](庭院事务.md) | [handlers/agency.py](../../yys/handlers/agency.py) | 分阶段处理 | 实机确认领奖回执 |
| 一键祝福吉闻 | [羁绊.md](羁绊.md) | [bond.py](../../yys/handlers/bond.py) | 分阶段处理 | 刚按旧版补上，**未真机验证**，中文输入存疑 |
| 领取每日免费礼包 | [商店购买.md](商店购买.md) | [handlers/shop.py](../../yys/handlers/shop.py) | 分阶段处理 | 实测无免费礼包时回庭院，回放核对免费礼包领取印章 |
| 每周商店购买 | [每周商店.md](每周商店.md) | [weekly_shop.py](../../yys/handlers/weekly_shop.py) | 分阶段处理 | 按勾选清单购买，已实机验证勋章、友情和功勋商品 |
| 寄养 | [寄养.md](寄养.md) | [handlers/foster.py](../../yys/handlers/foster.py) | 分阶段处理 | MuMu 续签到太鼓 76，查找优化已用实拍回放验证 |
| 放置结界卡 | [放置结界卡.md](放置结界卡.md) | [handlers/barrier_card.py](../../yys/handlers/barrier_card.py) | 分阶段处理 | 支持五种卡种，按优先级选卡并公开放置 |

## 其他任务（尚未写详细说明）

| 任务（键） | 代码 | 备注 |
|---|---|---|
| 分享首领绘卷领取每日蓝票（share） | [share.py](../../yys/handlers/share.py) | 支持设置反馈等待时限和记录实际领取回执。 |
| 读取队伍预设（roster_catalog） | [roster_catalog.py](../../yys/handlers/roster_catalog.py) | 从式神录读取分组和队名，供控制台搜索选择。 |
| 悬赏封印（bounty） | [handlers/bounty.py](../../yys/handlers/bounty.py) | 可选仅领取奖励，或领奖并挑战已接取的勾玉悬赏。 |
| 地域鬼王（digui） | [handlers/digui.py](../../yys/handlers/digui.py) | 自动选榜或固定热门榜第 1–5 名，可指定普通等级、极境和出战预设。 |
| 阴界之门（yinjie） | [handlers/yinjie.py](../../yys/handlers/yinjie.py) | 核对第 36 轮起点，应用指定队伍预设并单人挑战。结算并确认返回后交还画面。 |
| 组队战斗（team） | [handlers/team.py](../../yys/handlers/team.py) | |
| 秘闻副本、英杰经验本、英杰技能本 | [secret.py](../../yys/handlers/secret.py)、[hero_experience.py](../../yys/handlers/hero_experience.py)、[hero_skill.py](../../yys/handlers/hero_skill.py) | 共用副本生命周期，识别项见 `DUNGEON_REGISTRY`。[tasks.py](../../yys/tasks.py) |
| 契灵（qiling） | [handlers/qiling.py](../../yys/handlers/qiling.py) | |
| 六道椒图（liudao） | [handlers/liudao.py](../../yys/handlers/liudao.py) | 需手动停在六道页 |
| 六道觉（liudao_jue） | [handlers/liudao_jue.py](../../yys/handlers/liudao_jue.py) | |
| 狭间暗域（dark_domain） | [handlers/dark_domain.py](../../yys/handlers/dark_domain.py) | |
| 探查（investigation） | [investigation.py](../../yys/handlers/investigation.py) | 支持普通、五倍和发现指定契灵后提前结束 |
| 斗技（duel） | [duel.py](../../yys/handlers/duel.py) | |
| 百鬼夜行（hyakki） | [hyakki.py](../../yys/handlers/hyakki.py) | 支持随机或固定鬼王位置，可接续已入场的选鬼页 |
| 超鬼王（ultra） | [ultra.py](../../yys/handlers/ultra.py) | |
| 自动道馆（dojo） | [dojo.py](../../yys/handlers/dojo.py) | |
| LBS 现世（lbs） | [lbs.py](../../yys/handlers/lbs.py) | |
| 每月活动（monthly） | [monthly.py](../../yys/handlers/monthly.py) | |

## 改写时的几条约定

- UI 现在按画面放在 `yys/ui/screens/<场景>/*.py`。旧资源导入区由脚本生成；人工修正写在对应页面末尾的校正区，详见 [UI 维护说明](../UI.md)。
- 任务注册会自动记录阶段和结果。用 `explain(...)` 补充观察到的关键证据或改变后续路径的决策。
- 会花资源、会社交的新行为，请加配置开关并放进 [console/safety.py](../../yys/console/safety.py) 的 `RISKY_TRUE_FIELDS`，这样运行前必须确认。
- 改完跑 `uv run pytest -q`；每个任务都有对应测试（见各篇「改写提示」）。
