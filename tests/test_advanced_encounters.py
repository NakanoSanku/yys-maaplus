"""Scripted UI evidence through native OCR, with recorded-only inputs and an original courtyard frame."""
from dataclasses import replace
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

from yys.navigation import NavigationApp, create_navigator
from yys.persistence import journal_scope
from yys.replay_device import ReplayDevice, Step
from yys.settings import EXTRA_SIX_REALMS, Settings, YOKAI_TARGETS
from yys.tasks import register_tasks, validate_task_run


HOME = Path('tests/fixtures/live/courtyard/20261112T151027_589417.png')


@pytest.mark.parametrize('prompt', ['购买万相赐福', '是否购买'])
def test_advanced_six_paths_cancels_unowned_offers_even_before_resuming_a_trial(prompt, fake_clock):
    from maaplus import ExecutionContext, GuardResult, Tick
    from tests.fakes import FakeDevice, Frame, evidence
    from yys.guards import purchase_prompt_guard
    from yys.handlers.six_paths_realms import SixRealmHandler
    from yys.ui import locator, namespace
    cancel = (390, 483, 115, 48)
    hits = evidence(('六道椒图', prompt), ('六道椒图', '确定')) | {id(locator('六道椒图','取消')):cancel}
    device = FakeDevice([Frame('purchase',hits,'closed'), Frame('closed')], 'purchase', fake_clock)
    context = ExecutionContext('六道进阶试炼', started_monotonic=fake_clock[0])
    handler = SixRealmHandler(replace(Settings().six_paths_realms, enabled=True), None)
    for _ in range(2):
        tick = Tick(device, device.screenshot(), context)
        assert purchase_prompt_guard(tick) is GuardResult.IGNORE
        handler(tick)
    expected = getattr(namespace('六道椒图'),'CLICK_AREAS',{}).get('取消') or cancel
    assert device.actions == [('purchase', tuple(expected))]


@pytest.fixture(scope='module')
def native():
    from yys.diagnostics import image_runtime
    with image_runtime(compact=True) as runtime:
        yield runtime


@pytest.fixture(scope='module')
def script_font():
    path = Path('C:/Windows/Fonts/msyh.ttc')
    if not path.is_file():
        import subprocess
        path = subprocess.run(['fc-match', '-f', '%{file}', ':lang=zh'], capture_output=True, text=True, check=True).stdout
    return ImageFont.truetype(str(path), 33)


def screen(root, font, name, *labels, artwork=()):
    frame = Image.new('RGB', (1280, 720), '#26232b')
    draw = ImageDraw.Draw(frame)
    for x, y, text in labels:
        draw.text((x, y), text, font=font, fill='white')
    for x, y, filename in artwork:
        with Image.open(filename) as fragment:
            frame.paste(fragment.convert('RGB'), (x, y))
    path = root / (name + '.png')
    frame.save(path)
    return path


def run(native, root, key, settings, steps, clock):
    from yys.guards import register_guards
    device = ReplayDevice(native, steps, clock, seconds_per_capture=1.8, max_captures=8*len(steps)+8)
    with journal_scope(root), NavigationApp.from_runtime(device, navigator=create_navigator(settings)) as app:
        register_guards(app, settings)
        handle, handler = register_tasks(app, settings)[key]
        handle.submit()
        app.run(interval=0, raise_on_failure=True)
    return device, handler


@pytest.mark.native
@pytest.mark.parametrize('mode', ['solo', 'duo'])
def test_orochi_applies_own_roster_locks_and_marks_each_floor_and_spends_once(native, tmp_path, fake_clock, script_font, mode):
    from yys.handlers.true_orochi import WeeklyAttempts
    name = '白狼' if mode == 'solo' else '雪女'
    settings = Settings()
    settings = replace(settings, true_orochi=replace(settings.true_orochi, enabled=True, mode=mode,
                                                     **{mode + '_roster': (name,)}))
    def frame(key, *labels, art=()):
        return screen(tmp_path, script_font, key, *labels, artwork=art)
    title = (22, 22, '真八岐大蛇')
    party = (785, 22, '2/2' if mode == 'duo' else '单人')
    first = frame('roster-start', title, party, (930, 570, '预设大名单'))
    roster = frame('roster', (20, 20, '预设大名单'), (205, 290, name))
    selected = frame('selected', (20, 20, '预设大名单'), (827, 290, name), (920, 568, '保存大名单'))
    steps = [Step(first, click_in=(900,540,280,110)), Step(roster, click_in=(180,255,160,110)),
             Step(selected, click_in=(880,530,350,110))]
    battle = frame('combat', (571, 105, '真八岐大蛇'),
                   art=[(249, 678, 'resource/image/准备和挑战/战斗界面鬼火8.png')])
    for floor in range(1, 11):
        labels = (title, party, (276, 108, f'第{floor}层'))
        unlocked = frame(f'{floor}-unlocked', *labels, (510, 430, '未锁定'), (922, 560, '挑战'))
        locked = frame(f'{floor}-locked', *labels, (510, 430, '已锁定'), (922, 560, '挑战'))
        steps.extend([Step(unlocked, click_in=(475,395,205,115)), Step(locked, click_in=(895,530,170,105)),
                      Step(battle, click_in=(550,85,215,85))])
    award = frame('reward', (35, 35, '通关奖励'), (901, 560, '领取奖励'))
    exit_page = frame('finished',title, (930,565,'返回探索'))
    steps.extend([Step(award, click_in=(870,535,260,100)), Step(exit_page, click_in=(910,535,240,95)), Step(HOME, advance='hold')])
    device, handler = run(native, tmp_path, 'true_orochi', settings, steps, fake_clock)
    assert device.finished and handler.completed == 1
    assert len(device.actions) == 35 and all(a.advanced for a in device.actions)
    with journal_scope(tmp_path):
        ledger = WeeklyAttempts()
        assert ledger.read() == (1,0)
        ledger.save(2,0)
    blocked, capped = run(native, tmp_path, 'true_orochi', settings,
                          [Step(HOME, advance='hold', forbid=((0,0,1280,720),))], fake_clock)
    assert not blocked.actions and capped.result.status.value == 'skipped'


