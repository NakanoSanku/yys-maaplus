# 任务逻辑说明（逐个任务重写用）

每篇说明一个任务：**做什么、按什么顺序、每一步的判断规则、什么时候结束、用到哪些识别项、和旧版有什么不同、已知问题**，每一步都链接到对应的代码行。

建议阅读顺序：

1. 先读 [00-公共机制.md](00-公共机制.md)，了解任务调度、阶段、导航、守卫、结算和日志。
2. 再挑要重写的任务，对照说明读代码，对照「旧版」一栏读 `D:\UserData\Documents\打包版\src` 下的 Auto.js 原脚本。

> 专用规则、状态和步骤已合回对应任务文件。合并后的链接指向文件，请按函数名查找；其他旧行号仅作参考。

## 正在使用的任务

| 任务 | 说明 | 主要代码 | 写法 | 状态（2026-11-16） |
|---|---|---|---|---|
| 探索 | [探索.md](探索.md) | [handlers/exploration.py](../../yys/handlers/exploration.py) | 状态机 | 真机跑过；只认第 1/28 章 |
| 个人突破、寮突 | [突破（个人突破与寮突）.md](突破（个人突破与寮突）.md) | [handlers/raid.py](../../yys/handlers/raid.py) | 状态机 | 真机跑过；格子识别有隐患 |
| 业原火、御灵、单人觉醒、单人副本 | [单人副本（业原火、御灵、觉醒）.md](单人副本（业原火、御灵、觉醒）.md) | [handlers/battle.py](../../yys/handlers/battle.py) | 状态机 | 真机跑过 |
| 领取邮箱 | [领取邮箱.md](领取邮箱.md) | [handlers/claims.py](../../yys/handlers/claims.py) | 分阶段处理 | 真机跑过；比旧版少了已读/删除和插画弹窗 |
| 每日一签、庭院加成 | [每日一签与庭院加成.md](每日一签与庭院加成.md) | [handlers/claims.py](../../yys/handlers/claims.py) | 分阶段处理 | 真机跑过；分不清「已领」 |
| 庭院事务 | [庭院事务.md](庭院事务.md) | [handlers/agency.py](../../yys/handlers/agency.py) | 分阶段处理 | 一键完成刚按旧版补上，**未真机验证** |
| 花合战 | [花合战.md](花合战.md) | [handlers/rewards.py:25](../../yys/handlers/rewards.py#L25) | 分阶段处理 | 真机跑过；缺跳过新皮肤 |
| 羁绊（吉闻祝福） | [羁绊.md](羁绊.md) | [handlers/rewards.py:53](../../yys/handlers/rewards.py#L53) | 分阶段处理 | 刚按旧版补上，**未真机验证**，中文输入存疑 |
| 插画 | [插画.md](插画.md) | [handlers/rewards.py:154](../../yys/handlers/rewards.py#L154) | 分阶段处理 | 基本是空任务，建议并入邮箱 |
| 商店购买（免费礼包） | [商店购买.md](商店购买.md) | [handlers/shop.py](../../yys/handlers/shop.py) | 分阶段处理 | 只读跑过；实际领取未验证 |
| 每周商店 | [每周商店.md](每周商店.md) | [handlers/shop.py](../../yys/handlers/shop.py) | 分阶段处理 | 只读跑过；实际购买未验证 |
| 寄养 | [寄养.md](寄养.md) | [handlers/foster.py](../../yys/handlers/foster.py) | 分阶段处理 | 真机跑过；点空位那步未确认 |

## 其他任务（尚未写详细说明）

| 任务（键） | 代码 | 备注 |
|---|---|---|
| 分享蓝票（share） | [handlers/rewards.py:11](../../yys/handlers/rewards.py#L11) | 只打开二维码分享再关闭领奖，不发给任何人 |
| 悬赏封印（bounty） | [handlers/bounty.py](../../yys/handlers/bounty.py) | |
| 地域鬼王（digui） | [handlers/digui.py](../../yys/handlers/digui.py) | |
| 组队战斗（team） | [handlers/team.py](../../yys/handlers/team.py) | |
| 秘闻副本、英杰经验/技能本 | [handlers/dungeon.py](../../yys/handlers/dungeon.py) | 共用副本处理器，识别项见 [tasks.py](../../yys/tasks.py) `DUNGEON_REGISTRY` |
| 契灵（qiling） | [handlers/qiling.py](../../yys/handlers/qiling.py) | |
| 六道椒图（liudao） | [handlers/liudao.py](../../yys/handlers/liudao.py) | 需手动停在六道页 |
| 六道觉（liudao_jue） | [handlers/liudao_jue.py](../../yys/handlers/liudao_jue.py) | |
| 狭间暗域（dark_domain） | [handlers/dark_domain.py](../../yys/handlers/dark_domain.py) | |
| 探查、斗技、百鬼夜行、超鬼王、道馆、LBS、月活动、黄金之河、活动二阶段 | [handlers/activities.py](../../yys/handlers/activities.py) | 手动进入的活动类；移植情况见 [../PORTING.md](../PORTING.md) |
| 一键每日（daily）、一键绘卷（scroll） | [daily.py](../../yys/daily.py)、[daily.py](../../yys/daily.py) | 命令行用的组合任务；控制台里已改为「组合方案」，逐项排队 |

## 改写时的几条约定

- UI 现在按画面放在 `yys/ui/screens/<场景>/*.py`。旧资源导入区由脚本生成；人工修正写在对应页面末尾的校正区，详见 [UI 维护说明](../UI.md)。
- 新增步骤记得写 `explain(...)` / `self.explain(...)`，日志里才看得到【逻辑】说明。
- 会花资源、会社交的新行为，请加配置开关并放进 [console/safety.py](../../yys/console/safety.py) 的 `RISKY_TRUE_FIELDS`，这样运行前必须确认。
- 改完跑 `uv run pytest -q`；每个任务都有对应测试（见各篇「改写提示」）。
