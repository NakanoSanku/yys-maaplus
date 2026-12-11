"""Offline member audits and the two receipts required for an officer intent."""
import json
from copy import deepcopy
from dataclasses import replace

import pytest

from yys.console.safety import LIVE_CHECK_FORBIDDEN, active_safety_warnings
from yys.handlers.guild_officer import (
    GuildOfficerLedger,
    audit_members,
    member_csv,
    preview_action,
    read_member_page,
)
from yys.settings import GuildOfficerSettings, Settings
from yys.ui import locator

from .fakes import FakeDevice, Frame


def member(identifier, name, weekly_activity, merit):
    return {'id': identifier, 'name': name, 'weekly_activity': weekly_activity, 'merit': merit}


def snapshot(role='会长'):
    first = member('member-1', '测试同名', 120, 40)
    return {
        'schema_version': 1, 'guild_id': 'guild-1', 'account_id': 'officer-1', 'role': role,
        'week_start': '2026-12-07', 'total_members': 2,
        'pages': [{'number': 1, 'members': [first]},
                  {'number': 2, 'members': [first.copy(), member('member-2', '=测试文本', 60, 20)]}],
    }


def awards(report=None):
    return preview_action(report or audit_members(snapshot()), {'action': 'merit_rewards', 'recipients': ['member-1']})


def test_audit_is_read_only_preserves_ids_and_deduplicates_a_confirmed_page_overlap():
    raw = snapshot()
    report = audit_members(raw)
    assert report['total_members'] == 2 and [row['id'] for row in report['members']] == ['member-1', 'member-2']
    assert "'=测试文本" in member_csv(report)
    reordered = deepcopy(raw)
    reordered['pages'][1]['members'].reverse()
    assert audit_members(reordered)['revision'] == report['revision']
    bad = deepcopy(raw)
    bad['pages'][1]['members'][0]['merit'] += 1
    with pytest.raises(ValueError, match='冲突'):
        audit_members(bad)
    with pytest.raises(ValueError, match='总人数'):
        audit_members({**raw, 'pages': raw['pages'][:1]})
    with pytest.raises(ValueError, match='schema_version'):
        audit_members({**raw, 'schema_version': True})


def test_activity_and_reward_permissions_are_independent_and_blocked_in_live_check(tmp_path):
    settings = Settings()
    plan = awards()
    with pytest.raises(ValueError, match='allow_merit_rewards'):
        GuildOfficerLedger(tmp_path, settings.guild_officer).transition(
            plan, 'approve', revision=plan['revision'], confirm=True)
    options = GuildOfficerSettings(allow_merit_rewards=True)
    ledger = GuildOfficerLedger(tmp_path, options)
    restricted = awards(audit_members(snapshot('成员')))
    with pytest.raises(ValueError, match='会长'):
        ledger.transition(restricted, 'approve', revision=restricted['revision'], confirm=True)
    with pytest.raises(ValueError, match='live-check'):
        ledger.transition(plan, 'approve', revision=plan['revision'], confirm=True, live_check=True)
    opening = preview_action(audit_members(snapshot()), {
        'action': 'open_activity', 'activity': 'guild_feast', 'weekday': 5, 'time': '19:10'})
    assert opening['details']['at'] == '2026-12-12T19:10+08:00'
    with pytest.raises(ValueError, match='allow_open_activities'):
        ledger.transition(opening, 'approve', revision=opening['revision'], confirm=True)
    risky = active_safety_warnings(replace(settings, guild_officer=options), 'guild_officer')
    assert [warning['key'] for warning in risky if warning['key'].startswith('guild_officer.')] == [
        'guild_officer.allow_merit_rewards']
    assert {'guild_officer.allow_merit_rewards', 'guild_officer.allow_open_activities'} <= LIVE_CHECK_FORBIDDEN


