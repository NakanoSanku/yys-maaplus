"""Read category, stage and the private room target from their independent UI regions."""
import re
import numpy as np

from .dungeon_choices import TEAM_EXTRA_DUNGEONS
from .steps import InputGate, now, ocr_rows
from .ui.screens.team.team_selection import text_region


def read(tick, roi):
    return ocr_rows(tick.match(text_region(roi)))


def floor_pattern(number):
    standard = '一二三四五六七八九十'[number - 1]
    formal = '壹贰叁肆伍陆柒捌玖拾'[number - 1]
    return rf'第?(?:{number}|{formal}|{standard})层'


def target_confirmed(tick, dungeon, *, room=False):
    group, boss, number = TEAM_EXTRA_DUNGEONS[dungeon]
    # The create dialog displays its selection at y=282. The room's bottom-right line shows its target.
    roi = (818, 628, 310, 67) if room else (332, 269, 464, 67)
    text = ''.join(re.sub(r'[\s·・：:/／－-]', '', text) for text, _ in sorted(read(tick, roi), key=lambda row: row[1][0]))
    target = boss or group
    return bool(re.fullmatch(rf'(?:目标副本|副本目标|队伍目标|目标|副本)?(?:御魂|觉醒(?:材料)?)?{re.escape(target)}{floor_pattern(number)}(?:挑战)?', text))


def selection_background(tick, box):
    image = getattr(tick, 'image', None)
    if not isinstance(image, np.ndarray) or image.shape[:2] != (720,1280):
        return None
    x,y,w,h = box
    # Sample the plain interior on both sides of the floor label, outside the glyphs.
    bands = [image[y+2:y+h-2, max(382,x-23):max(382,x-5),:3], image[y+2:y+h-2,x+w+5:min(659,x+w+23),:3]]
    return tuple(np.median(b.reshape(-1,3),axis=0).astype(int) for b in bands if b.size)


def select_target(tick, dungeon):
    category, boss, number = TEAM_EXTRA_DUNGEONS[dungeon]
    state = tick.state.setdefault('team_extra_selection', {'gate': InputGate(), 'swipes': 0, 'retry_at': 0})
    if now(tick) < state['retry_at']:
        return
    gate = state['gate']
    categories = read(tick, (90, 84, 292, 609))
    header = ''.join(text for text, _ in read(tick, (383, 100, 264, 78)))
    variants = (category, category + '材料') if category == '觉醒' else (category,)
    selecting_category = not any(key in header for key in variants) and not (boss and boss in header)
    if selecting_category:
        candidates = [box for text, box in categories if text in variants]
        key = ('category', category)
    else:
        choices = read(tick, (382, 173, 278, 435))
        stage = floor_pattern(number)
        candidates = [box for text, box in choices if re.fullmatch(
            (re.escape(boss) + r'[·\s-]*' if boss else '') + stage, text)]
        key = ('floor', dungeon)
        if boss and not candidates:
            if boss in header:
                candidates = [box for text, box in choices if re.fullmatch(stage, text)]
            else:
                candidates = [box for text, box in choices if text == boss]
                key = ('boss', boss)
        if state.get('selected') == dungeon and key[0] == 'floor' and len(candidates) == 1:
            outline = selection_background(tick, candidates[0])
            prior = state.get('before')
            labels = [t for t,_ in read(tick,(382,100,558,74))]
            title_matches = any(re.fullmatch(r'(?:已选|当前)(?:层数)?[：:]?(?:' + re.escape(boss or category) + ')?' + stage,t) for t in labels)
            changed = (outline and prior and len(outline) == len(prior) and all(
                np.max(np.abs(new-old)) >= 18 for new,old in zip(outline,prior)))
            if not title_matches and not changed:
                return
            gate.click(tick, 'team_create_dialog', '创建队伍')
            return
    if len(candidates) == 1:
        before = selection_background(tick,candidates[0]) if key[0] == 'floor' else None
        if gate.target(tick, key, candidates[0]) and key[0] == 'floor':
            state['selected'] = dungeon
            state['before'] = before
        return
    gate.previous = None
    if len(candidates) > 1:
        return
    if state['swipes'] >= 10:
        raise RuntimeError(f'组队列表未找到「{dungeon}」')
    x = 210 if selecting_category else 515
    start, end = (520, 220) if state['swipes'] < 5 else (220, 520)
    tick.swipe([(x, start), (x, end)], duration=650)
    state['swipes'] += 1
    state['retry_at'] = now(tick) + 1200
