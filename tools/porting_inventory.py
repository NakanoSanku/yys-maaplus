"""Rebuild the per-file inventory in docs/PORTING.md, without writing to inputs."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT.parent/'打包版'
ROUND1 = {
    '单人战斗':'yys/handlers/battle.py + yys/tasks.py (solo)',
    '业原火':'yys/handlers/battle.py + yys/steps/setup.py (sougenbi)',
    '御灵':'yys/handlers/battle.py + yys/steps/setup.py (spirit)',
    '觉醒副本':'yys/handlers/battle.py + yys/steps/setup.py (awakening)',
    '结算':'yys/steps/settlement.py', '准备':'yys/steps/common.py:prepare_step',
    '自动战斗':'yys/steps/common.py:auto_battle_step',
    '加成管理':'yys/steps/buffs.py', '加成开关':'yys/steps/buffs.py',
    '监听游戏异常':'yys/guards.py + yys/recovery.py（去除通知推送）',
    '重启游戏':'yys/recovery.py（仅原生 controller，不移植 root/系统设置 UI）',
    '悬赏协作':'yys/guards.py:invitation_guard（无推送）',
    '检测在庭院':'yys/navigation.py（灯笼识别）', '从探索回庭院':'yys/navigation.py',
}
ROUND2 = {
    '个突新': 'yys/decisions/raid.py + handlers/raid.py + ui/raid.py + state.py',
    '寮突': 'yys/decisions/raid.py:guild + handlers/raid.py（独立八格视口）',
    '探索新': 'yys/handlers/exploration.py + exploration/*',
    '探索核心': 'yys/exploration/{search,battle,chest,exit,entry}.py + handlers/exploration.py',
    '进入突破界面': 'yys/navigation.py（探索入口及个人/阴阳寮标签）',
    '退出探索界面': 'yys/navigation.py + exploration/exit.py',
    '探索添加狗粮': 'yys/exploration/fodder.py（默认关闭，仅离线测试）',
    '探索贪吃鬼': 'yys/exploration/glutton.py（进食核心离线 helper；无自动入口/清仓触发）',
}
ROUND3 = {
    '一键每日': 'ported+offline-only: yys/daily.py + flows/*；普通 App 任务顺序队列、逐项结果、恢复；各子流程限制见 Round 3 表',
    '地域鬼王': 'not ported（明确排除；digui 默认禁用，启用时报告 not ported）',
    '悬赏封印': 'ported+offline-only（已持有勾玉悬赏发现/选址/碎片和秘闻战斗子集）：flows/bounty.py + bounty/* + decisions/bounty.py；新接受/现世/线索未移植',
    '寄养': 'ported+offline-only: flows/foster.py + decisions/foster.py；好友/跨区扫描、排序、放入、持久化；失效卡重扫未移植，实机未进入',
    '识别寄养时间': 'ported+offline-only: ui/ocr.py + decisions/foster.py（原生 OCR 两读、差值检查、+1 分钟、最多 6 小时）',
    '领取邮箱': 'ported+live-verified（无可领取时返回）；领取/确认/奖励分支 offline-only；删除/已读明确不移植',
    '商店购买': 'ported+offline-only: flows/shop.py:GiftFlow（源是登录礼包）；read_only 不点击即时领取；未进入实机商店',
    '每周商店': 'ported+offline-only: flows/shop.py:WeeklyShopFlow + decisions/shop.py；购买意图日志防重复；未实机打开弹窗',
    '庭院事务': 'not ported（完整批量完成被禁用：Round 3 导致禁止的召唤/喂养）；检查/关闭现有奖励已 live-verified，独立免费行只 offline-only',
    '抽厕纸': 'not ported（召唤不在授权范围）',
    '刷新庭院位置': 'not ported（源借进出寮刷新位置；尚无必要证据，不盲目导航）',
    '退出粉色叉界面': 'not ported（不采用无上下文泛用关闭；已知弹窗有具名图导航）',
    '退出战斗界面': 'not ported（通用旧入口未移植；个突故意失败 helper 仅 offline-only）',
}
UNPORTED = {'清理御魂':'本轮御魂满停止；自动清理不在三轮玩法范围内，需独立策略',
            '探索达摩':'YOLO/探索达摩明确排除',
            '血条标记':'本轮使用当前队伍自动战斗；可选血条标记未移植',
            '预设阵容':'未操作预设；与换粮独立的后续流程',
            '御魂副本清御魂':'同上；不执行奉纳', '奉纳御魂':'消耗资产的清理流程未实现',
            '手动清理御魂':'独立清理玩法不在三轮范围', '组队战斗':'本轮仅单人链，三轮没有组队玩法',
            '一键绘卷':'跨玩法编排不在三轮范围', '测试':'旧临时调试入口不迁移'}
ROUND4 = {
    '组队战斗': 'flows/team.py + routes/team.py + steps/team_invite.py + team_guards.py；清理御魂未移植',
    '地域鬼王': 'flows/digui.py + steps/digui_selection.py + ui/digui.py；daily 默认启用，边界见 Deviations',
    '秘闻副本': 'flows/dungeon.py + dungeon_hooks.py；挑战、剧情、标记、预设、可选分享',
    '契灵': 'flows/qiling.py + steps/qiling.py + qiling_team.py；单人/队长/队友、召唤、捕获；插队未移植',
    '英杰经验本': 'flows/dungeon.py + dungeon_hooks.py；清理御魂、寄养插队未移植',
    '英杰技能本': 'flows/dungeon.py + dungeon_hooks.py；升级/重置默认开启；清理御魂未移植',
    '一键绘卷': 'scroll.py，复用探索/个突/寮突 App tasks；YOLO/自动贪吃鬼/被顶重放未移植',
    '预设阵容': 'steps/preset.py；动态锚点、预设御魂确认、出战；默认关闭',
    '血条标记': 'decisions/marking.py + steps/marking.py；三次有界尝试、稳定坐标后点击',
}
CORE = {'actions':'yys/interaction.py + 原生 Tick actions', 'game':'原生 locators + yys/recognition.py',
        'wait':'MaaPlus Script.wait / wait_gone + timeout', 'monitorManager':'MaaPlus global guards',
        'gameRecovery':'yys/guards.py + recovery.py / INVALIDATE', 'kickState':'RecoveryGuard + settings',
        'taskRegistry':'yys/tasks.py', 'taskManifest':'yys/tasks.py', 'taskConfig':'yys/settings.py',
        'taskProgress':'BattleRun.completed + logging', 'taskResult':'MaaPlus TaskStatus / TaskFailedError',
        'stuckTracker':'MaaPlus timeout/max_consecutive + BattleRun 阶段期限',
        'stop':'MaaPlus stop / GuardResult.ABORT / 异常', 'pause':'MaaPlus pause/resume',
        'runtimeLog':'Python logging + TraceSession', 'fosterScheduler':'ported+offline-only: flows/foster.py:schedule，handle.at()/after() + persistence.FosterDeadline',
        'appLauncher':'yys/recovery.py（原生 app lifecycle）',
        'utils':'部分随机行为进 interaction；通知等 not ported（PC 项目不需要）',
        'rootCompat':'not ported（root/权限引导禁止移植）',
        'permissionBootstrap':'not ported（root/权限引导禁止移植）'}

ROUND5 = {
    '六道觉': 'decisions/liudao_jue.py + liudao/jue_{state,screens}.py + handlers/liudao_jue.py；实际金币/技能读数失败停止；寄养/卡住重启未移植',
    '狭间暗域': 'decisions/dark_domain.py + dark_domain/* + handlers/dark_domain.py；默认12实际进攻预算，6/4/2配额和可选蛇魔',
    **{name: 'round5/* + handlers/round5.py；边界见Round 5 Deviations' for name in
       ('探查', '斗技', '百鬼夜行', '超鬼王', '自动道馆', 'LBS现世', '活动')},
    '黄金之河': 'round5/*；disabled by default，活动专用/可能过期',
    '活动二阶段': 'round5/*；disabled by default，活动专用/可能过期，旧首领资源缺失',
}


def destination(file):
    name = file.stem
    if name == '对弈竞猜':
        return 'not ported (external network + betting; user decision)'
    if name == '六道椒图':
        return 'ported+live-verified（5局「极」）：yys/liudao/* + handlers/liudao.py + decisions/liudao.py；未验证分支见LIVE_TEST'
    if name in ROUND5:
        return 'ported+offline-only: ' + ROUND5[name]
    if name in ROUND4:
        return 'ported+offline-only: ' + ROUND4[name]
    if name in ROUND1:
        live = name in ('单人战斗', '业原火', '御灵', '觉醒副本', '结算', '检测在庭院', '从探索回庭院')
        return ('ported+live-verified（有限路径）: ' if live else 'ported+offline-only: ') + ROUND1[name]
    if name in ROUND2:
        live = name not in ('探索添加狗粮', '探索贪吃鬼')
        return ('ported+live-verified（有限路径）: ' if live else 'ported+offline-only（核心 helper）: ') + ROUND2[name]
    if name in ROUND3:
        return ROUND3[name]
    return 'not ported（' + UNPORTED.get(name, '玩法不在三轮范围内') + '）'


def main():
    report = json.loads((ROOT/'docs/MIGRATION_REPORT.json').read_text(encoding='utf-8'))
    lines = ['\n| 旧文件 | 新模块 / 计划 |', '|---|---|']
    for folder in ('src/yys', 'src/tasks', 'src/config', 'src/core'):
        for file in sorted((SOURCE/folder).iterdir()):
            if not file.is_file():
                continue
            path = file.relative_to(SOURCE).as_posix()
            if file.suffix == '.json' and folder == 'src/config':
                target = report['modules'][path] + '（资源已迁移；玩法按上表范围）'
            elif folder == 'src/core':
                target = CORE.get(file.stem, 'not ported（旧引擎辅助功能，由 MaaPlus 替代）')
            else:
                target = destination(file)
            lines.append(f'| `{path}` | {target} |')
    for path, reason in [
        ('main.js / start.js / src/ui/** / float/**','Android UI shell，不属于 PC 应用'),
        ('src/utils/lanzou.js / versionCheck*','版本检查、下载代码不迁移'),
        ('activation / licence（相关代码）','激活/授权代码明确排除'),
        ('src/yolo/**','YOLO 检测明确不在三轮范围'),
        ('notification/push（相关代码）','通知推送明确排除')]:
        lines.append(f'| `{path}` | not ported（{reason}） |')
    doc = ROOT/'docs/PORTING.md'
    head=doc.read_text(encoding='utf-8').split('<!-- inventory -->')[0]
    doc.write_text(head+'<!-- inventory -->\n'+'\n'.join(lines)+'\n',encoding='utf-8',newline='\n')
    print(f'PORTING inventory: {len(lines)-3} rows')


if __name__ == '__main__':
    main()
