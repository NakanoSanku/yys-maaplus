"""祈愿、赠片与捐献分别核对人物、库存及资源，每笔提交前记录意图。"""
import re
import unicodedata

from maaplus import CONTINUE

from ..navigation import Scene
from ..persistence import Journal
from ..steps import aligned_text_rows, ocr_rows, stable_reading, unique_text_row
from ..ui.screens.guild.guild import GuildTodoUI
from ..ui.screens.guild.guild_activities import GuildActivitiesUI as UI
from ..ui.screens.guild.guild_activities import requested_labels, wish_tabs_visible
from ..ui.screens.guild.slacking import SlackingUI
from .common import Handler, Status, navigate
from .weekly_boss import game_time


CURRENCIES = {'觉醒材料', '勋章', '勾玉', '魂玉', '金币'}


def number(labels, pattern):
    hits = [int(match[1]) for text, _ in labels if (match := re.fullmatch(pattern, text))]
    return hits[0] if len(hits) == 1 else None


def pending_operation(records):
    return next((key for key, record in records.items()
                 if isinstance(record, dict) and record.get('status') == 'pending'), None)


def donation_quote(lines, currency):
    currency_amount = re.compile(
        rf'(?:确认)?(?:消耗|捐献)?[:×x]?(?:([0-9]{{1,9}}){currency}|{currency}[:×x]?([0-9]{{1,9}}))'
        r'(?:进行捐献)?[。？?]?'
    )
    has_currency = False
    costs = set()
    for text in lines:
        if currency in text:
            has_currency = True
            if text == currency:
                continue
            quote = currency_amount.fullmatch(text)
            if not quote:
                return None
            costs.add(int(quote[1] or quote[2]))
        elif match := re.fullmatch(r'(?:数量|消耗|捐献)[:×x]?([0-9]{1,9})', text):
            costs.add(int(match[1]))
    if has_currency and len(costs) == 1 and (amount := costs.pop()) > 0:
        return amount


def slacking_row(tick):
    title = tick.match(GuildTodoUI.摸鱼行动)
    if not (title and tick.match(GuildTodoUI.活动列表已展开)):
        return None
    y = title.box[1] + title.box[3] / 2
    counts = [int(match[1]) for text, box in ocr_rows(tick.match(GuildTodoUI.摸鱼存储))
              if 21 <= box[1] + box[3] / 2 - y <= 43
              and (match := re.fullmatch(r'本周已存储奖励[（(]([0-8])[/／]8[）)]', text.replace(' ', '')))]
    arrows = [box for box in tick.match(GuildTodoUI.摸鱼箭头).boxes if 21 <= box[1] + box[3] / 2 - y <= 43]
    if len(counts) == len(arrows) == 1:
        return counts[0], arrows[0]
    return None


def slacking_overview(tick):
    if (not tick.match(SlackingUI.活动标题) or not tick.match(SlackingUI.福运御守图标)
            or tick.match(SlackingUI.规则说明)):
        return None
    text = tick.match(SlackingUI.福运御守数量).text
    if text and (match := re.fullmatch(r'(\d{1,2})\s*[/／]\s*14', text)) and int(match[1]) <= 14:
        return {'talismans': int(match[1]), 'talisman_capacity': 14,
                'storage_empty': True if tick.match(SlackingUI.暂无存储) else None}
    return None


def add_requested_labels(tick, field, rows, *labels):
    found = {text for text, _ in rows}
    missing = tuple(label for label in labels if label and label not in found)
    return rows + ocr_rows(tick.match(requested_labels(field, missing))) if missing else rows


