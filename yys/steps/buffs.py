"""加成面板有限子脚本；先识别行名，再验证开/关，绝不把未知状态当关闭。"""
from maa.pipeline import JCustomRecognition
from maaplus import UI, script
from ..ui import locator, click_any

# src/tasks/加成管理.js getEnhancementRows/isEnhancementActive/isEnhancementClosed
ROWS = ((118, 189, (768, 134, 123, 36)), (189, 259, (768, 202, 123, 31)),
        (259, 326, (768, 269, 123, 33)), (327, 394, (768, 337, 123, 30)),
        (395, 474, (768, 404, 123, 29)), (475, 523, (766, 471, 124, 24)))
ON = {'first': '#DE8600', 'points': [[3,0,'#E18800'],[8,1,'#E49100'],[11,-1,'#E49C00'],
      [3,0,'#E18800'],[12,1,'#E49900'],[1,0,'#E08700'],[0,1,'#DE8600'],[6,-1,'#E39200']], 'tolerance': 6}
OFF = {'first': '#AF0D28', 'points': [[1,4,'#AF0C2C'],[2,1,'#AF0D28'],[6,1,'#B20A2C'],
       [5,1,'#B20A2D'],[3,0,'#B10C29'],[0,3,'#AF0D28'],[76,2,'#D0220D'],[78,2,'#CF220D']], 'tolerance': 6}
BuffRowsUI = type('BuffRowsUI', (UI,), {
    f'{state}_{index}': JCustomRecognition(roi=area, custom_recognition='LegacyMultiColor', custom_recognition_param=params)
    for index, (_, _, area) in enumerate(ROWS) for state, params in (('ON', ON), ('OFF', OFF))})
ENTRIES = ('封魔界面加成', '挑战界面加成', '组队加成', '局内加成', '探索主界面加成')
LABELS = {'觉醒加成': ('觉醒加成',), '御魂加成': ('御魂加成',), '封魔加成': ('封魔加成',),
          '金币加成': ('金币一百', '金币五十'), '经验加成': ('经验一百', '经验五十'),
          '金币经验加成': ('金币一百', '金币五十', '经验一百', '经验五十')}
CLOSE = (935, 260, 96, 228)


def switch_buffs(session, names, enabled, timeout):
    if not names:
        return
    all_labels = tuple(dict.fromkeys(k for name in names for k in LABELS[name]))
    markers = tuple(locator('加成管理', key) for key in all_labels)
    if not any(session.tick.match(mark) for mark in markers):
        yield from session.wait_any(*(locator('加成管理', key) for key in ENTRIES), timeout=timeout)
        click_any(session.tick, '加成管理', ENTRIES)
        yield
    yield from session.wait_any(*markers, timeout=timeout)
    rows = set()
    # Detect selected groups before acting; all variants that are present are handled.
    for name in names:
        hits = [session.tick.match(locator('加成管理', key)) for key in LABELS[name]]
        found = False
        for hit in hits:
            if not hit or hit.box is None:
                continue
            center = hit.box[1] + hit.box[3] / 2
            row = next((i for i, (lo, hi, _) in enumerate(ROWS) if lo <= center <= hi), None)
            if row is None:
                raise RuntimeError(f'加成行坐标超出已知范围: {name} {hit.box}')
            found = True
            rows.add(row)
        if not found:
            raise RuntimeError(f'加成面板未找到指定加成: {name}')
    for index in sorted(rows):
        desired = getattr(BuffRowsUI, f'{"ON" if enabled else "OFF"}_{index}')
        opposite = getattr(BuffRowsUI, f'{"OFF" if enabled else "ON"}_{index}')
        yield from session.wait_any(desired, opposite, timeout=timeout)
        if not session.tick.match(desired):
            if not session.tick.click_area(ROWS[index][2]):
                raise RuntimeError('加成切换点击失败')
            yield
            yield from session.wait(desired, timeout=timeout)
    if not session.tick.click_area(CLOSE):
        raise RuntimeError('加成面板关闭失败')
    yield
    for marker in markers:
        yield from session.wait_gone(marker, timeout=timeout)


def make_buff_script(names, enabled, timeout):
    @script(default_timeout=timeout)
    def run(session):
        yield from switch_buffs(session, names, enabled, timeout)
    return run
