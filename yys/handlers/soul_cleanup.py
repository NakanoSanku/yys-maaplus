"""御魂喂食、奉纳与按主副属性预检弃置。"""
import re
from dataclasses import dataclass

from maaplus import CONTINUE, DONE

from ..navigation import Scene
from ..persistence import Journal
from ..settings.daily import SOUL_FILTER_POSITIONS
from ..soul_capacity import SOUL_DROPS, CapacityLedger, read_capacity
from ..soul_scoring import STATS, stat_label, stat_row, strong_six_star
from ..steps import ocr_rows, stable_reading, wait_for
from ..ui import click, locator
from ..ui.screens.inventory.soul_full_dialog import FullInventoryUI
from ..ui.screens.inventory.soul_inventory import SoulAuditUI, SoulNativeUI
from .common import Handler, Status, navigate
from .exploration import GluttonFeed, GluttonStage
from .soul_native import (
    FILTER_AREAS,
    checked_offer_cards,
    filter_state,
    has_protected_souls,
    named_scheme,
    native_grid,
    offer_area,
    offer_candidates,
    offer_preview,
    offer_scene,
    same_grid,
    unselected_offer_card,
)


@dataclass(frozen=True)
class Soul:
    name: str
    stars: int
    locked: bool
    discarded: bool
    main: str
    sub: tuple[str, ...]
    in_plan: bool | None = None


def read_soul(text):
    """Parse explicit item state; unknown plan membership cannot authorize a write."""
    match = re.fullmatch(r'(?:御魂[：:]\s*)?([^:：\s]+)\s+([1-6])\s*星\s+(已锁定|未锁定)\s+(已弃置|未弃置)'
                         r'(?:\s+(方案中|方案外|未纳入方案))?'
                         r'(?:\s+主属性[：:]\s*([^,，;；]+?))?(?:\s+副属性[：:]\s*(.+))?', text.strip())
    if match:
        attrs = tuple(re.split(r'\s*[、，,；;]\s*|\s+(?=[\u3400-\u9fff])', match[7].strip())) if match[7] else ()
        in_plan = match[5] == '方案中' if match[5] else None
        if '方案中' in text:
            in_plan = True
        return Soul(match[1], int(match[2]), match[3] == '已锁定', match[4] == '已弃置', match[6] or '', attrs, in_plan)


def eligible(soul, config):
    if (not soul or soul.locked is not False or soul.in_plan is not False
            or type(soul.stars) is not int or not 1 <= soul.stars <= 6 or type(soul.discarded) is not bool
            or soul.stars > config.max_stars):
        return False
    main = cleanup_stat_name(soul.main)
    substats = tuple(cleanup_stat_name(attr) for attr in soul.sub)
    if soul.stars == 6:
        if (main not in STATS or not substats or len(set(substats)) != len(substats)
                or any(name not in STATS for name in substats)
                or strong_six_star(6, None, main, substats)):
            return False
    if config.mode == 'discard' and soul.discarded:
        return False
    return ((not config.main_stats or main in {cleanup_stat_name(name) for name in config.main_stats})
            and (not config.sub_stats or bool(substats) and set(substats) <= {cleanup_stat_name(name) for name in config.sub_stats}))


def cleanup_stat_name(text):
    row = stat_row(text)
    return row[0] if row else stat_label(text)


def count_selected(tick):
    text = tick.match(SoulAuditUI.选中统计).text or ''
    m = re.fullmatch(r'(?:已选中|已选择|共选择)[:：\s]*([0-9]{1,3})\s*(?:件|个)(?:御魂)?', text)
    return int(m[1]) if m else None


def selected(tick, config):
    count = count_selected(tick)
    rows = ocr_rows(tick.match(SoulAuditUI.已选详情))
    if any(re.search(r'[1-6]\s*星', text) and read_soul(text) is None for text, _ in rows):
        return None
    souls = [soul for text, _ in rows if (soul := read_soul(text))]
    if count and count <= config.max_items and len(souls) == count and all(eligible(soul, config) for soul in souls):
        return tuple(souls)


def listed(tick):
    rows = ocr_rows(tick.match(SoulAuditUI.列表))
    return tuple((soul, tuple(box)) for text, box in rows if (soul := read_soul(text)))


RECEIPTS = {'feed': ('喂食成功', '进食成功'), 'offer': ('奉纳奖励', '奉纳成功'), 'discard': ('已标记弃置', '弃置成功')}


