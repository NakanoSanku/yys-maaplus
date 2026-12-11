"""加成面板的开关、状态复核和任务结束清理。"""

import logging

from maaplus import CONTINUE, ExecutionContext, Tick, script
from maaplus.scripts import Script

from .step_data import BUFF_ENTRIES, LABELS
from .ui import click, click_any, locator
from .ui.screens.battle.buff_panel import BuffRowsUI, CLOSE, ROWS


# ── 加成开关 ────────────────────────────────────────────────────
# 加成面板有限子脚本；先识别行名，再验证开/关，绝不把未知状态当关闭。

def switch_buffs(session, names, enabled, timeout, *, exact_labels=()):
    from .steps import now, wait_for

    if not names and not exact_labels:
        return
    groups = {name: LABELS[name] for name in names} | {key: (key,) for key in exact_labels}
    all_labels = tuple(dict.fromkeys(k for keys in groups.values() for k in keys))
    markers = tuple(locator('加成管理', key) for key in all_labels)
    confirmation_wait = min(3000, timeout)
    if not any(session.tick.match(mark) for mark in markers):
        open_started = now(session.tick)
        while not any(session.tick.match(mark) for mark in markers):
            if now(session.tick) - open_started > timeout:
                raise TimeoutError('未确认加成面板打开')
            if (click_any(session.tick, '加成管理', BUFF_ENTRIES)
                    or click(session.tick, 'courtyard', '庭院灯笼_加成')):
                yield CONTINUE
                if (yield from wait_for(session, lambda tick: any(tick.match(mark) for mark in markers),
                                        confirmation_wait)):
                    break
            else:
                yield CONTINUE

    def locate_rows(tick):
        found_rows = {}
        for name, labels in groups.items():
            found = False
            for key in labels:
                hit = tick.match(locator('加成管理', key))
                if not hit or hit.box is None:
                    continue
                center = hit.box[1] + hit.box[3] / 2
                row = next((i for i, (lo, hi, _) in enumerate(ROWS) if lo <= center <= hi), None)
                if row is None:
                    raise RuntimeError(f'加成行坐标超出已知范围: {name} {hit.box}')
                found = True
                found_rows.setdefault(row, set()).add(key)
            if not found:
                return None, name
        return found_rows, ''

    rows = None
    missing_name = ''
    scan_started = now(session.tick)
    while now(session.tick) - scan_started <= min(2500, timeout):
        rows, missing_name = locate_rows(session.tick)
        if rows is not None:
            break
        yield CONTINUE
    if rows is None:
        raise RuntimeError(f'加成面板未找到指定加成: {missing_name}')
    for index in sorted(rows):
        desired = getattr(BuffRowsUI, f'{"ON" if enabled else "OFF"}_{index}')
        opposite = getattr(BuffRowsUI, f'{"OFF" if enabled else "ON"}_{index}')
        yield from session.wait_any(desired, opposite, timeout=timeout)
        changed = not session.tick.match(desired)
        if changed:
            toggle_started = now(session.tick)
            while not session.tick.match(desired):
                if now(session.tick) - toggle_started > timeout:
                    raise TimeoutError('未确认加成状态切换')
                if not session.tick.click_area(ROWS[index][2]):
                    raise RuntimeError('加成切换点击失败')
                yield CONTINUE
                if (yield from wait_for(session, lambda tick, desired=desired: bool(tick.match(desired)),
                                        confirmation_wait)):
                    break
        active = getattr(session.tick.runtime, 'active_buffs', None)
        if active is not None:
            if enabled and changed:
                active.update(rows[index])
            elif not enabled:
                active.difference_update(rows[index])
    if not session.tick.click_area(CLOSE):
        raise RuntimeError('加成面板关闭失败')
    yield
    started = now(session.tick)
    # A closing animation can hide different labels on different frames.
    while any(session.tick.match(marker) for marker in markers):
        if now(session.tick) - started >= timeout:
            raise TimeoutError('未确认加成面板已关闭')
        yield CONTINUE


def close_active_buffs(runtime, timeout=15_000):
    from .steps import monotonic, sleep, switch_buffs

    active = getattr(runtime, 'active_buffs', None)
    if not active:
        return
    labels = tuple(active)
    active.clear()  # A failed cleanup must not run twice or hide the original task outcome.
    deadline = monotonic() + timeout / 1000
    context = ExecutionContext(task_name='关闭任务加成')
    closing = None
    try:
        while monotonic() <= deadline:
            tick = Tick(runtime, runtime.screenshot(), context)
            if tick.match(locator('单人挑战', '御魂满')) and click(tick, '单人挑战', '知道了'):
                sleep(.1)
                continue
            if closing is None:
                session = Script(tick, default_timeout=timeout)
                closing = session, switch_buffs(session, (), False, timeout, exact_labels=labels)
            session, steps = closing
            session.tick = tick
            try:
                next(steps)
            except StopIteration:
                return
            sleep(.1)
        raise TimeoutError('关闭加成超过时限')
    except Exception as error:
        logging.getLogger('yys.steps').warning('退出时未能关闭加成 %s：%s', '、'.join(labels), error)
    finally:
        if closing is not None:
            _, steps = closing
            steps.close()


def make_buff_script(names, enabled, timeout):
    @script(default_timeout=timeout)
    def run(session):
        from .steps import switch_buffs

        yield from switch_buffs(session, names, enabled, timeout)
    return run
