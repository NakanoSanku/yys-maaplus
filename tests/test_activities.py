"""Round 5 semantic frames only. No new live screenshots or device operations."""
from tests.safe_config import SAFE_CONFIG
import ast
from dataclasses import replace
from itertools import product
from pathlib import Path
import pytest
from maaplus import App, ExecutionContext, Tick, TaskStatus, GuardResult
from yys.settings import Settings, load
from yys.tasks import register_tasks, find_task, ACTIVITY_KEYS
from yys.guards import register_guards, popup_guard
from yys.navigation import create_navigator
from yys.ui import GROUPS, locator
from yys.steps.settlement import expand
from yys.steps.screen import InputGate
from yys.decisions import liudao_jue as jue
import yys.handlers.dark_domain as dark
from yys.decisions.liudao import BossAction, settle
from yys.handlers.activities import count_return
from yys.liudao.jue_state import JueRun
from yys.liudao.jue_screens import Screens as JueScreens
from yys.handlers.activities import Screens
from yys.handlers.activities import Run
from yys.handlers.activities import SPECS
from .fakes import FakeDevice, Frame, evidence, live


def result(name):
    return evidence(('结算', 'settlements/' + expand(name)[0]))


def drive(key, make_frames, clock, **options):
    settings = Settings()
    config = replace(getattr(settings, key), times=1, **options)
    if key in ('golden', 'event_phase2', 'monthly'):
        config = replace(config, enabled=True, page_title='测试活动')
    settings = replace(settings, **{key: config})
    device = FakeDevice([], 'start', clock)
    with App.from_runtime(device, navigator=create_navigator(settings)) as app:
        register_guards(app, settings)
        handle, handler = register_tasks(app, settings)[key]
        frames = make_frames(handler)
        device.frames = {f.name: f for f in frames}
        device.current = frames[0].name
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
        assert handle.status is TaskStatus.DONE
    return device, handler


def label(handler):
    return live('qiling_title') if handler.spec.key == 'investigation' else {id(handler.title): (10, 20, 80, 30)}


def page(handler):
    spec = handler.policy
    return {**label(handler), **evidence((spec.group, spec.challenge[0]),
             *((spec.group, k) for k in spec.locked))}


def ticks(device, context):
    return Tick(device, device.screenshot(), context)


def test_jue_pure_rules_exhaustive():
    for power, thunder, coins, offered, refreshes, retries in product(
            range(11), (False, True), (0, 199, 200, 299, 300, 399, 400, 799, 800),
            (False, True), range(5), range(5)):
        assert jue.summon_shop(power, thunder, coins) == (power > 4 and coins >= (400 if thunder else 800))
        action = jue.shop_action(thunder, offered, coins, refreshes)
        assert (action == 'buy') == (not thunder and offered and coins >= 200)
        assert (action == 'refresh') == (not thunder and not offered and coins >= 300 and refreshes < 3)
        assert (jue.boss_action(thunder, retries) is BossAction.CHALLENGE) == (thunder and retries <= 2)
        assert jue.island_priority(power, thunder)[0] == ('宁息' if power > 4 and not thunder else '神秘')
    for visible_bits in product((False, True), repeat=6):
        keys = ('六道轰雷一', '六道轰雷二', '六道轰雷三', '力量强化', '魅力强化', '舞技强化')
        visible = {k for k, present in zip(keys, visible_bits) if present}
        for thunder in (False, True):
            expected = next((k for k in keys if k in visible and (not thunder or not k.startswith('六道'))), None)
            assert jue.reward_key(thunder, visible) == expected


def test_dark_orders_all_modes_domains_and_snakes():
    for mode, first, second in product(dark.MODES, dark.DOMAINS, dark.DOMAINS):
        targets = dark.normal_targets(mode, first, second)
        assert len(targets) == len(set(targets)) == 24
        assert targets[0].domain == first
        assert targets[0].kind == ('首领' if mode.endswith('reverse') else '精英')
        assert {t.name for t in targets} == set(sum(dark.NAMES.values(), ()))
        if mode.startswith('type'):
            middle = [t for t in targets if t.kind == '副将']
            assert middle[0].domain == dark.domains(first, second)[1]
    for current in (None,) + dark.DOMAINS:
        targets = dark.snake_targets(current)
        assert len(targets) == 80 and targets[0].domain == (current or '孔雀')
        only = dark.snake_targets(current, only=True)
        assert len(only) == 100 and only[0].domain is None
    for done, index, sealed, unavailable in product(range(21), range(20), (False, True), (False, True)):
        t = dark.Target('孔雀', '蛇魔小怪', index)
        assert dark.skip_target(t, {}, done, {'孔雀'} if sealed else set(), {'孔雀'} if unavailable else set()) == (sealed or unavailable or index < done)


