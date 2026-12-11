from maaplus import App, DONE, script
import numpy as np
import pytest

from yys.handlers import roster_catalog
from yys.navigation import create_navigator
from yys.persistence import Journal
from yys.settings import RosterCatalogSettings, Settings
from yys.tasks import task_run_settings, validate_task_options
from yys.ui.screens.battle.preset import RosterPresetUI as Roster

from .fakes import FakeDevice, Frame, evidence


def preset_page(first, names, *, at_top=False, at_end=False):
    headers = [(519, first + index * 151, 32, 11) for index in range(len(names))]
    rows = [{'box': (579, y + 13, 140, 31), 'text': name} for (_, y, _, _), name in zip(headers, names)]
    rows.append({'box': (693, first + 54, 20, 17), 'text': '40'})
    if at_top:
        headers.append((519, 588, 32, 11))
    hits = evidence(('preset', '式神录标题'), ('preset', '式神录队伍预设'), ('preset', '式神录返回'))
    hits[id(Roster.式神录队伍行)] = {'results': [{'box': box} for box in headers]}
    hits[id(Roster.式神录队伍行文字)] = {'results': rows}
    if at_top:
        hits[id(Roster.式神录预设列表顶部)] = (1025, 125, 35, 40)
    if at_end:
        hits[id(Roster.式神录预设列表底部)] = (1025, 594, 35, 36)
    return hits


@pytest.mark.parametrize('condition', ['confirmed row', 'truncated text', 'moved row'])
def test_group_switch_verifies_the_selected_name_after_the_click(fake_clock, condition):
    label = Roster.式神录预设组名
    highlight = Roster.式神录选中小组边框
    target = roster_catalog.Row('日常', (1105, 228, 102, 38))
    other = {'box': (1105, 305, 102, 38), 'text': '活动'}
    panel = evidence(('preset', '式神录标题'), ('preset', '式神录队伍预设'))
    waiting = {**panel, id(label): {'results': [{'box': target.box, 'text': '日常'}, other]},
               id(highlight): (1088, 301, 5, 7)}
    top = 150 if condition == 'moved row' else target.box[1]
    current = {'box': (1105, top, 102, 38), 'text': '日常'}
    selected = {**panel, id(label): {'results': [current, other]}, id(highlight): (1088, top - 4, 5, 7)}
    cropped = roster_catalog.selected_group_label(top - 4)
    selected[id(cropped)] = {'results': [{**current, 'text': '常' if condition == 'truncated text' else '日常'}]}
    device = FakeDevice([Frame('before', waiting, next_click='previous highlight'),
                         Frame('previous highlight', waiting, after_captures=(1, 'updated')),
                         Frame('updated', selected)], 'before', fake_clock)
    finished = []

    @script
    def capture(s):
        yield from roster_catalog.show_group(s, target)
        finished.append(device.captures)
        return DONE

    with App.from_runtime(device) as app:
        app.task('读取队伍预设', capture).submit()
        app.run(interval=0, raise_on_failure=True)

    assert device.current == 'updated'
    assert device.actions == [('before', target.box)]
    read_sidebar = (finished[0], id(label)) in device.matches
    assert read_sidebar == (condition != 'confirmed row')


@pytest.mark.parametrize('stale_top_marker', [False, True])
def test_team_read_rewinds_after_a_group_switch_and_keeps_overlapping_rows(fake_clock, stale_top_marker):
    tail = preset_page(179, ['个突', '地鬼', '经验'], at_end=True)
    head = preset_page(136, ['探索', '个突', '地鬼'], at_top=True)
    moving = dict(tail)
    if stale_top_marker:
        moving[id(Roster.式神录预设列表顶部)] = (1025, 125, 35, 40)
    device = FakeDevice([Frame('old offset', tail, 'rewinding'),
                         Frame('rewinding', moving, after_captures=(1, 'start')), Frame('start', head, 'end'),
                         Frame('end', tail)], 'old offset', fake_clock)
    collected = []

    @script
    def capture(s):
        collected.extend((yield from roster_catalog.read_group_teams(s)))
        return DONE

    with App.from_runtime(device) as app:
        app.task('读取队伍预设', capture).submit()
        app.run(interval=0, raise_on_failure=True)

    assert collected == ['探索', '个突', '地鬼', '经验']
    assert (2, id(Roster.式神录队伍行文字)) not in device.matches
    assert device.actions == [('old offset', tuple(roster_catalog.TEAM_REWIND)),
                              ('start', tuple(roster_catalog.TEAM_SCROLL))]


