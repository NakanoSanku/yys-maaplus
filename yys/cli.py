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


def doctor():
    # Deliberately not maaplus doctor: that command performs ADB discovery.
    from .bootstrap import ROOT, RESOURCE
    from .ui import SCREENS
    from maa.pipeline import JTemplateMatch, JCustomRecognition
    problems = []
    total = 0
    for module in SCREENS.values():
        for locator in module.LOCATORS.values():
            total += 1
            paths = locator.template if isinstance(locator, JTemplateMatch) else []
            if isinstance(locator, JCustomRecognition) and locator.custom_recognition == 'LegacyColorTemplate':
                paths = locator.custom_recognition_param['templates']
            for path in paths:
                if not (RESOURCE / 'image' / path).is_file():
                    problems.append(path)
    print('离线诊断（不查找设备，不调用 ADB）')
    for package in ('yys-maaplus', 'maaplus', 'maafw', 'numpy', 'pillow'):
        print(f'{package}: {importlib.metadata.version(package)}')
    print(f'UI screens={len(SCREENS)} locators={total} missing_images={len(problems)}')
    for path in sorted(set(problems)):
        print(f'缺少识别模板 {path}', file=sys.stderr)
    report_path = ROOT / 'docs/MIGRATION_REPORT.json'
    if report_path.is_file():  # only present in a source checkout, not in an installed wheel
        report = json.loads(report_path.read_text(encoding='utf-8'))
        print(f'legacy_skips={len(report["skipped"])}; 详见 docs/MIGRATION_REPORT.json')
    print('doctor 只检查安装与资源引用；有限实机验证记录见 docs/LIVE_TEST.md。')
    return 1 if problems else 0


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
    from .bootstrap import ROOT
    from .maintenance import load_policy, run_cleanup
    maaplus = (config_dir or ROOT) / '.maaplus'
    policy = load_policy(maaplus / 'console/cleanup.json')
    result = run_cleanup(maaplus, policy, dry_run=dry_run)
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

    trace.write('task.started', task=spec.name)
    # App.close() also closes its trace. Record failures while the app still owns it.
    with ExitStack() as stack:
        try:
            app_options = {'workspace_dir': args.config_dir} if args.config_dir else {}
            app = stack.enter_context(create_app(settings, serial=args.serial, debug_images=policy,
                                                 trace=trace, **app_options))
            tasks = reg(app, settings, overrides=overrides)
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
                return int(result.status is Status.FAILED)
            return 0
        except Exception as exc:
            report = reports.for_exception(trace, spec.name, exc)
            trace.write('task.failed', task=spec.name, error=exc, report_path=report)
            return 1
        except KeyboardInterrupt:
            trace.write('task.cancelled', task=spec.name)
            return 130
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog='yys')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('list', help='列出本轮任务')
    sub.add_parser('doctor', help='只做离线安装和资源诊断')
    console = sub.add_parser('console', help='启动 Web 控制台')
    console.add_argument('--host', default=None, help='监听地址（默认 127.0.0.1；开启 --lan 时默认 0.0.0.0）')
    console.add_argument('--port', type=int, default=8765, help='监听端口（默认 8765）')
    console.add_argument('--config-dir', type=Path, default=None, help='配置与控制台数据目录（默认当前工作目录）')
    console.add_argument('--lan', action='store_true', help='开启局域网手机访问（绑定私网接口并启用配对令牌；默认仅本机可访问）')
    clean = sub.add_parser('clean', help='清理 .maaplus 下旧的调试截图和框架日志（保留失败报告）')
    clean.add_argument('--dry-run', action='store_true', help='只列出会删除的内容，不真正删除')
    clean.add_argument('--config-dir', type=Path, default=None, help='配置与运行数据目录（默认项目目录）')
    migrate = sub.add_parser('migrate-state', help='将确认归属的旧任务记录复制到指定设备')
    migrate.add_argument('--serial', required=True, help='旧记录所属的设备地址')
    migrate.add_argument('--config-dir', type=Path, help='任务记录目录（默认当前工作目录）')
    migrate.add_argument('--adb-path', default='adb', help='用于确认设备标识的 ADB 路径')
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
        if args.command == 'list':
            from .tasks import ALL_TASKS
            for spec in ALL_TASKS:
                suffix = ' [disabled by default; event-specific]' if not spec.enabled_by_default else ''
                print(f'{spec.key:12} {spec.name} — {spec.scene.value}{suffix}')
            return 0
        if args.command == 'doctor':
            return doctor()
        if args.command == 'clean':
            return clean_command(dry_run=args.dry_run, config_dir=args.config_dir)
        if args.command == 'console':
            from .console.server import serve
            return serve(host=args.host, port=args.port, config_dir=args.config_dir, lan=args.lan)
        if args.command == 'migrate-state':
            from subprocess import SubprocessError, run as adb_run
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
        if args.live_check:
            from .diagnostics import validate_live_settings
            validate_live_settings(settings, spec, args.times)
            if args.serial and args.serial != settings.device.serial:
                raise ValueError('--live-check forbids overriding the safe profile device address')
        settings, overrides = task_run_settings(settings, spec.key, args.times)
        logging.basicConfig(level=logging.WARNING, format='%(asctime)s %(levelname)s %(message)s')
        from .bootstrap import ROOT
        from .narration import TaskTraceSession, filter_framework_log
        from .notifications import PushNotifications, TaskNotice
        # --debug-images: every recognition; --live-check: hits as evidence, misses only in
        # failure reports (keeps ticks fast); otherwise only failure reports.
        policy = 'all' if args.debug_images else 'hits' if args.live_check else 'on_failure'
        data_dir = args.config_dir or ROOT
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