@pytest.mark.native
@pytest.mark.parametrize(('target', 'mode'), [(name, 'match') for name in YOKAI_TARGETS] + [('妖气封印', 'join')])
def test_yokai_only_matches_its_target_or_same_row_join(native, tmp_path, fake_clock, script_font, target, mode):
    settings = Settings()
    shikigami = '椒图' if target == '妖气封印' else ''
    wanted = shikigami or target
    settings = replace(settings, yokai_seal=replace(settings.yokai_seal, enabled=True, target=target,
                                                    shikigami=shikigami, match_mode=mode))
    def frame(key, *labels):
        return screen(tmp_path, script_font, key, *labels)
    listing = frame('list', (25,24,'组队大厅'), (120,220,target))
    selected = frame('selected', (25,24,'组队大厅'), (440,214,wanted), (971,214,'加入'),
                     (441,358,'挑战石像'), (971,358,'加入'))
    steps = [Step(listing, click_in=(95,194,225,100))]
    if mode == 'join':
        steps.append(Step(selected, click_in=(940,190,180,100), forbid=((880,325,300,120),)))
    else:
        steps.append(Step(selected, click_in=(414,180,215,108)))
        target_page = frame('target', (25,24,wanted), (925,555,'自动匹配'))
        steps.append(Step(target_page, click_in=(900,525,220,110)))
    award = frame('award', (35,35,'战斗胜利'), (940,520,'领取'))
    exit_page = frame('return', (25,24,'组队大厅'), (930,565,'返回庭院'))
    steps.extend([Step(award, click_in=(910,487,180,115)), Step(exit_page,click_in=(910,535,240,95)), Step(HOME, advance='hold')])
    device, handler = run(native, tmp_path, 'yokai_seal', settings, steps, fake_clock)
    assert device.finished and handler.completed == 1 and all(a.advanced for a in device.actions)


@pytest.mark.native
@pytest.mark.parametrize('name', EXTRA_SIX_REALMS)
def test_each_six_realm_follows_its_own_island_and_boss(native, tmp_path, fake_clock, script_font, name):
    from yys.handlers.six_paths_realms import REALMS
    boss, island, rewards = REALMS[name]
    settings = Settings()
    settings = replace(settings, six_paths_realms=replace(settings.six_paths_realms, enabled=True, realm=name))
    def stage(key, header, target, pos=(530, 460)):
        path = screen(tmp_path, script_font, key, (30,25,header), (*pos,target))
        return Step(path, click_in=(pos[0]-25,pos[1]-28,250,105))
    lobby = stage('lobby', name, '开启挑战', (938,563))
    steps = [stage('hub','六道之门',name), lobby, stage('map','试炼地图',island),
             stage('island',island,'开始战斗'), stage('skills','技能选择',rewards[0]),
             stage('boss-map','试炼地图',boss), stage('boss',boss,'挑战'),
             stage('reward','通关评分极','领取奖励'), stage('leave',name,'返回探索'), Step(HOME,advance='hold')]
    device, handler = run(native, tmp_path, 'six_paths_realms', settings, steps, fake_clock)
    assert device.finished and handler.completed == 1 and all(a.advanced for a in device.actions)


@pytest.mark.parametrize('key', ['true_orochi', 'yokai_seal', 'six_paths_realms'])
def test_advanced_tasks_are_visible_and_disabled_without_profile_consent(key):
    from yys.console.safety import active_safety_warnings
    from yys.tasks import find_task
    settings = Settings()
    assert not find_task(key).enabled_by_default
    with pytest.raises(ValueError, match='enabled=true'):
        validate_task_run(settings, key, 1)
    enabled = replace(settings, **{key:replace(getattr(settings, key), enabled=True)})
    assert key+'.enabled' in {w['key'] for w in active_safety_warnings(enabled, key)}