def test_count_policy_all_combinations():
    for key, active, victory, final, failed, summon in product(
            SPECS, (False, True), (False, True), (False, True), (False, True), (False, True)):
        expected = active and (final and summon if key == 'ultra' else final or victory if key == 'duel'
                               else not failed and (victory or final))
        assert count_return(key, active, victory, final, failed, summon) == expected


def test_gate_requires_same_box_two_times_and_three_seconds(fake_clock):
    marker = locator('六道觉', '开启')
    frames = [Frame('page', {id(marker): (10, 20, 30, 40)})]
    d = FakeDevice(frames, 'page', fake_clock)
    ctx, gate = ExecutionContext('六道觉'), InputGate()
    assert not gate.click(ticks(d, ctx), '六道觉', '开启')
    d.frames['page'].hits[id(marker)] = (50, 20, 30, 40)
    assert not gate.click(ticks(d, ctx), '六道觉', '开启')
    assert gate.click(ticks(d, ctx), '六道觉', '开启', limit=2)
    for _ in range(5):
        assert not gate.click(ticks(d, ctx), '六道觉', '开启', limit=2)
    assert gate.click(ticks(d, ctx), '六道觉', '开启', limit=2)
    for _ in range(5):
        gate.click(ticks(d, ctx), '六道觉', '开启', limit=2)
    with pytest.raises(TimeoutError):
        gate.click(ticks(d, ctx), '六道觉', '开启', limit=2)


def test_jue_fake_app_round_from_opening_to_ji_and_explore(fake_clock):
    def frames(h):
        def e(*keys):
            return evidence(*(('六道觉', k) for k in keys))
        return [Frame('start', e('攻略', '开启'), 'intro'),
                Frame('intro', e('祈愿之舞'), 'power'), Frame('power', e('怪力技能'), 'map'),
                Frame('map', e('岛屿选择界面', '鏖战岛屿_图色'), 'island'),
                Frame('island', e('鏖战之屿', '阵容上锁', '挑战'), 'battle'),
                Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(3, 'reward')),
                Frame('reward', e('舞技强化', '六道轰雷二'), 'coins'),
                Frame('coins', e('一百奖励', '获得奖励'), 'boss'),
                Frame('boss', e('首领挑战', '首领上锁'), 'bossbattle'),
                Frame('bossbattle', evidence(('准备', '检测在战斗场景')), after_captures=(3, 'chest')),
                Frame('chest', e('双倍宝箱使用', '双倍宝箱取消'), 'reward_end'),
                Frame('reward_end', e('结算获得奖励'), 'rating'),
                Frame('rating', e('分享界面', '六道评分极'), 'back'),
                Frame('back', e('攻略', '左上角返回'), 'explore'),
                Frame('explore', e('探索主界面加成', '六道之门入口'))]
    d, h = drive('liudao_jue', frames, fake_clock)
    assert h.completed == 1 and h.last_run.settlements == 1
    assert d.current == 'explore'
    assert [n for n, _ in d.actions].count('boss') == 1


def test_jue_blessing_never_confirms_even_pending_reminder(fake_clock):
    r = JueRun()
    r.round.reminder_pending = True
    hits = evidence(*(('六道觉', k) for k in ('购买万相赐福', '不再提醒', '取消按钮', '确定按钮')))
    d = FakeDevice([Frame('ask', hits, 'ask2'), Frame('ask2', hits, 'end'), Frame('end')], 'ask', fake_clock)
    ctx = ExecutionContext('六道觉')
    for _ in range(12):
        t = ticks(d, ctx)
        assert popup_guard(t) is GuardResult.IGNORE
        JueScreens(t, r, Settings().liudao_jue).overlays()
        if d.current == 'end':
            break
    assert [n for n, _ in d.actions] == ['ask', 'ask2']
    # Both buttons use their recognized box; inspect gate identities to distinguish actions.
    assert ('六道觉', '取消按钮') in r.gate.attempts
    assert ('六道觉', '确定按钮') not in r.gate.attempts