def cleanup_receipt(tick, mode):
    if mode == 'offer' and tick.match(locator('reward_dialog', '奉纳奖励')):
        return 'offer_reward'
    if mode == 'offer' and tick.match(locator('soul_inventory', '奉纳神赐')):
        return 'offer_gift'
    label = tick.match(SoulAuditUI.清理回执).text
    return label if label in RECEIPTS[mode] else None


class SoulCleanupHandler(Handler):
    preemptive = None

    def __init__(self, settings, navigator):
        super().__init__(settings, navigator)
        self.intents = Journal('soul_cleanup')

    def begin_write(self, batch, before):
        payload = {'mode': self.settings.mode, 'count': len(batch),
                   'candidates': [soul.name for soul in batch]}
        if self.settings.batch_mode == 'native':
            payload['fingerprints'] = [soul.fingerprint for soul in batch]
        if before:
            payload['inventory_before'] = f'{before.current}/{before.maximum}'
        record = self.intents.read()
        if record.get('pending'):
            raise RuntimeError('上次御魂整理待核对，已保留写前记录')
        self.intents.write({**record, 'pending': payload})

    def finish_write(self, receipt):
        record = self.intents.read()
        pending = record.pop('pending')
        self.intents.write({**record, 'last_completed': {**pending, 'receipt': receipt}})

    def observe_capacity(self, s):
        value = yield from stable_reading(s, read_capacity, self.settings.wait_timeout_ms)
        if value is not None:
            CapacityLedger().observe(value)
        return value

    def native(self, s, run):
        result = yield from self.organize_native(s, run)
        yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
        return result

    def organize_native(self, s, run):
        cfg = self.settings
        timeout = cfg.wait_timeout_ms
        if not s.tick.match(SoulNativeUI.待整理已选):
            return self.finish(Status.SKIPPED, '未确认御魂整理的待整理页', cleared=False)
        if cfg.native_scheme:
            return (yield from self.preview_scheme(s))
        if s.tick.match(SoulNativeUI.方案已选) and s.tick.match(SoulNativeUI.筛选标签):
            s.tick.match(SoulNativeUI.筛选标签).click()
            yield CONTINUE
        initial = yield from stable_reading(s, filter_state, timeout)
        if initial is None or not s.tick.match(SoulNativeUI.全选未勾) or s.tick.match(SoulNativeUI.格内勾选):
            return self.finish(Status.SKIPPED, '未确认筛选面板和未选中状态', cleared=False)
        requested = frozenset(cfg.native_filters)
        active = initial
        for label in FILTER_AREAS:
            if (label in active) == (label in requested):
                continue
            s.tick.click_area(FILTER_AREAS[label])
            yield CONTINUE
            expected = active ^ {label}
            current = yield from stable_reading(
                s, lambda tick, wanted=expected: wanted if filter_state(tick) == wanted else None, timeout,
            )
            if current != expected:
                return self.finish(Status.SKIPPED, f'未确认原生筛选「{label}」变更', cleared=False)
            active = current
        if s.tick.match(SoulNativeUI.无匹配御魂):
            return self.finish(Status.SKIPPED, '原生筛选没有符合条件的御魂', dry_run=cfg.dry_run,
                               filters=sorted(active), candidates=[], cleared=False)
        return (yield from self.native_preview(s, run, active, filter_state))

    def preview_scheme(self, s):
        cfg = self.settings
        timeout = cfg.wait_timeout_ms
        if not s.tick.match(SoulNativeUI.方案已选) and s.tick.match(SoulNativeUI.方案标签):
            s.tick.match(SoulNativeUI.方案标签).click()
            yield CONTINUE
        count = yield from stable_reading(s, lambda tick: named_scheme(tick, cfg.native_scheme), timeout)
        if count is None:
            reason = '未确认同名游戏内方案及件数'
        elif count > cfg.max_items:
            reason = '游戏内方案件数超过配置上限'
        elif count > 12:
            reason = '游戏内方案超过完整一屏，需逐件核对'
        else:
            reason = '已读取游戏内方案，未确认应用后的候选身份'
        return self.finish(Status.SKIPPED, reason, dry_run=cfg.dry_run, scheme=cfg.native_scheme,
                           candidate_count=count, cleared=False)

    def native_preview(self, s, run, active, read_filters):
        cfg = self.settings
        timeout = cfg.wait_timeout_ms
        def skip(reason, **details):
            return self.finish(Status.SKIPPED, reason, dry_run=cfg.dry_run,
                               filters=sorted(active), cleared=False, **details)

        batch = yield from stable_reading(s, lambda tick: native_grid(tick, checked=False)
                                       if read_filters(tick) == active else None, timeout)
        if not batch:
            reason = ('候选中存在锁定或方案中的御魂' if has_protected_souls(s.tick) else
                      '未核对到完整一屏候选及其星级')
            return skip(reason)
        stars = {int(label[0]) for label in active if re.fullmatch(r'[1-6]星', label)}
        if (len(batch) > cfg.max_items or not stars or any(soul.stars not in stars for soul in batch)
                or any(soul.stars > cfg.max_stars for soul in batch)
                or cfg.main_stats or cfg.sub_stats):
            return skip('候选不符合件数、星级或属性限制', candidate_count=len(batch))
        s.tick.match(SoulNativeUI.全选未勾).click()
        yield CONTINUE

        def verified_preview(tick):
            if read_filters(tick) == active and same_grid(batch, native_grid(tick, checked=True)):
                return True
            return None

        confirmed = yield from stable_reading(s, verified_preview, timeout)
        if not confirmed or cfg.dry_run or cfg.mode != 'discard':
            yield from self.clear_native_selection(s)
            if not confirmed:
                return skip('原生全选后的候选件数或身份不一致，已撤销选择')
            if cfg.dry_run:
                return skip('已核对原生筛选及全选预览', previewed=True, candidate_count=len(batch),
                            candidates=[soul.name for soul in batch])
            return skip('未确认候选能够原样转入奉纳或贪吃鬼')

        action = s.tick.match(SoulNativeUI.原生弃置可按)
        if not action:
            yield from self.clear_native_selection(s)
            return skip('未核对到启用的原生弃置按钮')
        self.begin_write(batch, run.capacity_before)
        if not action.click():
            raise RuntimeError('未确认提交原生弃置，保留待核对账本')
        yield CONTINUE
        discard_confirm = locator('soul_discard_confirm', '弃置确定')

        def discard_result(tick):
            if receipt := cleanup_receipt(tick, 'discard'):
                return receipt, None
            confirm = tick.match(discard_confirm)
            if confirm and same_grid(batch, native_grid(tick, checked=True)):
                return '', tuple(confirm.box)

        observed = yield from stable_reading(s, discard_result, timeout)
        receipt, final = observed or (None, None)
        if final:
            if not s.tick.click_area(final):
                raise RuntimeError('未确认原生弃置弹窗点击，保留待核对账本')
            yield CONTINUE
            receipt = yield from stable_reading(s, lambda tick: cleanup_receipt(tick, 'discard'), timeout)
        if receipt is None:
            raise RuntimeError('未确认原生弃置成功，保留待核对账本')
        self.finish_write(receipt)
        if s.tick.match(SoulAuditUI.回执关闭):
            s.tick.match(SoulAuditUI.回执关闭).click()
            yield CONTINUE
        return self.finish(reason='已核对原生御魂弃置回执', count=len(batch), cleared=False)

    def clear_native_selection(self, s):
        timeout = self.settings.wait_timeout_ms
        if s.tick.match(SoulNativeUI.全选已勾):
            s.tick.match(SoulNativeUI.全选已勾).click()
            yield CONTINUE
        if not (yield from stable_reading(s, lambda tick: True if tick.match(SoulNativeUI.全选未勾)
                                         and not tick.match(SoulNativeUI.格内勾选) else None, timeout)):
            raise RuntimeError('未确认原生全选已撤销，请在游戏内核对')

    def native_offer(self, s, run):
        result = yield from self.offer_native(s, run)
        yield from navigate(s, self.navigator, Scene.COURTYARD, self.settings.wait_timeout_ms)
        return result

    def offer_native(self, s, run):
        cfg = self.settings
        timeout = cfg.wait_timeout_ms
        positions = set(cfg.native_filters).intersection(SOUL_FILTER_POSITIONS)
        if cfg.main_stats or cfg.sub_stats:
            return self.finish(Status.SKIPPED, '奉纳材料尚未核对配置的主副属性', cleared=False)
        if not offer_scene(s.tick):
            tab = yield from stable_reading(s, lambda tick: tick.match(SoulNativeUI.奉纳弃置页签).box
                                            if tick.match(SoulNativeUI.奉纳已选) else None, timeout)
            if not tab or not s.tick.click_area(tab):
                return self.finish(Status.SKIPPED, '未确认奉纳的已弃置页签', cleared=False)
            yield CONTINUE
            if not (yield from stable_reading(s, lambda tick: True if offer_scene(tick) else None, timeout)):
                return self.finish(Status.SKIPPED, '未确认奉纳切换至已弃置', cleared=False)
        before = run.capacity_before or (yield from self.observe_capacity(s))
        batch = yield from stable_reading(s, lambda tick: offer_candidates(tick, cfg), timeout)
        if before is None or not batch:
            return self.finish(Status.SKIPPED, '没有核对到可奉纳的已弃置候选和实时库容', cleared=False)
        selected_batch, previews = [], []
        verified = True
        for soul in batch:
            if len(selected_batch) >= cfg.max_items:
                break
            indices = {item.position for item in selected_batch}
            action = yield from stable_reading(
                s, lambda tick, candidate=soul, chosen=indices: unselected_offer_card(tick, candidate, chosen), timeout,
            )
            if not action or not s.tick.click_area(action):
                verified = False
                break
            selected_batch.append(soul)
            yield CONTINUE
            detail = yield from stable_reading(s, lambda tick: offer_preview(tick, selected_batch), timeout)
            if not detail:
                verified = False
                break
            if positions and detail[1] not in positions:
                if not s.tick.click_area(offer_area(soul.position)):
                    raise RuntimeError('未确认已取消号位不符的奉纳候选')
                yield CONTINUE
                if not (yield from wait_for(s, lambda tick: checked_offer_cards(tick) == indices, timeout)):
                    raise RuntimeError('未确认已取消号位不符的奉纳候选')
                selected_batch.pop()
                continue
            previews.append(detail)
        if not verified or not selected_batch or cfg.dry_run:
            yield from self.clear_native_offer(s, selected_batch)
            reason = '已核对已弃置材料的奉纳预览' if verified and selected_batch else '奉纳候选件数、身份或属性未通过核对'
            return self.finish(Status.SKIPPED, reason, dry_run=cfg.dry_run, candidates=[name for name, _ in previews], cleared=False)
        batch = selected_batch
        ready = yield from stable_reading(s, lambda tick: tick.match(SoulNativeUI.原生奉纳可按).box
                                        if offer_preview(tick, batch) == previews[-1] else None, timeout)
        if not ready:
            yield from self.clear_native_offer(s, selected_batch)
            return self.finish(Status.SKIPPED, '奉纳提交前未核对到同一批候选', cleared=False)
        self.begin_write(batch, before)
        if not s.tick.click_area(ready):
            raise RuntimeError('未确认提交奉纳，保留待核对账本')
        yield CONTINUE
        receipt = yield from stable_reading(s, lambda tick: cleanup_receipt(tick, 'offer') or
                                           ('capacity' if self.offer_capacity_receipt(tick, before, len(batch)) else None), timeout)
        if receipt is None:
            raise RuntimeError('未确认奉纳回执，保留御魂待核对记录')
        if receipt == 'offer_reward':
            click(s.tick, '清理御魂', '奉纳奖励')
            yield CONTINUE
        elif receipt == 'offer_gift':
            click(s.tick, 'soul_inventory', '奉纳神赐')
            yield CONTINUE
        after = yield from stable_reading(s, lambda tick: self.offer_capacity_receipt(tick, before, len(batch)), timeout)
        if after is None:
            raise RuntimeError('未确认御魂实时库容按奉纳数量减少，保留待核对记录')
        CapacityLedger().observe(after)
        self.finish_write(receipt)
        remaining = run.capacity_before is None or (
            after.current + self.preemptive[1] * SOUL_DROPS[self.preemptive[2]] < after.maximum)
        return self.finish(reason='已核对原生奉纳与实际腾出的库容', count=len(batch),
                           cleared=True, capacity_checked=remaining)

    @staticmethod
    def offer_capacity_receipt(tick, before, count):
        if offer_scene(tick) and tick.match(SoulNativeUI.奉纳零件) and checked_offer_cards(tick) == set():
            after = read_capacity(tick)
            if after is not None and after.maximum == before.maximum and after.current == before.current - count:
                return after
        return None

    def clear_native_offer(self, s, batch):
        timeout = self.settings.wait_timeout_ms
        for item in reversed(batch):
            current = checked_offer_cards(s.tick)
            if current is None:
                raise RuntimeError('无法核对奉纳已选状态，请在游戏内检查')
            if item.position in current:
                s.tick.click_area(offer_area(item.position))
                yield CONTINUE
                expected = current - {item.position}
                if not (yield from wait_for(s, lambda tick, wanted=expected: checked_offer_cards(tick) == wanted, timeout)):
                    raise RuntimeError('未确认候选已从奉纳预览中撤销')
        if not (yield from stable_reading(s, lambda tick: True if checked_offer_cards(tick) == set()
                                         and tick.match(SoulNativeUI.奉纳零件) else None, timeout)):
            raise RuntimeError('未确认奉纳预览清零，请在游戏内检查')

    def start(self, s, run):
        cfg = self.settings
        timeout = cfg.wait_timeout_ms
        run.capacity_before = None
        if not cfg.dry_run and self.intents.read().get('pending'):
            return self.finish(Status.FAILED, '上次御魂整理待核对，已保留写前记录', cleared=False)
        if self.preemptive is not None:
            scene = self.navigator.detect(s.tick)
            if scene not in (Scene.COURTYARD, Scene.EXPLORE, Scene.SOUL_SELECTION, Scene.SOLO, Scene.SOUGENBI,
                             Scene.ROSTER, Scene.SOUL_INVENTORY, Scene.SOUL_CLEANUP, Scene.SOUL_OFFER, Scene.TEAM_SELECT,
                             Scene.CONTRACT_SELECT):
                return self.finish(Status.SKIPPED, '未确认可离开当前页面进行御魂库容核对', cleared=False)
            yield from navigate(s, self.navigator, Scene.SOUL_INVENTORY, timeout)
            before = yield from self.observe_capacity(s)
            if before is None:
                yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
                return self.finish(Status.FAILED, '未确认实时御魂库容', cleared=False)
            threshold, rounds, task = self.preemptive
            if before.current + rounds * SOUL_DROPS[task] < before.maximum * threshold:
                yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
                return self.finish(Status.SKIPPED, '实时御魂库容满足下一批', capacity_checked=True, cleared=False)
            run.capacity_before = before
        if s.tick.match(locator('单人挑战', '御魂满')):
            action = yield from stable_reading(s, lambda tick: tick.match(FullInventoryUI.前往整理).box, timeout)
            if not action:
                raise RuntimeError('御魂已满，未识别到弹窗的整理入口')
            s.tick.click_area(action)
            yield CONTINUE
        if cfg.batch_mode == 'native' and cfg.mode == 'offer' and not cfg.native_scheme:
            yield from navigate(s, self.navigator, Scene.SOUL_OFFER, timeout)
            return self.native_offer
        yield from navigate(s, self.navigator, Scene.SOUL_CLEANUP, timeout)
        if cfg.batch_mode == 'native':
            return self.native
        return self.feed if self.settings.mode == 'feed' else self.inventory

    def feed(self, s, run):
        cfg = self.settings
        previous = None
        authorized = None
        def authorize(tick, button):
            nonlocal previous, authorized
            batch = selected(tick, cfg)
            ready = bool(batch and previous == (button, batch))
            previous = button, batch
            if button == '立即进食' and ready:
                authorized = batch
                self.begin_write(batch, run.capacity_before)
            return bool(ready and batch == authorized)
        flow = GluttonFeed(cfg.wait_timeout_ms, authorize=authorize)
        saw_receipt = False
        while True:
            if cfg.dry_run and flow.stage is GluttonStage.FEED:
                batch = yield from stable_reading(s, lambda tick: selected(tick, cfg), cfg.wait_timeout_ms)
                yield from navigate(s, self.navigator, Scene.COURTYARD, cfg.wait_timeout_ms)
                return self.finish(Status.SKIPPED, '贪吃鬼喂食预检', dry_run=True, candidates=[s.name for s in batch or ()],
                                   cleared=False)
            if flow.stage is GluttonStage.SAVE and cleanup_receipt(s.tick, 'feed'):
                if not saw_receipt:
                    self.finish_write(cleanup_receipt(s.tick, 'feed'))
                    saw_receipt = True
                if not s.tick.match(locator('清理御魂', '小屋确定')) and s.tick.match(SoulAuditUI.回执关闭):
                    s.tick.match(SoulAuditUI.回执关闭).click()
                    yield CONTINUE
                    if not (yield from wait_for(s, lambda tick: not cleanup_receipt(tick, 'feed'), cfg.wait_timeout_ms)):
                        raise RuntimeError('贪吃鬼回执关闭后未返回小屋')
                    continue
            step = flow(s.tick)
            if step is DONE:
                break
            yield CONTINUE
        yield from navigate(s, self.navigator, Scene.COURTYARD, cfg.wait_timeout_ms)
        if not saw_receipt:
            return self.finish(Status.FAILED, '未见贪吃鬼喂食成功回执', cleared=False)
        return self.finish(reason='已核对贪吃鬼喂食回执', count=len(authorized), cleared=True)

    def inventory(self, s, run):
        cfg = self.settings
        timeout = cfg.wait_timeout_ms
        if not listed(s.tick) and s.tick.match(locator('soul_inventory', '进入奉纳')):
            s.tick.match(locator('soul_inventory', '进入奉纳')).click()
            yield CONTINUE
        processed = []
        while len(processed) < cfg.max_items:
            current = yield from stable_reading(s, lambda tick: listed(tick) or
                (() if tick.match(locator('soul_inventory', '已弃置界面')) else None), timeout)
            if current is None:
                raise RuntimeError('未识别御魂星级、锁定与弃置状态')
            candidates = [(soul, box) for soul, box in current if eligible(soul, cfg)]
            if cfg.dry_run or not candidates:
                if cfg.dry_run:
                    yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
                    return self.finish(Status.SKIPPED, '已预检当前御魂', dry_run=True,
                                       candidates=[soul.name for soul, _ in candidates[:cfg.max_items]], cleared=False)
                break
            before = count_selected(s.tick)
            if before != 0 and not (before is None and s.tick.match(locator('soul_inventory', '奉纳零御魂'))):
                raise RuntimeError('本次整理开始前已有选中御魂')
            soul, box = candidates[0]
            s.tick.click_area(box)
            yield CONTINUE
            expected = (soul,)
            if (yield from stable_reading(s, lambda tick: selected(tick, cfg), timeout)) != expected:
                raise RuntimeError('御魂详情与预检身份不一致')
            action = SoulAuditUI.弃置按钮 if cfg.mode == 'discard' else locator('soul_inventory', '奉纳')
            button = s.tick.match(action)
            if not button:
                raise RuntimeError('未确认所选御魂的整理操作')
            self.begin_write(expected, run.capacity_before)
            button.click()
            yield CONTINUE
            confirm = locator('soul_discard_confirm', '弃置确定') if cfg.mode == 'discard' else locator('soul_offer_confirm', '确定')
            def confirm_one(tick, marker=confirm, candidate=expected):
                return tick.match(marker).box if selected(tick, cfg) == candidate else None
            final = yield from stable_reading(s, confirm_one, timeout)
            if not final:
                raise RuntimeError('整理确认框未核对到同一件符合规则的御魂')
            s.tick.click_area(final)
            yield CONTINUE
            if not (yield from wait_for(s, lambda tick: cleanup_receipt(tick, cfg.mode), timeout)):
                raise RuntimeError('御魂整理提交后未见成功回执')
            self.finish_write(cleanup_receipt(s.tick, cfg.mode))
            processed.append(soul.name)
            if cleanup_receipt(s.tick, cfg.mode) == 'offer_reward':
                click(s.tick, '清理御魂', '奉纳奖励')
                yield CONTINUE
            elif cleanup_receipt(s.tick, cfg.mode) == 'offer_gift':
                click(s.tick, 'soul_inventory', '奉纳神赐')
                yield CONTINUE
            elif s.tick.match(SoulAuditUI.回执关闭):
                s.tick.match(SoulAuditUI.回执关闭).click()
                yield CONTINUE
            if not (yield from wait_for(s, lambda tick: not cleanup_receipt(tick, cfg.mode), timeout)):
                raise RuntimeError('整理回执持续显示，停止后续处理')
        yield from navigate(s, self.navigator, Scene.COURTYARD, timeout)
        cleared = bool(processed) and cfg.mode == 'offer'
        return self.finish(Status.COMPLETED if processed else Status.SKIPPED, '御魂整理已结束', processed=processed, cleared=cleared)
