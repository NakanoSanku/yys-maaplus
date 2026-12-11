"""Passive, device-scoped resource observations and game-day summaries."""
from __future__ import annotations

import logging
import re
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from functools import lru_cache
from threading import Lock
from time import monotonic

from .notification_channels import classify_failure
from .persistence import Journal, active_state_root

CHINA = timezone(timedelta(hours=8))
LIMITS = {'金币': 10**12, '勾玉': 10**7, '体力': 10**7, '挑战券': 10**7,
          '突破券': 9999, '勋章': 10**7, '功勋': 10**7, '鸣契石': 200, '探查券': 30}
RATIO_RESOURCES = frozenset({'突破券', '体力', '鸣契石', '探查券'})
AMOUNT_PATTERN = re.compile(r'([0-9]+(?:\.[0-9]+)?)([万亿]?)(?:/([0-9]+))?(?:\.?\+)?')
_metrics_lock = Lock()
ROI_TASKS = frozenset({'solo', 'team', 'sougenbi', 'exploration', 'qiling', 'liudao', 'liudao_jue',
                       'six_paths_realms', 'event_tower', 'monthly', 'ultra', 'soul_sea', 'sunwheel',
                       'awakening', 'spirit', 'secret', 'hero_experience', 'hero_skill', 'true_orochi',
                       'yokai_seal', 'digui', 'demon_encounter', 'otherworld_demon', 'duel', 'dojo',
                       'dark_domain', 'kirin', 'guild_boss', 'yinjie', 'personal', 'guild', 'lbs'})
_run_balance = ContextVar('yys_run_balance', default=None)


def game_day(when=None):
    when = when or datetime.now(CHINA)
    if when.tzinfo is None:
        when = when.replace(tzinfo=CHINA)
    return (when.astimezone(CHINA) - timedelta(hours=6)).date()


class RunBalance:
    """First and last accepted wallet readings within a single account run."""

    def __init__(self):
        self.series = {}
        self.mixed = False

    def record(self, readings, when):
        for resource, reading in readings.items():
            sample = (*reading, when)
            first, last = self.series.get(resource, (sample, sample))
            self.series[resource] = min(first, sample, key=lambda point: point[2]), max(
                last, sample, key=lambda point: point[2],
            )

    def deltas(self):
        if self.mixed:
            return {}
        return {name: end[0] - start[0] for name, (start, end) in self.series.items()
                if start[2] < end[2] and (max(start[1], end[1]) == 1 or
                                         abs(end[0] - start[0]) >= max(start[1], end[1]))}


@contextmanager
def track_run_balance(balance):
    token = _run_balance.set(balance)
    try:
        yield
    finally:
        _run_balance.reset(token)


def parse_amount(resource, text):
    normalized = str(text).strip().replace(',', '').replace('，', '').replace(' ', '').replace('／', '/')
    number = AMOUNT_PATTERN.fullmatch(normalized)
    limit = LIMITS.get(resource)
    if not number or limit is None:
        return None
    if ('.' in number[1] and not number[2]) or (number[3] and (resource not in RATIO_RESOURCES or number[2])):
        return None
    unit = {'': 1, '万': 10000, '亿': 100000000}[number[2]]
    value = Decimal(number[1]) * unit
    if value != value.to_integral_value() or not 0 <= value <= limit:
        return None
    if number[3] and (value > int(number[3]) or not 1 <= int(number[3]) <= limit):
        return None
    precision = max(1, int(unit * Decimal(10) ** Decimal(number[1]).as_tuple().exponent))
    return int(value), precision


