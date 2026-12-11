"""羁绊与吉闻祝福。"""
import re
from unicodedata import category, normalize

from maaplus import CONTINUE

from ..emulators import input_mumu_text
from ..navigation import Scene
from ..steps import ANDROID_BACK, controller_job, now, ocr_rows, Outcome, step, wait_for
from ..ui import click
from ..ui.screens.daily.blessing_dialog import (
    BlessingDialogUI, GREETING_AREA, PLACEHOLDER_TEXT, SKIP_TEXT, blessing_dialog_visible,
    focused_blessing_dialog,
)
from ..ui.screens.daily.jiwen import JiwenUI, jiwen_page
from .common import Handler, Status, navigate


GREETING_NOT_APPLIED = f'祝福赠言仍显示「{PLACEHOLDER_TEXT}」，输入未生效'
GREETING_STILL_EMPTY = '上移后的赠言框仍为空，输入未生效'
GREETING_CENTRAL_EMPTY = '中央赠言框仍为空，输入未生效'


def greeting_key(text):
    normalized = ''.join(normalize('NFKC', text).split())
    # OCR can omit punctuation between words or at line breaks.
    return ''.join(char for char in normalized if char.isalnum() or category(char).startswith('S')) or normalized


def greeting_saved(tick, expected):
    if focused_blessing_dialog(tick):
        content = BlessingDialogUI.上移赠言内容
    elif tick.match(BlessingDialogUI.标题) and not tick.match(BlessingDialogUI.赠言占位):
        content = BlessingDialogUI.赠言内容
    else:
        return False
    rows = sorted(ocr_rows(tick.match(content)), key=lambda row: (row[1][1], row[1][0]))
    lines = []
    for text, box in rows:
        if not lines or box[1] - lines[-1][0][1][1] > 12:
            lines.append([])
        lines[-1].append((text, box))
    visible = greeting_key(''.join(text for line in lines for text, _ in sorted(line, key=lambda item: item[1][0])))
    return bool(visible and visible != PLACEHOLDER_TEXT and visible == greeting_key(expected))


def central_greeting_empty(tick):
    return bool(tick.match(BlessingDialogUI.标题) and not tick.match(BlessingDialogUI.赠言占位)
                and not tick.match(BlessingDialogUI.中央赠言深色像素))


def greeting_editor(tick):
    return bool(focused_blessing_dialog(tick) or tick.match(BlessingDialogUI.编辑确认)
                or (tick.match(BlessingDialogUI.中央赠言光标) and central_greeting_empty(tick)))


