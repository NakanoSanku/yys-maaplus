"""yys list / doctor (offline) / run (explicit live request)."""
from __future__ import annotations
import argparse
from datetime import datetime
import importlib.metadata
import json
import logging
import sys
from pathlib import Path
from .settings import load

_LAZY_TASK_EXPORTS = frozenset(('ALL_TASKS', 'find_task', 'register_tasks', 'task_run_settings', 'validate_task_run'))


def __getattr__(name):
    if name in _LAZY_TASK_EXPORTS:
        from . import tasks
        return getattr(tasks, name)
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')


from .doctor import doctor


def require_cli_approval(config_path: Path, settings, task: str, *, confirmed: bool) -> None:
    """Same gate as the console worker: risky switches (inherited defaults included) need consent.

    Consent is either the content-bound receipt written by the console's config editor, or
    --confirm-risky for this one run. Runs before any device connection.
    """
    from .console.safety import active_safety_warnings, require_config_approval
    raw = Path(config_path).read_text(encoding='utf-8-sig')
    try:
        require_config_approval(Path(config_path), raw, settings, task)
    except ValueError:
        keys = ', '.join(f"{w['key']}={w['new_value']}" for w in active_safety_warnings(settings, task))
        if not confirmed:
            raise ValueError(
                f'{config_path}: 以下开关会消耗资源、进行社交或自动恢复操作（含省略时继承的默认值），需要先确认: {keys}。'
                '请在控制台的配置编辑器里确认并保存，或加 --confirm-risky 仅确认本次运行。') from None
        print(f'已通过 --confirm-risky 确认本次运行的开关: {keys}', file=sys.stderr)


def clean_command(*, dry_run: bool, config_dir: Path | None = None) -> int:
    from .bootstrap import lease_directory
    from .maintenance import load_policy, run_cleanup
    maaplus = (config_dir or Path.cwd()) / '.maaplus'
    policy = load_policy(maaplus / 'console/cleanup.json')
    result = run_cleanup(maaplus, policy, dry_run=dry_run, lease_dir=lease_directory())
    for line in result.actions:
        print(('[演练] ' if dry_run else '') + line)
    verb = '可以腾出' if dry_run else '已腾出'
    print(f'{verb} {result.freed_bytes / 1024 ** 3:.2f} GB：调试截图 {result.images_removed} 个运行、'
          f'旧运行 {result.runs_removed} 个、旧框架日志 {result.logs_removed} 个；'
          f'runs 剩余 {result.runs_bytes_after / 1024 ** 3:.2f} GB。失败报告和运行日志保留。')
    for error in result.errors:
        print(f'未能删除：{error}')
    return 1 if result.errors else 0


def _print_task_log(*, task, level, message, **fields):
    print(f'{level} [{task}] {message}', file=sys.stderr)


def _print_result(result, *, show_json):
    if show_json or not sys.stdout.isatty():
        print(json.dumps(result, ensure_ascii=False, indent=2))