def test_jue_no_stale_count_giveup_and_two_reads_of_real_skills(fake_clock):
    r = JueRun()
    r.round.opened = r.round.skill_checked = True
    e = lambda *keys: evidence(*(('六道觉', k) for k in keys))
    d = FakeDevice([Frame('boss', e('首领挑战', '备战按钮', '左上角返回'), 'prep'),
                    Frame('prep', e('备战界面', '备战_六道轰雷'), 'detail'),
                    Frame('detail', e('备战界面', '力量强化5', '左上角返回'), 'end'), Frame('end')], 'boss', fake_clock)
    ctx = ExecutionContext('六道觉')
    assert JueScreens(ticks(d, ctx), r, Settings().liudao_jue).boss()
    assert not r.round.skill_checked and not r.round.level_verified
    for _ in range(20):
        JueScreens(ticks(d, ctx), r, Settings().liudao_jue).skills()
        if d.current == 'end':
            break
    assert r.round.thunder and r.round.level == 5 and r.round.level_verified
    assert r.give_ups == 0


def test_jue_reward_duplicate_does_not_count_power_before_transition(fake_clock):
    r = JueRun()
    r.phase = 'rewards'
    e = lambda *keys: evidence(*(('六道觉', k) for k in keys))
    d = FakeDevice([Frame('reward', e('力量强化'), 'duplicate'), Frame('duplicate', e('力量强化'), 'map'),
                    Frame('map', e('岛屿选择界面'))], 'reward', fake_clock)
    ctx = ExecutionContext('六道觉')
    for _ in range(16):
        s = JueScreens(ticks(d, ctx), r, Settings().liudao_jue)
        if not s.pending():
            s.rewards()
    assert r.round.level == 1
    assert len(d.actions) == 2


def test_dark_fake_app_single_timed_target_and_home(fake_clock):
    from yys.handlers.dark_domain import REPORT_DOMAINS as DOMAINS
    def frames(h):
        e = lambda *keys: evidence(*(('狭间暗域', k) for k in keys))
        report = e('战报红叉图色', '当前图色')
        x1, y1, x2, y2 = DOMAINS['孔雀']
        report[id(locator('狭间暗域', '当前图色'))] = (x1, y1, x2-x1, y2-y1)
        return [Frame('start', e('战报', '进攻中图色'), 'report'),
                Frame('report', report, 'challenge'),
                Frame('challenge', e('挑战', '狭间阵容上锁'), 'battle'),
                Frame('battle', e('检测在战斗场景'), after_captures=(3, 'victory')),
                Frame('victory', result('胜利结算'), 'map'),
                Frame('map', e('战报', '进攻中图色', '返回庭院图色'), 'home'),
                Frame('home', e('庭院加成'))]
    d, h = drive('dark_domain', frames, fake_clock)
    assert h.completed == h.last_run.attacks == 1
    assert h.last_run.counts['精英'] == 1 and d.current == 'home'


@pytest.mark.parametrize('key', ['investigation', 'duel', 'dojo', 'lbs', 'monthly', 'golden', 'event_phase2'])
def test_manual_tasks_fake_app_one_battle_each(key, fake_clock):
    def frames(h):
        p = page(h)
        ending = result(h.policy.success[0])
        back = {**p, **evidence(('探查', '契灵返回'))} if key == 'investigation' else p
        return [Frame('start', p, 'battle'),
                Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(3, 'victory')),
                Frame('victory', result('胜利结算'), 'reward'),
                Frame('reward', ending, 'duplicate'), Frame('duplicate', ending, 'back'),
                Frame('back', back, 'explore' if key == 'investigation' else None),
                Frame('explore', evidence(('探查', '探索主界面加成'), ('探查', '契灵之境入口')))]
    options = {'mark': False} if key == 'lbs' else {}
    d, h = drive(key, frames, fake_clock, **options)
    assert h.completed == 1 and h.last_run.attacks == 1
    assert [n for n, _ in d.actions].count('start') == 1


