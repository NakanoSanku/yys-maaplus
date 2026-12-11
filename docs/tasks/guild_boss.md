# 首领退治

入口为「首领退治」。任务键为 `guild_boss`。

## 运行

根据 targets 查找已开启的退治首领，应用预设并进入战斗。claim_rewards 决定是否领取奖励。

## 结束与恢复

每次结算累加已完成数量。入口未开启、超时或次数用尽时结束。

[任务实现](../../yys/handlers/guild_boss.py) · [配置样例](../../config.example.toml) · [任务索引](README.md)
