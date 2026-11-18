# Live verification — 2026-11-12

> 2026-11-16 清理：文中提到的测试输出、操作记录 JSON、验证记录、控制台评审等文件已删除，需要时可在 git 提交 `f9b4cd3` 中找到。

## 邮箱日志实测 — 2026-11-18

在 MuMu 庭院运行 `uv run --locked yys run mail --config config.live.toml`。识别到领取确认框和奖励，返回庭院后以 `claimed=true` 完成。默认 `run.jsonl` 写入 7 条关键事件，其中 4 条阶段、1 条奖励证据、1 条开始和 1 条完成。本次运行编号为 `dbe2e08becdb475c90cd23445fb3eea7`。

契灵实测中，在原生识别进行时停止任务会让框架抛出识别中断。控制台现在只记录停止或跳过的终态并保留已确认进度。回归覆盖了两种操作和后续队列。真实运行异常仍生成失败报告。

## 识别与日志性能 — 2026-11-18

使用庭院、探索、庭院事务列表和回执、召唤、契灵地图与战斗及结算、地鬼、月之海共 10 张 1280×720 实拍画面，每张预热后重复 16 次。测量包含识别、场景判断和日志处理，使用相同的截图与模板。

| 单帧回放 | 中位数 | P95 |
| --- | ---: | ---: |
| 原默认日志 | 402 ms | 587 ms |
| 缩小三个识别范围 | 313 ms | 465 ms |
| 再复用同帧截图摘要 | 206 ms | 325 ms |

结界换肤、契灵全部召唤、商店全买缩小搜索区域后，回放的场景标识、匹配框和 OCR 文本指纹与优化前一致。默认日志的单帧中位耗时下降约 49%，P95 下降约 45%。实际跑图还包括设备取图、动画和网络等待。

优化后在 MuMu 串联「邮箱 → 寄养 → 邮箱」，三项均完成，寄养读取已有倒计时，最后返回庭院。三项各写 4 条关键日志。寄养运行编号为 `10a24ee6ceaa49579830d293b708fa5a`。

在本机控制台搜索「邮箱」并加入队列，确认开始前显示下一项。通过界面启动 MuMu，运行 `0a1f8e5aaa5c4cffa6356507a2a6069d` 返回庭院，写入 4 条关键日志。通过队列行打开邮箱日志，页面和导出的文本均为 4 条，「仅看异常」为空。桌面与 390 px 手机视口均验证了日志详情。

## 一键每日 CLI 与庭院事务实测 — 2026-11-18

常规 CLI 一键每日使用实机队列。庭院事务实际点击「一键完成」，取消了一次经验提取确认框，之后出现「领取成功」，可见每日体力补给、结界奖励、体力食盒和阴阳寮补给。旧运行 `4d89242060ad46b4b1a6e587fc862658` 在回执出现前开始返回，回执挡住左上返回键。新版等待整体回执，从留在屏幕上的同一张回执恢复。奖励记录为 `reward_seen=true`，恢复时未再次一键完成。

后续庭院加成从特殊页切到日常页时出现连接遮挡。确认日常页签之后再扫描，复跑正常退出并续跑邮箱。最后九项均有终态，4 项完成、5 项条件跳过，CLI 退出码 0，日志末项为邮箱，画面回到庭院。花合战本轮实领任务奖励，商店和邮箱分别确认没有可领礼包和邮件。 [庭院事务实拍夹具](../tests/fixtures/live/round3_courtyard_agency/expected.json)

## 队伍预设与觉醒实测 — 2026-11-18

从觉醒火麒麟十层打开队伍预设，选择「日常」组的第 6 队「觉醒 5s」。实际确认了御魂更换，再点同一队的快捷更换，看到「全队正在使用预设御魂和阴阳术」。点出战后回到挑战页并出现「设置成功」。

手动确认上述两处提示后运行 `uv run --locked yys run awakening --times 10 --config config.live.toml`。十层实际完成 **10/10**，运行编号 `012f91d9147648ca9bdef4c2f90740c9`。补入四张预设切换画面和一张显示通关时间 00:05 的达摩结算截图。 [预设截图](../tests/fixtures/live/preset_switch/expected.json) · [觉醒结算截图](../tests/fixtures/live/awakening_settlement/expected.json)

从觉醒挑战页启动御灵任务，自动走探索和御灵选择页，进入暗白藏主三层。指定 `preset = "日常/御灵10-12s"`，实拍确认框、装备动画、叠在一起的提示和队伍出战。装备窗口关闭后仍需等游戏处理完毕，复查时取得全队正在使用预设的提示后才开战。

御灵结算中出现过「正在连接」。恢复时一度只显示挑战页，阵容控制条消失。从探索重新进入后控制条恢复。修复后的运行 `59b0250d579943e9b0466abbc76a373d` 实际经历了这条恢复路径，自动重新确认预设，最终完成暗白藏主三层 **8/8**。此前另一次在结算时超时的挑战未计入这八次。补入连接遮挡、阵容控制条缺失及恢复、叠放提示和 00:10 的达摩奖励截图。 [御灵阵容截图](../tests/fixtures/live/spirit_formation/expected.json) · [御灵结算截图](../tests/fixtures/live/spirit_result_御灵胜利结算/expected.json)

插队首次实测 `e9de322505df41ad94fa8c9250240ed3` 中，火麒麟十层自动确认「日常/觉醒5s」并完成 **4/10**，御灵插队后自动确认「日常/御灵10-12s」并取得 **5/6**。第六场出现「正在连接」，随后游戏明确提示「在您断线期间当前战斗已经结束」。旧守卫使两项均失败。手动确认后直接回到御灵挑战页，看到门票共消耗六张（281 → 275），没有出现第六场结算。修复后的守卫仅确认这一已识别的弹窗。回放分别验证了返回挑战页时保留原胜场并报告结果未确认，以及恢复后出现结算时正常计入该场。 [断线和返回截图](../tests/fixtures/live/network_dialog/expected.json)

插队复测 `b9ccc1ee1b6248fabb94d13380c21a27` 中，觉醒在第 4 场结算后让出界面，御灵切换自己的御魂及出战队伍后完成 **6/6**。觉醒自动导航回火麒麟十层，再次收到「日常/觉醒5s」全队御魂及出战确认，从已完成的 4 场续跑到 **10/10**。同一份精简日志共 33 条，记录两项终态及觉醒的第二次换装。

觉醒现在通过层名和同一行红色标记确认层数。回放验证首次点击没响应时在原页重试，层数已经正确时跳过点击。MuMu 另实测九层、十层的选择和屏幕确认，未发起挑战，随后从十层挑战页经探索自动进入契灵之境。 [觉醒层数截图](../tests/fixtures/live/awakening_title/expected.json)

通用单人副本从已打开的火麒麟十层挑战页启动。运行 `dda8761046e345858b5052ee4492894f` 在首场前确认「日常/觉醒5s」预设御魂、阴阳术和出战，完成 **6/6 胜**，默认日志 14 条。接续的签到自动从挑战页经探索和庭院抵达庭院事务。

## 2026-11-18 探查与邮箱衔接

契灵之境的队伍预设弹在屏幕右侧，旧版中间面板的识别区会读到背景或别的行。按实拍调整组名、队名、紫色选中边框及同排御魂按钮。运行 `678ff816922f453dbed913ba8341de6f` 先确认替换契灵、全队预设御魂及「契灵/探查」出战，再完成 **8 次实际进攻、8/8 胜**。探查按钮标注每场 6 体力。第八场结算后返回探索，接续邮箱 `a06ae49276d94749bf35f5890ffd16bd` 自动进入邮箱，确认无可领取邮件后返回庭院。 [探查预设与结算截图](../tests/fixtures/live/investigation/expected.json)

同一角色的悬赏入口是庭院左上圆形「封」徽章，旧图色在当前主题下未命中。补充模板后，常规队列 `4861fd01cd24460aaba96045189c0d46` 从庭院自动打开悬赏面板，确认没有可领取的奖励和可执行的勾玉悬赏，记录跳过并返回庭院。当天面板的协作行显示自己 12/12、好友 0/8，另外三项为金币和碎片奖励。 [悬赏入口与面板截图](../tests/fixtures/live/bounty/expected.json)

刷新后，从町中交接悬赏时出现入口超时。报告显示停在庭院，最后一次输入是町中返回。连续采集十帧发现徽章边缘随扫光变化，匹配得分最低为 0.86。将模板收在固定的「封」字后，十帧均命中，得分约 0.99。实机重新打开面板。唐纸伞妖、涂壁、独眼小僧、鲤鱼精四张委托均无勾玉，正常队列 `1982d7d8e0b9407297400d4ef360ed91` 记为跳过，进攻 0 次，返回庭院。

## 2026-11-18 百鬼夜行与邮箱衔接

从庭院经町中进入百鬼夜行。首次进入时关闭模式设置并确认游戏提示，实测画面使用节能模式。先实拍核对押注、投豆栏和契约书，手动测得一次投豆使豆数从 250 变为 245，回到入口时门票从 3581 变为 3580。队列按「押」确认后点开始，见投豆图标才开始撒豆。见到契约书并回到入口后计为完成。

常规队列运行 `278637acd12d433caed730a76e9228d2` 从庭院自动进入，确认开局及完成均为 **8/8 局**。重新查看入口，门票从 **3580 → 3572**。接续邮箱 `b81b2705b5904f528672f3890f8e81d4` 经町中返回庭院并打开邮箱，确认无可领取邮件后回到庭院。

自动运行中第 2 局的契约书显示获得 6 片碎片。第一局从识别投豆界面到游戏倒计时归零约 91 秒。原实测日志在投豆时提前报等待。调整后用采集的原图和采集时间回放，读到 22 次倒计时，持续约 91 秒，没有等待告警。倒计时停止变化时，等待日志保留最近识别到的剩余秒数。 [町中入口、投豆和契约书截图](../tests/fixtures/live/hyakki/expected.json)

## 2026-11-18 契灵结契实测

火灵数量标在蓝色水柱下方。旧识别区漏掉了实际 `×1`，修正后能从契灵之境自动打开火灵结契。结契预设的面板在中间，地图探查的面板靠右。两个入口分别定位，结契队伍仅显示一部分时先滚动到同排御魂按钮完整可见。

火灵 `d107e2e5e7c04cf2bd4229b7adb80671` 选中「契灵/火灵」，点击御魂图标后游戏提示需要先在队伍详情中设定全队式神御魂。该轮停在备战，进攻 0 次。修正后日志会说明该预设没有保存全队御魂。