def test_ultra_fake_app_keeps_same_boss_until_killed(fake_clock):
    def frames(h):
        p = page(h)
        summon = {**label(h), **evidence(('超鬼王', '召唤鬼王'))}
        reward = evidence(('超鬼王', '超鬼王结算'))
        return [Frame('start', summon, 'challenge'), Frame('challenge', p, 'battle'),
                Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(3, 'result')),
                Frame('result', reward, 'again'), Frame('again', p, 'battle2'),
                Frame('battle2', evidence(('准备', '检测在战斗场景')), after_captures=(3, 'result2')),
                Frame('result2', reward, 'done'), Frame('done', summon)]
    d, h = drive('ultra', frames, fake_clock)
    assert h.completed == 1 and h.last_run.attacks == 2
    assert [n for n, _ in d.actions].count('start') == 1
    assert not any(n == 'done' for n, _ in d.actions)


def test_hyakki_fake_app_pick_throw_no_beans_and_return(fake_clock):
    def frames(h):
        e = lambda *keys: evidence(*(('准备', k) for k in keys))
        return [Frame('start', page(h), 'pick'),
                Frame('pick', {**label(h), **e('百鬼开始')}, 'bet'),
                Frame('bet', e('百鬼押中', '百鬼开始'), 'throw'),
                Frame('throw', {}, 'empty'), Frame('empty', e('百鬼无豆'), after_captures=(3, 'end')),
                Frame('end', e('百鬼结束'), 'back'), Frame('back', page(h))]
    d, h = drive('hyakki', frames, fake_clock)
    assert h.completed == 1 and h.last_run.attacks == 1
    assert not any(n == 'empty' for n, _ in d.actions)


@pytest.mark.parametrize('key', list(SPECS))
def test_generic_button_without_page_title_is_never_a_scene(key, fake_clock):
    from yys.handlers.activities import ManualHandler
    settings = getattr(Settings(), key)
    h = ManualHandler(find_task(key), settings)
    p = evidence((h.policy.group, h.policy.challenge[0]))
    d = FakeDevice([Frame('page', p)], 'page', fake_clock)
    ctx, r = ExecutionContext(find_task(key).name), Run()
    for _ in range(5):
        s = Screens(ticks(d, ctx), r, settings, key, h.policy, h.title)
        assert not s.challenge()
    assert d.actions == []


@pytest.mark.parametrize('key,option,frame', [('ultra', 'auto_summon', '召唤鬼王'), ('lbs', 'create_room', '创建')])
def test_sensitive_switch_off_has_no_input(key, option, frame, fake_clock):
    from yys.handlers.activities import ManualHandler
    settings = replace(getattr(Settings(), key), **{option: False})
    h = ManualHandler(find_task(key), settings)
    p = {**label(h), **evidence((h.policy.group, frame))}
    d = FakeDevice([Frame('page', p)], 'page', fake_clock)
    r, ctx = Run(), ExecutionContext(find_task(key).name)
    s = Screens(ticks(d, ctx), r, settings, key, h.policy, h.title)
    assert s.lobby()
    assert r.phase == 'LEAVE' and d.actions == []


def test_new_defaults_and_explicit_live_gates(tmp_path):
    from yys.diagnostics import validate_live_settings
    s = load(SAFE_CONFIG)
    defaults = Settings()
    for key in ACTIVITY_KEYS:
        assert getattr(defaults, key).times == (12 if key == 'dark_domain' else 40 if key == 'lbs' else 520)
    assert not defaults.golden.enabled and not defaults.event_phase2.enabled
    for key, field in [('ultra', 'auto_summon'), ('lbs', 'create_room'), ('liudao_jue', 'shop_buy')]:
        changed = replace(s, **{key: replace(getattr(s, key), **{field: True})})
        object.__setattr__(changed, 'explicit_keys', frozenset())
        with pytest.raises(ValueError, match='explicit'):
            validate_live_settings(changed, find_task(key), 1)
        object.__setattr__(changed, 'explicit_keys', frozenset({f'{key}.{field}', 'liudao_jue.double_chest', 'liudao_jue.summon_shop'}))
        validate_live_settings(changed, find_task(key), 1)
    with pytest.raises(ValueError):
        find_task('对弈竞猜')


