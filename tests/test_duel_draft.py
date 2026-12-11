from dataclasses import replace
from itertools import product
import json

import pytest

from yys.cli import main
from yys.duel_bp import DraftRules, choose, tactics, tier_at
from yys.settings import Settings
from yys.ui.screens.duel.duel_match import DuelLobbyUI
from tests.fakes import Frame
from tests.test_activities import drive, page, result


THREATS = ('阎魔', '雪女', '白藏主', '铃鹿御前', '千姬')
CORES = ('山兔', '座敷童子', '茨木童子')
RESERVES = ('日和坊', '惠比寿')
COUNTERS = ('雨女', '鬼灯', '白狼', '般若', '清姬')
RULES = {'core':CORES, 'reserves':RESERVES, 'ban_priority':THREATS,
         'counters':[{'hand':4, 'opponents':[enemy], 'picks':[counter]}
                     for enemy,counter in zip(THREATS, COUNTERS)]}


@pytest.mark.parametrize('index,scenario', list(product(range(5),range(4))))
def test_twenty_opponent_lineups_choose_legal_ban_core_counter_and_last_pick(index, scenario):
    rules = DraftRules.read(RULES)
    enemy = THREATS[index]
    roster = [enemy,*('敌方'+str(i) for i in range(scenario))]
    base = {'our_turn':True, 'remaining_ms':1500, 'age_ms':200, 'opponents':roster,
            'available':[*CORES,*RESERVES,*THREATS,*COUNTERS], 'banned':[]}
    ban = choose(rules, {**base, 'phase':'ban', 'available':roster})
    assert ban.name == enemy
    picks = []
    if scenario == 1:
        base['banned'] = [COUNTERS[index]]
    if scenario == 2:
        base['available'].remove(CORES[1])
    if scenario == 3:
        base['opponents'] = []
    for hand in range(5):
        decision = choose(rules, {**base, 'phase':'pick', 'our_picks':picks})
        assert decision.action == 'pick' and decision.priority == '立即提交' and decision.name not in picks
        picks.append(decision.name)
    if scenario == 0:
        assert picks == [*CORES, COUNTERS[index], RESERVES[0]]
    elif scenario in (1,3):
        assert picks == [*CORES,*RESERVES]
    else:
        assert picks == [CORES[0], CORES[2], RESERVES[0], COUNTERS[index], RESERVES[1]]
    assert choose(rules, {**base, 'phase':'pick', 'our_picks':picks}).action == 'hold'
    assert choose(rules, {**base, 'phase':'ban', 'remaining_ms':400, 'age_ms':200}).action == 'hold'


def test_tactics_only_marks_living_confirmed_targets_and_needs_two_complete_core_death_readings():
    policy = {'core':CORES, 'enemy_threats':THREATS, 'skills':{CORES[1]:'妖术'}, 'surrender_if_core_dead':True}
    frame = {'battle':True, 'allies':{name:'alive' for name in CORES}, 'enemies':{THREATS[2]:'alive'}}
    assert tactics(policy,frame,frame) == [{'action':'green_mark','target':CORES[0]},
           {'action':'red_mark','target':THREATS[2]}, {'action':'skill','target':CORES[1], 'mode':'妖术'}]
    dead = {**frame, 'allies':{name:'dead' for name in CORES}}
    assert {'action':'retreat'} not in tactics(policy,frame,dead)
    assert tactics(policy,dead,dead) == [{'action':'retreat'}]
    assert {'action':'retreat'} not in tactics(policy,dead,{**dead,'allies':{CORES[0]:'dead'}})


def test_tiers_read_actual_score_each_round_and_use_the_selected_preset(monkeypatch, fake_clock):
    tiers = ('0|1-1|auto_battle','1600|2-1|auto_battle','2400|3-1|auto_battle','3000|4-1|auto_battle')
    assert [tier_at(n,tiers)[0] for n in (1599,1600,2399,2400,2999,3000)] == ['1-1','2-1','2-1','3-1','3-1','4-1']
    with pytest.raises(ValueError):
        replace(Settings().duel, score_tiers=tiers[::-1])
    presets = []
    monkeypatch.setattr('yys.handlers.duel.optional_step', lambda tick,settings,entry: not presets.append(settings.preset))
    def frames(h):
        a = page(h) | {id(DuelLobbyUI.积分):{'text':'当前积分 1599'}}
        b = page(h) | {id(DuelLobbyUI.积分):{'text':'当前积分 1633'}}
        return [Frame('before',a,'first'),Frame('first',result('斗技专用结算'),'after'),
                Frame('after',b,'second'),Frame('second',result('斗技专用结算'),'done'),Frame('done',b)]
    _, handler = drive('duel', frames, fake_clock, times=2, score_tiers=tiers)
    assert handler.completed == 2 and presets == ['1-1','2-1']


def test_cli_replays_do_not_connect_to_a_device(tmp_path, capsys):
    path = tmp_path/'draft.json'
    path.write_text(json.dumps({'rules':RULES,'frames':[{'phase':'ban','remaining_ms':2000,'our_turn':True,
        'available':[THREATS[4]]}]},ensure_ascii=False),encoding='utf-8')
    assert main(['duel-draft','replay',str(path)]) == 0
    assert json.loads(capsys.readouterr().out)['decisions'][0]['name'] == THREATS[4]