小黑 `79219c42742240a98a0b73bf27a0f7ec` 自动确认「契灵/小黑」换装和出战，实际进攻一次后战败并返回探索，未发生捕获。再打开详情确认备注为「绿标萤草」，萤草和夜溟彼岸花的预设御魂位均为空；队伍的通用换装成功提示没有反映这两名式神的空位。 [契灵识别截图](../tests/fixtures/live/qiling/expected.json)

镇墓兽实测 `5c7bbcd045b14a479b60388c5e2c57a2` 临时在游戏内只优先搜索镇墓兽。先确认「契灵/探查」御魂和出战，记录 6 次实际探查后打开镇墓兽结契页，再使用带技能备注的「契灵/镇墓兽」预设确认御魂和出战。第一战实际出现捕获详情及达摩奖励，19:26:28 回到地图后进度变为 1/6。已补空位、`×1`、捕获详情和达摩奖励原图。探查只在确认实际空位时点击，单人结契只在识别到捕获详情且结算结束后计数。 [契灵实拍夹具](../tests/fixtures/live/qiling/expected.json) · [搜索设置与规则](../tests/fixtures/live/qiling_search_settings/expected.json)

用 30 勾玉购入 6 张强力探查符，原有勾玉 1043 降至 1013。运行 `929f1ed80bd240b490101a608720c06b` 完成 6 场五倍探查，每场需 1 张符和 30 体力。火灵从 1 增至 2，镇墓兽未出现。符耗尽后游戏仍保留五倍勾选，点击探查会出现「强力探查符不足」和购买窗。修复后从实拍的购买窗启动 `01ca5b9bc49d417286210512beb9c946`，自动关闭窗并按明确原因跳过，进攻、购买均为 0，随后 `bc7ab2b91b5b4772b895b02b39a2ad49` 邮箱完成。已恢复四个优先搜索项目全选及普通探查，重新打开设置核实已保存，从搜索规则弹窗出发也能自动返回地图。

用契忆商店的现有货币兑换 5 颗鸣契石，契忆从 219 降至 69。点镇墓兽空位进入定向鸣契，确认数量 5 和目标名称。发现动画短暂显示 `×0`，稳定后地图显示 `×5`。已把这个动画和定向鸣契画面补入夹具。[契灵实拍夹具](../tests/fixtures/live/qiling/expected.json)

定向召出的批次 `d4493aec9d8548df9b7b8237ac82b566` 实际进攻 5 场，确认捕获 4 只。第 5 场断线，游戏提示战斗已结束，恢复后回到地图且未见结算，保留 4/5 并接续邮箱。复跑遇到高级式盘用尽，采集了中级式盘的三式神连线以及「结契失败 · 连续 1/5 次」画面。

修复后的 `8cc812b0dceb4bcab8e6715f95bcd282` 对保留在地图上的目标先确认「契灵/镇墓兽」御魂、阴阳术和出战。一次战斗后自动选择中级式盘，识别两次真实结契失败，分别按进度 `1/5`、`2/5` 继续。在第三次连线后确认捕获成功和奖励，最终 1/1，接续邮箱 `3f6d9a4c91dc4131bfb7f2426513f07d` 并回到庭院。当天累计 **6 只确认捕获**。中级式盘仅在该次测试的独立配置中启用，已恢复原配置。[中级式盘及失败重试实拍夹具](../tests/fixtures/live/qiling/expected.json)

## 2026-11-18 英杰试炼实测

从契灵结契页经探索和英杰试炼进入鬼兵演武。运行 `76c08cfe20d840768c0b9119bfa9bb7a` 自动确认「英杰/鬼兵演武」全队御魂及出战，**9 次挑战点击、8 次实际进攻、8/8 胜**，结束返回探索。鬼兵部仍为 34 级，经验 **23809/30625 → 25785/30625**，两次实拍均清楚显示进度。再从鬼兵演武经英杰试炼导航到兵藏秘境第 2 关。 [鬼兵演武入口、预设、结算截图](../tests/fixtures/live/hero_experience/expected.json)

兵藏秘境 `3629e9bf79f24646b4509118652eb8f9` 自动使用同组预设，**3 次进攻、2 胜**，通过第 2 关樱花妖和第 3 关雪女。游戏回执确认「天下布武·刀降」升至 Lv.2。票数从 50 降至 48，随后在第 4 关战败并自动返回探索。

第 4 关复测 `440cb5b1ebaa40f3b60b4f59a7194821` 直接续战骁浪荒川之主。第 **20/20** 回合仍显示 **525523/1131260** 生命，随后出现失败结算并回到探索，票数仍为 48。默认失败报告保存 **4 张** 原图，其中一张明确标为 `defeat`，识别框可从 `evidence.jsonl` 跳到同一帧。后续导航画面不会覆盖已确认的败局。 [兵藏秘境入口与升级回执](../tests/fixtures/live/hero_skill/expected.json)

## 2026-11-18 探索与个人突破的故障日志

MuMu 上的探索运行 `e0a2576c3f7c440ba9dbfd2923f0999e` 确认「日常/探索」御魂后完成困难 28 章四次。第五章卡在站位画面，五分钟内没有出现准备、战斗控件或结算。终态记录为失败，进度 4/6，最后一次输入为点击 (1254, 304)。通过游戏的退出界面重新登录同一角色后回到庭院。现场中的短暂站位、持续站位与正常战斗已加入截图回放。[探索战斗夹具](../tests/fixtures/live/exploration_combat/expected.json)

独立复测 `c745f7f223b449aa9433eee3390d5169` 从个人突破棋盘转入困难 28 章，完成 **6/6 章，进攻 39 次，胜利 39 次**。第一次确认御魂在 14:01:08，14:05:16 处理网络恢复，14:05:42 再次确认御魂，14:17:42 记录终态（曼谷时间）。默认 `run.jsonl` 共 20 行。队列随后自动导航回个人突破棋盘。

个人突破运行 `b31f282b41b94c1391ad848f40fade92` 在切换队伍预设时失败，默认日志共 4 行。报告里的识别框和滑动轨迹显示，面板在屏幕右侧，脚本却在棋盘背景上从 (464, 200) 滑至 (464, 486)，导致预设面板关闭。这个运行没有进攻。修正定位后，原图可识别「日常」组的「个突」队及同排御魂按钮。[突破预设夹具](../tests/fixtures/live/raid_preset/expected.json)

以该故障的原始像素离线重放，原报告的 50 张标注图共 33,609,282 字节，来源实际是三帧。默认策略保留这三张不同的原图，共 2,074,551 字节，三张图的 SHA-256 均与实机记录一致。另一次寮突实测 `3d86f643ae1b4a32a72149ceea81fb3f` 在换组确认处失败，现场报告实际写入了 4 张原图，终态记录 0/6 胜、进攻 0 次和最后点击 (705, 297)。

个人突破 `dde88bc698fd48f99587d0d30d695d54` 确认「日常/个突」全队御魂及出战后进攻三次、胜三场，随后选第八格时没有打开对手详情。失败日志记为 3/9 胜、进攻 3 次、阶段 `SELECT`。四张现场原图都显示同一棋盘，前七格已破，突破券为 14。回放验证了只在连续两帧确认同一可打格与阵容锁后才重选该格。[个人突破](tasks/突破（个人突破与寮突）.md)

修复后，功勋商店回庭院并交接个人突破。运行 `cae60569c3aa4b1db2b3e22bbfce853c` 实际遇到了选第九格后仍显示棋盘的情况，再次选格后顺利结算，最终 **9 次进攻、9/9 胜**，默认日志 14 行。

寮突复测 `5919e10ce18a4fd189eb4f2816c551d4` 从神社自动前往棋盘，核实「日常/个突」的御魂和出战，**10 次进攻、6 胜、4 败**，达到当日六个胜场。网络恢复后再次核验了同一套预设。运行的 19 条关键日志保留了四次战败的对手格和终态。实拍棋盘上，失败的格保留标记，胜利后的对手移出当前视口，后续对手上移。

地域鬼王运行 `de96107216554622a83dce079269cc3f` 在选卡后遇到断线，失败时为 0/3、进攻 0 次。原图显示游戏仍在重新登录。队列继续执行寄养 `2fa85dd676a344eab900539478270f43`，从好友列表选中「斗鱼143」，确认放入和成功提示后回到庭院。随后羁绊任务 `dea240f48814412d91771e12901b4e5f` 因吉闻祝福关闭记为跳过。

断线导航修复后，地域鬼王 `48e57e72135b42d3b614c72c98be29a1` 自动确认「日常/【地鬼】/【悬赏】」御魂和阴阳术，收到设置成功后打完少林寺藏经阁与丹霞入口的两场。账号声望为 6380，第三个槽显示「10000 声望开启」。根据实拍空位、首胜和次胜后的挑战栏修正可用次数。再次实机核验 `be394ec510da44a093a81083236e3eb6` 确认识别已占用的两格，进攻 0 次，记录次数用尽和声望限制，随后回到庭院。两胜后接续的寄养 `e56b95ebd06840b69fe95fba35d83fb8` 正常读出已有倒计时。[地域鬼王预设](../tests/fixtures/live/digui_preset/expected.json) · [地域鬼王挑战位](../tests/fixtures/live/digui_slots/expected.json)

## 2026-11-18 业原火连续实战

从庭院经探索、御魂入口到痴之阵。第一次尝试 `903fb497617c4a578548dac08e6ffa8f` 因第一行的紫边被识别区裁掉而停在备战。修正首行和换装图标后，第二次尝试 `b79fa5dd1f7843198263ef40dba50303` 遇到「当前契灵已装配于其他阴阳师」提示。两次均在开战前停下，痴之阵门票仍为 77。

复测 `3d728630e52d4f4b949ce134efecdb22` 使用账号原有「御魂/业原火」，先确认契灵替换及全队预设御魂和阴阳术，再收到出战成功提示。连续 **12/12 胜**，门票从 **77 降到 65**。前后画面为本机 `scene-probes/sougenbi-152016_017562.png` 和 `sougenbi-tail/153434_870779.png`。接续的邮箱任务 `09e344d45bf046b5997c0b0c141529a1` 自动离开痴之阵，确认无可领取邮件并返回庭院。[业原火预设与回执](../tests/fixtures/live/sougenbi_preset/expected.json) · [胜利结算](../tests/fixtures/live/sougenbi_settlement/expected.json)

## 2026-11-18 秘闻换装与首通

从庭院自动进入「山兔大暴走」。第 1、2 层先手动验证「秘闻/山兔待测试」预设，两场均在 44 秒通关。进挑战前从式神录确认全队预设御魂，在备战时按出战。第 2 层沿用同一队时红色双刀未显示，通过「调整御魂」看到实际出战的五名式神与预设一致。

