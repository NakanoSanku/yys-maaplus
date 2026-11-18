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
| 领取邮箱 | [领取邮箱.md](领取邮箱.md) | [mail.py](../../yys/handlers/mail.py) | 显式状态机 | 无附件分支有真机记录，领取和超时分支有离线测试 |
| 每日一签、庭院加成 | [每日一签与庭院加成.md](每日一签与庭院加成.md) | [signin.py](../../yys/handlers/signin.py)、[courtyard_bonus.py](../../yys/handlers/courtyard_bonus.py) | 分阶段处理 | 真机跑过；分不清「已领」 |
| 庭院事务 | [庭院事务.md](庭院事务.md) | [handlers/agency.py](../../yys/handlers/agency.py) | 分阶段处理 | 一键完成刚按旧版补上，**未真机验证** |
| 花合战 | [花合战.md](花合战.md) | [flower.py](../../yys/handlers/flower.py) | 分阶段处理 | 真机跑过；缺跳过新皮肤 |
| 羁绊（吉闻祝福） | [羁绊.md](羁绊.md) | [bond.py](../../yys/handlers/bond.py) | 分阶段处理 | 刚按旧版补上，**未真机验证**，中文输入存疑 |
| 插画 | [插画.md](插画.md) | [illustration.py](../../yys/handlers/illustration.py) | 分阶段处理 | 基本是空任务，建议并入邮箱 |
| 商店购买（免费礼包） | [商店购买.md](商店购买.md) | [handlers/shop.py](../../yys/handlers/shop.py) | 分阶段处理 | 实测无免费礼包时回庭院，首次领取缺奖励截图 |
| 每周商店 | [每周商店.md](每周商店.md) | [weekly_shop.py](../../yys/handlers/weekly_shop.py) | 分阶段处理 | 实购六种勋章商品，特殊页御灵门票已售罄 |
| 寄养 | [寄养.md](寄养.md) | [handlers/foster.py](../../yys/handlers/foster.py) | 分阶段处理 | MuMu 续签到太鼓 76，查找优化已用实拍回放验证 |
| 放置结界卡 | [放置结界卡.md](放置结界卡.md) | [handlers/barrier_card.py](../../yys/handlers/barrier_card.py) | 分阶段处理 | 支持五种卡种，MuMu 已核对库存和预览 |

## 其他任务（尚未写详细说明）

| 任务（键） | 代码 | 备注 |
|---|---|---|
| 分享蓝票（share） | [share.py](../../yys/handlers/share.py) | 只打开二维码分享再关闭领奖，不发给任何人 |
| 悬赏封印（bounty） | [handlers/bounty.py](../../yys/handlers/bounty.py) | |
| 地域鬼王（digui） | [handlers/digui.py](../../yys/handlers/digui.py) | |
| 组队战斗（team） | [handlers/team.py](../../yys/handlers/team.py) | |
| 秘闻副本、英杰经验本、英杰技能本 | [secret.py](../../yys/handlers/secret.py)、[hero_experience.py](../../yys/handlers/hero_experience.py)、[hero_skill.py](../../yys/handlers/hero_skill.py) | 共用副本生命周期，识别项见 `DUNGEON_REGISTRY`。[tasks.py](../../yys/tasks.py) |
| 契灵（qiling） | [handlers/qiling.py](../../yys/handlers/qiling.py) | |
| 六道椒图（liudao） | [handlers/liudao.py](../../yys/handlers/liudao.py) | 需手动停在六道页 |
| 六道觉（liudao_jue） | [handlers/liudao_jue.py](../../yys/handlers/liudao_jue.py) | |
| 狭间暗域（dark_domain） | [handlers/dark_domain.py](../../yys/handlers/dark_domain.py) | |
| 探查（investigation） | [investigation.py](../../yys/handlers/investigation.py) | 可从探索进入 |
| 斗技（duel） | [duel.py](../../yys/handlers/duel.py) | |
| 百鬼夜行（hyakki） | [hyakki.py](../../yys/handlers/hyakki.py) | |
| 超鬼王（ultra） | [ultra.py](../../yys/handlers/ultra.py) | |
| 自动道馆（dojo） | [dojo.py](../../yys/handlers/dojo.py) | |
| LBS 现世（lbs） | [lbs.py](../../yys/handlers/lbs.py) | |
| 每月活动（monthly） | [monthly.py](../../yys/handlers/monthly.py) | |
| 黄金之河（golden） | [golden.py](../../yys/handlers/golden.py) | 默认关闭 |
| 活动二阶段（event_phase2） | [event_phase2.py](../../yys/handlers/event_phase2.py) | 默认关闭 |
| 一键每日（daily）、一键绘卷（scroll） | [daily.py](../../yys/handlers/daily.py)、[scroll.py](../../yys/handlers/scroll.py) | CLI 按顺序运行子任务，控制台以组合方案逐项排队 |

## 改写时的几条约定

- UI 现在按画面放在 `yys/ui/screens/<场景>/*.py`。旧资源导入区由脚本生成；人工修正写在对应页面末尾的校正区，详见 [UI 维护说明](../UI.md)。
- 任务注册会自动记录阶段和结果。用 `explain(...)` 补充观察到的关键证据或改变后续路径的决策。
- 会花资源、会社交的新行为，请加配置开关并放进 [console/safety.py](../../yys/console/safety.py) 的 `RISKY_TRUE_FIELDS`，这样运行前必须确认。
- 改完跑 `uv run pytest -q`；每个任务都有对应测试（见各篇「改写提示」）。