def test_generated_locator_keys_used_by_new_steps_exist():
    # Includes indirect hit()/press() calls which test_review's general scanner cannot infer.
    for file, group in [('yys/liudao/jue_screens.py', '六道觉'), ('yys/handlers/dark_domain.py', '狭间暗域')]:
        tree = ast.parse(Path(file).read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ('hit', 'press', 'transact'):
                if node.args and isinstance(node.args[0], ast.Constant):
                    assert node.args[0].value in GROUPS[group].LOCATORS, (file, node.args[0].value)
    for spec in SPECS.values():
        for key in spec.challenge + spec.locked + spec.unlocked:
            locator(spec.group, key)
        for key in spec.success + spec.failure:
            for variant in expand(key):
                locator('结算', 'settlements/' + variant)
    from yys.liudao.jue_screens import POWER, REWARDS
    for key in POWER + REWARDS:
        locator('六道觉', key)
    for name in ('神秘', '鏖战', '绽放', '宁息', '混沌'):
        locator('六道觉', name + '岛屿_图色')
    for name in ('神秘', '绽放', '宁息'):
        locator('六道觉', name + '岛屿_图片')


@pytest.mark.parametrize('text,expected', [('金币：800', 800), ('当前金币: 1200 购买200', 1200),
    ('金币:300 金币:400', 300), ('200', None), ('金币:9999999', None), ('金币:300.5', None),
    ('金币:3万', None), ('金币:O00', None), ('金币:0', 0)])
def test_coin_ocr_first_valid_label_and_reject_garbage(text, expected):
    assert jue.parse_coins(text) == expected


def test_jue_shop_reads_real_balance_before_buying_and_commits_once(fake_clock):
    from yys.liudao.jue_screens import CoinUI
    r = JueRun()
    r.round.level_verified = True
    r.round.coins = 0  # counted events drifted; the screen has 450
    e = lambda *keys: evidence(*(('六道觉', k) for k in keys))
    balance = {id(CoinUI.balance): {'text': '当前金币:450', 'box': (10, 20, 50, 30)}}
    item = {id(locator('六道觉', '购买六道轰雷')): (700, 84, 65, 65)}
    d = FakeDevice([Frame('shop', {**e('宁息之屿', '购买六道轰雷', '商店离开'), **balance, **item}, 'confirm'),
                    Frame('confirm', {**e('宁息之屿', '确定按钮'), **balance}, 'after'),
                    Frame('after', e('宁息之屿', '商店离开'), 'map'),
                    Frame('map', e('岛屿选择界面'))], 'shop', fake_clock)
    ctx = ExecutionContext('六道觉')
    for _ in range(26):
        s = JueScreens(ticks(d, ctx), r, Settings().liudao_jue)
        if not s.pending():
            s.shops()
    assert r.round.thunder and r.round.coins == 300  # 450 - 200 + leave 50
    assert [n for n, _ in d.actions] == ['shop', 'confirm', 'after']
    assert d.actions[0][1] == (666, 86, 28, 63)


def test_jue_shop_never_spends_unreadable_or_stale_balance(fake_clock):
    r = JueRun()
    r.round.level_verified = True
    r.round.coins = 999
    d = FakeDevice([Frame('shop', evidence(('六道觉', '宁息之屿'), ('六道觉', '购买六道轰雷')))], 'shop', fake_clock)
    ctx = ExecutionContext('六道觉')
    with pytest.raises(RuntimeError, match='实际金币'):
        JueScreens(ticks(d, ctx), r, Settings().liudao_jue).shops()
    assert not d.actions


@pytest.mark.parametrize('abandoned,double,expected', [(False, True, '双倍宝箱使用'),
    (True, True, '双倍宝箱取消'), (False, False, '双倍宝箱取消')])
def test_jue_shared_chest_policy(abandoned, double, expected, fake_clock):
    r = JueRun()
    r.round.abandoned = abandoned
    r.round.boss_confirmed = True
    config = replace(Settings().liudao_jue, double_chest=double)
    hits = evidence(('六道觉', '双倍宝箱使用'), ('六道觉', '双倍宝箱取消'))
    d = FakeDevice([Frame('chest', hits)], 'chest', fake_clock)
    ctx = ExecutionContext('六道觉')
    for _ in range(2):
        JueScreens(ticks(d, ctx), r, config).overlays()
    assert d.actions[0][1] == GROUPS['六道觉'].CLICK_AREAS[expected]


def test_shared_rating_three_low_stop_no_double_count_and_ji_reset():
    from yys.liudao.shared import finish_rating
    from yys.liudao.screens import record_low
    r = JueRun()
    for _ in range(3):
        record_low(r)
        record_low(r)
        finish_rating(r, False)
    assert r.low_streak == r.settlements == 3 and r.completed == 0 and r.stop_pending
    r = JueRun()
    finish_rating(r, False)
    finish_rating(r, True)
    assert r.low_streak == 0 and r.completed == 1 and r.settlements == 2


def test_jue_timeout_clock_starts_on_battle_not_challenge(fake_clock):
    r = JueRun()
    r.round.boss_entering = True
    d = FakeDevice([Frame('loading'), Frame('battle', evidence(('准备', '检测在战斗场景')))], 'loading', fake_clock)
    ctx = ExecutionContext('六道觉')
    for _ in range(5):
        JueScreens(ticks(d, ctx), r, Settings().liudao_jue).battle_timeout()
    assert r.round.boss_started is None
    d.current = 'battle'
    JueScreens(ticks(d, ctx), r, Settings().liudao_jue).battle_timeout()
    assert r.round.boss_started is not None and not d.actions


def test_dark_reward_limit_is_cancel_not_global_confirm(fake_clock):
    from yys.handlers.dark_domain import Run as DarkRun
    from yys.handlers.dark_domain import Screens as DarkScreens
    r = DarkRun(phase='ENTER_BATTLE', targets=[dark.Target('孔雀', '精英1')])
    hits = evidence(('狭间暗域', '无法获得奖励'), ('狭间暗域', '确定按钮'),
                    ('单人挑战', '不再提醒2'), ('单人挑战', '确定'))
    d = FakeDevice([Frame('limit', hits, 'end'), Frame('end')], 'limit', fake_clock)
    ctx = ExecutionContext('狭间暗域')
    for _ in range(2):
        t = ticks(d, ctx)
        assert popup_guard(t) is GuardResult.IGNORE
        DarkScreens(t, r, Settings().dark_domain).overlays()
    assert d.actions[0][1] == GROUPS['狭间暗域'].CLICK_AREAS['无法获得奖励']
    assert r.counts['精英'] == 6 and r.completed == 0 and r.close_pending


def test_dark_defeated_requires_three_consecutive_frames(fake_clock):
    from yys.handlers.dark_domain import Run as DarkRun
    from yys.handlers.dark_domain import Screens as DarkScreens
    from yys.handlers.dark_domain import ReportUI
    from yys.handlers.dark_domain import REPORT_DOMAINS as DOMAINS
    r = DarkRun(phase='SELECT', targets=[dark.Target('孔雀', '精英1')], selected_domain='孔雀')
    hits = evidence(('狭间暗域', '战报红叉图色'), ('狭间暗域', '当前图色'))
    hits[id(ReportUI.defeated_精英1)] = (450, 420, 10, 10)
    d = FakeDevice([Frame('report', hits)], 'report', fake_clock)
    ctx = ExecutionContext('狭间暗域')
    for i in range(3):
        DarkScreens(ticks(d, ctx), r, Settings().dark_domain).select()
        assert r.index == int(i == 2)
    assert not d.actions and r.completed == 0


def test_dark_snakes_never_timed_withdraw(fake_clock):
    from yys.handlers.dark_domain import Run as DarkRun
    from yys.handlers.dark_domain import Screens as DarkScreens
    from yys.steps.common import now
    r = DarkRun(phase='BATTLE', targets=[dark.Target('孔雀', '蛇魔小怪', 0)], battle_started=-100000)
    d = FakeDevice([Frame('battle', evidence(('狭间暗域', '检测在战斗场景')))], 'battle', fake_clock)
    ctx = ExecutionContext('狭间暗域')
    for _ in range(6):
        DarkScreens(ticks(d, ctx), r, Settings().dark_domain).battle()
    assert not r.withdrawing and not d.actions


@pytest.mark.parametrize('key', ['investigation', 'duel', 'dojo', 'monthly', 'event_phase2'])
def test_victory_then_return_without_final_reward_is_success(key, fake_clock):
    def frames(h):
        p = page(h)
        back = {**p, **evidence(('探查', '契灵返回'))} if key == 'investigation' else p
        return [Frame('start', p, 'battle'),
                Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'win')),
                Frame('win', result('胜利结算'), 'back'),
                Frame('back', back, 'explore' if key == 'investigation' else None),
                Frame('explore', evidence(('探查', '探索主界面加成'), ('探查', '契灵之境入口')))]
    d, h = drive(key, frames, fake_clock)
    assert h.completed == 1