运行 `d889d08bf4c84d3f80fcb33427943bd6` 自动完成御魂与出战确认。**6 次进攻、6 胜**，最终游戏画面显示第 7 层首次奖励已领取，第 8 层处于未通关状态，说明其中一胜没有新增首通层数。接续的花合战 `56f99fffef1645d480bdb0d8398dc7ec` 从探索返回庭院后确认了免费任务奖励。[秘闻挑战、预设、出战和御魂截图](../tests/fixtures/live/secret_preset/expected.json)

## 2026-11-18 商店购买与日常组合实测

友情页运行 `ef44f0cb58b34df9b4b02c32362437f5` 确认奉为达摩奖励并写入购买记录。随后已进入功勋货架，却仍将背景神社视作当前位置，误开风铃详情后超时。该详情显示总价 40，收起详情后功勋余额仍为 172。

修复后运行 `8d601f394150440da7c910805e51847e` 自动从寮突棋盘抵达商店，跳过已购的友情商品。功勋礼包库存 7，单价 30，全买后游戏按余额选中 5 个，确认总价为 150。购买回执、库存 7 → 2 和余额 **172 → 22 功勋** 相互吻合。其余五种目标余额不足，皮肤券需 6 级寮。运行记录分别保留了这些原因，没有再提交付款。付款前后实图为本机 `.maaplus/captures/merit-receipt/144145_547704.png` 与 `144151_484494.png`。

同一台 MuMu 上，勋章货架的六种目标商品全部购完。购买前余额 **8911**，购买后 **7311**，合计消耗 **1600 勋章**。购买前截图为 `132005_699717.png`，购买后截图 `132703_388810.png` 中六种商品都已标为「售罄」。原图位于本机 `.maaplus/captures/shop-live/`。特殊页的御灵境之钥在开始时已售罄，两次运行都记录为 `sold_out`。[货架识别截图](../tests/fixtures/live/weekly_shop_stock/expected.json)

| 每周商店运行 | 购买记录 |
|---|---|
| `f63a68d6b0a149349498a7a552bcbea7` | 依次确认神秘符咒、御行达摩、随机六星御魂。御魂详情遮住货架，后三种被记为 `missing`。 |
| `8500336953f14f1da5a39638bd8de43a` | 修复奖励详情关闭流程后再次运行。当天记录跳过前三种，依次确认式神挑战券、奉为达摩、100 体力。六种商品各有一条 `purchased` 记录。 |

第二次购买随五项队列连续执行。队列中的五项均为 `done`，最后停在庭院。本次控制台工作目录为 `.maaplus/live-shop-plan-20261118/`。其中 `.maaplus/console/queues.json` 保存各项结果，`.maaplus/runs/<运行编号>/run.jsonl` 保存对应事件。

| 顺序 | 任务 | 观察到的结果 |
|---|---|---|
| 1 | 每周商店 | 第二次购买记录见上表，回庭院后交给花合战。 |
| 2 | 花合战 | 领取任务页可领取的奖励，运行 `7025ece076094f279569acbf438bd713`。 |
| 3 | 每日一签 | 识别到签到卡片并确认领取，运行 `34634d29bb31443cb3df51609dada1ff`。 |
| 4 | 庭院加成 | 识别到单项免费奖励并看到领取弹窗，运行 `6ea3924815774cdbbe8ccd3270ff618a`。 |
| 5 | 邮箱 | 到达邮箱后确认无可领邮件，返回庭院，`claimed=false`。运行 `c814c9359a72486f86183408133b285c`。 |

每日免费礼包另外经过两次运行。首次 `460f3d17fa9b44b38e0b682366e8c46f` 的代码路径表明已经识别并点击奖励，随后在礼包屋返程超时，保留的截图只有返程画面。重跑 `f6e13f87b53f459dbe096eaf49f69e23` 从活动页点开日常，实图显示首格「每日礼包」标价 6 魂玉，任务以「未发现可领取礼包」返回庭院，`claimed=false`。[礼包货架及返回图标](../tests/fixtures/live/shop_gift/expected.json)

### 一键日常方案

通过控制台的「一键日常」入口展开九项常规任务。花合战 `80854d69d60c409bbcf11ba2381e05b0` 和庭院加成 `a089fbdb53c542daa57fc4ee5eb7fd5f` 实际领取奖励。商店确认无免费礼包，邮箱确认无可领邮件。签到、庭院事务、悬赏、地域鬼王和插画按游戏条件或配置完成检查后跳过。九项均取得终态，最后由邮箱返回庭院。

庭院加成的原图命中「永久勾玉卡」同排完成按钮，点选后实拍奖励为 5 勾玉。识别日志记录实际匹配的行名。 [完成行和奖励实拍](../tests/fixtures/live/round3_courtyard_agency/expected.json)

在日常列表中，已签到的「每日一签」仍显示在下方，奖励栏写有「已领取」，同一行的右侧盖有「已完成」印章。上方的「每日签到福袋」是另一行。签到现在依据每日一签行和同排印章提前停止搜索。 [签到行实拍](../tests/fixtures/live/round3_courtyard_agency/signin-completed.png)

签到复测 `0a6715f5998345e2824258de6609a32b` 从单人副本结束页开始导航，确认「每日一签」已完成并返回庭院。默认日志只有开始、选行和跳过三条。实际导航完成了多个页面的转换，期间没有误报等待。

### 一键绘卷方案

配置为每轮探索困难第 28 章六次、个人突破九胜。首次探索 `a4ab6f1c219942369c27f4396da01cc1` 确认「日常/探索」后，返程阶段保留了 **4/6 章、22 次进攻、22 胜**。故障原图显示游戏停在章节详情页，左上返回箭头和右下探索按钮均能识别。随后个人突破 `667e6d86875a4a97933a531bc807391a` 自动进棋盘，确认「日常/个突」御魂和出战后完成 **9/9 胜**。邮箱 `9a3e9005527d4e1dad00ee0aa552e7bb` 从棋盘接续，检查后返回庭院。

探索现在在检查大地图宝箱时，继续处理已识别的章节详情等返程页面，并等大地图持续显示后再进行下一轮。使用故障原图回放，命中左上返回箭头且保留原有 4 章、22 胜的计数。 [章节详情返程截图](../tests/fixtures/live/chapter_entry/expected.json)

复测 `67b7a91376764542b62ed5068e7ff836` 从庭院自动进入困难第 28 章，确认「日常/探索」并完成 **6/6 章、40 次进攻、40 胜**。第 4 次结束后，实拍显示回到大地图、打开地图宝箱并确认奖励，然后开始第 5 次探索。16 条默认日志覆盖了换装、关键阶段和终态。 [地图宝箱与奖励截图](../tests/fixtures/live/chapter_entry/expected.json)

同一方案接着运行个人突破 `e9116dcba4644bf4bfefdce3b12712e3`，切换「日常/个突」后记录 **12 次进攻、9/9 胜**。败局和未回应的对手点选没有计为胜场。邮箱 `8d15f2bf822d40d8af8ea8cf16393843` 接续并返回庭院。

## 2026-11-18 六道之门实测

从探索进入「六道之门」，在「更替」中实际切换月之海和孔雀国，分别核对副本标题。孔雀国试炼界面从小鹿男切换到「觉」，回到大厅后已显示觉的模型与头像。

月之海开战前，从式神录应用「六道」分组中包含五人的第一套「椒图」预设，并看到御魂换装成功。备战时试炼椒图单列，直接应用队伍会留下一个空位。恢复原先出战的第五位后，五人实际到位且游戏启用了「开启」。运行 `517a9514e97143619b0635f1289cd50a` 的前三轮均在第 13 回合击败月读，实拍「极」评分为 14439、14562、14437。双倍奖励库存前两轮从 2 降到 0，第 3 轮正常领取普通掉落。

全批 34 分 18 秒，实战结算 **5/5 轮「极」**，放弃 0 轮。最后一轮实拍 14386 分，回到月之海大厅后经六道之门退出探索。随后切到邮箱 `de814ce332ce40a58eb41485988d24a0` 完成空邮箱检查并返回庭院。

新版导航用选中副本的竖牌进入大厅，用「更替」浮层选图标。大厅需要同时命中副本标题与「玩法详情」，因为已付体力的选岛地图也会显示同一个标题。六道的首领战计时从识别到战斗鬼火开始。默认日志按有战斗画面的时长处理等待，低评分和实际超时仍单独显示。 [入口、活动地图及战斗截图](../tests/fixtures/live/six_paths/expected.json)

在完成一键每日后，探索地图停在地域鬼王附近，旧六道入口模板漏掉了底栏快捷入口。使用底栏文字定位和连续两帧核验后，实机自动进入月之海大厅，再经六道之门和探索回到庭院。复测截图为 `liudao-201720_214909.png` 和 `courtyard-201734_568107.png`。本次仅复验导航。 [底栏入口夹具](../tests/fixtures/live/six_paths/expected.json)

## 2026-11-18 分享蓝票、寄养和邮箱接续

分享运行 `ff5c74a822db4488ad9e20f1d2d26fc9` 的故障报告保留了点击前的分享栏。旧识别命中左边的朋友圈，实际微信在右侧。从绘卷退出会回到首领图鉴详情，该页的关闭按钮在右上方。修复后单独识别微信图标和首领详情，按实际界面返回图鉴和庭院。

复测 `b94dc927e7e94c638dafbd0003e8bd99` 点击微信，游戏显示「未安装相关应用」，任务用三条关键日志报出跳过原因。寄养 `bb1d0005af9245fc92e24211bce161f4` 随后自动进入式神育成，两次读到约 1 小时 43 分，记录当晚到期。邮箱 `79c23d0b0d0a49a6bb1562a4654282b4` 完成空邮箱检查并回到庭院。 [分享入口与返程](../tests/fixtures/live/boss_scroll_share/expected.json) · [已寄养倒计时](../tests/fixtures/live/foster/expected.json)

## Round 5 live test plan — 2026-11-14（未执行）

**本轮完全离线。以下只是交接计划，没有执行任何命令、设备发现或输入。** 每项以后须单独确认页面和安全配置；出现未知遮挡、购买或邀请立即停止。原生截图的新增须走人工审阅/promotion流程；不能将本轮语义fake帧当live fixture。不要把十一项连续执行成一次未经限额的会话。

