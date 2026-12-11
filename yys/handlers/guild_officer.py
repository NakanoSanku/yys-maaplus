"""Read-only guild records and offline approval of bounded administrative intents."""
import json
import re
from csv import DictWriter
from datetime import date
from hashlib import sha256
from io import StringIO
from pathlib import Path

from ..console.audit_log import AuditLog
from ..console.guild_calendar import officer_opening_slot
from ..console.safety import require_guild_officer_permission
from ..paths import within_project
from ..persistence import Journal

MEMBER_FIELDS = ('id', 'name', 'weekly_activity', 'merit')
SCREEN_MEMBER_FIELDS = ('page', 'name', 'role', 'weekly_guild_medals', 'online_status')
OFFICER_ROLES = frozenset(('会长', '副会长'))
MEMBER_ROLES = OFFICER_ROLES | {'成员', '精英'}
_IDENTIFIER = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}\Z')
_INTENT_LIMIT_BYTES = 1024 * 1024


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _digest(value):
    return sha256(_json(value).encode('utf-8')).hexdigest()


def _identifier(value):
    return isinstance(value, str) and _IDENTIFIER.fullmatch(value) is not None


def audit_members(source):
    """Summarize a transcribed roster only after all reported pages are present."""
    if not isinstance(source, dict) or type(source.get('schema_version')) is not int or source['schema_version'] != 1:
        raise ValueError('成员快照须使用整数 schema_version = 1')
    guild_id, account_id, role = (source.get(key) for key in ('guild_id', 'account_id', 'role'))
    if not _identifier(guild_id) or not _identifier(account_id) or not isinstance(role, str) or role not in MEMBER_ROLES:
        raise ValueError('成员快照缺少寮 ID、账号 ID 或可核对的角色')
    try:
        week = date.fromisoformat(source.get('week_start'))
    except (TypeError, ValueError) as error:
        raise ValueError('周次须为北京时间周一日期') from error
    if week.weekday() != 0 or week.isoformat() != source['week_start']:
        raise ValueError('周次须为北京时间周一日期')
    pages, total = source.get('pages'), source.get('total_members')
    if type(total) is not int or total < 1 or not isinstance(pages, list) or not pages:
        raise ValueError('成员快照须含页序和总成员数')
    members = {}
    for position, page in enumerate(pages, 1):
        if (not isinstance(page, dict) or type(page.get('number')) is not int or page['number'] != position
                or not isinstance(page.get('members'), list) or not page['members']):
            raise ValueError('成员页不完整或页序不连续')
        for row in page['members']:
            if not isinstance(row, dict) or set(row) != set(MEMBER_FIELDS) or not _identifier(row['id']):
                raise ValueError('成员行缺少可唯一核对的成员 ID')
            name = row['name']
            if (not isinstance(name, str) or not name.isprintable() or not 1 <= len(name.strip()) <= 80
                    or name != name.strip()
                    or any(type(row[field]) is not int or row[field] < 0 for field in MEMBER_FIELDS[2:])):
                raise ValueError('成员昵称、周活跃度或功勋读数无效')
            previous = members.setdefault(row['id'], row.copy())
            if previous != row:
                raise ValueError('翻页重叠成员的读数冲突，请重新核对快照')
    if len(members) != total:
        raise ValueError('核对到的唯一成员数与寮内总人数不一致')
    report = {
        'guild_id': guild_id, 'account_id': account_id, 'role': role, 'week_start': week.isoformat(),
        'members': sorted(members.values(), key=lambda member: member['id']), 'total_members': total,
    }
    return {**report, 'revision': _digest(report)}


def _csv(records, fields):
    output = StringIO(newline='')
    writer = DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for row in records:
        writer.writerow({key: "'" + value if isinstance(value, str) and value.startswith(('=', '+', '-', '@'))
                         else value for key, value in row.items()})
    return output.getvalue()


def member_csv(report):
    records = ({**member, 'guild_id': report['guild_id'], 'week_start': report['week_start']}
               for member in report['members'])
    return _csv(records, ('guild_id', 'week_start', *MEMBER_FIELDS))


def _one_row(rows, y, low, high):
    matches = [text for text, box in rows if low <= box[1] + box[3] / 2 - y <= high]
    return matches[0] if len(matches) == 1 else None