def test_roster_read_uses_the_majority_title_for_each_stationary_row(fake_clock):
    def page(*names):
        return preset_page(136, names, at_top=True, at_end=True)

    device = FakeDevice([
        Frame('first', page('觉醒５s', '阴界', '御灵'), after_captures=(1, 'second')),
        Frame('second', page('覚醒5s', '阴界', '御灵'), after_captures=(1, 'third')),
        Frame('third', page('觉醒5s', '阴畀', '御灵')),
    ], 'first', fake_clock)
    teams = []

    @script
    def capture(s):
        teams.extend((yield from roster_catalog.read_group_teams(s)))
        return DONE

    with App.from_runtime(device) as app:
        app.task('读取队伍预设', capture).submit()
        app.run(interval=0, raise_on_failure=True)
    assert teams == ['觉醒5s', '阴界', '御灵']
    assert device.captures == 3 and device.actions == []


def test_wide_scroll_rewinds_using_the_thumb_and_retries_with_a_shorter_scroll(fake_clock):
    head = preset_page(136, ['探索', '个突', '地鬼'], at_top=True)
    skipped = preset_page(179, ['经验', '觉醒', '御灵'], at_end=True)
    skipped[id(Roster.式神录预设列表滑块)] = (1025, 592, 35, 40)
    tail = preset_page(179, ['个突', '地鬼', '经验'], at_end=True)
    device = FakeDevice([Frame('start', head, 'skipped'), Frame('skipped', skipped, 'start again'),
                         Frame('start again', head, 'end'), Frame('end', tail)], 'start', fake_clock)
    collected = []

    @script
    def capture(s):
        collected.extend((yield from roster_catalog.read_group_teams(s)))
        return DONE

    with App.from_runtime(device) as app:
        app.task('读取队伍预设', capture).submit()
        app.run(interval=0, raise_on_failure=True)

    assert collected == ['探索', '个突', '地鬼', '经验']
    assert device.actions == [('start', tuple(roster_catalog.TEAM_SCROLL)),
                              ('skipped', ((1042, 612), (1043, 145))),
                              ('start again', tuple(roster_catalog.TEAM_SCROLL_FALLBACK))]


def test_read_merges_a_confirmed_card_when_ocr_misses_a_suffix():
    ink = np.zeros((39, 300), dtype=bool)
    ink[8:22, 19:32] = True
    before = (roster_catalog.Row('真蛇', (519, 281, 32, 11), ink),
              roster_catalog.Row('真蛇2', (519, 432, 32, 11)))
    after = (roster_catalog.Row('真蛇1', (519, 169, 32, 11), ink),
             roster_catalog.Row('真蛇2', (519, 320, 32, 11)),
             roster_catalog.Row('魂海', (519, 471, 32, 11)))
    assert [row.name for row in roster_catalog.merge_team_rows(before, before, after)] == ['真蛇1', '真蛇2', '魂海']


def test_incomplete_read_returns_to_courtyard_without_replacing_saved_names(tmp_path, fake_clock, monkeypatch):
    journal = Journal('roster_catalog', root=tmp_path)
    previous = {'updated_at': 'before', 'groups': [{'name': '日常', 'teams': ['觉醒']}]}
    journal.write(previous)
    device = FakeDevice([
        Frame('preset', evidence(('preset', '式神录标题'), ('preset', '式神录队伍预设'), ('preset', '式神录返回')), 'home'),
        Frame('home', evidence(('庭院灯笼', '加成'))),
    ], 'preset', fake_clock)
    settings = Settings()
    navigator = create_navigator(settings)
    handler = roster_catalog.RosterCatalogHandler(settings.roster_catalog, navigator, journal)

    def unreadable(s):
        raise TimeoutError('未确认队伍列表顶部')

    monkeypatch.setattr(roster_catalog, 'scan_preset_rows', unreadable)
    with App.from_runtime(device, navigator=navigator) as app:
        app.task('读取队伍预设', handler).submit()
        app.run(interval=0, raise_on_failure=True)

    assert handler.result.reason == '未确认队伍列表顶部'
    assert handler.completed == 0 and device.current == 'home'
    assert journal.read() == previous