def _run_task(args, settings, spec, trace, policy, reports, notifications, *, overrides=None):
    from contextlib import ExitStack
    from .bootstrap import create_app
    from .handlers.common import Status
    reg = globals().get('register_tasks') or __getattr__('register_tasks')

    plugin = getattr(args, 'plugin_host', None)
    trace.write('task.started', task=spec.name)
    # App.close() also closes its trace. Record failures while the app still owns it.
    with ExitStack() as stack:
        try:
            app_options = {'workspace_dir': args.config_dir} if args.config_dir else {}
            app = stack.enter_context(create_app(settings, serial=args.serial, debug_images=policy,
                                                 trace=trace, **app_options))
            from .roster_audit import preflight_warnings
            for message in preflight_warnings(settings, spec.key):
                _print_task_log(task=spec.name, level='WARNING', message=f'阵容体检 · {message}')
            tasks = reg(app, settings, overrides=overrides, **({'plugin_host': plugin} if plugin else {}))
            if args.live_check:
                from .diagnostics import install_live_observer
                install_live_observer(app, spec)

            handle, handler = tasks[spec.key]
            if args.command == 'schedule':
                from maaplus import TaskStatus
                from .handlers.foster import schedule as run_schedule
                run_schedule(app, handle, handler, interval=settings.device.interval_ms,
                             max_duration=args.max_duration * 1000 if args.max_duration else None)
                if handle.status is TaskStatus.CANCELLED:
                    trace.write('task.cancelled', task=spec.name, reason='寄养计划结束，已取消待完成的寄养')
            else:
                handle.submit()
                app.run(interval=settings.device.interval_ms, raise_on_failure=True)
            result = getattr(handler, 'result', None)
            if result is not None:
                if spec.key == 'barrier_card' and result.status is Status.SKIPPED:
                    from .notifications import TaskNotice, missing_barrier_card_types
                    if missing := missing_barrier_card_types(result.details):
                        notifications.publish(TaskNotice(
                            task_name=spec.name, task_key=spec.key, status='skipped', missing_card_types=missing,
                            finished_at=datetime.now().astimezone().isoformat(timespec='seconds'),
                            run_id=trace.run_id,
                        ), lambda reason: _print_task_log(task=spec.name, level='WARNING', message=f'消息推送失败 · {reason}'))
                _print_result(result.json(), show_json=args.json)
                if plugin:
                    plugin.on_task_finished(trace, result.status.value)
                return int(result.status is Status.FAILED)
            if plugin:
                plugin.on_task_finished(trace, 'done')
            return 0
        except Exception as exc:
            report = reports.for_exception(trace, spec.name, exc)
            trace.write('task.failed', task=spec.name, error=exc, report_path=report)
            if plugin:
                plugin.on_failure_report(trace)
                plugin.on_task_finished(trace, 'failed')
            return 1
        except KeyboardInterrupt:
            trace.write('task.cancelled', task=spec.name)
            if plugin:
                plugin.on_task_finished(trace, 'cancelled')
            return 130
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog='yys')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('list', aliases=['tasks'], help='列出本轮任务')
    plugins = sub.add_parser('plugins', help='在本机预览及审批声明式活动包')
    actions = plugins.add_subparsers(dest='action', required=True)
    for action in ('inspect', 'approve'):
        entry = actions.add_parser(action)
        entry.add_argument('event_id')
        entry.add_argument('--config-dir', type=Path, default=Path.cwd())
        if action == 'approve':
            entry.add_argument('--digest', required=True)
    diagnostics = sub.add_parser('doctor', help='检查安装、资源和可选的设备状态')
    verify_release = sub.add_parser('verify-release', help='校验本地下载的发布包及 Ed25519 签名')
    verify_release.add_argument('asset', type=Path)
    verify_release.add_argument('--checksums', type=Path, default=Path('SHA256SUMS.txt'))
    verify_release.add_argument('--signature', type=Path, default=Path('SHA256SUMS.txt.sig'))
    verify_release.add_argument('--public-key', required=True, help='从独立可信渠道获取的 Ed25519 十六进制发布公钥')
    diagnostics.add_argument('--device', nargs='?', const='', help='只读检查在线设备，可指定序列号')
    diagnostics.add_argument('--config', type=Path, help='设备配置文件')
    replay = sub.add_parser('replay', help='导出离线回放')
    export = replay.add_subparsers(dest='action', required=True).add_parser('export')
    export.add_argument('run_id')
    export.add_argument('--workspace', type=Path, default=Path.cwd())
    export.add_argument('--output', type=Path, default=Path('replay.html'))
    replay_diff = sub.add_parser('replay-bundle', help='在当前版本离线重放失败现场')
    replay_diff.add_argument('source', type=Path)
    replay_diff.add_argument('--emit-test', nargs='?', type=Path, const=Path('test_failure_replay.py'))
    calibration = sub.add_parser('calibrate-courtyard', help='校准当前设备画面中的庭院、町中或结界入口')
    from .screen_calibration import parser_into as calibration_arguments
    calibration_arguments(sub.add_parser('calibrate-screen', help='用实拍 PNG 校准页面图标和 OCR 区域'))
    from .smoke import parser_into as smoke_arguments
    smoke_arguments(sub.add_parser('smoke',help='白名单设备冒烟诊断或实拍离线回放'))
    tour = sub.add_parser('capture-tour', help='只读巡游实机界面并保存识别报告')
    tour.add_argument('--device', required=True, help='ADB 设备地址')
    tour.add_argument('--scenes', default='all', help='all 或逗号分隔的场景')
    tour.add_argument('--out', type=Path, help='保存 PNG、JSON 和 HTML 的空目录')
    tour.add_argument('--config', type=Path, default=Path('config.toml'))
    calibration.add_argument('--serial', help='设备序列号')
    calibration.add_argument('--account', default='', help='当前庭院所属的账号 ID')
    calibration.add_argument('--config', type=Path, default=Path('config.toml'))
    console = sub.add_parser('console', help='启动 Web 控制台')
    console.add_argument('--host', default=None, help='监听地址（默认 127.0.0.1；开启 --lan 时默认 0.0.0.0）')
    console.add_argument('--port', type=int, default=8765, help='监听端口（默认 8765）')
    console.add_argument('--config-dir', type=Path, default=None, help='配置与控制台数据目录（默认当前工作目录）')
    console.add_argument('--lan', action='store_true', help='开启局域网手机访问（绑定私网接口并启用配对令牌；默认仅本机可访问）')
    mcp = sub.add_parser('mcp', help='以 stdio 提供本机设备巡检工具')
    mcp.add_argument('--port', type=int, default=8765, help='本机控制台端口')
    mcp.add_argument('--config-dir', type=Path, default=Path.cwd(), help='本机控制台工作区')
    mcp.add_argument('--allow-control', action='store_true', help='启用受控队列与导出工具')
    from .pack_format import register_cli as pack_cli
    pack_cli(sub.add_parser('pack', help='验证、安装与回滚签名资源包'))
    from .handlers.guild_officer import register_cli as guild_officer_cli
    guild_officer_cli(sub.add_parser('guild-officer', help='离线审计寮成员和核对寮务计划'))
    tray = sub.add_parser('tray', help='在 Windows 通知区运行本机控制台')
    tray.add_argument('--port', type=int, default=8765)
    tray.add_argument('--config-dir', type=Path)
    tray.add_argument('--background', action='store_true')
    tray.add_argument('--lan', action='store_true', help='在受信任的局域网启用手机配对')
    autostart = tray.add_mutually_exclusive_group()
    autostart.add_argument('--autostart', action='store_true', default=None)
    autostart.add_argument('--no-autostart', action='store_false', dest='autostart')
    init = sub.add_parser('init', help='从玩家画像生成配置')
    init.add_argument('--profile', required=True)
    init.add_argument('--config', type=Path, default=Path('config.toml'))
    init.add_argument('--dry-run', action='store_true')
    init.add_argument('--confirm-risky', action='store_true')
    config = sub.add_parser('config', help='管理配置版本')
    config_migrate = config.add_subparsers(dest='config_command', required=True).add_parser('migrate')
    config_migrate.add_argument('--config', type=Path, default=Path('config.toml'))
    config_migrate.add_argument('--dry-run', action='store_true')
    clean = sub.add_parser('clean', help='清理 .maaplus 下旧的调试截图和框架日志（保留失败报告）')
    clean.add_argument('--dry-run', action='store_true', help='只列出会删除的内容，不真正删除')
    clean.add_argument('--config-dir', type=Path, default=None, help='配置与运行数据目录（默认项目目录）')
    migrate = sub.add_parser('migrate-state', help='将确认归属的旧任务记录复制到指定设备')
    migrate.add_argument('--serial', required=True, help='旧记录所属的设备地址')
    migrate.add_argument('--config-dir', type=Path, help='任务记录目录（默认当前工作目录）')
    migrate.add_argument('--adb-path', default='adb', help='用于确认设备标识的 ADB 路径')
    draft = sub.add_parser('duel-draft', help='斗技翻牌离线策略')
    draft_replay = draft.add_subparsers(dest='draft_command', required=True).add_parser('replay', help='回放双方翻牌与禁用决策')
    draft_replay.add_argument('source', type=Path, help='含 rules 规则及 frames 观察数组的 JSON 文件')
    souls = sub.add_parser('souls', help='御魂观察与评分')
    soul_commands = souls.add_subparsers(dest='soul_command', required=True)
    score = soul_commands.add_parser('score', help='干跑评分完整观察数据')
    score.add_argument('source', type=Path, help='含 souls 观察数组和可选 rules 评分规则的 JSON 文件')
    score.add_argument('--config-dir', type=Path, default=Path.cwd(), help='已安装评分包所在的工作区')
    score.add_argument('--pack', help='指定已安装的御魂评分包 ID')
    soul_commands.add_parser('read', help='只读识别六星装配御魂详情截图').add_argument('source', type=Path)
    quiz = sub.add_parser('quiz', help='管理逢魔密信离线题库')
    quiz_commands = quiz.add_subparsers(dest='quiz_command', required=True)
    quiz_import = quiz_commands.add_parser('import', help='导入已获授权的 JSON 题库')
    quiz_import.add_argument('source', type=Path)
    quiz_import.add_argument('--config-dir', type=Path, default=Path.cwd())
    quiz_commands.add_parser('verify', help='只读核对密信题库的题数、别名及答案冲突').add_argument('source', type=Path)
    journal = sub.add_parser('journal', help='核对不确定的消费与社交操作')
    journal_commands = journal.add_subparsers(dest='journal_command', required=True)
    journal_list = journal_commands.add_parser('list', help='列出待核对账目及版本')
    journal_resolve = journal_commands.add_parser('resolve', help='按游戏内实际结果核销一笔账目')
    for command in (journal_list, journal_resolve):
        identity = command.add_mutually_exclusive_group(required=True)
        identity.add_argument('--device-identity', help='设备租约标识，可离线核对')
        identity.add_argument('--serial', help='查询此设备的租约标识')
        command.add_argument('--account', default='', help='设备上登记的账号 ID；默认沿用设备')
        command.add_argument('--config-dir', type=Path, default=Path.cwd())
    from .pending_journals import FILES as journal_files

    journal_resolve.add_argument('journal', choices=tuple(journal_files))
    journal_resolve.add_argument('entry')
    journal_resolve.add_argument('outcome', choices=('confirmed', 'cleared'))
    journal_resolve.add_argument('--revision', required=True)
    journal_resolve.add_argument('--confirm', action='store_true', help='确认已在游戏内核对本笔结果')
    run = sub.add_parser('run', help='连接设备并运行指定任务')
    run.add_argument('task')
    run.add_argument('--times', type=int)
    run.add_argument('--serial')
    run.add_argument('--live-check', action='store_true', help='本轮安全设置、每任务最多三次、保存阶段截图')
    run.add_argument('--debug-images', action='store_true', help='保存完整原始事件和每次识别的标注截图，运行会明显变慢')
    run.add_argument('--verbose', action='store_true', help='在 run.jsonl 保存完整原始事件')
    run.add_argument('--config', type=Path)
    run.add_argument('--confirm-risky', action='store_true', help='仅本次运行：确认配置中会消耗资源/社交/自动恢复的开关（不写入确认回执）')
    schedule = sub.add_parser('schedule', help='持久化寄养计划；保持进程运行')
    schedule.add_argument('task', choices=('foster', '寄养'))
    schedule.add_argument('--config', type=Path)
    schedule.add_argument('--max-duration', type=int, help='optional wall-time limit in seconds')
    schedule.add_argument('--live-check', action='store_true')
    schedule.add_argument('--confirm-risky', action='store_true')
    schedule.add_argument('--debug-images', action='store_true')
    schedule.add_argument('--verbose', action='store_true', help='在 run.jsonl 保存完整原始事件')
    for command in (run, schedule):
        command.add_argument('--config-dir', type=Path, help='配置与任务记录目录（默认当前工作目录）')
        command.add_argument('--json', action='store_true', help='在交互终端同时显示任务返回的 JSON，重定向输出时自动保留')
    schedule.set_defaults(times=1, serial=None)
    for command in ('capture', 'inspect', 'goto'):
        debug = sub.add_parser(command, help='截图/只读识别/单步导航')
        debug.add_argument('--serial')
        debug.add_argument('--config', type=Path, default=Path('config.toml'))
        if command == 'capture':
            debug.add_argument('--scene', help='截图目录名，默认检测场景')
        elif command == 'inspect':
            debug.add_argument('--group', help='画面 ID（如 mail、spirit_challenge）；兼容旧任务分组名')
            debug.add_argument('--scene', action='store_true')
            debug.add_argument('--image', type=Path, help='离线 PNG，不连接设备')
        else:
            debug.add_argument('target', help='Scene 名或中文场景名；最多一个导航动作')
    args = parser.parse_args(argv)
    try:
        if args.command in ('list', 'tasks'):
            from .tasks import ALL_TASKS
            for spec in ALL_TASKS:
                suffix = ' [disabled by default; event-specific]' if not spec.enabled_by_default else ''
                print(f'{spec.key:12} {spec.name} — {spec.scene.value}{suffix}')
            return 0
        if args.command == 'replay-bundle':
            from .bundle_replay import run as replay_run
            return replay_run(args.source, args.emit_test)
        if args.command == 'plugins':
            from .plugins import EventStore
            store = EventStore(args.config_dir)
            overview = (store.approve(args.event_id, args.digest) if args.action == 'approve'
                        else store.load(args.event_id).overview())
            print(json.dumps(overview, indent=2, ensure_ascii=False))
            return 0
        if args.command == 'replay':
            from .console.history import resolve_run_directory
            from .replay_bundle import html_for, read_frames
            run_dir = resolve_run_directory(args.workspace, args.run_id)
            if run_dir is None:
                raise ValueError('找不到该运行')
            args.output.write_text(html_for(read_frames(run_dir)), encoding='utf-8')
            print(args.output.resolve())
            return 0
        if args.command == 'smoke':
            from .smoke import command
            return command(args)
        if args.command == 'calibrate-screen':
            from .screen_calibration import command
            return command(args)
        if args.command == 'calibrate-courtyard':
            from functools import partial
            from .bootstrap import device_lease, discover_device, resolve_device_identity
            from .console.discovery import adb_idle_capture
            from .persistence import device_state_root
            from .ui.skin_calibration import calibrate
            from dataclasses import replace
            device = load(args.config).device
            if args.serial:
                device = replace(device, serial=args.serial)
            elif not device.serial:
                found = discover_device()
                device = replace(device, serial=found.address, adb_path=str(found.adb_path))
            identity = resolve_device_identity(device.serial, device.adb_path)
            workspace = args.config.resolve().parent
            with device_lease(identity):
                root = device_state_root(workspace, identity, args.account)
                result = calibrate(partial(adb_idle_capture, device, workspace, local_cli=True), root)
            print('已保存皮肤入口 ' + '、'.join(result['labels']))
            return 0
        if args.command == 'doctor':
            return doctor(args.device, args.config)
        if args.command == 'verify-release':
            from .version_info import verify_release_asset
            digest = verify_release_asset(args.asset, args.checksums, args.signature, args.public_key)
            print(f'发布包签名和 SHA-256 校验通过 · {args.asset.name} · {digest}')
            return 0
        if args.command == 'capture-tour':
            from .capture_tour import capture_tour
            output = args.out or args.config.resolve().parent / '.maaplus' / 'capture-tours' / datetime.now().strftime('%Y%m%d-%H%M%S-%f')
            result = capture_tour(load(args.config), serial=args.device, scenes=args.scenes,
                                  out=output, workspace=args.config.resolve().parent)
            print(output.resolve() / 'tour-report.html')
            return int(not result['returned_to_courtyard'] or any(row['status'] in ('blocked', 'mismatch') for row in result['scenes']))
        if args.command == 'init':
            from .profiles import apply_profile
            result = apply_profile(args.config, args.profile, dry_run=args.dry_run, confirmed=args.confirm_risky)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return int(result.get('requires_confirmation', False))
        if args.command == 'config':
            from dataclasses import asdict
            from .config_migrations import migrate_file
            print(json.dumps(asdict(migrate_file(args.config, dry_run=args.dry_run)), ensure_ascii=False))
            return 0
        if args.command == 'clean':
            return clean_command(dry_run=args.dry_run, config_dir=args.config_dir)
        if args.command == 'console':
            from .console.server import serve
            return serve(host=args.host, port=args.port, config_dir=args.config_dir, lan=args.lan)
        if args.command == 'mcp':
            from .mcp_server import serve
            return serve(args.config_dir, args.port, allow_control=args.allow_control)
        if args.command == 'pack':
            from .pack_format import command as pack_command
            print(json.dumps(pack_command(args), ensure_ascii=False, indent=2))
            return 0
        if args.command == 'tray':
            from .tray import run as run_tray
            return run_tray(port=args.port, workspace=args.config_dir, background=args.background,
                            autostart=args.autostart, lan=args.lan)
        if args.command == 'duel-draft':
            from .duel_bp import replay as replay_draft
            print(json.dumps(replay_draft(args.source), ensure_ascii=False, indent=2))
            return 0
        if args.command == 'souls':
            if args.soul_command == 'read':
                from .soul_detail import read_soul_frame
                report = read_soul_frame(args.source)
            else:
                from .soul_scoring import dry_report
                report = dry_report(args.source, workspace=args.config_dir, pack_id=args.pack)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0
        if args.command == 'guild-officer':
            from .handlers.guild_officer import command as guild_officer
            output = guild_officer(args)
            print(output, end='' if output.endswith('\n') else '\n')
            return 0
        if args.command == 'quiz':
            from .demon_quiz import bank_summary, import_bank, read_bank
            if args.quiz_command == 'verify':
                print(json.dumps(bank_summary(read_bank(args.source)), ensure_ascii=False))
            else:
                print(f'已导入 {import_bank(args.source, args.config_dir)} 道密信题')
            return 0
        if args.command == 'journal':
            from .bootstrap import device_lease, resolve_device_identity
            from .pending_journals import list_pending, resolve_pending
            from .persistence import device_state_root
            identity = args.device_identity or resolve_device_identity(args.serial)
            root = device_state_root(args.config_dir.resolve(), identity, args.account)
            if args.journal_command == 'list':
                result = list_pending(root)
            else:
                with device_lease(identity):
                    result = resolve_pending(root, args.journal, args.entry, args.revision, args.outcome, confirm=args.confirm)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        if args.command == 'migrate-state':
            from subprocess import SubprocessError
            from .adb import run_command as adb_run
            from .bootstrap import device_lease, resolve_device_identity
            from .persistence import migrate_legacy_state
            workspace = (args.config_dir or Path.cwd()).resolve()
            address = args.serial.strip()
            try:
                state = adb_run([args.adb_path, '-s', address, 'get-state'], capture_output=True,
                                text=True, encoding='utf-8', errors='replace', timeout=5)
            except SubprocessError as exc:
                raise RuntimeError('ADB 无法确认旧记录所属的设备') from exc
            if state.returncode or state.stdout.strip() != 'device':
                raise ValueError('请先让原设备出现在 adb devices 列表中，再迁移记录')
            identity = resolve_device_identity(address, args.adb_path)
            with device_lease(f'journal-migration:{workspace}'), device_lease(identity):
                root = migrate_legacy_state(workspace, identity)
            print(f'设备任务记录目录 {root}')
            return 0
        if args.config is None:
            args.config = (args.config_dir or Path('.')) / 'config.toml'
        settings = load(args.config)
        if args.command in ('capture', 'inspect', 'goto'):
            from .diagnostics import diagnostic_command
            return diagnostic_command(args, settings)
        from .logic import FailureReports
        from .tasks import find_task, task_run_settings, validate_task_run
        spec = find_task(args.task)
        validate_task_run(settings, spec.key, args.times)
        if args.command == 'schedule' and args.max_duration is not None and args.max_duration <= 0:
            raise ValueError('--max-duration must be positive')
        require_cli_approval(args.config, settings, spec.key, confirmed=args.confirm_risky)
        if spec.key in ('monthly', 'event_tower') and settings.plugins.event_id:
            from .plugins import EventStore
            args.plugin_host = EventStore(args.config_dir or Path.cwd()).selected(settings)
        if args.live_check:
            from .diagnostics import validate_live_settings
            validate_live_settings(settings, spec, args.times, workspace=args.config_dir or Path.cwd())
            if args.serial and args.serial != settings.device.serial:
                raise ValueError('--live-check forbids overriding the safe profile device address')
        settings, overrides = task_run_settings(settings, spec.key, args.times)
        logging.basicConfig(level=logging.WARNING, format='%(asctime)s %(levelname)s %(message)s')
        from .narration import TaskTraceSession, filter_framework_log
        from .notifications import PushNotifications, TaskNotice
        from .notification_channels import classify_failure
        # --debug-images: every recognition; --live-check: hits as evidence, misses only in
        # failure reports (keeps ticks fast); otherwise only failure reports.
        policy = 'all' if args.debug_images else 'hits' if args.live_check else 'on_failure'
        data_dir = args.config_dir or Path.cwd()
        notifications = PushNotifications(data_dir)

        def emit(*, event, task, level, message, fields):
            _print_task_log(task=task, level=level, message=message)
            if task == spec.name and event in ('task.done', 'task.failed'):
                previewed = fields.get('previewed') is True
                goal_met = fields.get('goal_met') is True
                notifications.publish(TaskNotice(
                    task_name=task, task_key=spec.key, status=event.split('.')[1], previewed=previewed,
                    finished_at=datetime.now().astimezone().isoformat(timespec='seconds'),
                    completed=None if previewed else fields.get('completed'),
                    target=None if goal_met or previewed else fields.get('target'), run_id=trace.run_id,
                    reason=(fields.get('reason') or '') if goal_met or previewed else '',
                    error_category=classify_failure(fields.get('error') or message) if event == 'task.failed' else '',
                ), lambda reason: _print_task_log(task=task, level='WARNING', message=f'消息推送失败 · {reason}'))

        reports = FailureReports(emit)
        try:
            with filter_framework_log(), TaskTraceSession(
                data_dir / '.maaplus/runs', emit=reports, task_name=spec.name, verbose=args.verbose or args.debug_images,
            ) as trace:
                return _run_task(args, settings, spec, trace, policy, reports, notifications, overrides=overrides)
        finally:
            notifications.close(flush=True)
    except (ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, f'错误: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
