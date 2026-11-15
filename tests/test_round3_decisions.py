from itertools import permutations, product
import json
from dataclasses import replace
import pytest
from yys.decisions.foster import Candidate, PRIORITY, delay_seconds, direct, parse_remaining, rank
from yys.decisions.shop import PurchaseAction, choose
from yys.decisions.bounty import discover, location, may_accept
from yys.persistence import FosterDeadline, Journal
from yys.daily import DailyQueue
from yys.settings import DailySettings, Settings, ShopSettings, FosterSettings


def test_foster_priority_all_pairs_and_fallback():
    for a, b in permutations(PRIORITY, 2):
        cards = [Candidate(a, 0, 0, 0), Candidate(b, 1, 1, 3)]
        assert [card.reward for card in rank(cards)] == sorted((a, b), key=PRIORITY.index)
    fish = [Candidate('斗鱼151', 0, 0, 0), Candidate('斗鱼92', 1, 0, 1)]
    assert rank(fish, 'taiko_only') == fish
    mixed = fish + [Candidate('太鼓42', 0, 1, 2)]
    assert rank(mixed, 'taiko_only') == mixed[-1:]
    assert direct(Candidate('斗鱼143', 0, 0, 0), 'douyu_only')
    assert not direct(Candidate('斗鱼143', 0, 0, 0), 'all_cards')


@pytest.mark.parametrize('text,minutes', [('剩余时间1小时59分钟', 119), ('0小时0分钟', 0), ('6:00', 360), ('01：46', 106),
                                          # live 2026-11-14 OCR, seconds + card star label
                                          ('剩余时间:5小时54分钟28秒999999', 354)])
def test_foster_parse(text, minutes):
    assert parse_remaining(text) == minutes


@pytest.mark.parametrize('text', ['', '小时分钟', '1小时60分钟', '6小时1分钟', '7:00', '奖励100', '1:4', '5小时-1分钟'])
def test_foster_bad_ocr_is_not_a_zero_countdown(text):
    with pytest.raises(ValueError):
        parse_remaining(text)


def test_countdown_boundaries_and_disagreement():
    for minute in range(361):
        assert delay_seconds([minute, minute]) == min(360, minute + 1) * 60
    assert delay_seconds([106, 105]) == 106 * 60
    for readings in ([1], [60, 64], [False, 0], [-1, 0], [361, 360]):
        with pytest.raises(ValueError):
            delay_seconds(readings)


def test_purchase_policy_exhaustive_read_only_and_no_repeat():
    names = ('全买', '金币购买', '勋章购买', '购买成功', '获得奖励')
    for bits in product((False, True), repeat=len(names)):
        visible = {name for name, flag in zip(names, bits) if flag}
        for selected, submitted in product((False, True), repeat=2):
            assert choose(visible, read_only=True, selected_all=selected, submitted=submitted) not in (PurchaseAction.BUY, PurchaseAction.ALL)
            if submitted:
                assert choose(visible, read_only=False, selected_all=selected, submitted=True) not in (PurchaseAction.BUY, PurchaseAction.ALL)
    assert choose({'金币购买'}, read_only=False) is PurchaseAction.BUY
    assert choose({'全买', '金币购买'}, read_only=False) is PurchaseAction.ALL


def test_bounty_row_association_and_priority():
    forward = [(800, 200, 40, 20), (800, 300, 40, 20)]
    assert location(forward, [(500, 302, 80, 20)], [(500, 200, 80, 20)]) == ('fragment', forward[1])
    assert location(forward, [(500, 500, 80, 20)], []) is None
    assert location(forward, [], [(500, 200, 80, 20)]) == ('secret', forward[0])
    cards = discover([(300, 550, 20, 20), (600, 550, 20, 20)], [(300, 450, 20, 20)])
    assert len(cards) == 1 and cards[0].identity == 610
    assert not discover([(20, 550, 20, 20)], [])
    assert may_accept(owned=False, currency='free', cost=0)
    for currency, cost in (('勾玉', 0), ('勾玉', 1), ('free', 1), ('free', False)):
        assert not may_accept(owned=False, currency=currency, cost=cost)


def test_free_claims_reject_summon_feeding_and_misaligned_buttons():
    from yys.decisions.claims import FREE_ROWS, claim_row
    button = ('完成', (1010, 160, 60, 30))
    for label in ('每日首抽免费', '宠物喂养', '寮集体任务', '经验酒壶', '签到购买'):
        assert claim_row([(label, (400, 160, 150, 30))], [button], FREE_ROWS['signin']) is None
    assert claim_row([('每日一签', (400, 160, 150, 30))], [button], FREE_ROWS['signin']) == button[1]
    assert claim_row([('每日一签', (400, 280, 150, 30))], [button], FREE_ROWS['signin']) is None
    assert claim_row([('每日一签', (400, 160, 150, 30))], [button, button], FREE_ROWS['signin']) is None


def test_bounty_source_limits_and_countdown_seconds_validation():
    from yys.decisions.bounty import attempt_limit
    assert attempt_limit('fragment') == 2
    assert attempt_limit('secret') == 6
    with pytest.raises(ValueError):
        attempt_limit('unknown')
    assert parse_remaining('01:30:59') == 90
    with pytest.raises(ValueError):
        parse_remaining('01:30:99')


def test_persisted_foster_deadline_and_corruption(tmp_path):
    journal = FosterDeadline(tmp_path)
    journal.save(123456, 'already fostering', readings=['1小时0分钟'])
    assert FosterDeadline(tmp_path).due() == 123456
    assert not journal.path.with_suffix('.tmp').exists()
    journal.path.write_text('{"next_due": "tomorrow"}')
    with pytest.raises(ValueError):
        journal.due()


def test_daily_resume_order_and_day_boundary(tmp_path):
    settings = DailySettings(order=('mail', 'agency', 'digui'), signin=False, digui=True)
    journal = Journal('daily', tmp_path)
    queue = DailyQueue(settings, journal)
    state = queue.prepare('2026-11-12')
    state['results']['mail'] = {'status': 'completed'}
    state['current'] = 'agency'
    journal.write(state)
    assert DailyQueue(settings, journal).prepare('2026-11-12') == state
    with pytest.raises(ValueError, match='order changed'):
        DailyQueue(replace(settings, order=('agency', 'mail')), journal).prepare('2026-11-12')
    assert queue.prepare('2026-11-13')['results'] == {}


@pytest.mark.parametrize('make', [lambda: DailySettings(order=('mail', 'mail')), lambda: DailySettings(mail=1),
                                 lambda: FosterSettings(read_only=0), lambda: ShopSettings(pages=('jade',))])
def test_round3_strict_settings(make):
    with pytest.raises(ValueError):
        make()
