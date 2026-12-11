from dataclasses import replace
from itertools import combinations
import json

import pytest

from tests.pbt import booleans, forall, integers, lists, sampled_from
from yys.handlers.soul_cleanup import eligible, read_soul
from yys.persistence import Journal
from yys.settings import Settings
from yys.soul_scoring import EnhancementBudget, Rules, SoulReading, compare_stage, dry_report, evaluate, stat_row


AFFIXES = ('速度 +2.7', '暴击 +2.8%', '暴击伤害 +3.6%', '生命 +100', '防御 +7', '命中 +4%', '攻击 +3%')


def test_protected_affixes_exhaustively_for_all_supported_six_star_slots_and_substat_sets():
    from yys.soul_scoring import STATS, strong_six_star
    for number in range(5):
        for stats in combinations(STATS, number):
            if number == 4 or '速度' in stats or {'暴击','暴击伤害'} <= set(stats):
                assert all(strong_six_star(6, slot, '防御', stats) for slot in range(1,7))


def soul(stats, **changes):
    return {'key':'本机样例-1', 'set_name':'破势', 'stars':6, 'slot':1, 'level':0,
            'locked':False, 'discarded':False, 'main':'攻击', 'substats':list(stats),
            'substat_count':len(stats), **changes}


@forall(slot=integers(1,6), count=integers(0,4), labels=lists(sampled_from(AFFIXES), min_size=4, max_size=4, unique=True),
        locked=booleans(), discarded=booleans(), examples=350)
def test_full_six_star_speed_dual_crit_and_key_main_always_survive(slot, count, labels, locked, discarded):
    main = {1:'攻击', 2:'速度', 3:'防御', 4:'效果抵抗', 5:'生命', 6:'暴击'}[slot]
    observed = SoulReading.read(soul(labels[:count], slot=slot, main=main, locked=locked, discarded=discarded))
    names = dict(observed.substats)
    if locked or count == 4 or '速度' in names or {'暴击', '暴击伤害'} <= names.keys() or slot in (2,4,6):
        verdict = evaluate(observed, Rules.read())
        assert verdict.protected and verdict.action in ('keep', 'lock')
        legacy = read_soul(f"破势 6星 未锁定 已弃置 主属性:{main} 副属性:{'、'.join(text.replace(' ', '') for text in labels[:count])}")
        if count or slot in (2,4,6):
            if not locked:
                assert not eligible(legacy, Settings().soul_cleanup)


def test_numeric_stat_units_and_missing_observations_do_not_create_candidates():
    assert stat_row('速度＋2.7') == ('速度',2.7)
    assert stat_row('攻击 +3.2％') == ('攻击加成',3.2)
    assert stat_row('攻击 +23') == ('攻击',23)
    assert stat_row('暴击伤害 +3.6') is None
    assert stat_row('速度 +2.7%') is None
    for changes in ({'locked':None},{'main':'防御'},{'substat_count':4},{'substats':['暴击 +4%', '暴击率+3%']}):
        with pytest.raises(ValueError):
            SoulReading.read(soul(AFFIXES[:2], **changes))
    low = SoulReading.read(soul(['防御 +7','生命 +100']))
    assert evaluate(low, Rules.read()).action == 'discard'


def test_stage_stop_loss_is_durable_and_neither_currency_can_exceed_its_cap(tmp_path):
    initial = soul(['速度+2.7', '防御+7'])
    source = SoulReading.read(initial)
    rules = Rules.read()
    journal = Journal('trial', tmp_path)
    budget = EnhancementBudget(journal, 100, 9)
    budget.reserve(source, 40, 4, rules)
    assert journal.read()['pending']['key'] == source.key
    with pytest.raises(ValueError):
        EnhancementBudget(journal, 100, 9).reserve(source, 40, 4, rules)
    at3 = SoulReading.read(soul(['速度+5.4', '防御+7'], level=3))
    assert budget.confirm(source, at3, rules) == 'continue'
    for gold, fodder in ((61,5),(60,6)):
        with pytest.raises(ValueError, match='预算'):
            budget.reserve(at3,gold,fodder,rules)
    budget.reserve(at3,60,5,rules)
    at6 = SoulReading.read(soul(['速度+5.4', '防御+14'], level=6))
    with pytest.raises(ValueError):
        budget.confirm(replace(at3, key='其他胚子'), at6, rules)
    assert budget.confirm(at3,at6,rules) == 'stop_keep'
    assert (journal.read()['gold'], journal.read()['fodder']) == (100,9)
    with pytest.raises(ValueError, match='止损'):
        EnhancementBudget(journal,1000,100).reserve(at6,5,1,rules)
    cannot_keep = SoulReading.read(soul(['暴击+2.8%','防御+7']))
    missed = SoulReading.read(soul(['暴击+2.8%','防御+14'],level=3))
    assert compare_stage(cannot_keep, missed, rules) == 'stop_discard'


def test_offline_report_replays_five_steps_to_level_15(tmp_path):
    initial = soul(['速度+2', '防御+7'])
    payload = {'souls':[initial], 'budget':{'gold':50,'fodder':5}, 'enhancements':[]}
    for stage in range(1,6):
        after = soul([f'速度+{2+2*stage}', '防御+7'],level=3*stage)
        payload['enhancements'].append({'key':initial['key'], 'gold':10, 'fodder':1, 'after':after})
    path = tmp_path/'observations.json'
    path.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf-8')
    data = dry_report(path)
    assert data['dry_run'] and data['spent'] == {'gold':50,'fodder':5}
    assert [s['decision'] for s in data['stages']] == ['continue']*4 + ['complete']
