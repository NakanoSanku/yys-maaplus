import json

import pytest

from yys.console import plans
from yys.console.completions import countdown_due
from yys.console.models import QueueItem
from yys.demon_quiz import answers_for, import_bank, load_bank, validate_bank
from yys.handlers.delegation import Mission, active_countdowns
from yys.handlers.event_tower import TowerRules, TowerRun
from yys.handlers.true_orochi import floor_number
from yys.pending_journals import list_pending, resolve_pending
from yys.persistence import Journal


@pytest.mark.parametrize('status', ['failed','cancelled','skipped'])
def test_delegation_releases_unused_reservation_for_each_terminal_outcome(status):
    plan = {'items': [{'task':'delegation'},{'task':'awakening'}], 'max_stamina_budget': 60}
    dispatch = QueueItem('first','delegation', plan_index=0, budget_stamina_limit=60, status=status)
    plans.admission(plan, dispatch)
    plans.settle_budget(plan, dispatch, {})
    assert plan['budget_reserved'] == 0
    plan['budget_reserved'] = 60
    plans.settle_budget(plan, dispatch, {'stamina_spent':8,'stamina_unconfirmed':14})
    assert plan['budget_reserved'] == 22


def test_tower_charges_one_confirmed_entry_including_fast_settlement():
    screen = TowerRules()
    screen.r = run = TowerRun(active=True, stage='ticket', currency='ticket', costs_stamina=True)
    for _ in range(3):
        screen.charge_entry()
    assert (run.ticket_battles,run.stamina_battles) == (0,0)
    run.entered = True
    screen.charge_entry()
    screen.charge_entry()
    assert (run.ticket_battles,run.stamina_battles) == (1,1)
    assert floor_number([('第拾层',())]) == 10


def test_import_offline_question_bank_validates_450_distinct_rows_and_conservative_matching(tmp_path):
    question = '这是一道用来测试文字识别校正的本地示例问题'
    examples = [{'question': f'本机生成的测试数据第{i}行', 'answer': str(i)} for i in range(450)]
    examples.append({'question':question,'answers':['示例答案']})
    source = tmp_path/'example.json'
    source.write_text(json.dumps({'questions':examples}, ensure_ascii=False),encoding='utf-8')
    assert import_bank(source,tmp_path) == 451
    bank = load_bank(tmp_path)
    assert answers_for('这是一道，用来测试文宇识別校正的本地示例问题？',bank) == {'示例答案'}
    assert not answers_for('毫无关系的题目',bank)
    with pytest.raises(ValueError,match='冲突'):
        validate_bank([{'question':'同一题','answer':'甲'},{'question':'同一题？','answer':'乙'}])
    near = validate_bank([{'question':question,'answer':'甲'},{'question':question.replace('本地','本机'),'answer':'乙'}])
    assert not answers_for(question.replace('本地','本家'),near)


@pytest.mark.parametrize(('task','file','raw','key'),[
    ('barrier_synth','barrier_synth',{'day':'2026-12-09','count':1,'pending':[['太阴',5]]},'2026-12-09'),
    ('bet','bet',{'stake':10000,'side':'左','pending':'day/3'},'day/3'),
    ('weekly_shop','purchases',{'day/商品':'intent: outcome unknown'},'day/商品'),
    ('guild_daily','guild-daily',{'day/wish/':{'status':'pending','name':'铁鼠'}},'day/wish/'),
])
def test_journal_reconciliation_requires_revision_confirmation_and_affects_only_one_record(tmp_path, task, file, raw, key):
    journal = Journal(file,tmp_path)
    journal.write(raw)
    entry, = list_pending(tmp_path)
    assert (entry['journal'],entry['entry']) == (task,key)
    rev = entry['revision']
    with pytest.raises(ValueError):
        resolve_pending(tmp_path,task,key,rev,'confirmed')
    with pytest.raises(ValueError,match='变化'):
        resolve_pending(tmp_path,task,key,'stale','confirmed',confirm=True)
    assert journal.read() == raw
    assert resolve_pending(tmp_path,task,key,rev,'confirmed',confirm=True)['outcome'] == 'confirmed'
    assert not list_pending(tmp_path)
    data = journal.read()
    assert (data.get('count') == 2 if task == 'barrier_synth' else
            key in data.get('rounds',{}) if task == 'bet' else
            data[key] == 'purchased' if task == 'weekly_shop' else data[key]['status'] == 'confirmed')
    journal.write(raw)
    rev = list_pending(tmp_path)[0]['revision']
    resolve_pending(tmp_path,task,key,rev,'cleared',confirm=True)
    assert not list_pending(tmp_path)
    if task == 'barrier_synth':
        assert journal.read()['count'] == 1


def test_delegation_renews_only_for_matching_active_mission_row(monkeypatch):
    selected = (900,240,70,30)
    missions = [Mission('归来','金币','active',selected),Mission('过客','经验','open',(900,440,60,28))]
    monkeypatch.setattr('yys.handlers.delegation.rows', lambda tick, marker:
                        [('02:05:45',(760,241,100,30)),('01:00:00',(760,440,100,30))])
    assert active_countdowns(None,missions) == {'归来':(7546,'02:05:45')}
    entry = {'task':'delegation','status':'skipped','error':'','result':{'details':{
        'mission':'归来','next_due':2000,'readings':['02:05:45','02:05:44']}}}
    assert countdown_due(entry) == 2000
    del entry['result']['details']['mission']
    assert countdown_due(entry) is None


def test_true_orochi_ten_roster_members_must_be_verified_and_saved_only_once():
    from types import SimpleNamespace
    from dataclasses import replace
    from yys.handlers.true_orochi import OrochiRun, TrueOrochiHandler
    from yys.settings import Settings
    names = tuple('成员'+str(i) for i in range(10))
    base = Settings().true_orochi
    with pytest.raises(ValueError, match='10 位'):
        replace(base, enabled=True, solo_roster=(*names, '超员'))
    # Preserve inactive legacy profile contents until this particular roster is enabled.
    assert len(replace(base, solo_roster=(*names,'超员')).solo_roster) == 11
    run = OrochiRun()
    selected = []
    writes = []
    class Roster:
        tick = SimpleNamespace(context=SimpleNamespace(elapsed_ms=lambda clock: 10000))
        def rows(self, field):
            return [(f'已选{len(selected)}/10', ())] + [(n,()) for n in selected[-3:]]
        def find(self, field, name):
            return name not in selected
        def press(self, run, field, *labels, **kwargs):
            if field == '待选式神':
                selected.append(labels[0])
            else:
                writes.append(tuple(selected))
            return True
    board = Roster()
    handler = TrueOrochiHandler(replace(base,enabled=True,solo_roster=names), None)
    for _ in range(11):
        handler.roster(board, run, names)
    assert run.roster_ready and writes == [names]
