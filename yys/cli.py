"""yys list / doctor (offline) / run (explicit live request)."""
from __future__ import annotations
import argparse
import importlib.metadata
import json
import logging
from pathlib import Path
from .settings import load
from .tasks import ALL_TASKS, find_task, register_tasks


def doctor():
    # Deliberately not maaplus doctor: that command performs ADB discovery.
    from .bootstrap import ROOT, RESOURCE
    from .ui import GROUPS
    from maa.pipeline import JTemplateMatch, JCustomRecognition
    problems = []
    total = 0
    for module in GROUPS.values():
        for locator in module.LOCATORS.values():
            total += 1
            paths = locator.template if isinstance(locator, JTemplateMatch) else []
            if isinstance(locator, JCustomRecognition) and locator.custom_recognition == 'LegacyColorTemplate':
                paths = locator.custom_recognition_param['templates']
            for path in paths:
                if not (RESOURCE / 'image' / path).is_file():
                    problems.append(path)
    report = json.loads((ROOT / 'docs/MIGRATION_REPORT.json').read_text(encoding='utf-8'))
    print('离线诊断（不查找设备，不调用 ADB）')
    for package in ('yys-maaplus', 'maaplus', 'maafw', 'numpy', 'pillow'):
        print(f'{package}: {importlib.metadata.version(package)}')
    print(f'UI groups={len(GROUPS)} locators={total} missing_generated_images={len(problems)}')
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
        print(f'已通过 --confirm-risky 确认本次运行的开关: {keys}')