def offer(tick, mode, name, scope='', rank=''):
    if mode == 'donation':
        visible = tick.match(UI.捐献标题)
    else:
        visible = wish_tabs_visible(tick) or tick.match(UI.祈愿标题) or (
            mode == 'wish' and tick.match(UI.祈愿选择标题))
    if not visible:
        return None
    rows = add_requested_labels(tick, '清单', ocr_rows(tick.match(UI.清单)), name)
    labels = {text for text, _ in rows}
    if mode == 'wish' and ('今日已祈愿' in labels or tick.match(UI.回执).text == '今日已祈愿'):
        return 'done', (), 0, ''
    if mode == 'gift' and not ({f'当前：{scope}', f'当前:{scope}', f'{scope}祈愿中', f'{scope}（已选）'} & labels):
        box = unique_text_row(rows, scope)
        return ('tab', tuple(box), 0, '') if box else None
    for text, box in rows:
        if text != name:
            continue
        row = aligned_text_rows(rows, box)
        fields = {t for t, _ in row}
        if mode == 'wish' and rank not in fields and f'{rank}（已选）' not in labels:
            continue
        if fields & {'已祈愿', '今日已赠予', '今日已捐献', '已达上限'}:
            return 'done', (), 0, ''
        if mode == 'wish':
            button = unique_text_row(row, '祈愿') or unique_text_row(row, '选择')
            if button:
                return 'open', tuple(button), 0, ''
        else:
            stock = number(row, r'(?:持有|拥有|库存)[：: ]*(\d+)')
            action = ('赠予', '赠送') if mode == 'gift' else ('捐献',)
            button = next((target for label in action if (target := unique_text_row(row, label))), None)
            recipients = [match[1] for t, _ in row if (match := re.fullmatch(r'(?:祈愿者|受赠人)[：:] *(.+)', t))]
            if button and stock is not None and (mode != 'gift' or len(recipients) == 1):
                return 'open', tuple(button), stock, recipients[0] if recipients else ''
    if mode == 'wish':
        for label in ('发起祈愿', '选择式神', rank):
            if label == rank and f'{rank}（已选）' in labels:
                continue
            box = unique_text_row(rows, label)
            if box:
                return 'tab', tuple(box), 0, ''
        if wish_tabs_visible(tick) and (box := tick.match(UI.发布心愿).box):
            return 'tab', tuple(box), 0, ''
    if labels & {'暂无祈愿', '暂无可赠送碎片', '捐献次数已用完'}:
        return 'done', (), 0, ''
    if labels:
        return 'scan', (), 0, tuple(sorted(labels))


def confirmation(tick, mode, name, rank, recipient):
    rows = ocr_rows(tick.match(UI.确认详情))
    title = {'wish': '确认祈愿', 'gift': '确认赠予', 'donation': '确认捐献'}[mode]
    button = unique_text_row(rows, title)
    if button is None and mode == 'gift':
        button = unique_text_row(rows, '确认赠送')
    if not button:
        return None
    rows = add_requested_labels(tick, '确认详情', rows, name, recipient)
    labels = {text for text, _ in rows}
    compact = [''.join(unicodedata.normalize('NFKC', text).split()) for text, _ in rows]
    forbidden = CURRENCIES - {name} if mode == 'donation' else CURRENCIES
    if any(currency in text for text in compact for currency in forbidden):
        return None
    if mode == 'donation':
        amount = donation_quote(compact, name)
        return (amount, tuple(button)) if amount is not None else None
    if name not in labels:
        return None
    if mode == 'wish' and rank not in labels:
        return None
    if mode == 'gift' and not ({recipient, f'受赠人：{recipient}', f'受赠人:{recipient}'} & labels):
        return None
    amount = 0 if mode == 'wish' else number(rows, r'(?:数量|消耗|赠予|捐献)\s*[：:×x]?\s*(\d+)')
    if amount is not None and (mode == 'wish' or amount > 0):
        return amount, tuple(button)


