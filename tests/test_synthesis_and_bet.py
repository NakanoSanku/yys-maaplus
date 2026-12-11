from dataclasses import replace

import pytest
from maaplus import App
from yys.navigation import create_navigator
from yys.handlers.barrier_synth import fits, parse_card
from yys.handlers.common import Status
from yys.persistence import Journal, journal_scope
from yys.settings import Settings
from yys.tasks import register_daily_tasks
from yys.ui.screens.activities.bet_selection import BetDialogUI as Bet, BetSelectionUI
from yys.ui.screens.activities.bet_success import BetSuccessUI
from yys.ui.screens.guild.barrier_cards import BarrierSynthesisUI as Synth
from .fakes import FakeDevice, Frame, evidence


HOME = evidence(('庭院灯笼', '加成'))


def hit(text, box=(420, 200, 128, 32)):
    return {'text': text, 'box': box}


def rows(values):
    return {'results': [hit(v, (280+i*85, 250, 80, 30)) for i,v in enumerate(values)]}


@pytest.mark.parametrize('amount_on_confirm,submits', [('金币10000', True), ('金币300000', False)])
def test_bet_requires_both_gold_amount_and_side_and_deduplicates_round(fake_clock, tmp_path, amount_on_confirm, submits):
    settings = replace(Settings(), bet=replace(Settings().bet, enabled=True, stake=10000, wait_timeout_ms=3000))
    panel = {id(BetSelectionUI.选边界面): (10,10,100,40), id(Bet.局号): hit('第2场'),
             id(Bet.选择文字): rows(['应援左方', '应援右方'])}
    frames = [Frame('panel', panel, 'stakes'), Frame('stakes', {id(Bet.选择文字): rows(['1万', '30万'])}, 'confirm'),
              Frame('confirm', {id(Bet.确认内容): rows(['押注左方', amount_on_confirm, '确认押注'])}, 'result'),
              Frame('result', {id(BetSuccessUI.竞猜成功):(20,30,50,90)}, after_captures=(3, 'home')),
              Frame('again', panel | evidence(('team_selection','返回')), 'home'), Frame('home', HOME)]
    device = FakeDevice(frames, 'panel', fake_clock)
    with journal_scope(tmp_path), App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_daily_tasks(app, settings)['bet']
        handle.submit()
        app.run(interval=0)
        if submits:
            assert handler.result.details['stake'] == 10000
            assert 'pending' not in Journal('bet').read()
            assert [name for name,_ in device.actions] == ['panel','stakes','confirm']
            device.current = 'again'
            handle.submit()
            app.run(interval=0, raise_on_failure=True)
            assert handler.result.status is Status.SKIPPED and device.actions[-1][0] == 'again'
        else:
            assert app.failures and [name for name,_ in device.actions] == ['panel','stakes']
            assert not Journal('bet').read()


@pytest.mark.parametrize('strategy,materials', [
    ('high_taiyin', ['5星太阴符咒', '太阴2星', '太阴★']),
    ('three_low_mutants', ['2星斗鱼', '太鼓★★★', '伞室内1星'])])
def test_barrier_synthesis_requires_three_confirmed_materials(strategy, materials, tmp_path, fake_clock):
    settings = replace(Settings(), barrier_synth=replace(Settings().barrier_synth, enabled=True, strategy=strategy,
                                                         wait_timeout_ms=3000))
    frames = []
    for n in range(4):
        hits = {id(Synth.合成标题): hit('结界卡合成'), id(Synth.合成数量): hit(f'已选{n}/3'),
                id(Synth.材料列表): rows(['6星太鼓', '5星斗鱼', *materials[n:]]),
                id(Synth.已选材料): rows(materials[:n])}
        if n == 3:
            hits[id(Synth.提交合成)] = hit('合成')
        frames.append(Frame(str(n), hits, str(n+1)))
    frames += [Frame('4', {id(Synth.合成成功): hit('合成成功'), id(Synth.领取合成结果): hit('收下')}, 'done'), Frame('done', HOME)]
    device = FakeDevice(frames, '0', fake_clock)
    with journal_scope(tmp_path), App.from_runtime(device, navigator=create_navigator(settings)) as app:
        handle, handler = register_daily_tasks(app, settings)['barrier_synth']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.details['batches'] == 1 and Journal('barrier_synth').read()['count'] == 1
        assert [name for name,_ in device.actions] == ['0','1','2','3','4']
        assert all(not fits(strategy, i, parse_card('6星太鼓')) for i in range(3))


def test_pending_synthesis_never_replays_input(tmp_path, fake_clock):
    settings = replace(Settings(), barrier_synth=replace(Settings().barrier_synth, enabled=True))
    device = FakeDevice([Frame('home', HOME)], 'home', fake_clock)
    with journal_scope(tmp_path), App.from_runtime(device, navigator=create_navigator(settings)) as app:
        Journal('barrier_synth').write({'pending': [['太阴',4], ['太阴',1], ['太阴',1]]})
        handle, handler = register_daily_tasks(app, settings)['barrier_synth']
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handler.result.details['manual_input_required'] and not device.actions

@pytest.mark.parametrize('message,confirmed', [
    ('确定使用1万金币应援红方', True),
    ('确定使用1万金币应援蓝方', False),
    ('使用1万金币及勾玉应援红方', False),
    ('应援红方 支付1万金币或30万金币', False),
])
def test_bet_validates_intermediate_and_final_cost_with_image_only_banners(fake_clock, tmp_path, message, confirmed):
    settings = Settings()
    settings = replace(settings, bet=replace(settings.bet, enabled=True, stake=10000, wait_timeout_ms=2500))
    panel = {id(BetSelectionUI.选边界面): (100, 110, 75, 26), id(Bet.局号): hit('第3轮')}
    frames = [Frame('side', panel, 'stake'), Frame('stake', {id(Bet.选择文字): rows(['1万', '30万'])}, 'review'),
              Frame('review', {id(Bet.确认内容): rows(['应援左方', '10000金币', '押注'])}, 'final'),
              Frame('final', {id(Bet.确认内容): rows([message, '确定'])}, 'result'),
              Frame('result', {id(BetSuccessUI.竞猜成功): (300, 200, 70, 45)}, after_captures=(3,'home')),
              Frame('home',HOME)]
    device = FakeDevice(frames, 'side', fake_clock)
    with journal_scope(tmp_path), App.from_runtime(device, navigator=create_navigator(settings)) as app:
        task, handler = register_daily_tasks(app, settings)['bet']
        task.submit()
        app.run(interval=0)
        assert [name for name, _ in device.actions] == ['side', 'stake', 'review'] + (['final'] if confirmed else [])
        if confirmed:
            assert handler.result.details['stake'] == 10_000
        else:
            assert Journal('bet').read()['pending']
            device.current = 'home'
            task.submit()
            app.run(interval=0)
            assert handler.result.details['manual_input_required']
            assert len(device.actions) == 3