class BondHandler(Handler):
    """好友 → 吉闻 → 一键祝福 → 填写并核对赠言 → 提交。"""

    def start(self, s, run):
        if click(s.tick, 'bond_dialog', '羁绊提升'):
            yield CONTINUE
        yield from navigate(s, self.navigator, Scene.JIWEN, self.settings.wait_timeout_ms,
                            dismiss=lambda tick: click(tick, 'bond_dialog', '羁绊提升'))
        return self.open_blessing

    def open_blessing(self, s, run):
        if not (yield from self.wait_visible(s, lambda tick: tick.match(JiwenUI.一键祝福), 3_000)):
            result = self.feedback(s.tick)
            if result is None:
                if jiwen_page(s.tick) and not s.tick.match(JiwenUI.当前屏祝福按钮):
                    result = self.finish(Status.SKIPPED, '吉闻页未显示可祝福的好友')
                else:
                    result = self.finish(Status.FAILED, '未识别到吉闻页的「一键祝福」入口')
            return (yield from self.leave(s, result))
        if not s.tick.match(JiwenUI.一键祝福).click():
            return (yield from self.leave(s, self.finish(Status.FAILED, '点击「一键祝福」失败')))
        yield CONTINUE
        if not (yield from self.wait_visible(s, blessing_dialog_visible, 6_000)):
            result = self.feedback(s.tick) or self.finish(Status.FAILED, '点击「一键祝福」后未打开赠言弹窗')
            return (yield from self.leave(s, result))
        return self.edit_blessing

    def edit_blessing(self, s, run):
        text = self.settings.blessing_text.strip()
        if greeting_saved(s.tick, text):
            return self.submit_blessing

        # MaaTouch writes to the Android clipboard and issues Paste. A successful
        # controller job does not tell us whether the focused editor accepted it.
        try:
            reason = yield from self.write_greeting(s, text)
            if reason in (GREETING_NOT_APPLIED, GREETING_STILL_EMPTY, GREETING_CENTRAL_EMPTY):
                self.explain(s, '赠言框仍为空，确认焦点后重试输入一次')
                reason = yield from self.write_greeting(s, text)
        except RuntimeError as error:
            reason = f'编辑祝福赠言失败（{error}）'
            yield CONTINUE
        if reason == GREETING_CENTRAL_EMPTY and central_greeting_empty(s.tick):
            if (yield from self.write_mumu_greeting(s, text)):
                reason = ''
            elif central_greeting_empty(s.tick):
                return self.finish(Status.SKIPPED, '模拟器未能写入祝福赠言，请在当前弹窗手动填写并核对后提交',
                                   manual_input_required=True)
            else:
                reason = '窗口输入后未能核对祝福赠言'
        if reason:
            return (yield from self.leave(s, self.finish(Status.FAILED, reason), dismiss_editor=True))
        self.explain(s, '已在祝福弹窗核对赠言内容')
        return self.submit_blessing

    def write_mumu_greeting(self, s, text):
        def focused_empty(tick):
            return central_greeting_empty(tick) and bool(tick.match(BlessingDialogUI.中央赠言光标))

        if not (yield from wait_for(s, focused_empty, 1_800)):
            return False
        runtime = s.tick.runtime
        controller = getattr(runtime, 'controller', None)
        package = getattr(runtime, 'game_package', '')
        if not input_mumu_text(controller, package, text):
            return False
        yield CONTINUE
        return (yield from self.save_greeting(s, text))

    def write_greeting(self, s, text):
        if not greeting_editor(s.tick):
            if not s.tick.match(BlessingDialogUI.标题) or not s.tick.click_area(GREETING_AREA, post_delay=400):
                return '未能聚焦祝福赠言输入框'
            yield CONTINUE
            editor = yield from wait_for(s, greeting_editor, 2_500)
            if not editor and not s.tick.match(BlessingDialogUI.标题):
                return '点开赠言输入框后未识别到聚焦态或编辑器'
        if focused_blessing_dialog(s.tick) and s.tick.match(BlessingDialogUI.上移赠言深色像素):
            return '' if greeting_saved(s.tick, text) else '聚焦后的赠言框已含有文字，未能核对配置赠言'
        if (s.tick.match(BlessingDialogUI.标题) and not s.tick.match(BlessingDialogUI.赠言占位)
                and s.tick.match(BlessingDialogUI.中央赠言深色像素)):
            return '' if greeting_saved(s.tick, text) else '中央赠言框已含有文字，未能核对配置赠言'

        posted = controller_job(s.tick, 'post_input_text', text)
        yield CONTINUE
        if not posted:
            if central_greeting_empty(s.tick):
                return GREETING_CENTRAL_EMPTY
            return '设备未能输入祝福赠言，当前输入方式可能不支持该文字'

        if (yield from self.save_greeting(s, text)):
            return ''
        if focused_blessing_dialog(s.tick):
            if not s.tick.match(BlessingDialogUI.上移赠言深色像素):
                return GREETING_STILL_EMPTY
            return '上移后的赠言框未显示与配置相符的赠言'
        if s.tick.match(BlessingDialogUI.编辑确认) or not blessing_dialog_visible(s.tick):
            return '未能确认赠言编辑已保存并返回祝福弹窗'
        if s.tick.match(BlessingDialogUI.赠言占位):
            return GREETING_NOT_APPLIED
        if central_greeting_empty(s.tick):
            return GREETING_CENTRAL_EMPTY
        return '祝福弹窗未显示与配置相符的赠言'

    def save_greeting(self, s, text):
        started = now(s.tick)
        saves = 0
        next_save = started
        while now(s.tick) - started <= 4_500:
            confirm = not focused_blessing_dialog(s.tick) and s.tick.match(BlessingDialogUI.编辑确认)
            if not confirm and greeting_saved(s.tick, text):
                return True
            # On some editors the first confirmation dismisses the IME and the
            # following screen has the editor's own confirmation.
            if confirm and saves < 2 and now(s.tick) >= next_save:
                if not confirm.click(post_delay=600):
                    return False
                saves += 1
                next_save = now(s.tick) + 800
            yield CONTINUE
        return False

    def submit_blessing(self, s, run):
        focused = focused_blessing_dialog(s.tick)
        if ((not focused and s.tick.match(BlessingDialogUI.编辑确认))
                or not greeting_saved(s.tick, self.settings.blessing_text)):
            result = self.finish(Status.FAILED, '提交前未确认祝福赠言已保存')
            return (yield from self.leave(s, result, dismiss_editor=True))
        try:
            button = BlessingDialogUI.上移祝福按钮 if focused else BlessingDialogUI.祝福按钮
            submitted = s.tick.match(button).click()
        except RuntimeError:
            submitted = False
        yield CONTINUE
        if submitted:
            return self.settlement
        result = self.finish(Status.FAILED, '未能确认「祝福」按钮点击成功')
        return (yield from self.leave(s, result))

    def settlement(self, s, run):
        try:
            result = yield from self.wait_reward(s)
        except RuntimeError as error:
            result = self.finish(Status.FAILED, f'处理吉闻祝福回执失败（{error}）')
            yield CONTINUE
        return (yield from self.leave(s, result))

    def feedback(self, tick):
        text = tick.match(BlessingDialogUI.提交提示).text
        if text and greeting_key(text) != greeting_key(self.settings.blessing_text):
            return self.finish(Status.SKIPPED if re.search(SKIP_TEXT, text) else Status.FAILED, text)

    def popups(self, s):
        for key in ('羁绊提升', '获得奖励', '截图分享'):
            if click(s.tick, '一键每日', key):
                return key
        return None

    def wait_visible(self, s, visible, timeout):
        started = now(s.tick)
        while now(s.tick) - started <= timeout:
            if visible(s.tick):
                return True
            self.popups(s)
            yield CONTINUE
        return False

    def wait_reward(self, s):
        started = now(s.tick)
        rewarded = False
        returned = False
        dialog_since = None
        while now(s.tick) - started <= 12_000:
            if result := self.feedback(s.tick):
                return result
            outcome = step(s.tick, success=('通用达摩奖励',), failure=(), intermediate=())
            popup = self.popups(s) if outcome is Outcome.NONE else None
            if outcome is not Outcome.NONE or popup:
                started = now(s.tick)
                rewarded = rewarded or outcome is Outcome.SUCCESS or popup == '获得奖励'
                returned = False
                dialog_since = None
            elif blessing_dialog_visible(s.tick):
                if dialog_since is None:
                    dialog_since = now(s.tick)
                if not rewarded and now(s.tick) - dialog_since >= 6_000:
                    return self.rejected_submission(s.tick)
                returned = False
            else:
                dialog_since = None
                visible = jiwen_page(s.tick)
                if visible and returned and (rewarded or now(s.tick) - started >= 2_000):
                    return self.finish(reason='吉闻祝福已提交', rewarded=rewarded)
                returned = visible
            yield CONTINUE
        if rewarded:
            return self.finish(reason='已收到吉闻祝福奖励', rewarded=True)
        if blessing_dialog_visible(s.tick):
            return self.rejected_submission(s.tick)
        return self.finish(Status.FAILED, '点击祝福后未见奖励回执或吉闻页，提交结果未知')

    def rejected_submission(self, tick):
        if tick.match(BlessingDialogUI.赠言占位):
            return self.finish(Status.FAILED, '点击祝福后仍显示赠言占位文字，游戏未确认提交')
        if focused_blessing_dialog(tick) and not tick.match(BlessingDialogUI.上移赠言深色像素):
            return self.finish(Status.FAILED, '点击祝福后赠言框仍为空，游戏未确认提交')
        return self.finish(Status.FAILED, '点击祝福后赠言弹窗仍在，游戏未反馈提交结果')

    def leave(self, s, result, *, dismiss_editor=False):
        if dismiss_editor and not blessing_dialog_visible(s.tick) and s.tick.match(BlessingDialogUI.编辑确认):
            sent = controller_job(s.tick, 'post_click_key', ANDROID_BACK)
            message = '识别到独立编辑器，尝试一次安卓返回键'
            self.explain(s, message if sent else f'{message}（输入失败）', cleanup=True)
            yield CONTINUE
        try:
            # The same graph edge closes abandoned dialogs for other tasks.
            yield from navigate(s, self.navigator, Scene.COURTYARD, timeout=self.settings.wait_timeout_ms,
                                dismiss=lambda tick: click(tick, 'bond_dialog', '羁绊提升'))
        except (RuntimeError, TimeoutError) as error:
            self.explain(s, f'吉闻清理未能返回庭院（{error}）', cleanup=True)
            result.reason += '，清理未能返回庭院'
            result.details.update(returned_to_courtyard=False, cleanup_error=str(error))
        else:
            self.explain(s, '吉闻清理已确认返回庭院', cleanup=True)
        return result