class GuildDailyHandler(Handler):
    def __init__(self, settings, navigator, journal=None):
        super().__init__(settings, navigator)
        self.journal = journal or Journal('guild-daily')

    def start(self, s, run):
        cfg = self.settings
        operations = []
        if cfg.wish_name:
            operations.append(('wish', cfg.wish_name, 0))
        if cfg.gift_scope != 'off':
            operations.extend(('gift', name, 0) for name in cfg.gift_names)
        for resource, cap in (('觉醒材料', cfg.donate_materials), ('勋章', cfg.donate_medals), ('勾玉', cfg.donate_jade)):
            if cap:
                operations.append(('donation', resource, cap))
        if not operations and not cfg.inspect_slacking_rewards:
            return self.finish(Status.SKIPPED, '未配置祈愿、赠片或捐献')
        details = {}
        if cfg.inspect_slacking_rewards:
            details['slacking'] = yield from self.inspect_slacking(s)
            if not operations:
                yield from navigate(s, self.navigator, Scene.COURTYARD, cfg.wait_timeout_ms)
                if details['slacking'].get('talismans') is not None:
                    return self.finish(reason='已核对摸鱼行动的御守和本周储存', **details)
                return self.finish(Status.SKIPPED, '未核对到摸鱼行动的储存详情', **details)
        results = []
        for mode, name, cap in operations:
            records = self.journal.read()
            if (pending := pending_operation(records)) is not None:
                yield from navigate(s, self.navigator, Scene.COURTYARD, cfg.wait_timeout_ms)
                return self.finish(Status.FAILED, f'寮操作「{pending}」提交结果未知，已保留记录', operations=results)
            day = game_time().date().isoformat()
            # A second wish configured later that day cannot submit another wish.
            identity = f'{day}/{mode}/' + ('' if mode == 'wish' else name)
            record = records.get(identity)
            if record:
                results.append(record)
                continue
            target = Scene.GUILD_DONATION if mode == 'donation' else Scene.GUILD_WISH
            yield from navigate(s, self.navigator, target, cfg.wait_timeout_ms)
            result = yield from self.perform(s, mode, name, cap, identity)
            results.append(result)
        yield from navigate(s, self.navigator, Scene.COURTYARD, cfg.wait_timeout_ms)
        return self.finish(reason='寮祈愿、赠片与捐献已核对', operations=results, **details)

    def inspect_slacking(self, s):
        timeout = self.settings.wait_timeout_ms
        yield from navigate(s, self.navigator, Scene.GUILD, timeout)
        row = yield from stable_reading(s, slacking_row, min(timeout, 2600))
        if row is None:
            yield from navigate(s, self.navigator, Scene.MOYU_PANEL, timeout)
            overview = yield from stable_reading(s, slacking_overview, timeout)
            return {'stored': 0 if overview and overview['storage_empty'] else None, **(overview or {})}
        stored, entry = row
        if not s.tick.click_area(entry):
            return {}
        yield CONTINUE
        overview = yield from stable_reading(s, slacking_overview, timeout)
        return {'stored': stored, **(overview or {})}

    def perform(self, s, mode, name, cap, identity):
        cfg = self.settings
        scope = {'off': '', 'friends': '好友', 'guild': '全寮'}[cfg.gift_scope]
        tabs = set()
        pages = set()
        while True:
            state = yield from stable_reading(s, lambda t: offer(t, mode, name, scope, cfg.wish_rarity), cfg.wait_timeout_ms)
            if state is None:
                raise TimeoutError(f'未能辨认「{name}」的列表行')
            status, box, stock, recipient = state
            if status == 'scan':
                if recipient in pages or len(pages) >= 12:
                    return {'action': mode, 'name': name, 'status': 'not_found'}
                pages.add(recipient)
                s.tick.swipe([(750,535),(750,212)],duration=450)
                yield CONTINUE
                continue
            if status != 'tab':
                break
            if box in tabs or len(tabs) >= 4:
                raise RuntimeError(f'「{name}」的筛选页没有变化')
            tabs.add(box)
            s.tick.click_area(box)
            yield CONTINUE
        record = {'action': mode, 'name': name, 'status': status}
        if status == 'done':
            return record
        ceiling = stock - cfg.reserve_shards if mode == 'gift' else min(stock, cap)
        if mode != 'wish' and ceiling < 1:
            return {**record, 'status': 'below_reserve'}
        s.tick.click_area(box)
        yield CONTINUE
        def read_detail(tick):
            return confirmation(tick, mode, name, cfg.wish_rarity, recipient)
        detail = yield from stable_reading(s, read_detail, cfg.wait_timeout_ms)
        if detail is None:
            raise RuntimeError(f'「{name}」确认窗口的名称、范围或数量无法核对')
        amount, button = detail
        for _ in range(min(100, max(0,amount-ceiling))):
            if amount <= ceiling:
                break
            rows = ocr_rows(s.tick.match(UI.确认详情))
            decrease = unique_text_row(rows,'－') or unique_text_row(rows,'-') or unique_text_row(rows,'减少')
            if not decrease:
                break
            s.tick.click_area(decrease)
            yield CONTINUE
            previous = amount
            def decreased(tick):
                value = read_detail(tick)
                return value if value and 0 < value[0] < previous else None
            updated = yield from stable_reading(s, decreased, cfg.wait_timeout_ms)
            if not updated:
                raise RuntimeError(f'「{name}」数量调整后未确认减少')
            amount, button = updated
        if amount > ceiling:
            raise RuntimeError(f'「{name}」消耗 {amount} 超出允许数量 {ceiling}')
        record.update(status='pending', quantity=amount)
        if recipient:
            record['recipient'] = recipient
        data = self.journal.read()
        if (pending := pending_operation(data)) is not None:
            raise RuntimeError(f'寮操作「{pending}」提交结果待核对')
        if not identity.startswith(f'{game_time().date().isoformat()}/'):
            raise RuntimeError('寮操作等待跨日后重新核对')
        data[identity] = record
        self.journal.write(data)
        if not s.tick.click_area(button):
            raise RuntimeError(f'「{name}」未确认点击提交，已保留记录')
        yield CONTINUE
        receipts = {'wish': ('祈愿成功', '今日已祈愿'), 'gift': ('赠予成功', '赠送成功'), 'donation': ('捐献成功',)}[mode]
        if not (yield from stable_reading(s, lambda t: True if t.match(UI.回执).text in receipts else None, cfg.wait_timeout_ms)):
            raise TimeoutError(f'「{name}」已提交，未见成功回执，保留记录以免重复')
        record['status'] = 'confirmed'
        data[identity] = record
        self.journal.write(data)
        self.explain(s, f'「{name}」已确认', **record)
        return record