def read_member_page(tick):
    """Read the current member table with row roles and numeric medals aligned to each name."""
    from ..steps import ocr_rows
    from ..ui.screens.guild.guild_info import GuildInfoUI

    if not tick.match(GuildInfoUI.成员列标题):
        return None
    names = ocr_rows(tick.match(GuildInfoUI.成员昵称))
    roles = ocr_rows(tick.match(GuildInfoUI.成员职位))
    medals = ocr_rows(tick.match(GuildInfoUI.本周寮勋))
    online = ocr_rows(tick.match(GuildInfoUI.成员在线状态))
    rows = []
    for label, box in sorted(names, key=lambda row: row[1][1]):
        name = label.strip()
        if not name or name in MEMBER_ROLES:
            continue
        y = box[1] + box[3] / 2
        role = _one_row(roles, y, 26, 53)
        value = _one_row(medals, y, 8, 31)
        if role in MEMBER_ROLES and value and value.isascii() and value.isdecimal():
            rows.append({'name': name, 'role': role, 'weekly_guild_medals': int(value),
                         'online_status': _one_row(online, y, 8, 31)})
    return rows


def audit_screen_files(paths):
    from maaplus import Tick

    from ..diagnostics import image_runtime
    from ..replay_device import load_frame

    observed, unreadable = [], []
    with image_runtime(compact=True) as runtime:
        for page, path in enumerate(paths, 1):
            rows = read_member_page(Tick(runtime, load_frame(path)))
            if rows:
                observed.extend({'page': page, **row} for row in rows)
            else:
                unreadable.append(page)
    return {'observations': observed, 'unreadable_pages': unreadable}


def preview_action(report, request):
    if not isinstance(request, dict):
        raise ValueError('寮务计划须为对象')
    action = request.get('action')
    if action == 'merit_rewards' and request.keys() == {'action', 'recipients'}:
        recipients = request['recipients']
        members = {member['id']: member for member in report['members']}
        if (not isinstance(recipients, list) or not recipients
                or any(not _identifier(item) or item not in members for item in recipients)
                or len(recipients) != len(set(recipients))):
            raise ValueError('发奖名单须来自同一份完整成员审计且成员 ID 不重复')
        details = {'recipients': [members[identifier] for identifier in sorted(recipients)], 'reward': '功勋礼盒'}
    elif action == 'open_activity' and request.keys() == {'action', 'activity', 'weekday', 'time'}:
        details = officer_opening_slot(date.fromisoformat(report['week_start']), request['activity'],
                                       request['weekday'], request['time'])
    else:
        raise ValueError('请选择发放功勋礼盒或寮周历活动开启计划')
    plan = {key: report[key] for key in ('guild_id', 'account_id', 'role', 'week_start')}
    plan.update(action=action, details=details, members_revision=report['revision'])
    return {**plan, 'revision': _digest(plan), 'dry_run': True}


def _subjects(plan):
    if plan['action'] == 'open_activity':
        details = plan['details']
        return {f"{details['activity']}/{details['at'][:10]}"}
    return {member['id'] for member in plan['details']['recipients']}


def _plan_revision(plan):
    return _digest({key: value for key, value in plan.items() if key not in ('revision', 'dry_run')})