def test_investigation_visible_explore_entry_and_missed_click_retry(fake_clock):
    def frames(h):
        entry = evidence(('探查', '契灵之境入口'), ('探查', '探索主界面加成'))
        p = page(h)
        return [Frame('start', entry, 'still_entry'), Frame('still_entry', entry, 'page'),
                Frame('page', p, 'miss'), Frame('miss', p, 'battle'),
                Frame('battle', evidence(('准备', '检测在战斗场景')), after_captures=(2, 'win')),
                Frame('win', result('胜利结算'), 'back'),
                Frame('back', {**p, **evidence(('探查', '契灵返回'))}, 'explore'), Frame('explore', entry)]
    d, h = drive('investigation', frames, fake_clock)
    assert h.completed == 1
    assert [n for n, _ in d.actions][:4] == ['start', 'still_entry', 'page', 'miss']


@pytest.mark.parametrize('key', ['monthly', 'duel', 'dojo', 'ultra', 'lbs'])
def test_missed_challenges_stop_after_source_limit(key, fake_clock):
    d, h = drive(key, lambda h: [Frame('page', page(h))], fake_clock,
                 **({'mark': False} if key == 'lbs' else {}))
    assert h.completed == 0 and len(d.actions) == SPECS[key].attempts
    assert 'bounded' in h.last_run.reason


