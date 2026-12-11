from dataclasses import replace
from datetime import datetime

import pytest

from yys.console.safety import active_safety_warnings
from yys.handlers.common import Status
from yys.handlers.guild_daily import confirmation
from yys.persistence import Journal, journal_scope
from yys.profiles import profile
from yys.settings import Settings
from yys.ui.screens.guild.guild_activities import GuildActivitiesUI as UI
from .fakes import FakeDevice, Frame, evidence
from .test_activities import result
from .test_weekly_bosses import rows, run_task


HOME = evidence(('庭院灯笼', '加成'))
GUILD = evidence(('寄养', '进入结界'), ('庭院事务', '阴阳寮返回'))
SHRINE = evidence(('shrine', '功勋商店标题'), ('每周商店', '一键返回'))
INFO = evidence(('每周商店', '神社'), ('每周商店', '一键返回'))


def line(*names, y=220):
    return tuple((name, (100 + i * 136, y, 105, 30)) for i, name in enumerate(names))


def page(title, *elements):
    return evidence(('guild_activities', title), ('guild_activities', '返回')) | {id(UI.清单): rows(*elements)}


def test_boss_both_settlements_and_reward(monkeypatch, fake_clock):
    monkeypatch.setattr('yys.handlers.guild_boss.game_time', lambda: datetime(2026, 12, 12, 10, 0))
    initial = page('首领标题', *line('铁鼠', '可挑战'), *line('年兽', '可挑战', y=370))
    mid = page('首领标题', *line('铁鼠', '已退治'), *line('年兽', '可挑战', y=370))
    done = page('首领标题', *line('铁鼠', '已退治'), *line('年兽', '已退治', y=370))
    def branch(name, index, nxt):
        return [Frame(f'boss{index}', {id(UI.首领名称): {'text': name}} | evidence(('guild_activities', '挑战')), f'battle{index}'),
                Frame(f'battle{index}', evidence(('battle', '准备_检测在战斗场景')), after_captures=(2, f'won{index}')),
                Frame(f'won{index}', result('通用达摩奖励'), nxt)]
    frames = [Frame('start', initial, 'boss1'), *branch('铁鼠', 1, 'mid'), Frame('mid', mid, 'boss2'),
              *branch('年兽', 2, 'done'), Frame('done', done | evidence(('guild_activities', '退治奖励')), 'stamp'),
              Frame('stamp', done | evidence(('guild_activities', '退治已领')), 'shrine'), Frame('shrine', SHRINE, 'guild'),
              Frame('guild', GUILD, 'home'), Frame('home', HOME)]
    _, record = run_task('guild_boss', Settings(), frames, fake_clock)
    assert record.status is Status.COMPLETED
    assert record.details == {'bosses': {'铁鼠': 'won', '年兽': 'won'}, 'reward': 'claimed', 'wins': 2, 'losses': 0, 'completed': 2}


@pytest.mark.parametrize('day,hour', [(11, 13), (12, 9), (12, 23)])
def test_boss_closed_before_navigation(day, hour, monkeypatch, fake_clock):
    monkeypatch.setattr('yys.handlers.guild_boss.game_time', lambda: datetime(2026, 12, day, hour))
    device, record = run_task('guild_boss', Settings(), [Frame('home', HOME)], fake_clock)
    assert record.status is Status.SKIPPED and not device.actions


def test_feast_prefers_rare_and_stays_for_later_dish(fake_clock):
    first = page('宴会标题', *line('体力', '享用'), *line('御行达摩', '享用', y=365))
    after = page('宴会标题', *line('体力', '享用'), *line('御行达摩', '已享用', y=365))
    waiting = page('宴会标题', *line('体力', '已享用'), *line('御行达摩', '已享用', y=365))
    finished = waiting | evidence(('guild_activities', '宴会结束'))
    frames = [Frame('table', first, 'after'), Frame('after', after, 'waiting'), Frame('waiting', waiting, after_captures=(7, 'end')),
              Frame('end', finished, 'guild'), Frame('guild', GUILD, 'home'), Frame('home', HOME)]
    device, record = run_task('guild_feast', Settings(), frames, fake_clock)
    assert record.status is Status.COMPLETED and record.details['foods'] == ['御行达摩', '体力']
    assert ('table', (236, 365, 105, 30)) in device.actions