def test_single_group_read_verifies_the_whole_group_list_and_only_reads_its_teams(fake_clock, monkeypatch):
    def groups(*names):
        return {id(Roster.式神录预设组名): {'results': [
            {'box': (1090, 95 + index * 70, 140, 31), 'text': name} for index, name in enumerate(names)
        ]}} | evidence(('preset', '式神录标题'), ('preset', '式神录队伍预设'))

    pages = [Frame('first rail', groups('【活动】', '【日常】', '【秘闻】'), 'second rail'),
             Frame('second rail', groups('【秘闻】', '【英杰】', '默认'))]
    device = FakeDevice(pages, 'first rail', fake_clock)
    selected = []
    scanned = []

    def first_group(_scope, number):
        assert number == 1
        yield from ()

    def select(_scope, row):
        selected.append(row.name)
        yield from ()

    def read_teams(_scope):
        yield from ()
        return ['觉醒5s', '探查']

    monkeypatch.setattr(roster_catalog, 'numbered_roster_group', first_group)
    monkeypatch.setattr(roster_catalog, 'show_group', select)
    monkeypatch.setattr(roster_catalog, 'read_group_teams', read_teams)

    @script
    def capture(s):
        scanned.extend((yield from roster_catalog.scan_preset_rows(s, '日常')))
        return DONE

    with App.from_runtime(device) as app:
        app.task('读取队伍预设', capture).submit()
        app.run(interval=0, raise_on_failure=True)

    assert scanned == [{'name': '【日常】', 'teams': ['觉醒5s', '探查']}]
    assert selected == ['【日常】']
    assert device.actions == [('first rail', tuple(roster_catalog.GROUP_SCROLL)),
                              ('second rail', tuple(roster_catalog.GROUP_SCROLL))]


def test_partial_catalog_uses_each_groups_own_timestamp_after_repeated_updates():
    old = {'updated_at': 'all-then', 'groups': [
        {'name': '【日常】', 'teams': ['觉醒']}, {'name': '秘闻', 'teams': ['小鹿男']},
    ]}
    read = roster_catalog.merge_catalog_group(old, {'name': '日常', 'teams': ['觉醒5s']}, 'routine-now')
    read = roster_catalog.merge_catalog_group(read, {'name': '【秘闻】', 'teams': []}, 'secret-now')
    assert read == {'updated_at': 'secret-now', 'groups': [
        {'name': '日常', 'teams': ['觉醒5s'], 'updated_at': 'routine-now'},
        {'name': '【秘闻】', 'teams': [], 'updated_at': 'secret-now'},
    ]}
    assert old['groups'][0]['teams'] == ['觉醒']

    new = roster_catalog.merge_catalog_group({}, {'name': '【日常】', 'teams': ['觉醒5s']}, 'first-read')
    assert new == {'updated_at': 'first-read', 'groups': [
        {'name': '【日常】', 'teams': ['觉醒5s'], 'updated_at': 'first-read'},
    ]}


@pytest.mark.parametrize('group', ['', '日常/觉醒', '1【】', '日常\n秘闻'])
def test_group_read_requires_a_valid_group_before_connecting(group):
    with pytest.raises(ValueError, match='分组名'):
        RosterCatalogSettings(mode='group', group=group)


def test_explicit_group_read_options_validate_and_override_the_device_default():
    with pytest.raises(ValueError, match='分组名'):
        validate_task_options('roster_catalog', {'mode': 'group'})

    settings = Settings(roster_catalog=RosterCatalogSettings(mode='group', group='日常'))
    run, _ = task_run_settings(settings, 'roster_catalog', 1, options={'mode': 'group', 'group': ' 秘闻 '})
    assert run.roster_catalog.group == '秘闻'
    assert settings.roster_catalog.group == '日常'


def test_missing_group_returns_to_courtyard_without_replacing_the_catalog(tmp_path, monkeypatch, fake_clock):
    journal = Journal('roster_catalog', root=tmp_path)
    original = {'updated_at': 'before', 'groups': [{'name': '日常', 'teams': ['觉醒']}]}
    journal.write(original)
    device = FakeDevice([
        Frame('preset', evidence(('preset', '式神录标题'), ('preset', '式神录队伍预设'), ('preset', '式神录返回')), 'home'),
        Frame('home', evidence(('庭院灯笼', '加成'))),
    ], 'preset', fake_clock)
    settings = Settings(roster_catalog=RosterCatalogSettings(mode='group', group='新分组'))
    navigator = create_navigator(settings)
    handler = roster_catalog.RosterCatalogHandler(settings.roster_catalog, navigator, journal)

    def missing(_scope, target):
        assert target == '新分组'
        raise roster_catalog.RosterGroupNotFound('未在式神录的预设分组中找到「新分组」')

    monkeypatch.setattr(roster_catalog, 'scan_preset_rows', missing)
    with App.from_runtime(device, navigator=navigator) as app:
        app.task('读取队伍预设', handler).submit()
        app.run(interval=0, raise_on_failure=True)

    assert handler.result.status is roster_catalog.Status.SKIPPED
    assert device.current == 'home' and handler.completed == 0
    assert journal.read() == original