def test_event_disabled_and_unknown_title_rejected_before_device(monkeypatch):
    from yys import cli, bootstrap
    monkeypatch.setattr(bootstrap, 'create_app', lambda *a, **kw: pytest.fail('connected before config validation'))
    for task in ('golden', 'event_phase2', 'monthly'):
        with pytest.raises(SystemExit):
            cli.main(['run', task, '--times', '1', '--config', str(SAFE_CONFIG), '--live-check'])


def test_all_new_safe_config_sections_and_forbidden_betting_code():
    s = load(SAFE_CONFIG)
    load('config.example.toml')
    for key in ACTIVITY_KEYS:
        assert getattr(s, key).times == 1
        assert f'{key}.times' in s.explicit_keys
    assert not s.ultra.auto_summon and not s.lbs.create_room
    assert not s.liudao_jue.shop_buy and not s.liudao_jue.summon_shop and not s.liudao_jue.double_chest
    # The betting source's external RSS route must not be imported or implemented.
    sources = '\n'.join(p.read_text(encoding='utf-8') for p in Path('yys').rglob('*.py') if 'generated' not in p.parts)
    assert 'readRss' not in sources and 'extractRecommendation' not in sources


def test_manual_screen_keys_are_all_generated_in_their_own_group():
    extras = {
        'investigation': ('不再提醒1', '不再提醒2', '确定', '继续挑战', '契灵之境入口', '探索主界面加成', '契灵返回'),
        'duel': ('名仕五角星', '斗技练习', '恭喜晋升', '红叉', '斗技自动上阵'),
        'hyakki': ('百鬼押中', '百鬼开始', '百鬼结束', '百鬼无豆'),
        'ultra': ('疲劳满', '召唤鬼王', '超鬼王结算'),
        'dojo': ('馆主', '道馆准备'),
        'lbs': ('无次数', '确定', '现世组队', '创建', '策划鼠'),
        'monthly': ('御魂满', '限购界面'),
        'golden': ('御魂满', '限购界面', '跳过', '跳过剧情', '跳过获得式神', '确认跳过'),
        'event_phase2': ('御魂满', '限购界面'),
    }
    known = set()
    for task, keys in extras.items():
        for key in keys + SPECS[task].challenge:
            locator(SPECS[task].group, key)
            known.add(key)
    tree = ast.parse(Path('yys/handlers/activities.py').read_text(encoding='utf-8'))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ('hit', 'press'):
            if node.args and isinstance(node.args[0], ast.Constant):
                assert node.args[0].value in known