def clean_command(*, dry_run: bool) -> int:
    from .bootstrap import ROOT
    from .maintenance import load_policy, run_cleanup
    maaplus = ROOT / '.maaplus'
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
    run = sub.add_parser('run', help='连接设备并运行指定任务')
    run.add_argument('task')
    run.add_argument('--times', type=int)
    run.add_argument('--serial')
    run.add_argument('--live-check', action='store_true', help='本轮安全设置、每任务最多三次、保存阶段截图')
    run.add_argument('--debug-images', action='store_true', help='每次识别都保存标注截图（明显变慢；--live-check 自动开启）；默认只在任务失败时写入最近 50 次识别')
    run.add_argument('--config', type=Path, default=Path('config.toml'))
    run.add_argument('--confirm-risky', action='store_true', help='仅本次运行：确认配置中会消耗资源/社交/自动恢复的开关（不写入确认回执）')
    schedule = sub.add_parser('schedule', help='持久化寄养计划；保持进程运行')
    schedule.add_argument('task', choices=('foster', '寄养'))
    schedule.add_argument('--config', type=Path, default=Path('config.toml'))
    schedule.add_argument('--max-duration', type=int, help='optional wall-time limit in seconds')
    schedule.add_argument('--live-check', action='store_true')
    schedule.add_argument('--confirm-risky', action='store_true')
    schedule.add_argument('--debug-images', action='store_true')
    schedule.set_defaults(times=1, serial=None)
    for command in ('capture', 'inspect', 'goto'):
        debug = sub.add_parser(command, help='截图/只读识别/单步导航')
        debug.add_argument('--serial')
        debug.add_argument('--config', type=Path, default=Path('config.toml'))
        if command == 'capture':
            debug.add_argument('--scene', help='截图目录名，默认检测场景')
        elif command == 'inspect':
            debug.add_argument('--group')
            debug.add_argument('--scene', action='store_true')
            debug.add_argument('--image', type=Path, help='离线 PNG，不连接设备')
        else:
            debug.add_argument('target', help='Scene 名或中文场景名；最多一个导航动作')
    args = parser.parse_args(argv)
    try:
        if args.command == 'list':
            for spec in ALL_TASKS:
                suffix = ' [disabled by default; event-specific]' if not spec.enabled_by_default else ''
                print(f'{spec.key:12} {spec.name} — {spec.scene.value}{suffix}')
            return 0
        if args.command == 'doctor':
            return doctor()
        if args.command == 'clean':
            return clean_command(dry_run=args.dry_run)
        if args.command == 'console':
            from .console.server import serve
            return serve(host=args.host, port=args.port, config_dir=args.config_dir, lan=args.lan)
        settings = load(args.config)
        if args.command in ('capture', 'inspect', 'goto'):
            from .diagnostics import diagnostic_command
            return diagnostic_command(args, settings)
        spec = find_task(args.task)
        from .tasks import ACTIVITY_KEYS
        if spec.key in ACTIVITY_KEYS:
            config = getattr(settings, spec.key)
            if not getattr(config, 'enabled', True):
                raise ValueError(f'{spec.key}: event disabled by default; set enabled=true explicitly')
            if spec.key in ('monthly', 'event_phase2') and not config.page_title.strip():
                raise ValueError(f'{spec.key}.page_title must be the current event title before connecting')
        if args.command == 'schedule' and args.max_duration is not None and args.max_duration <= 0:
            raise ValueError('--max-duration must be positive')
        if spec.key in ('daily', 'signin', 'agency', 'mail', 'shop', 'weekly_shop', 'foster', 'share', 'flower', 'bond') and args.times not in (None, 1):
            raise ValueError('Non-battle flows execute once')
        if args.times is not None and args.times < 1:
            raise ValueError('--times 必须为正整数')
        require_cli_approval(args.config, settings, spec.key, confirmed=args.confirm_risky)
        if args.live_check:
            from .diagnostics import validate_live_settings
            validate_live_settings(settings, spec, args.times)
            if args.serial and args.serial != settings.device.serial:
                raise ValueError('--live-check forbids overriding the safe profile device address')
            from dataclasses import replace
            if spec.key in ('personal', 'guild'):
                settings = replace(settings, **{spec.key: replace(getattr(settings, spec.key), max_attacks=args.times)})
            elif spec.key == 'exploration':
                settings = replace(settings, exploration=replace(settings.exploration, max_battles=3, max_entries=1))
            elif spec.key == 'bounty':
                settings = replace(settings, bounty=replace(settings.bounty, times=args.times, max_battles=min(args.times, 2)))
            elif spec.key in ('team', 'digui', 'secret', 'qiling', 'hero_experience', 'hero_skill'):
                settings = replace(settings, **{spec.key: replace(getattr(settings, spec.key),
                    times=args.times, max_attacks=args.times)})
            elif spec.key in ACTIVITY_KEYS and spec.key not in ('liudao_jue', 'dark_domain'):
                settings = replace(settings, **{spec.key: replace(getattr(settings, spec.key),
                    times=args.times, max_attacks=args.times)})
        if spec.key == 'scroll':
            from dataclasses import replace
            scroll = replace(settings.scroll, times=args.times or settings.scroll.times)
            explore = replace(settings.exploration, times=scroll.exploration_times,
                              max_entries=max(settings.exploration.max_entries, scroll.exploration_times),
                              stop_when_tickets_full=True)
            if 'exploration.max_battles' not in settings.explicit_keys:
                explore = replace(explore, max_battles=scroll.exploration_times * 100)
            personal = replace(settings.personal, times=scroll.personal_times)
            guild = settings.guild
            if args.live_check:
                explore = replace(explore, times=1, max_entries=1, max_battles=3)
                personal = replace(personal, times=1, max_attacks=1)
                guild = replace(guild, times=1, max_attacks=1)
            settings = replace(settings, scroll=scroll, exploration=explore, personal=personal, guild=guild)
        logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
        if spec.key == 'bounty' and args.times is not None:
            from dataclasses import replace
            settings = replace(settings, bounty=replace(settings.bounty, times=args.times))
        from .bootstrap import create_app
        # --debug-images: every recognition; --live-check: hits as evidence, misses only in
        # failure reports (keeps ticks fast); otherwise only failure reports.
        policy = 'all' if args.debug_images else 'hits' if args.live_check else 'on_failure'
        with create_app(settings, serial=args.serial, debug_images=policy) as app:
            battle_keys = ('solo', 'sougenbi', 'spirit', 'awakening', 'personal', 'guild', 'exploration',
                           'team', 'digui', 'secret', 'qiling', 'hero_experience', 'hero_skill', 'liudao') + ACTIVITY_KEYS
            overrides = {spec.key: {'times': args.times}} if args.times is not None and spec.key in battle_keys else None
            tasks = register_tasks(app, settings, overrides=overrides)
            if spec.key == 'scroll':
                from .scroll import ScrollQueue
                if args.live_check:
                    from .diagnostics import install_live_observer
                    install_live_observer(app, spec)
                print(json.dumps(ScrollQueue(settings.scroll).run(app, tasks,
                    interval=settings.device.interval_ms), ensure_ascii=False, indent=2))
                return 0
            if spec.key == 'daily':
                from .daily import DailyQueue
                if args.live_check:
                    from .diagnostics import install_live_observer
                    install_live_observer(app, spec)
                results = DailyQueue(settings.daily).run(app, tasks, interval=settings.device.interval_ms)
                print(json.dumps(results, ensure_ascii=False, indent=2))
                return 0
            handle, handler = tasks[spec.key]
            if args.live_check:
                from .diagnostics import install_live_observer
                install_live_observer(app, spec)
            if args.command == 'schedule':
                from .flows.foster import schedule as run_schedule
                run_schedule(app, handle, handler, interval=settings.device.interval_ms,
                             max_duration=args.max_duration * 1000 if args.max_duration else None)
            else:
                handle.submit()
                app.run(interval=settings.device.interval_ms, raise_on_failure=True)
            print(f'{spec.name}: 完成 {handler.completed} 次')
            if getattr(handler, 'result', None):
                print(json.dumps(handler.result.json(), ensure_ascii=False, indent=2))
                from .flows.common import Status
                if handler.result.status is Status.FAILED:
                    raise RuntimeError(handler.result.reason)
            if spec.key in ('liudao', 'liudao_jue') and handler.last_run:
                run = handler.last_run
                print(f'settlements={run.settlements}; give_ups={run.give_ups}; '
                      f'low_streak={run.low_streak}; reason={run.finish_reason}')
            if spec.key in ACTIVITY_KEYS and spec.key != 'liudao_jue' and handler.last_run:
                print(f'attacks={handler.last_run.attacks}; reason={handler.last_run.reason}')
            if spec.key in ('personal', 'guild', 'exploration'):
                print(f'attacks={handler.last_run.attacks}; outcome={getattr(handler.last_run, "reason", getattr(handler.last_run, "exit_reason", ""))}')
        return 0
    except (ValueError, RuntimeError, OSError) as exc:
        parser.exit(1, f'错误: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
