# 逢魔之时

从町中进入「逢魔之时」后，选择双入口大厅右侧的「现世逢魔」。任务键为 `demon_encounter`，每日 17:00–23:00 开放。

## 运行

依次处理当日现世探索、免费宝箱、密信和受配置许可的首领。可以离线导入用户有权使用的题库。on_unknown_quiz 决定跳过或进入手动挂起。

## 结束与恢复

付费宝箱只取消。`boss_join_until` 设置停止加入首领集结的时间，默认 21:00。已加入的集结按 `assembly_wait_ms` 等候开战。

[任务实现](../../yys/handlers/demon_encounter.py) · [配置样例](../../config.example.toml) · [任务索引](README.md)