@pytest.mark.parametrize('key', ['liudao_jue', 'dark_domain', 'monthly'])
def test_timed_withdrawal_uses_stable_return_and_confirm(key, fake_clock):
    from yys.steps.raid_battle import Withdrawal
    from yys.handlers.dark_domain import Run as DarkRun
    from yys.handlers.dark_domain import Screens as DarkScreens
    from yys.handlers.activities import ManualHandler
    hits = evidence(('准备', '检测在战斗场景'), ('狭间暗域', '检测在战斗场景'), ('返回', '默认返回'))
    d = FakeDevice([Frame('battle', hits, 'confirm'),
                    Frame('confirm', evidence(('返回', '退出确认')), 'done'), Frame('done')], 'battle', fake_clock)
    ctx = ExecutionContext(find_task(key).name)
    if key == 'liudao_jue':
        r = JueRun()
        r.round.boss_started = -100000
        config = replace(Settings().liudao_jue, boss_timeout_ms=1000)
        call = lambda t: JueScreens(t, r, config).battle_timeout()
    elif key == 'dark_domain':
        r = DarkRun(phase='BATTLE', targets=[dark.Target('孔雀', '精英1')], battle_started=-100000)
        config = replace(Settings().dark_domain, elite_seconds=1)
        call = lambda t: DarkScreens(t, r, config).battle()
    else:
        r = Run(phase='BATTLE', active=True, entered=True, battle_at=-100000)
        config = replace(Settings().monthly, timed_exit=True, timed_exit_ms=1000, page_title='测试活动')
        h = ManualHandler(find_task(key), config)
        call = lambda t: Screens(t, r, config, key, h.policy, h.title).battle()
    for _ in range(20):
        call(ticks(d, ctx))
        if d.current == 'done':
            break
    assert [n for n, _ in d.actions] == ['battle', 'confirm']
    if key == 'liudao_jue':
        assert r.round.boss_attempts == 1 and r.round.boss_started is None
    elif key == 'dark_domain':
        assert r.exit_at is not None and not r.withdrawing
    else:
        assert r.withdrawal is Withdrawal.RESULT


def test_actual_toml_opt_in_is_preserved(tmp_path):
    from yys.diagnostics import validate_live_settings
    text = SAFE_CONFIG.read_text(encoding='utf-8')
    text = text.replace('[ultra]\ntimes = 1\nauto_summon = false',
                        '[ultra]\ntimes = 1\nauto_summon = true')
    file = tmp_path / 'explicit.toml'
    file.write_text(text, encoding='utf-8')
    settings = load(file)
    assert settings.ultra.auto_summon
    validate_live_settings(settings, find_task('ultra'), 1)


def test_shared_settings_do_not_enable_unported_options():
    defaults = Settings()
    with pytest.raises(ValueError, match='preset'):
        replace(defaults, duel=replace(defaults.duel, preset_enabled=True))
    with pytest.raises(ValueError, match='marking'):
        replace(defaults, investigation=replace(defaults.investigation, mark=True))
    with pytest.raises(ValueError, match='timed-exit'):
        replace(defaults, golden=replace(defaults.golden, timed_exit=True))


def test_battle_ticks_do_not_scan_page_title_or_reward_only_details(fake_clock):
    from yys.handlers.activities import ManualHandler
    from yys.liudao.jue_screens import CoinUI
    for key in ('duel', 'dojo', 'monthly', 'ultra'):
        h = ManualHandler(find_task(key), getattr(Settings(), key))
        r = Run(active=True, entered=True, phase='BATTLE')
        d = FakeDevice([Frame('battle', evidence(('准备', '检测在战斗场景')))], 'battle', fake_clock)
        t = ticks(d, ExecutionContext(find_task(key).name))
        s = Screens(t, r, h.settings, key, h.policy, h.title)
        assert not s.overlays() and not s.results()
        s.battle()
        assert id(h.title) not in {marker for _, marker in d.matches}
    r = JueRun()
    d = FakeDevice([Frame('battle')], 'battle', fake_clock)
    s = JueScreens(ticks(d, ExecutionContext('六道觉')), r, Settings().liudao_jue)
    assert not s.rewards() and not s.battle_timeout()
    scanned = {marker for _, marker in d.matches}
    assert id(CoinUI.balance) not in scanned
    for key in ('六道轰雷一', '六道轰雷二', '六道轰雷三', '力量强化'):
        assert id(locator('六道觉', key)) not in scanned