@lru_cache(maxsize=1)
def resource_fields():
    from .ui.screens.courtyard.courtyard import CourtyardUI
    from .ui.screens.courtyard.explore import ExploreUI
    from .ui.screens.raid.personal_board import PersonalBoardUI
    from .ui.screens.shop.merit_shop import MeritShopUI
    return (
        ('金币', CourtyardUI.顶栏金币图标, None),
        ('勾玉', CourtyardUI.顶栏勾玉图标, None),
        ('体力', ExploreUI.顶栏体力图标, None),
        ('体力', CourtyardUI.顶栏体力图标, None),
        ('挑战券', ExploreUI.顶栏挑战券图标, None),
        ('突破券', ExploreUI.顶栏突破券图标, None),
        ('突破券', PersonalBoardUI.顶栏突破券图标, PersonalBoardUI.顶栏突破券数值),
        ('功勋', MeritShopUI.顶栏功勋图标, MeritShopUI.顶栏功勋数值),
    )


@lru_cache(maxsize=1)
def qiling_resource_fields():
    from .ui.screens.qiling.qiling_map import QilingMapUI

    return (
        ('鸣契石', QilingMapUI.顶栏鸣契石图标, QilingMapUI.顶栏鸣契石数值),
        ('探查券', QilingMapUI.顶栏探查券图标, QilingMapUI.顶栏探查券数值),
        ('体力', QilingMapUI.顶栏体力图标, QilingMapUI.顶栏体力数值),
    )


def _contrast_wallet_amount(tick, marker):
    """Suppress the saturated map art behind the pale challenge-ticket digits."""
    import numpy as np

    x, y, width, height = marker.roi
    crop = tick.image[y:y + height, x:x + width]
    light = crop.min(axis=2).astype(np.int16)
    neutral = crop.max(axis=2).astype(np.int16) - light < 55
    contrast = np.where(neutral, np.clip((light - 85) * 2, 0, 255), 0).astype(np.uint8)
    foreground = np.repeat(contrast[:, :, None], 3, axis=2)
    result = tick.runtime.match(replace(marker, roi=(0, 0, width, height)), foreground)
    return parse_amount('挑战券', result.text) if result else None


def sample(tick):
    from .steps import ocr_rows
    from .ui import locator
    from .ui.screens.courtyard.explore import amount_after_wallet_icon
    from .ui.screens.qiling.qiling_map import QilingMapUI
    for value in getattr(tick, 'state', {}).values():
        phase = getattr(value, 'phase', None)
        if getattr(phase, 'name', phase) in ('BATTLE', 'BOSS_BATTLE', 'COMBAT'):
            return {}
    if tick.match(locator('自动战斗', '战斗界面鬼火8')):
        return {}
    fields = []
    seen = set()
    anchored = []
    wallet_fields = qiling_resource_fields() if tick.match(QilingMapUI.qiling_title) else resource_fields()
    for name, icon, amount in wallet_fields:
        if name in seen or not (hit := tick.match(icon)):
            continue
        if amount is not None:
            fields.append((name, amount))
        elif hit.box:
            anchored.append((name, hit.box))
        else:
            continue
        seen.add(name)
    anchored.sort(key=lambda field: field[1][0])
    for index, (name, box) in enumerate(anchored):
        right = anchored[index + 1][1][0] - 2 if index + 1 < len(anchored) else 1280
        if marker := amount_after_wallet_icon(box, right):
            fields.append((name, marker))
    from .ui.screens.foster.foster_card import FosterCardUI
    from .ui.screens.shop.shop_purchase_dialog import (
        ShopPurchaseDialogUI,
        amount_after_icon,
    )
    for name, marker in (('勋章', ShopPurchaseDialogUI.钱包勋章), ('金币', FosterCardUI.金币)):
        if name not in seen and (icon := tick.match(marker)) and icon.box and len(icon.box) == 4:
            x, y, w, h = icon.box
            if 0 <= x < x + w + 4 < 1280 and 0 <= y < 60 and h > 0:
                fields.append((name, amount_after_icon(tuple(icon.box))))
    if fields and (batch := getattr(tick.runtime, 'cache_ocr_fields', None)):
        batch(tick.image, [amount for _, amount in fields])
    readings = {}
    for name, marker in fields:
        rows = ocr_rows(tick.match(marker))
        amount = parse_amount(name, rows[0][0]) if len(rows) == 1 else None
        if amount is None and name == '挑战券':
            amount = _contrast_wallet_amount(tick, marker)
        if amount is not None:
            readings[name] = amount
    return readings