class GuildOfficerLedger:
    """Write device-free approvals against an exact reviewed plan and a signed receipt."""

    def __init__(self, workspace, settings):
        self.workspace = Path(workspace).resolve()
        self.settings = settings
        self.audit = AuditLog(self.workspace)

    def _journal(self, plan):
        base = within_project(self.workspace / '.maaplus/state/guild-officer', self.workspace)
        root = within_project(base / plan['week_start'], base)
        journal = Journal(_digest(plan['guild_id']), root)
        within_project(journal.path, root)
        return journal

    def _receipt(self, revision, action, identifier):
        offset = 0
        while offset is not None:
            page = self.audit.page(source='loopback', action=f'guild-officer.{action}', offset=offset, limit=1000)
            if any(row['id'] == identifier and row['target'] == revision for row in page['items']):
                return
            offset = page['next_offset']
        raise ValueError('找不到与此寮务计划一致的签名审计收据')

    def transition(self, plan, step, *, revision, confirm=False, approval='', outcome='', live_check=False):
        from ..bootstrap import device_lease

        if confirm is not True or revision != plan['revision'] or revision != _plan_revision(plan):
            raise ValueError('请使用离线预览的计划摘要并明确确认')
        if live_check:
            raise ValueError('--live-check 仅允许寮管理官只读审计和预览')
        if step in ('approve', 'reserve'):
            require_guild_officer_permission(self.settings, plan['action'])
            if plan['role'] not in OFFICER_ROLES:
                raise ValueError('该快照未核对为会长或副会长角色')
        journal = self._journal(plan)
        lock = 'guild-officer-' + _digest((str(self.workspace), plan['guild_id'], plan['week_start']))
        with device_lease(lock):
            entries = journal.read()
            if any(not isinstance(entry, dict) or entry.get('phase') not in (
                    'approved', 'pending', 'confirmed', 'cleared')
                    or not isinstance(entry.get('plan'), dict) or token != _plan_revision(entry['plan'])
                    for token, entry in entries.items()):
                raise ValueError('寮务账本的记录内容与计划摘要不一致')
            previous = entries.get(revision)
            if step == 'approve':
                if previous and previous.get('phase') != 'cleared':
                    raise ValueError('该计划已有审计记录，请继续核对现有记录')
                receipt = self.audit.record('loopback', 'guild-officer.approve', target=revision)
                current = {'phase': 'approved', 'plan': plan, 'approval': receipt['id']}
            elif step == 'reserve':
                if not previous or previous.get('phase') != 'approved' or previous.get('approval') != approval:
                    raise ValueError('请提供同一计划的第一阶段审批 ID')
                self._receipt(revision, 'approve', approval)
                for existing in entries.values():
                    if (existing['phase'] in ('pending', 'confirmed') and existing['plan']['action'] == plan['action']
                            and _subjects(existing['plan']) & _subjects(plan)):
                        raise ValueError('该成员或活动已有待核对或已确认的同周账目')
                receipt = self.audit.record('loopback', 'guild-officer.reserve', target=revision, status=202)
                current = {**previous, 'phase': 'pending', 'reservation': receipt['id']}
            elif step == 'reconcile':
                if not previous or previous.get('phase') != 'pending' or outcome not in ('confirmed', 'cleared'):
                    raise ValueError('请核对待处理的账目并选择 confirmed 或 cleared')
                self._receipt(revision, 'reserve', previous['reservation'])
                receipt = self.audit.record('loopback', f'guild-officer.{outcome}', target=revision)
                current = {**previous, 'phase': outcome, 'reconciliation': receipt['id']}
            else:
                raise ValueError('未识别寮务账目操作')
            entries[revision] = current
            journal.write(entries)
        return current


def _read(path):
    with path.open('rb') as file:
        raw = file.read(_INTENT_LIMIT_BYTES + 1)
    if len(raw) > _INTENT_LIMIT_BYTES:
        raise ValueError('寮务输入文件超过 1 MiB')
    return json.loads(raw.decode('utf-8-sig'))


def register_cli(parser):
    actions = parser.add_subparsers(dest='officer_command', required=True)
    audit = actions.add_parser('audit', help='导出完整成员快照审计')
    audit.add_argument('snapshot', type=Path)
    audit.add_argument('--format', choices=('json', 'csv'), default='json')
    captures = actions.add_parser('read-screens', help='只读识别已有的 1280×720 寮信息截图')
    captures.add_argument('screenshots', type=Path, nargs='+')
    captures.add_argument('--format', choices=('json', 'csv'), default='json')
    for name, label in (('preview', '离线预览'), ('approve', '确认预览'), ('reserve', '第二次确认并预记账'),
                        ('reconcile', '记录线下核对结果')):
        command = actions.add_parser(name, help=label)
        command.add_argument('snapshot', type=Path)
        command.add_argument('request', type=Path)
        if name != 'preview':
            command.add_argument('--config', type=Path, default=Path('config.toml'))
            command.add_argument('--config-dir', type=Path, default=Path.cwd())
            command.add_argument('--revision', required=True)
            command.add_argument('--confirm', action='store_true')
            command.add_argument('--live-check', action='store_true')
        if name == 'reserve':
            command.add_argument('--approval', required=True)
        if name == 'reconcile':
            command.add_argument('--outcome', choices=('confirmed', 'cleared'), required=True)


def command(args):
    from ..settings import load

    if args.officer_command == 'read-screens':
        result = audit_screen_files(args.screenshots)
        return _csv(result['observations'], SCREEN_MEMBER_FIELDS) if args.format == 'csv' else _json(result)
    report = audit_members(_read(args.snapshot))
    if args.officer_command == 'audit':
        return member_csv(report) if args.format == 'csv' else _json(report)
    plan = preview_action(report, _read(args.request))
    if args.officer_command == 'preview':
        return _json(plan)
    config = args.config if args.config.is_absolute() else args.config_dir / args.config
    result = GuildOfficerLedger(args.config_dir, load(config).guild_officer).transition(
        plan, args.officer_command, revision=args.revision, confirm=args.confirm, live_check=args.live_check,
        approval=getattr(args, 'approval', ''), outcome=getattr(args, 'outcome', ''),
    )
    return _json(result)