def test_double_confirmation_reserves_exact_members_and_keeps_a_signed_receipt(tmp_path):
    ledger = GuildOfficerLedger(tmp_path, GuildOfficerSettings(allow_merit_rewards=True))
    plan = awards()
    revision = plan['revision']
    assert plan['dry_run'] and not ledger._journal(plan).path.exists()
    with pytest.raises(ValueError, match='明确确认'):
        ledger.transition(plan, 'approve', revision=revision)
    with pytest.raises(ValueError, match='第一阶段'):
        ledger.transition(plan, 'reserve', revision=revision, confirm=True, approval='missing')
    approved = ledger.transition(plan, 'approve', revision=revision, confirm=True)
    with pytest.raises(ValueError, match='审批 ID'):
        ledger.transition(plan, 'reserve', revision=revision, confirm=True, approval='wrong')
    pending = ledger.transition(plan, 'reserve', revision=revision, confirm=True, approval=approved['approval'])
    assert pending['phase'] == 'pending'
    assert ledger._journal(plan).read()[revision]['phase'] == 'pending'
    with pytest.raises(ValueError, match='第一阶段'):
        ledger.transition(plan, 'reserve', revision=revision, confirm=True, approval=approved['approval'])
    result = ledger.transition(plan, 'reconcile', revision=revision, confirm=True, outcome='confirmed')
    assert result['phase'] == 'confirmed'
    other = snapshot('副会长')
    other['account_id'] = 'officer-2'
    duplicate = awards(audit_members(other))
    stage1 = ledger.transition(duplicate, 'approve', revision=duplicate['revision'], confirm=True)
    with pytest.raises(ValueError, match='同周账目'):
        ledger.transition(duplicate, 'reserve', revision=duplicate['revision'],
                          confirm=True, approval=stage1['approval'])
    notes = ledger.audit.page(action='guild-officer.reserve')
    assert notes['invalid'] == 0 and [row['target'] for row in notes['items']] == [revision]


def test_tampered_approval_receipt_is_rejected(tmp_path):
    ledger = GuildOfficerLedger(tmp_path, GuildOfficerSettings(allow_merit_rewards=True))
    plan = awards()
    revision = plan['revision']
    approved = ledger.transition(plan, 'approve', revision=revision, confirm=True)
    path, = ledger.audit.directory.glob('*.jsonl')
    body = json.loads(path.read_text(encoding='utf-8'))
    body['target'] = 'changed'
    path.write_text(json.dumps(body) + '\n', encoding='utf-8')
    with pytest.raises(ValueError, match='签名审计收据'):
        ledger.transition(plan, 'reserve', revision=revision, confirm=True, approval=approved['approval'])
    assert ledger._journal(plan).read()[revision]['phase'] == 'approved'


def test_screen_rows_require_the_member_headers_and_align_each_value_to_a_full_row(fake_clock):
    from maaplus import Tick

    ui = lambda key: id(locator('guild_info', key))
    evidence = {
        ui('成员列标题'): (517, 94, 513, 36),
        ui('成员昵称'): {'results': [{'text': '测试甲', 'box': (588, 153, 100, 32)},
                                  {'text': '测试乙', 'box': (588, 243, 100, 32)},
                                  {'text': '末尾半行', 'box': (588, 575, 100, 20)}]},
        ui('成员职位'): {'results': [{'text': '成员', 'box': (588, 193, 60, 34)},
                                  {'text': '副会长', 'box': (588, 283, 90, 34)}]},
        ui('本周寮勋'): {'results': [{'text': '10', 'box': (955, 172, 51, 32)},
                                  {'text': '0', 'box': (955, 262, 51, 32)}]},
        ui('成员在线状态'): {'results': [{'text': '在线', 'box': (1077, 172, 56, 32)}]},
    }
    device = FakeDevice([Frame('guild', evidence)], 'guild', fake_clock)
    assert read_member_page(Tick(device, device.screenshot())) == [
        {'name': '测试甲', 'role': '成员', 'weekly_guild_medals': 10, 'online_status': '在线'},
        {'name': '测试乙', 'role': '副会长', 'weekly_guild_medals': 0, 'online_status': None},
    ]
    assert not device.actions
    evidence.pop(ui('成员列标题'))
    assert read_member_page(Tick(device, device.screenshot())) is None