class ResourceObserver:
    def __init__(self):
        from .soul_capacity import CapacityObserver

        self.capacity = CapacityObserver()
        self.next_at = 0
        self.previous = None
        self.root = None

    def __call__(self, tick):
        self.capacity(tick)
        clock = monotonic()
        root = active_state_root()
        if root != self.root:
            self.root, self.previous, self.next_at = root, None, 0
        if clock < self.next_at:
            return
        # Two independent frames per observation, then yield the OCR budget for a minute.
        try:
            readings = sample(tick)
            if self.previous is None:
                self.previous = readings or None
                self.next_at = clock + (.2 if readings else 3)
                return
            agreed = {name: value for name, value in readings.items() if self.previous.get(name) == value}
            self.previous = None
            self.next_at = clock + (60 if agreed else 3)
            if agreed:
                self.record(Journal('daily_metrics'), agreed, datetime.now(CHINA))
        except Exception:
            self.previous = None
            self.next_at = clock + 60
            logging.getLogger(__name__).debug('未能采集顶栏资源', exc_info=True)

    @staticmethod
    def record(journal, readings, when):
        if when.tzinfo is None:
            when = when.replace(tzinfo=CHINA)
        with _metrics_lock:
            ResourceObserver._record_locked(journal, readings, when.astimezone(CHINA))
        if (balance := _run_balance.get()) is not None:
            balance.record(readings, when)
        from . import metrics
        if (collector := metrics.active) is not None:
            from hashlib import sha256
            scope = sha256(str(journal.path.parent).encode()).hexdigest()[:12]
            for name, (value, _precision) in readings.items():
                collector.gauge('yys_resource_balance', value, resource=name, scope=scope)

    @staticmethod
    def _record_locked(journal, readings, when):
        data = journal.read()
        days = data.setdefault('days', {})
        day = game_day(when).isoformat()
        stocks = days.setdefault(day, {})
        for name, (value, precision) in readings.items():
            point = {'value': value, 'precision': precision, 'at': when.isoformat(timespec='seconds')}
            record = stocks.setdefault(name, {'first': point, 'last': point})
            if point['at'] < record['first']['at']:
                record['first'] = point
            if point['at'] >= record['last']['at']:
                record['last'] = point
        data['days'] = {key: days[key] for key in sorted(days)[-93:]}
        journal.write(data)


def _time(value):
    try:
        stamp = datetime.fromisoformat(value)
        return stamp if stamp.tzinfo else stamp.replace(tzinfo=CHINA)
    except (TypeError, ValueError, OverflowError):
        return None