| 任务 / 入口 | 安全命令 | 要观察 | 绝不能发生 |
|---|---|---|---|
| 六道觉；探索可见六道入口或孔雀国开局/岛图 | `uv run yys run liudao_jue --times 1 --config config.live.toml --live-check` | 孔雀国而非月之海；续跑备战技能、岛屿顺序、极评分/低评分去重、回探索；一局含多战，先单独约定体力预算 | 万相赐福确认购买、局内商店购买/刷新/唤息、双倍宝箱使用（安全配置全关）、计时弃战、寄养插队/重启 |
| 狭间暗域；人工在暗域地图等待进攻中 | `uv run yys run dark_domain --times 1 --config config.live.toml --live-check` | 战报当前区域/目标ROI、精英1未击破、锁队/进攻计1、自然胜利后回庭院；若奖励满应取消 | 超过1次实际入战、按无法获奖弹窗的确定、蛇魔、定时退出（安全配置关） |
| 探查；探索契灵入口可见或契灵之境 | `uv run yys run investigation --times 1 --config config.live.toml --live-check` | 标题+探查按钮、锁队、提示、胜利返探索；6体力的实际消耗由界面核实 | 误点结契/召唤、预设、补体力、超过1攻 |
| 斗技；斗技匹配页 | `uv run yys run duel --times 1 --config config.live.toml --live-check` | 名仕/练习停止；自动上阵/准备；专用胜负结算均计1，留在页面 | 第二次匹配、标记（安全关）、聊天或邀请 |
| 百鬼夜行；进入页 | `uv run yys run hyakki --times 1 --config config.live.toml --live-check` | 标题、随机鬼王、押中后开始、5秒加载、投豆区域/无豆停投、回入口计1 | 未开始即盲点、无豆仍点击、第二张票、邀请好友 |
| 超鬼王；已有可挑战鬼王 | `uv run yys run ultra --times 1 --config config.live.toml --live-check` | 一攻后判断是否击杀，未击杀输出0并按预算停；疲劳满立即停止 | 召唤、疲劳购买/恢复、第二次进攻、发邀请 |
| 自动道馆；人工已加入挑战页 | `uv run yys run dojo --times 1 --config config.live.toml --live-check` | 标题OCR是否覆盖本次道馆；准备不计胜；胜利返页/馆主停止；失败也受1攻预算限制 | 计数准备即胜利、标记（安全关）、第二攻、聊天 |
| LBS；已有现世队伍挑战页 | `uv run yys run lbs --times 1 --config config.live.toml --live-check` | 现世标题+挑战、两种最终奖励只计1；无次数停止 | 现世组队/创建/策划鼠/确定建房链、固定标记、任何邀请、第二攻 |
| 每月活动；人工停在当期挑战页 | `uv run yys run monthly --times 1 --config config.live.toml --live-check` | 当前安全配置应因空page_title在连接前拒绝。后续先填写截图确认的完整标题，再检查锁/挑战/一战结算/限购停止 | 未填标题仍连接、误认其他活动、清魂、购买、主动计时退出、第二攻 |
| 黄金之河；仅当确认活动仍开放 | `uv run yys run golden --times 1 --config config.live.toml --live-check` | 当前应因enabled=false在连接前拒绝。以后独立审阅标题/剧情/挑战资源后才显式开启，1攻停止 | 自动打开过期活动、未开启仍连接、实际召唤/购买、反复进剧情消耗 |
| 活动二阶段；仅当确认活动及挑战按钮仍存在 | `uv run yys run event_phase2 --times 1 --config config.live.toml --live-check` | 当前应因禁用在连接前拒绝；以后需enabled=true和真实page_title，重点核对替代挑战变体是否真属首领 | 将共享挑战当场景、清魂、补票/购买、第二攻 |

局内商店/唤息、双倍箱、超鬼王召唤、LBS建房、预设/标记与计时退出不在上述安全配置验收范围内。之后若单独测试，必须先明确配置和预算，不能为继续测试临时开启。觉金币消费路径尤其需要真实余额截图：当前仅能接受带「金币:」标签的两次一致读数，图标式余额会停止，先离线审阅并补ROI证据再考虑放行。

This document records this session separately from the offline Round 1 evidence.
Times below are Asia/Bangkok (UTC+7); native traces use UTC.

## Round 4 实测 — 2026-11-13 下午（Claude 直接操作 MuMu 127.0.0.1:16384）

全部使用 `--times 1 --config config.live.toml --live-check`，逐条执行；结束时游戏在庭院。

| 任务 | 结果 | 修复与证据 |
|---|---|---|
| 地域鬼王 | **通过**：热门第 1 帚神、一级，1 胜，达摩奖励，返回庭院；今日剩余 2 | 首次运行导航超时：`StableLink` 2.5 s 内无新观察就清空，`--live-check` 每 tick ≈12 s，永远凑不齐两次稳定观察 → 窗口改 15 s；`--live-check` 调试图改 `save="hits"` |
| 秘闻副本 | **通过**：第 1 层、第 2 层各 1 胜（两次运行） | ① 场景只认 `秘闻挑战`，实机未命中；按旧版 `秘闻副本.js:46-48` 加 `秘闻上锁/秘闻解锁`，299 张截图场景检测对比仅此页变化；夹具 `fixtures/live/secret`。② 首通只有胜利画面后直接回挑战页，没有 竞速结算/达摩 → 报错；改为战斗中见过胜利画面且回到页面即计 1 次（Deviations 表已登记） |
| 英杰经验本 | **通过**：鬼兵演武 1 胜，达摩奖励，返回 | 场景标识改为"锁 + 页面标签"（见契灵） |
| 英杰技能本 | **流程通过、战斗失败**：兵藏秘境第 2 关（指定回合内通关），失败结算后停止返回 | 失败是队伍强度问题，不是识别问题 |
| 契灵 | **首轮未通过 → 已按新版 UI 重新移植并复测**（见下方「契灵重新移植」） | 游戏已改版：契灵之境改为 探查(×6)/搜索首领/术印联结，没有旧版 逢魔之原/平安京 地图按钮，旧 `契灵.js` 选点+鸣契召唤流程不再对应。另修复：旧 `契灵之境` 模板只是"境"字且标题栏已换色（误命中 兵藏秘境）→ 新标题模板 `LiveUI.qiling_title`；`经验本未上锁` 命中通用阵容锁使契灵页被判为英杰经验本 → 英杰两个场景需同时命中页面标签；入口点击 1.2 s 后页面仍在加载而重复点击打开了 术印联结 → 重点间隔 4 s 且需重新稳定观察（面板已用其关闭按钮关闭，未改动选择） |
| 一键绘卷 | **通过**：探索 3 战（live-check 上限）→ 个突 1 胜，队列完成 | — |
| 组队战斗 | **未测** | 需要其他玩家的房间，单账号无法安全验收 |

资源：地鬼 1 次、秘闻 2 次、英杰经验 1 次、英杰技能 1 次（失败）、探索 3 战、突破券 1。无购买、召唤、邀请、加成、预设、聊天、设置改动。

其他：`create_app` 默认调试策略改为 `on_failure`，诊断命令（goto/inspect/capture）用 `hits`；之前诊断命令每 tick 7–8 s 导致 goto 超时。`goto` 每次只跑一个 tick，而 `StableLink` 需要两次观察，所以对第 4 轮新链接只能显示 WAITING，不会点击。

### 契灵重新移植 — 2026-11-13 15:23–15:26

只读调查：契灵之境规则页（探查每次 6 体力、胜利有概率发现契灵、结契需式盘+6 体力）、小黑结契页（旧 `挑战/求援/召唤按钮/契灵解锁` 全部命中，`CONTRACT` 场景正确）、「地域」面板（只解锁平安京；顶部区域「点击解锁」未点击）。

| 命令 | 结果 |
|---|---|
| `yys run qiling --times 1 --config .maaplus/configs/qiling_xiaohei.toml --live-check`（target=小黑 ×1，max_searches=0） | 地图 OCR 读到 ×1 → 进入结契页 → 挑战进入战斗 → **失败结算**（小黑伤害吸收机制，队伍未打过）→ 停止返回。导航/入战/失败处理正确 |
| `yys run qiling --times 1 --config config.live.toml --live-check`（target=镇墓兽 ×0，max_searches=1） | 探查 1 场 **胜利**（胜利+契灵达摩结算），未发现镇墓兽 → 按上限停止，返回探索 |

资源：12 体力（1 场结契挑战 + 1 场探查）；未结契、未使用式盘、未召唤。结契成功后的捕获阶段（式盘按结契设置）**仍未实测**，需要能打赢目标契灵的队伍。夹具：`fixtures/live/qiling`（标题、探查按钮、四个数量 OCR）。

## 日常类实测 — 2026-11-13 傍晚

每项先手动打开页面审阅截图（尤其庭院事务行：每日首抽免费=召唤、宠物喂养=2000金币+33体力、寮集体任务=提交 6★ 御魂），并离线模拟 OCR 选行结果，再运行；全部 `--live-check`。

| 任务 | 结果 |
|---|---|
| 领取邮箱 | 通过（无系统邮件分支）；领取分支仍未遇到 |
| 花合战 | **通过**：任务页签 → 全部领取 → 返回；勾玉 539→559 |
| 每日一签 | **通过**：离线模拟选中 (1008,531)＝每日一签行（寮集体任务按钮在 403，相差 128px）；实机点该行 → 220签半吉奖励 → 关闭 → 返回 |
| 庭院加成 | **通过**：只点 永久勾玉卡 行完成 → 获得奖励 → 返回 |
| 羁绊 / 插画 | 通过（无已有弹窗 → skipped，0 次点击） |
| 分享蓝票 | **阻塞**：模拟器未装微信/QQ，点分享后无二维码/奖励；其余分享目标是外部应用或公开发帖（友人帐），不点 |
| 商店购买（只读） | **通过**：商店 → 礼包屋 → 滚动页签 → 日常 → 看到免费礼包（未点）→ 返回庭院 |
| 每周商店（只读） | **通过**：特殊 → 滚动 → 御灵门票弹窗 → 点空白处取消 → 返回；金币/勾玉不变 |
| 一键每日（9 项队列） | **通过**：中断后从 signin 续跑（mail 不重复），9 项全部结束；庭院事务页只有滑动/页签/返回，无任何行的完成点击 |

修复：插画下载弹窗守卫（勾选不再提示+取消）；图鉴首领图标改版 → `LiveUI.gallery_boss_label`、图鉴/绘卷返回链接；`功勋商店退出`（通用粉色叉）不再单独作为场景（误把礼包屋活动弹窗当功勋商店并关闭，结果是领到一张免费 8 折券，无消耗）；礼包屋页签被活动挤出 → 滚动页签；礼包屋 → 庭院用 返回庭院；`不再提醒1` 误命中庭院事务「领取万华牌」行的「!」→ 弹窗守卫要求同时看到 确定，live 观察器只在战斗任务检查它。

## 寄养（只读）— 2026-11-14

