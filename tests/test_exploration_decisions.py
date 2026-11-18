from itertools import product
import pytest
from yys.decisions import SearchAction, choose
from yys.handlers.exploration import ChestState
from yys.handlers.exploration import chest_action as decide
from yys.handlers.exploration import ExitAction
from yys.handlers.exploration import exit_action as exit_choice
from yys.handlers.exploration import Monster
from yys.handlers.exploration import counts
from yys.handlers.exploration import Choice, candidate_area, choose_candidate


def test_search_all_observations_and_swipe_boundaries():
    names = ('boss', 'small', 'chest')
    for flags, swipes, stable in product(product((False, True), repeat=3), range(6), (False, True)):
        visible = {name for name, flag in zip(names, flags) if flag}
        action = choose(visible, swipes, stable=stable)
        if not stable:
            expected = SearchAction.WAIT
        elif 'chest' in visible:
            expected = SearchAction.CHEST
        elif 'boss' in visible:
            expected = SearchAction.BOSS
        elif 'small' in visible:
            expected = SearchAction.SMALL
        else:
            expected = SearchAction.EXIT if swipes >= 4 else SearchAction.SWIPE
        assert action is expected


@pytest.mark.parametrize(('found', 'observed'), [('chest', ['chest']), ('boss', ['chest', 'boss'])])
def test_search_stops_observing_lower_priority_targets(found, observed):
    calls = []

    def observe(target):
        calls.append(target)
        return target == found

    assert choose(observe, 0) is SearchAction(found)
    assert calls == observed


def test_chest_every_state_observation_combination():
    for state, flags in product(ChestState, product((False, True), repeat=3)):
        visible = {name for name, present in zip(('chest', 'reward', 'page'), flags) if present}
        result = decide(state, visible)
        if state is ChestState.FIND:
            assert result is (ChestState.REWARD if 'chest' in visible else ChestState.DONE)
        elif state is ChestState.REWARD and 'reward' in visible:
            assert result is ChestState.RETURN
        elif state is ChestState.RETURN and 'page' in visible:
            assert result is ChestState.DONE
        else:
            assert result is state


def test_exit_and_battle_accounting():
    for scene, expected in (
        ('EXPLORE_MAP', ExitAction.MAP_BACK), ('EXPLORE_EXIT_CONFIRM', ExitAction.CONFIRM),
        ('EXPLORE_CHAPTER', ExitAction.CHAPTER_BACK), ('EXPLORE', ExitAction.DONE),
        ('UNKNOWN', ExitAction.WAIT), ('BATTLE', ExitAction.WAIT),
    ):
        assert exit_choice(scene) is expected
    for monster, victory in product(Monster, (False, True)):
        assert counts(monster, victory) == ((1, int(monster is Monster.BOSS)) if victory else (0, 0))


def test_fodder_full_exhaustion_and_candidate_bounds():
    for count, full, attempts, slides in product(range(13), (False, True), range(12), range(12)):
        action = choose_candidate(count, full, attempts, slides)
        expected = Choice.CONFIRM if full or attempts >= 10 or slides >= 10 else (Choice.PRESS if count else Choice.SWIPE)
        assert action is expected
    assert candidate_area((151, 650, 25, 25)) == (147, 545, 89, 92)
    assert candidate_area((2, 650, 25, 25))[0] == 0
    assert sum(candidate_area((1250, 650, 25, 25))[::2]) == 1279
    with pytest.raises(ValueError):
        candidate_area((1, 1, 25, 25))