def test_wish_gift_donate_verify_confirm_and_do_not_replay(fake_clock, tmp_path):
    config = Settings()
    config = replace(config, guild_daily=replace(config.guild_daily, wish_name='不见岳', wish_rarity='SSR',
                     gift_scope='friends', gift_names=('鬼切',), reserve_shards=5, donate_medals=10))
    wish = page('祈愿标题', *line('不见岳', 'SSR', '祈愿'))
    friends = page('祈愿标题', *line('好友'))
    gifts = page('祈愿标题', *line('当前：好友', y=130), *line('鬼切', '祈愿者：小花', '持有8', '赠予'))
    donation = page('捐献标题', *line('勋章', '持有100', '捐献'))
    def confirm(*values):
        return {id(UI.确认详情): rows(*line(*values))}
    def stamp(name):
        return {id(UI.回执): {'text': name}}
    frames = [Frame('wish', wish, 'wishConfirm'), Frame('wishConfirm', confirm('不见岳', 'SSR', '确认祈愿'), 'wished'),
              Frame('wished', friends | stamp('祈愿成功'), 'friends'), Frame('friends', gifts, 'giftConfirm'),
              Frame('giftConfirm', confirm('鬼切', '受赠人：小花', '数量1', '确认赠予'), 'gifted'),
              Frame('gifted', friends | stamp('赠予成功'), 'guild1'),
              Frame('guild1', GUILD | evidence(('每周商店', '寮信息')), 'info1'),
              Frame('info1', INFO | evidence(('guild_activities', '捐献入口')), 'donate'),
              Frame('donate', donation, 'donationConfirm'), Frame('donationConfirm', confirm('勋章', '消耗10', '确认捐献'), 'donated'),
              Frame('donated', donation | stamp('捐献成功'), 'info2'), Frame('info2', INFO, 'guild2'),
              Frame('guild2', GUILD, 'home'), Frame('home', HOME)]
    with journal_scope(tmp_path):
        _, record = run_task('guild_daily', config, frames, fake_clock)
        assert record.status is Status.COMPLETED
        assert [item['status'] for item in record.details['operations']] == ['confirmed'] * 3
        device, replay = run_task('guild_daily', config, [Frame('home', HOME)], fake_clock)
        assert replay.details == record.details and not device.actions
    warnings = {w['key'] for w in active_safety_warnings(config, 'guild_daily')}
    assert {'guild_daily.donate_medals', 'guild_daily.gift_scope'} <= warnings
    assert not any(w['key'].startswith('guild_daily.') for w in active_safety_warnings(Settings(), 'guild_daily'))
    assert {'guild_boss', 'guild_feast', 'guild_daily'} <= {t['task'] for t in profile('guild_grinder')['plan']['items']}


def test_jade_ceiling_never_submits_or_records(tmp_path, fake_clock):
    config = Settings()
    config = replace(config, guild_daily=replace(config.guild_daily, donate_jade=10))
    rows_on_shelf = page('捐献标题', *line('勾玉', '持有100', '捐献'))
    confirm = {id(UI.确认详情): rows(*line('勾玉', '消耗50', '确认捐献'))}
    with journal_scope(tmp_path):
        with pytest.raises(Exception, match='超出允许数量'):
            run_task('guild_daily', config, [Frame('shelf', rows_on_shelf, 'confirm'), Frame('confirm', confirm)], fake_clock)
        assert not Journal('guild-daily').read()


def test_unacknowledged_donation_cannot_replay(tmp_path, fake_clock):
    config = Settings()
    config = replace(config, guild_daily=replace(config.guild_daily, donate_materials=3, wait_timeout_ms=3000))
    before = page('捐献标题', *line('觉醒材料', '持有12', '捐献'))
    confirm = {id(UI.确认详情): rows(*line('觉醒材料', '消耗3', '确认捐献'))}
    frames = [Frame('shelf', before, 'confirm'), Frame('confirm', confirm, 'no-receipt'), Frame('no-receipt', {})]
    with journal_scope(tmp_path):
        with pytest.raises(Exception, match='未见成功回执'):
            run_task('guild_daily', config, frames, fake_clock)
        assert next(iter(Journal('guild-daily').read().values()))['status'] == 'pending'
        device, record = run_task('guild_daily', config, [Frame('home', HOME)], fake_clock)
    assert record.status is Status.FAILED and not device.actions


def test_donation_uses_unfiltered_currency_and_rejects_a_conflicting_quantity(fake_clock):
    import re
    from maaplus import Tick

    for label in ('确认消耗50勾玉进行捐献', '需要魂 玉', '确认消耗５０勋章进行捐献'):
        assert any(re.search(pattern, label) for pattern in UI.确认详情.expected)
        details = {id(UI.确认详情): rows(*line('勋章', '消耗10', '确认捐献'), *line(label, y=170))}
        device = FakeDevice([Frame('confirm', details)], 'confirm', fake_clock)
        assert confirmation(Tick(device, device.screenshot()), 'donation', '勋章', '', '') is None


def test_prior_day_donation_pending_blocks_new_day_before_navigation(tmp_path, fake_clock):
    config = Settings()
    config = replace(config, guild_daily=replace(config.guild_daily, donate_medals=10))
    pending = {'2026-11-02/donation/勾玉': {'action': 'donation', 'name': '勾玉', 'status': 'pending', 'quantity': 3}}
    with journal_scope(tmp_path):
        journal = Journal('guild-daily')
        journal.write(pending)
        device, record = run_task('guild_daily', config, [Frame('home', HOME)], fake_clock)
        assert journal.read() == pending
    assert record.status is Status.FAILED and not device.actions