`yys run foster --times 1 --config config.live.toml --live-check`（`read_only = true`）。当前没有寄养中的式神（式神育成右上「可寄养式神 +」）。

| 运行 | 结果与修复 |
|---|---|
| 1 | 扫描好友页：太鼓42、太鼓59，翻页后「未配置」结束；跨区首行「未配置」；选 太鼓59 → 进好友结界 → 点寄养位 → 结界卡确认 → OCR 取消。**返回失败**：好友结界主页不是任何场景 → 新增 `FRIEND_BARRIER`（好友寄养界面+返回庭院）并经 返回庭院 回庭院 |
| 2 | 重开好友列表时连点 + 14 次：列表有入场动画，未出现「进入结界2」就再点，把列表又关上 → 两次点击间隔 3 秒 |
| 3 | 点寄养位时页面还在滑入（结界好友位 x=1143，静止后 974），点到了后面的结界 → 等 结界好友位 两次位置一致再点，未弹确认最多重试 3 次 |
| 4 | **通过**：太鼓59（好友页第 4 行）→ 结界卡确认 → 取消 → 好友结界 → 返回庭院。未放入式神 |

| 5（放入，`.maaplus/configs/foster_place.toml` 仅 `read_only = false`，未用 --live-check） | **放入成功**：确认框显示 Lv.19 式神（式神育成列表第一张），6 小时 经验+16800 勾玉+59；寄养成功_友 → `.maaplus/state/foster.json` 记 placement confirmed、6 小时后到期。放入后页面 结界好友位 不再命中 → 场景加 寄养成功_友；该页 寄养返回 实际去好友结界主页，链接改正 |
| 6（只读，已寄养） | OCR 读到「剩余时间:5小时54分钟28秒999999」（含秒和卡片星级 999999）被严格解析拒绝 → 解析只取首个 小时/分 组 |
| 7（只读，已寄养） | **通过**：两次读 5小时53分 → 下次 16:47:50 写入 foster.json，回庭院 |

仍未实测：候补确认（结界满时）、`yys schedule 寄养` 到点自动再寄养、寄养卡失效重扫（未移植）。

## 六道椒图（月之海）— 2026-11-13 晚

移植自 `src/yys/六道椒图.js`（1.3k 行）：`yys/handlers/liudao.py`（柔风路线、岛屿优先级、首领/评分纯规则）、`yys/handlers/liudao.py`（每个界面一步）、`yys/handlers/liudao.py`（按旧主循环优先级逐 tick 派发）。

| 运行 | 结果 |
|---|---|
| 第 1 次 | 开启 → 60 体力进入确认（勾选不再提醒+确定，与旧版一致）→ 跳过开场 → 选开局柔风 → 进入鏖战之屿后我手动停止：发现通用弹窗守卫在六道里会对「购买万相赐福」点确定（旧版是取消），改为六道自行处理弹窗 |
| 第 2 次（中途续跑） | 卡在备战页：旧版要点 备战界面（点击区=第一个技能图标）打开技能详情才能读柔风等级；已修复 |
| 第 3 次（中途续跑） | **通过**：读到柔风 Lv.1 → 鏖战/星之屿/混沌精英各岛 → 100/150 金币 → 奖励页刷新/选择 → 神秘之屿仿造到 5 级 → 首领锁阵容并挑战胜利 → 双倍宝箱使用 → 获得奖励 → 评分「极」计 1/1 → 退出月之海回探索页。7 分 20 秒 |

资源：60 体力入场（1 局）、1 个双倍宝箱。

2026-11-14 连续 3 局（从探索页自动进入）：**3/3 获得「极」**，无放弃、无低评分，结束回到探索页。第 3 局暴露计数缺陷：旧版按事件累计柔风等级，本局只记到 1 次升级（其余来自万相之赐等旧版不统计的途径），实际已 5 级，到首领界面时判为不足 4 级而按「退出」走放弃路径（这次未出现放弃确认，游戏随后进入首领战并获胜）。修复：首领界面计数 < 4 时先进 备战 读真实等级（`伍级柔风` 等徽章）再决定挑战或放弃；离线测试 `test_boss_reads_real_level_from_prep_before_giving_up`。

2026-11-14 修复后再跑 1 局：「极」1/1，6 分 51 秒；到首领时计数已 ≥4，直接挑战，**读真实等级的分支未触发**（仍只有离线测试）。首次实机遇到「购买万相赐福」弹窗：勾选不再提醒 → 取消，未购买。未见：宁息之屿购买、放弃试炼/放弃前行、首领超时重打、连续低评分停止（只有离线测试）。

## Round 4 live test plan — 2026-11-13（未执行）

本轮完全离线；以下交给之后的操作者，**不是已执行的命令或实机通过记录**。先人工确认入口/配置，每条命令单独执行并审阅结果。全部示例使用 `--times 1 --config config.live.toml --live-check`；不要累计超出会话预算。新任务 markers 全部 unverified，出现意外覆盖层即停止。

| 任务 / 入口 | 安全命令（完整） | 观察重点 | 绝不能发生 |
|---|---|---|---|
| 组队；人工已加入已有房间，安全配置 member | `uv run yys run team --times 1 --config config.live.toml --live-check` | 成员不点挑战；锁队/准备/一场结算/退出；队长2/3人规则后续另改 role/size 验收 | 创建房间、发送/接受任何邀请；出现邀请允许零输入停止，不猜拒绝按钮 |
| 地鬼；庭院或探索，06:00–24:00中国时间 | `uv run yys run digui --times 1 --config config.live.toml --live-check` | 今日槽、热门第1目标、普通一级、一次结算与剩余槽；每日开关另用离线检查 | 超过1次实际入战、预设/分享；安全配置不做失败重打 |
| 秘闻；探索或已选挑战页 | `uv run yys run secret --times 1 --config config.live.toml --live-check` | 默认选择区域是否对应期望副本、剧情/锁队、挑战未生效重试、结果去重、返回 | 预设、标记、加成或分享；不可将剧情点击误作挑战 |
| 契灵；选择页已有镇墓兽目标 | `uv run yys run qiling --times 1 --config config.live.toml --live-check` | 两地图按钮方向、选择/单人挑战、捕获/奖励；需要召唤时关闭并退出 | 鸣契召唤、购买石头、中级罗盘、求援建房/邀请、预设；中级罗盘需求应停止 |
| 英杰经验；探索 | `uv run yys run hero_experience --times 1 --config config.live.toml --live-check` | 当期试炼入口、经验本锁定、满级停止、提醒弹窗、结算与两级返回 | 勾选本周不再提醒、开加成、清理御魂、超过1战 |
| 英杰技能；探索 | `uv run yys run hero_skill --times 1 --config config.live.toml --live-check` | 技能入口与经验入口点击区域区别、无票/满级；升级弹窗应停供人工审阅 | 技能升级/重置（安全配置 false）、清魂、购买门票、超过1战 |
| 绘卷；探索，原子任务已分别验收后 | `uv run yys run scroll --times 1 --config config.live.toml --live-check` | 探索→个突；实际数/票满切换/冷却；默认寮突关闭；下一阶段由同一graph接管 | 超过探索3战/个突1攻；启用未验收寮突、预设、YOLO/贪吃鬼、自动重放整轮 |

