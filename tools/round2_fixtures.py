"""Explicit semantic gold labels from the Round 2 visual review, native box checks."""
import json
from pathlib import Path
import numpy as np
from PIL import Image
from maaplus import Tick
from yys.diagnostics import image_runtime
from yys.ui import locator
from yys.handlers.raid import PersonalCells
from yys.handlers.raid import GuildCells

CASES = [
    ('review_after/20261112T154418_080256.png', 'personal', 'PERSONAL_BREAKTHROUGH', {
        '个人突破/达摩': True, '进入突破界面/个人突破': True,
        '进入突破界面/寮突': True, '进入突破界面/寮突一': False,
        '个人突破/刷新': True, '个人突破/阵容上锁': True,
        '个人突破/阵容解锁': False, '个人突破/突破无票': False,
        '个人突破/个突_进攻': False, '退出突破界面/退出': True,
        **{f'PersonalCells/defeated_{i}': i < 5 for i in range(9)},
        **{f'PersonalCells/failed_{i}': False for i in range(9)},
    }),
    ('review_after/20261112T154444_053166.png', 'guild', 'GUILD_BREAKTHROUGH', {
        '进入突破界面/寮突一': True, '进入突破界面/个人突破一': True,
        '寮突/寮突上锁': True, '寮突/击败无次数': False, '寮突/选择阴阳寮': False,
        '寮突/进攻': False, '退出突破界面/退出': True,
        **{f'GuildCells/defeated_{i}': False for i in range(8)},
        **{f'GuildCells/failed_{i}': False for i in range(8)},
    }),
]

CASES += [
    ('review_after/20261112T155307_214762.png', 'chapter28', 'EXPLORE_CHAPTER', {
        '探索/探索按钮': True, '探索/探索退出按钮': True,
        '探索/探索主界面加成': True, '探索/探索界面': False,
    }),
    ('review_after/20261112T155330_066213.png', 'exploration_map', 'EXPLORE_MAP', {
        '探索/探索界面': True, '探索/式神录': True, '探索/探索阵容上锁': True,
        '探索/阵容未上锁': False, '探索/小怪': True, '探索/大怪': False,
        '探索/探索按钮': False, '探索/探索退出按钮': True, '探索/探索_退出确认': False,
    }),
    ('review_after/20261112T155354_382103.png', 'exploration_exit', 'EXPLORE_EXIT_CONFIRM', {
        '探索/探索退出战斗': True, '探索/探索_退出确认': True,
        '探索/探索界面': True, '探索/小怪': True,
    }),
    ('personal_select/20261112T154828_459275.png', 'personal_popup', None, {
        '个人突破/个突_进攻': True, '个人突破/达摩': False,
    }),
    ('guild_select/20261112T155116_422350.png', 'guild_popup', None, {'寮突/进攻': True}),
    ('personal_result_个突达摩结算/20261112T155027_580626.png', 'personal_reward', None, {
        '结算/settlements/个突达摩结算': True,
    }),
    ('guild_result_寮突加成结算/20261112T155202_687080.png', 'guild_reward', None, {
        '结算/settlements/寮突加成结算': True,
    }),
    ('exploration_result_探索结算/20261112T155736_992026.png', 'exploration_reward', None, {
        '结算/settlements/探索结算': True, '结算/settlements/探索结算_图色': True,
    }),
    ('explore/20261112T154402_749578.png', 'raid_entry', None, {'进入突破界面/结界突破': True}),
    ('review_after/20261112T155247_105877.png', 'chapter_entry', None, {'探索/第二十八章': True}),
    ('explore/20261112T155229_283645.png', 'chapter_tab', None, {'探索/玩法界面': True}),
    ('courtyard/20261112T155935_415019.png', 'round2_final_courtyard', None, {
        '庭院灯笼/加成': True, '庭院灯笼/庭院灯笼': True,
    }),
]

CROPS = {
    'personal_popup': (560, 470, 600, 190),
    'guild_popup': (570, 330, 190, 100),
    'personal_reward': (450, 530, 180, 140),
    'guild_reward': (130, 620, 290, 90),
    'exploration_reward': (15, 10, 180, 115),
    'raid_entry': (230, 610, 110, 100),
    'chapter_entry': (1050, 435, 150, 80),
    'chapter_tab': (1040, 290, 120, 90),
    'round2_final_courtyard': (340, 20, 390, 210),
}


def marker(reference):
    group, key = reference.split('/', 1)
    if group in ('PersonalCells', 'GuildCells'):
        return getattr(PersonalCells if group == 'PersonalCells' else GuildCells, key)
    return locator(group, key)


def main():
    with image_runtime() as runtime:
        for source, directory, scene, labels in CASES:
            path = Path('.maaplus/captures') / source
            with Image.open(path) as original:
                im = original.convert('RGB')
            tick = Tick(runtime, np.asarray(im)[:, :, ::-1].copy())
            expectations = {}
            for reference, expected in labels.items():
                hit = tick.match(marker(reference))
                assert bool(hit) == expected, (path, reference, expected, hit.box)
                expectations[reference] = {'hit': expected}
                if expected:
                    expectations[reference]['box'] = list(hit.box)
            destination = Path('tests/fixtures/live') / directory
            destination.mkdir(parents=True, exist_ok=True)
            annotation = {'scene': scene, 'locators': expectations,
                          'review': 'Round 2 2026-11-12 visual labels assigned before native box measurement.'}
            if directory in CROPS:
                x, y, width, height = CROPS[directory]
                im = im.crop((x, y, x + width, y + height))
                annotation['crop'] = list(CROPS[directory])
            im.save(destination / path.name, optimize=True, compress_level=9)
            (destination / 'expected.json').write_text(json.dumps({path.name: annotation}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