def daily_digest(journal, entries, when, device_id):
    day = game_day(when)
    stocks = journal.read().get('days', {}).get(day.isoformat(), {})
    resources = {name: {**record, 'delta': record['last']['value'] - record['first']['value']}
                 for name, record in stocks.items()}
    tasks, cards, products, errors = Counter(), Counter(), Counter(), Counter()
    spent = Counter()
    battles = {}
    from .tasks import BATTLE_OVERRIDE_KEYS
    battle_keys = BATTLE_OVERRIDE_KEYS | {'kirin', 'demon_encounter', 'guild_boss', 'yinjie'}
    seconds = wins = losses = chapters = 0
    intervals = []
    day_start = datetime.combine(day, datetime.min.time(), tzinfo=CHINA) + timedelta(hours=6)
    estimates = Counter()
    seen_runs = set()
    for entry in entries:
        finished = _time(entry.get('finished_at'))
        if entry.get('device_id') != device_id or finished is None or game_day(finished) != day:
            continue
        identifier = entry.get('run_id')
        if identifier:
            key = (device_id, identifier, entry.get('queue_item_id', entry.get('task')))
            if key in seen_runs:
                continue
            seen_runs.add(key)
        if started := _time(entry.get('started_at')):
            if finished > started:
                intervals.append((max(started, day_start), finished))
        result = entry.get('result') or {}
        details = result.get('details') or {}
        task = entry.get('task', '')
        tasks[task] += 1
        if entry.get('status') == 'failed':
            errors[classify_failure(entry.get('error') or result.get('reason'))] += 1
        # A completed mail, purchase or placement is a task receipt, not a battle win.
        if task in battle_keys or any(k in details for k in ('wins', 'victories', 'attacks', 'challenge_clicks')):
            completed = details.get('completed', entry.get('completed', 0))
            if task == 'exploration' and type(completed) is int:
                chapters += max(0, completed)
            won = details.get('wins', details.get('victories', 0 if task == 'exploration' else completed))
            lost = details.get('defeats', details.get('losses', 0))
            if type(won) is int and type(lost) is int and min(won, lost) >= 0:
                wins += won
                losses += lost
                counts = battles.setdefault(task, {'wins': 0, 'losses': 0})
                counts['wins'] += won
                counts['losses'] += lost
        if task == 'foster' and result.get('reason') == 'placement confirmed':
            candidate = details.get('candidate') or {}
            if isinstance(candidate, dict) and candidate.get('reward'):
                reward = str(candidate['reward'])
                # The placement panel displays the projected total next to its currency.
                if match := re.fullmatch(r'(太鼓|斗鱼)([0-9]{1,3})', reward):
                    kind, amount = match.groups()
                    cards[kind] += 1
                    estimates['勾玉' if kind == '太鼓' else '体力'] += int(amount)
                else:
                    cards[reward] += 1
        if task == 'weekly_shop':
            for row in details.get('receipts', details.get('products', ())):
                if row.get('status') in ('purchased', '已购买', '购买成功'):
                    products[row['product']] += row.get('quantity', 1)
                    if type(row.get('total_price')) is int and row.get('currency'):
                        spent[row['currency'].removesuffix('购买')] += row['total_price']
    covered = day_start
    for start, end in sorted(intervals):
        seconds += max(0, int((end - max(covered, start)).total_seconds()))
        covered = max(end, covered)
    return {'device_id': device_id, 'day': day.isoformat(), 'resources': resources, 'tasks': dict(tasks),
            'wins': wins, 'losses': losses, 'exploration_chapters': chapters, 'seconds': seconds, 'foster_cards': dict(cards),
            'battles': battles, 'estimated_yields': dict(estimates), 'purchases': dict(products),
            'spent': dict(spent), 'errors': dict(errors.most_common(5))}


def format_digest(report):
    parts = []
    if (capacity := report.get('soul_capacity')) and capacity.get('warning'):
        parts.append(f"{capacity['warning']}（预计 {capacity['projected']}/{capacity['maximum']}）")
    for name, stock in report['resources'].items():
        approximate = '约 ' if max(stock['first']['precision'], stock['last']['precision']) > 1 else ''
        parts.append(f"{name} {approximate}{stock['first']['value']}→{stock['last']['value']}（{stock['delta']:+d}）")
    rounds = report['wins'] + report['losses']
    if rounds:
        parts.append(f"有战果记录 {rounds} 场，胜率 {report['wins'] / rounds:.1%}")
    if report.get('exploration_chapters'):
        parts.append(f"探索通关 {report['exploration_chapters']} 章")
    parts += [f"寄养 {name}×{n}" for name, n in report['foster_cards'].items()]
    parts += [f"寄养预计 {name} +{n}" for name, n in report['estimated_yields'].items()]
    parts += [f"商店消耗 {name} {n}" for name, n in report['spent'].items()]
    parts += [f"购买 {name}×{n}" for name, n in report['purchases'].items()]
    parts.append(f"任务耗时 {report['seconds'] // 60} 分钟")
    parts += [f"{name} {n} 次" for name, n in report['errors'].items()]
    return ' | '.join(parts)