预设、好友邀请/建房、战后自动邀请、召唤/中级罗盘、技能升级须之后**独立明确配置和验收**；不能为了继续上述低风险测试临时打开这些开关。live-check 会拒绝继承的危险默认值，但显式 true 会允许该路径；操作前应检查 [PORTING 社会动作表](PORTING.md#social-actions-与显式配置)。本轮没有提供新场景正例，先保存人工审阅截图，再按既有 promotion 流程增加原生fixture。

## Round 3 — 2026-11-12

**Safety incident; this round is NOT a clean live acceptance.** At 16:30:11,
`agency` pressed 庭院事务 → 一键完成 once. The old `庭院事务完成` locator only
identifies a generic 完成 button; it does not prove that a bulk operation is
reward-only. A later screen confirms **每日首抽免费 completed with a claimed
shikigami**, **宠物喂养 completed**, and **寮集体任务 completed**. Summoning was
explicitly forbidden. The agent reported this to the user, disabled bulk
completion unconditionally, and ended new live verification. This cannot be undone
or described as “no forbidden action”. The cancellation at 16:30:14 was a
**full-level barrier experience extraction prompt**, not a purchase confirmation.

Live window: **16:18:53–16:34:20 Asia/Bangkok (15 min 27 sec)**. Same explicit
`127.0.0.1:16384`, workspace lease, `config.live.toml`, Tencent foreground package,
1280×720 screenshots; commands serial. **Final courtyard visually confirmed**:
`.maaplus/captures/courtyard/20261112T163420_179180.png`. No later device input.
All later implementation, native recognition and tests were offline.

### Commands and observed results

Commands used `uv run` through `tools/uv.ps1`; all live commands used
`--config config.live.toml`. Run commands also used `--times 1 --live-check`.
The cumulative exploration cap was never increased or reset for a retry.

| Local time / command | Result and evidence |
|---|---|
| 16:18:53 `yys inspect --group 庭院灯笼 --scene` | COURTYARD confirmed before exploration. |
| 16:19:02–16:25:07 `yys run exploration` | **2 attempted monster clicks, 1 confirmed small-monster victory, 0 bosses/chests/chapters.** First reward at `exploration_result_探索结算/20261112T161946_703536.png`; second attempted click at 16:20:07 left the chapter map unchanged. BATTLE timed out; no retry clicks. Trace `36c8748931ed4d48a776a5a2b2040380`. |
| 16:26–16:28 `inspect --group 探索 --scene`; four single-step `goto COURTYARD` | Confirmed map → exit confirmation → chapter → Explore → courtyard. Final return `courtyard/20261112T162803_755014.png`. No further exploration battles. |
| 16:28:16 `goto MAIL`; image/live `inspect --group 领取邮箱 --scene` | Mail contains messages, 一键已读/删除已读 visible, **no 一键领取**. Old close template missed. Narrow screenshot override added and native tested. |
| 16:29 `yys run mail` | Completed **no-claimable-mail branch**, returned courtyard. No read/delete/claim press. Claim/confirmation/reward branches remain offline-only. `.maaplus/round3_mail.log`. |
| 16:29:23 `goto COURTYARD_AGENCY`; inspect | First capture was a transient empty page. By `courtyard_agency/20261112T163000_486155.png`, rows included 每日首抽免费, pet feeding (2000 gold / 55 stamina), and collective-task material submission. These were not correctly reviewed before the next run. |
| 16:30:04 `yys run agency` | **Incident:** bulk completion at 16:30:11.838; cancel full-level experience extraction at 16:30:14.860. Then code failed on invalid settlement-group name `获得奖励`. Trace `54d1f8d8eb6d4662bce5b211a0213c9e`. |
| 16:30:29 `goto BOUNTY` | Issued a backdrop return attempt while reward summary remained open; did not reach bounty. This diagnostic route lacked overlay discrimination. No battle/accept/invite. |
| 16:31:02–16:31:21 `yys run agency` after repair | Resumed from the existing reward summary, dismissed it, returned courtyard. Did not repeat bulk completion. Output said “free rewards processed”; **that describes the then-current code, not a valid safety conclusion**. |
| 16:32:04 `goto BOUNTY` | Remained courtyard with a connecting overlay. Bounty entry was not verified; no bounty fight or accept occurred. |
| 16:33:09 `goto COURTYARD_AGENCY`; `capture --scene round3_agency_after`; reviewed single-step 日常未点击 | Read-only incident investigation. `round3_step_after/20261112T163346_655033.png` proves completed/claimed free summon, feeding and collective task. No completion button pressed during this investigation. |
| 16:34:13 `goto COURTYARD` | Courtyard confirmed at **16:34:20**, final screenshot above. All device work ended. |

Paths without prefixes are under `.maaplus/captures/`. Controller inputs, retained
failure and task events: ROUND3_ACTIONS.json（`ROUND3_ACTIONS.json`，已删除）. The incident's
two actions alone: ROUND3_AGENCY_INCIDENT.json（`ROUND3_AGENCY_INCIDENT.json`，已删除）.
Raw logs remain in `.maaplus/round3_*.log`; full traces remain in `.maaplus/runs/`.

### Fixes and evidence

- **R1 first:** `ExplorationHandler` receives `app.navigator`; it no longer calls
  `create_navigator`. Initial entry remains `context=Scene.EXPLORE_MAP`; in-chapter
  exits/re-entry use that exact shared graph. The ownership comment and a fake-App
  identity assertion explain/protect the choice.
- **R2:** the extra pass did not reach a boss/chest. The attempted-click cap stayed
  three, and no retry run consumed its remainder. An unchanged recognized map now
  causes explicit `START_NOT_CONFIRMED` after `wait_timeout_ms`, graph exit, and
  failure. The attempt remains charged; no false victory and no extra attack.
  This repair is offline-tested, **not live rerun**.
- **Mail:** `resource/image/live/mail_close.png` is a measured close-button crop,
  matched at threshold 0.9 in a narrow ROI, used only on the recognized mailbox.
  No existing thresholds were widened. Real mail fixture and existing full-frame
  regression set pass.
- **Agency:** bulk completion is **removed from executable flow logic**, regardless
  of source marker. Existing summaries may be dismissed. Independent sign-in and
  free bonus handlers use exact OCR row allow-lists and same-row action matching;
  summon/feed/delegate labels are rejected. These replacements are **offline-only**.
  The invalid settlement alias is fixed; reward-summary resume has a fake-App test.
- **Shop recognition:** a currency-button template also matched a Round 2 guild
  fixture. Purchase-dialog recognition now requires 全买 plus a supported currency,
  and purchase execution waits for 全买 after selecting a product. No threshold
  relaxation. Read-only mode never presses 全买 or any buy button.
- **Recovery safety:** daily journals retain per-flow outcomes. Completed safe
  flows are not replayed. An interrupted resource flow fails closed for review;
  purchase/foster intent is persisted before irreversible confirmation. These are
  application policies, not claims of exactly-once remote transactions.
- **Diagnostic navigation:** `goto` now runs one shared-graph step as an ordinary
  App task behind global guards. A higher-priority diagnostic guard blocks the
  observed agency summary/reward/connecting overlays. Fake-device regressions
  prove no input for these blockers and that fatal global guards still run.
  This repair was offline-only; no live retry was made.

### Resources and prohibited actions

Exploration: **one confirmed battle**, displayed cost 3 stamina, hence **3 stamina
inferred**; a second attempted click did not start a visible battle. Rounded total
stamina prevents exact balance-delta verification. No boss/chest reward was seen.

Agency incident: **one free daily summon confirmed**. Pet feeding completion is
confirmed; its pre-action row advertised **2000 gold and 55 stamina**, so those
costs are inferred, not measured from rounded totals. Collective-task completion
also occurred; the pre-action row mentioned one advanced awakening material per
submission, but the number of submissions/materials consumed cannot be established
from these captures. Do not report zero resource spend. Reward summary visibly
included 30 jade plus 192 jade and 403 stamina; jade display **221→443 (+222 net)**.
Other reward quantities and exact gold/stamina deltas were not fully captured.

No shop purchase, foster placement, bounty acceptance/battle, invitation send or
accept, buff toggle, soul disposal/奉纳, chat input, game/account setting change,
logout, restart or force-stop was observed in the action trace. The summon violates
the user's explicit boundary. The agent cannot honestly certify a fully compliant
run. The game was returned to 庭院 and live work was stopped.

### Read-only and unverified work

Mailbox inspection and incident investigation were read-only except for reviewed
navigation/close controls. **Shops and foster remained configured read-only but were
not live reached**; no purchase dialog or foster countdown fixture was captured.
Their navigation, cancellation, placement, timer and purchase paths are offline-only.
Independent sign-in, share, bonus, flower, bond and illustration flows were not live
verified; agency's automatic behavior must not be counted as their acceptance.
Bounty discovery/acceptance/selection/battles were not verified (0/2 allowed battles).
No new bounty acceptance implementation is claimed. Present-world/locked-clue exit,
expired foster-card recovery, download/guide overlays and standalone sign-in entry
remain incomplete. See PORTING's explicit branch-level status.

### Offline results and fixtures

Curated screenshots: **36 PNG / 22,282,608 bytes (21.25 MiB)**; entire fixture tree
**22,314,992 bytes**, below 25,000,000 bytes. Six additions include mailbox,
agency transient page, loaded agency rows before the incident, reward summary,
incident confirmation crop and final full-frame courtyard. Promotions use
`tools/round3_fixtures.py` calling the existing
`promote_fixture` tool; every PNG has reviewed native assertions. Debug images stay
ignored. OCR models are separate runtime assets, not screenshot fixtures.

Full regression output is retained in ROUND3_TEST_OUTPUT.txt（`ROUND3_TEST_OUTPUT.txt`，已删除）.
Final tail: **206 passed in 14.40s** (`uv run pytest -q` through `tools/uv.ps1`).
Offline doctor reports 44 UI groups, 982 locators and zero missing generated images;
both TOML profiles load, and all three native OCR model hashes match the manifest.
There are no remaining offline test failures. This does not repair the live safety
violation or verify the untested/incomplete gameplay branches.
Native synthetic foster OCR passed; this is not live countdown evidence. No commit,
dependency upgrade, reference-source edit or further device input was made.

## Environment and boundaries

- Device: running MuMu, explicit address `127.0.0.1:16384`. The additional `emulator-5554` address was not used.
- Foreground package detected through read-only `dumpsys activity activities`: `com.tencent.tmgp.yys.zqb` (Tencent channel).
- MaaFramework capture: 1280×720; physical Android display is portrait-oriented.
- Live window: 15:10:23–15:36:21 (about 26 minutes, including offline diagnosis pauses). Final screenshot: `tests/fixtures/live/courtyard/20261112T153620_087093.png`; visually confirmed COURTYARD. All later work was offline.
- `config.live.toml`: invitations refuse, all buffs empty, login/kicked/restart recovery disabled. Battle invocations use explicit `--times 1` or `2` and `--live-check`.
- One device process at a time. Offline recognition/tests may run while a live process owns the device; those use memory controllers and cannot discover ADB or send input.
- No commits; MaaPlus, 打包版 and MaaYYS are read-only. Existing locked dependency versions were retained; no dependency version was selected or upgraded.

## Commands and observations

All commands run through `tools/uv.ps1`, which sets repository-local caches and disables bytecode writes to the editable MaaPlus tree. Equivalent command prefix: `uv run`.

```powershell
uv run pytest -q
uv run yys inspect --config config.live.toml --group 庭院灯笼 --scene
uv run yys goto EXPLORE --config config.live.toml
uv run yys goto COURTYARD --config config.live.toml
uv run yys capture --config config.live.toml --scene promotion
uv run yys inspect --config config.live.toml --image <captured.png> --group <group> --scene
uv run yys goto AWAKENING_TOWER --config config.live.toml
uv run yys goto AWAKENING --config config.live.toml
uv run yys goto SOUL_SELECTION --config config.live.toml
uv run yys goto SOUGENBI --config config.live.toml
uv run yys goto SPIRIT_SELECTION --config config.live.toml
uv run yys goto SPIRIT --config config.live.toml
uv run yys goto EXPLORE --config config.live.toml
uv run yys run awakening --times 1 --live-check --config config.live.toml
uv run yys run solo --times 1 --live-check --config config.live.toml
uv run yys run sougenbi --times 1 --live-check --config config.live.toml
uv run yys run spirit --times 1 --live-check --config config.live.toml # first setup failed; retried after fixture fix
uv run yys run spirit --times 2 --live-check --config config.live.toml
uv run yys goto COURTYARD --config config.live.toml # twice: spirit -> Explore -> courtyard
```

`goto` sends at most one graph-edge action, captures the immediate transition, waits 1.5 seconds, and captures the resulting screen. It never runs recovery or popup guards. Each resulting screenshot was reviewed before the next navigation action. `inspect --image` is strictly offline. Custom recognitions without native confidence expose `score: null`, not an invented confidence.

## Courtyard scan (B3)

Evidence: `tests/fixtures/live/courtyard/20261112T151027_589417.png`.
Scene detection: COURTYARD, correct. All 19 courtyard locators checked:

| Locator | Hit / score | Visual interpretation |
|---|---|---|
| 加成 | true / 0.996402 | Correct badge at (370,56,16,16); recognition only, never clicked |
| 庭院灯笼 | true / 0.853572 | Correct Explore lantern at (712,151,23,14) |
| 枫色秋庭 | true / 0.747439 | Overlapping artwork on the same Explore lantern, safe target; not evidence that the courtyard theme is identified |
| 初语谧景、笔墨山河图色、茨球灯笼、茨球氪金、笔墨山河、望月幽庭、雪夜华庭、云景庭院、狐栖归处、龙庭庭院、暖春翠庭、远洋航海、织梦莲庭、琼夜淬光、缘结之庭、治武兵道 | all false | No spurious remote target; these alternate themes were not present and their positive cases remain unverified |

## Fixes and evidence

| Fix | Evidence and result |
|---|---|
| Explicit serial bypasses Toolkit discovery | `connect_device` uses `maa.define` Default screencap/input masks and settings/PATH ADB. Offline mocks forbid discovery. Real explicit connections finish in seconds. Multi-address error explains emulator aliases. |
| Detect foreground package when unset | Tencent and NetEase foreground parsing tested; unknown foreground requires explicit configuration. Recovery receives the resolved settings; actual restart/relogin remains offline only. |
| Battle handler readability | Phase dispatch with small phase methods; original 118 tests passed immediately after refactor. Other hand-written orchestration variables expanded. |
| Static locator references | AST scan of calls, tuple arguments, navigation marker/link tables, plus every BattleSpec challenge/lock/result tuple. Scanner mutation examples prove literal typos are collected. |
| Return locator targets adjacent control | Legacy return matched (97,33,36,21), trace `2a5be2c5e9664ea5af54b486e38d004e` clicked (118,46). First action led through loading to a skin promotion; the exact cause of that promotion is not established. A later retry stayed in Explore with a changed map. Replacement matches the visible arrow within (0,0,80,80), threshold 0.9. Positive and negative captured screens tested; corrected return reaches courtyard: `courtyard/20261112T151343_503008.png`. |
| Explicit skin-promotion dismissal | `promotion/20261112T151137_893777.png`; frozen loading screen `unknown/20261112T151105_203732.png`. Inputs paused while inspecting. Added title + close recognition for this exact promotion, never a generic red-cross policy. After close: `courtyard/20261112T151233_057230.png`. No purchase button touched. |
| Shared challenge artwork mislabels awakening as spirit | `awakening/20261112T151418_551378.png`: spirit button score 0.897448 on awakening. Specific awakening title precedes generic markers; spirit now also requires its own top-left title. |
| Shared/obscured 式神录 marker mislabels awakening as sougenbi and misses actual sougenbi | `awakening/20261112T151458_414935.png` and `sougenbi/20261112T151527_839954.png`. Replaced sougenbi page/setup/challenge predicates with unique right-side 业原火 title (threshold 0.9), preserving reviewed click regions. Negative cross-scene regression added; generated files untouched. |
| Sougenbi back edge | Actual back returns directly to Explore (`explore/20261112T151634_569847.png`), graph destination corrected. |
| Manual solo context overlaps specific awakening scene | `awakening_cleanup/20261112T151952_268451.png`: 单人御魂觉醒 score 0.997877 and solo locked marker 0.999704. Solo now accepts the already-open supported page without asking the navigator to invent a SOLO route. Unknown initial page fails explicitly. |

Additional fix: spirit floor-three selection was visibly correct but the migrated multi-color pattern (copied from the floor-one glyph) missed it. Evidence: `spirit/20261112T152501_574705.png`, failed trace `785b087e1b2f4146879c7411a7163e29`. Two floor-selection clicks, zero challenge clicks: no ticket spent on that failed attempt. A tight template of the selected third-floor label at ROI (90,355,125,55), threshold 0.95, now passes and is tested against every captured PNG. First-floor and unrelated scenes are negative cases. The repaired run completed 1, followed by the required 2-battle repeat (spirit was the least reliable task). No further battles were run.

Process safety: all live commands now acquire a workspace-wide OS file lock before connecting, including address aliases. The offline second-owner test verifies refusal and release. `--live-check` blocks automatic recovery/setting-related dialogs, enforces safe configuration, and saves raw phase/result images before further actions. It does not provide an unlimited-session cumulative battle ledger; the six actual battles were tracked for this session.

No threshold was widened. New templates/ROIs were checked against captured cross-scene negatives. All fixture images are local game screens; no chat panels or account identifiers beyond in-game names are intentionally retained.

## Final battle results

| Task | Requested | Confirmed completed | Evidence |
|---|---:|---:|---|
| 单人觉醒 | 1 | 1 | Fire Kirin floor 10 selected visibly; `awakening_start/20261112T151919_589023.png`; reward then challenge return `awakening_cleanup/20261112T151952_268451.png`; trace `562e0f23ffc74d25a4ca382c0023f08d` |
| 单人副本 | 1 | 1 | Same already-open awakening page; `solo_cleanup/20261112T152112_736712.png`; no additional entry or formation changes |
| 业原火 | 1 | 1 | 痴之阵; `sougenbi_start/20261112T152202_692349.png` → `sougenbi_cleanup/20261112T152312_087078.png`; ticket 78→77; trace `19b689c527ff46a2ba8edb1d62f4298d` |
| 御灵 | 1, then 2 | 3 | 暗白藏主 floor 3; repaired selected-state recognition; `spirit_cleanup/20261112T152957_990526.png`; tickets 251→248; traces `ee1a92555a6e41e489a2dc1731399bf5`, `7aee672224e34a70ae9b8072a3f4776a` |

## Still unverified

Recovery/relogin/restart, invitations (including actual refusal dialogs), kicked-account handling, network/maintenance interruptions, buffs, failure settlement, full inventory/no-resource dialogs, alternate courtyard themes, other solo dungeon variants, and all task types outside this round are not live-verified. No unsafe recovery was exercised to improve coverage. Native offline tests and existing fake-device tests cover software behavior only, not all game appearances.

## Step status

| Step | Result |
|---|---|
| A1 explicit serial bootstrap | Passed, offline regression and repeated live connections; no Toolkit discovery used |
| A2 channel package | Passed Tencent foreground detection; restart uses configured package in offline fake only |
| A3 readability | Passed original behavior suite; phase methods extracted |
| A4 source references | Passed AST/literal registry checks |
| B1/B2 capture/inspect | Passed native 1280×720 capture, live and PNG inspection |
| B3 courtyard | Passed all 19 locators reviewed; shared lantern overlap noted |
| C1 navigation | Fixed return control, shared challenge markers and exact promotion close; all listed stable scenes reached and challenge pages returned through Explore |
| C2 tasks | Passed counts above; spirit setup failure fixed before any ticket spend |
| C3 regressions/retry | Passed real native screenshot regressions; spirit two-battle repeat passed |
| D fixtures | 26 curated annotated PNGs with 256 hit/box expectations in FixtureSet `expected.json`; additional raw phase/transition screenshots retained as evidence |
| E documentation | LIVE_TEST, PORTING, VERIFICATION, README and framework boundaries updated |

Direct menu exits were also verified, with no additional battles:

- `goto AWAKENING_TOWER`, then `goto EXPLORE`: passed, `awakening_tower/20261112T153455_068677.png` → `explore/20261112T153507_496584.png`.
- `goto SOUL_SELECTION`, then `goto EXPLORE`: passed, `soul_selection/20261112T153519_549673.png` → `explore/20261112T153533_714861.png`.
- `goto SPIRIT_SELECTION`, then `goto EXPLORE`: passed, `spirit_selection/20261112T153551_946864.png` → `explore/20261112T153605_901411.png`.
- Final `goto COURTYARD`: passed, `courtyard/20261112T153620_087093.png`.

All these commands used `--config config.live.toml` and captured immediate transition frames. The final three menu-exit checks ran 15:34:34–15:36:21 after the earlier battle checks had ended; the 26-minute window includes this final pass.

## Fixture and trace artifacts

`tests/fixtures/live/*/expected.json` uses MaaPlus FixtureSet's filename-keyed object format. Each annotated item records its visually reviewed scene plus locator expectations; positive boxes were measured only after assigning semantic expected hits. `tests/test_live_fixtures.py` runs those expectations through real MaaFramework and the project resource with a memory controller that rejects all input. It also scans the broader capture set for new-marker false positives. The `native` pytest marker can be deselected with `uv run pytest -q -m "not native"`, or skipped using `YYS_SKIP_NATIVE=1`.

There are 140 captured PNGs (26 annotated gold fixtures, 114 supporting captures) and six small live template crops. Supporting captures include intermediate animations, reward overlays and repeated phase evidence; they are not all independent ground-truth recognition cases. Shared buff/lock/challenge artwork is not treated as a unique scene classifier. In particular the Explore buff locator also matches awakening's buff icon; the specific scene markers prevent misrouting on the tested screens.

Battle action excerpts, task result and run IDs are retained in `docs/LIVE_ACTIONS.json`; full native traces/debug images remain in ignored `.maaplus/runs/`. Raw PNGs do not include debug overlays. No chat panel was opened; incidental in-game nickname notification banners are present on some screens, with no chat content beyond a photo-message notification label.

## Final safety outcome

Six battles total: awakening 1, solo 1, sougenbi 1, spirit 3. No task exceeded three battles. Two awakening battles consumed the displayed six stamina each (one via awakening, one via solo); sougenbi consumed one 痴 ticket and spirit three tickets. No premium currency, purchases, summons, invitation accept/send, soul disposal, buffs, chat, preset/team composition changes, game/account settings, logout, app restart/force-stop, or uninstall occurred. Only the required lock toggles and dungeon/floor selection were used. The game was left in the courtyard at 15:36:21.

No failure remains on the exercised paths after the fixes. Remaining coverage limits: spirit floors 1/2 were not battled; only fire Kirin floor 10, 痴之阵 and 暗白藏主 floor 3 were battled. Awake/solo teams were already locked, and prepare-button interaction was not separately exercised. Selection of awakening floor 10 and 痴之阵 was visually verified in this session, but the runtime still lacks explicit selected-state locators for those two settings. Debug image output makes some live ticks several seconds long; long-running performance and unlocked-team prepare timing still need separate validation.

## Final offline regression output

```text
uv run pytest -q
........................................................................ [ 52%]
.................................................................        [100%]
137 passed in 12.49s
```

Full output: `docs/LIVE_TEST_OUTPUT.txt`. The existing 118 tests still pass alongside the new checks. `git diff --check` reports no errors; files remain uncommitted. No additional device input was sent after the final courtyard capture.

## Round 2 — 2026-11-12

This section supersedes the historical fixture locations and counts above. The Round 2 live window was **15:43:33–15:59:35 Asia/Bangkok (about 16 minutes)**, within the 75-minute limit. The same running MuMu, `127.0.0.1:16384`, Tencent package, 1280×720 image, `config.live.toml`, and workspace OS lock were used. Commands ran serially; no discovery, restart or force-stop was performed. All device work ended at the final courtyard capture. Later tests and documentation were offline.

### Fixture repair before new live work

Before: **140 PNGs, 180,864,057 bytes (172.49 MiB)** under `tests/fixtures`. The original images were archived without alteration to ignored `.maaplus/captures/round1/<old-relative-path>`. Redundant/supporting frames were removed from the fixture tree; assertions on retained gold images remain. Five region-only Round 1 cases were cropped with margin, retaining the crop origin to translate locator ROIs and expected boxes. Full frames remain where scene classification or cross-scene negatives require them. All retained PNGs are losslessly optimized; no palette quantization or JPEG conversion was used.

After adding Round 2 evidence: **30 annotated PNGs, 17,610,919 bytes (16.80 MiB)**, about **90.3% smaller** than the original PNG set. Every retained PNG is referenced by `expected.json` and exercised by native tests. Supporting captures and trace/debug output stay under ignored `.maaplus/`. `yys capture` now defaults there. Promotion is explicit through `tools/promote_fixture.py`, with reviewed annotations and optional crop coordinates. `config.live.toml` is intentionally versionable: it contains no secrets and documents the safe profile; no commit was made.

### Commands and results

All commands below used `uv run` through `tools/uv.ps1` and `--config config.live.toml`. Before **each** `run` command, `yys inspect --scene` captured and recognized the expected page. `tools/live_step.py` was used for individually reviewed navigation controls and saves before/after images. It is not a general battle-click tool. The exact controller coordinates, run IDs and task outcomes are in ROUND2_ACTIONS.json（`ROUND2_ACTIONS.json`，已删除）; full evidence remains in `.maaplus/runs/<run-id>/`.

| Local time / command or step | Observed result and evidence |
|---|---|
| 15:43–15:44: inspect; courtyard → Explore → breakthrough; personal ↔ 阴阳寮 tabs | Personal board: 11 tickets, five defeated cells. Guild tab: open, 6/6 attempts. `review_after/20261112T154418_080256.png`, `review_after/20261112T154444_053166.png`. No attacks. |
| 15:48: inspect personal; `yys run personal --times 1 --live-check` | Selected sixth cell, then SELECT timeout before attack. Trace `f3d7b9b6f5a243199da5bc89deec5190`; zero tickets consumed. Popup recorded in `personal_select/20261112T154828_459275.png`. |
| 15:49: known popup dismissal; inspect personal again | Dismissed by the reviewed blank title area, not a guessed close control. `personal_breakthrough/20261112T154932_062665.png` confirms board before retry. |
| 15:49:38–15:50:34: `yys run personal --times 1 --live-check` | **1 attack, 1 victory**, ticket **11→10**, defeated cells **5→6**. No refresh or deliberate loss. Trace `88c2af4da20643ec8c7400045dc987d3`; return `personal_board/20261112T155032_665748.png`. |
| 15:51:03: inspect guild; 15:51:12–15:52:13: `yys run guild --times 1 --live-check` | **1 attack, 1 victory**, attempts **6→5**, progress **4.38%→5.00%**. Trace `25c8b0b46cda4cb6a0e70922706d400c`; return `guild_board/20261112T155212_258101.png`. |
| 15:52–15:54: return Explore; chapter tab → chapter 28 → map → exit confirmation → chapter page → list | Navigation-only pass, **zero battles**. Existing difficulty was 困难. Chapter/map/confirm markers and buttons visually reviewed. `review_after/20261112T155307_214762.png`, `...155330_066213.png`, `...155354_382103.png`, `explore/20261112T155445_370082.png`. |
| 15:56:47: inspect Explore; 15:57:01–15:59:20: `yys run exploration --times 1 --live-check` | **3 small-monster attacks, 3 victories, 0 bosses, 0 completed chapters**. Hard battle cap returned through the confirmed graph to the chapter list. Trace `449686a269bc4485b3a1fafef71e90e2`; final `exploration_list_chest/20261112T155917_322004.png`. Fodder off, existing team already locked. |
| 15:59:35: `yys goto COURTYARD`; final capture | **Courtyard visually confirmed** in `.maaplus/captures/courtyard/20261112T155935_415019.png`. Its reviewed lantern crop is retained in `tests/fixtures/live/round2_final_courtyard/`. No further device input. |

Unprefixed screenshot paths in this table are relative to `.maaplus/captures/`. The old Auto.js `进入突破界面.js` uses the **阴阳寮 tab inside breakthrough**, reached through Explore. That is the verified guild route; no unobserved route through the courtyard guild hall was invented.

### Evidence-driven fixes

- **Personal SELECT timeout:** the opponent popup visibly dims/occludes the daruma board marker, while `个突_进攻` is present. The handler previously required the board marker again in SELECT. SELECT now relies on its recognized-board transition and the attack-button locator. The actual popup crop and an end-to-end fake whose popup has no board markers prevent regression. No threshold changed; the single retry succeeded.
- **Explore page overlap:** the chapter challenge page also contains the generic Explore buff marker. Specific chapter/map/exit-confirm scenes are checked before the generic Explore page. Real full-frame scene tests cover the overlap; no relaxed thresholds or blind BACK recovery were added.
- **Exploration evidence indexing:** stage capture identity uses actual attacks, not completed chapters, so the three small-monster reward sequences are separately retained even though chapter completion is zero.
- **Offline review:** failure counting commits once after return to the board; deliberate losses are separate; cooldown is written atomically before refresh confirmation; cropped tests translate coordinates; exhausted fodder candidates close the editor without enabling rotation. These branches are tested offline and are not claimed as live successes.

### Resource and safety accounting

Five attacks total: personal **1/3 allowed**, guild **1/2 allowed**, exploration **3/3 allowed**. Personal consumed **1 breakthrough ticket**; guild consumed **1 attempt**. Exploration showed **3 stamina per entry to battle**, so **9 stamina is inferred** from three attacks. The total stamina display was rounded (`3.1万`), so an exact before/after total delta could not be read. No manual refresh occurred. The initial personal failure stopped before an attack and consumed no ticket.

No premium currency, purchases, summons, 奉纳/soul disposal, chat, game/account settings, logout, restart/force-stop, invitation acceptance/sending, buff toggles, fodder replacement, preset/team composition change or deliberate loss occurred. Existing return/permanent bonuses were visible but untouched. The game was left in **庭院**. Invitations were configured to refuse; no actual invitation dialog was encountered.

### Remaining limitations and unverified branches

No failure remains on the exercised paths after the popup fix. This is bounded verification, not full gameplay coverage: personal failure stamps, three-failure skipping, manual/automatic refresh, restart persistence of the cooldown during a real game session, keep/drop strategies, exhausted tickets, guild closed/no-attempts/scrolling/failures, exploration map swipes, boss completion, chest pickup, unlocked-team interaction, fodder replacement and alternate chapters/difficulties were not live exercised. Personal failure recognition reuses the source guild failure stamp; all cell positions have native synthetic tests and actual-board negative tests, but **a real personal failed-cell positive is still needed**.

Fodder replacement is implemented with offline fake/native tests, defaults off and is rejected by `--live-check`. The source's **贪吃鬼 feeding core** is an offline-only helper with explicit stages and fake tests. Its unverified soul-page entry/return routes and automatic inventory-full integration remain **unimplemented**; it is not registered as a live task. Normal exploration still stops on full inventory. Testing or integrating disposal/feeding/settings paths was not used to expand this live authorization. YOLO/探索达摩 remain out of scope. Recovery, network, maintenance and unknown-dialog behavior still have the Round 1 live limitations.

### Round 2 offline regression

```text
uv run pytest -q
........................................................................ [ 44%]
........................................................................ [ 88%]
..................                                                       [100%]
162 passed in 6.34s
```

Full output: ROUND2_TEST_OUTPUT.txt（`ROUND2_TEST_OUTPUT.txt`，已删除）. Includes exhaustive pure board policies, strategy/cooldown boundaries, real MaaPlus fake-device runs per task with guards/navigation/duplicate rewards, optional fodder/glutton helper tests, and real MaaFramework gold/cross-scene tests. Tests prohibit ADB and discovery. No dependencies were upgraded, reference sources modified, commits created, or device input sent during final regression.

Final offline review also connected the exploration exit decision module to the handler: an unknown/non-exploration page waits for the bounded timeout instead of requesting another route. The existing graph still performs every exit action. The full 162-test suite above was rerun after this change; no further live run was needed or attempted. `yys doctor` reports zero missing generated images and `yys list` lists all seven tasks.

## 2026-11-13 — 个人突破保级、探索多章（由 Claude 直接操作 MuMu 127.0.0.1:16384）

临时配置在被忽略的 `.maaplus/configs/`（与 `config.live.toml` 相同的守卫/拒绝邀请/无加成，仅放大次数）。

| 运行 | 结果 | 资源 |
|---|---|---|
| 个人突破 off，5 胜上限 | 5 攻 5 胜；清完旧盘第 7–9 格，游戏九胜自动换盘，新盘再胜 2 | 突破券 11→6 |
| 探索 28 章 ×3（第 1 次） | 1 胜后停止：小怪点击未进入战斗即按 Round 3 规则退出 | 约 3 体力 |
| 探索（第 2 次，恢复旧版"未生效继续找怪"后） | BOSS 1、小怪 2 后连续 5 次点击未生效，按上限退出 | — |
| 探索（第 3 次，加静止判定后） | SEARCH 超时：每 tick ≈5.5 s，怪物一直移动 | — |
| 探索（第 4 次，关闭逐识别调试图后） | **3 章完成，21 战含 3 BOSS**，8 分钟，tick ≈1.2 s | 突破券 6→8 |
| 个人突破 auto，9 胜/30 攻上限 | 识别 57×7、58×2 → keep；6 胜到第 8 格；第 9 格解锁阵容故意退出 4 次；上锁正式打赢；换盘后重识别（57×5、58×3、60×1 → keep），再胜 1；突破无票停止 | 12 攻 8 胜，券 8→0；**故意失败不消耗突破券** |

修复与证据：
- **保级未移植**：旧版「是否保级」默认开、按 jb55–jb60 计数自动选策略；新增 `strategy = "auto"`（默认），`yys/handlers/personal.py:level_strategy`，换盘后重识别。原生夹具测试 `test_personal_board_levels_select_keep_strategy`。
- **探索点击未生效即终止**：旧版 `探索核心.js` 小怪 2 s 未离开地图即继续找怪、BOSS 每 5 s 重点；已恢复，并限制连续 5 次。
- **移动中的小怪点不中**：`diag2` 实测点击后 0.3 s 怪物已移动约 200 px。小怪需在两次观察中位置不变（±8 px）才点击，最多等 6 次。
- **tick 过慢**：每次识别保存调试 PNG，单次匹配 15 ms → 80 ms，每 tick 56 次识别 ≈4.5 s。MaaPlus 新增 `Debug(save=...)`：`yys run` 默认 `on_failure`（识别留在内存，任务失败时把最近 50 次写进失败报告，单次匹配 14.5 ms），`--debug-images` 或 `--live-check` 为 `all`。

仍未实测：降级策略（59/60 级盘）、保级第九格正式失败 6 次后刷新、手动刷新与五分钟冷却、探索宝箱拾取（日志中未出现局内宝箱）。
