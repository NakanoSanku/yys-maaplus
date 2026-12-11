"""Verify invitation ownership on the visible card before making a social input."""
from dataclasses import dataclass, field
import re

from .steps import boxes, InputGate, now, ocr_rows, unique_text_row
from .ui import locator
from .ui.screens.team.team_friend_invite import RecentFriendsUI
from .ui.screens.team.team_invitation_dialog import InvitationSenderUI


def trusted_sender(tick, names, buttons, badges):
    if len(buttons) != 1 or not badges:
        return None
    button = buttons[0]
    by = button[1] + button[3] / 2
    if any(abs(b[1] + b[3] / 2 - by) > 90 for b in badges):
        return None  # Multiple invitation cards cannot share an acceptance button.
    senders = []
    for text, box in ocr_rows(tick.match(InvitationSenderUI.邀请来源)):
        if abs(box[1] + box[3] / 2 - by) > 90:
            continue
        source = re.fullmatch(r'(?:邀请人[：:]\s*(.+)|(.+?)\s*邀请(?:你|您)(?:加入|组队|参与|挑战).*)', text.strip())
        if source:
            senders.append(next(group for group in source.groups() if group is not None).strip())
    if not senders:
        rows = [(text.strip(),box) for text,box in ocr_rows(tick.match(InvitationSenderUI.卡片文字))
                if abs(box[1] + box[3] / 2 - by) <= 90]
        for i,(text,box) in enumerate(rows):
            if re.fullmatch(r'邀请人[：:]?',text) or re.fullmatch(r'邀请[你您](?:加入|组队|参与|挑战).*',text):
                nearby = [name for j,(name,area) in enumerate(rows) if i != j and name
                    and name not in ('接受','拒绝','组队邀请','取消')
                    and not re.search(r'邀请|副本|挑战|人数', name)
                    and abs(area[1]-box[1]) <= max(area[3],box[3])*1.8 and abs(area[0]-box[0]) <= 145]
                if len(nearby) == 1 and nearby[0] in names:
                    senders.extend(nearby)
    return senders[0] if len(senders) == 1 and senders[0] in names else None


def accept_trusted(tick, config, group, invite_keys):
    buttons = tuple(dict.fromkeys(box for name in ('接受邀请1', '接受邀请2')
                                  for box in boxes(tick.match(locator(group, name)))))
    badges = tuple(box for name in invite_keys for box in boxes(tick.match(locator(group, name))))
    sender = trusted_sender(tick, config.trusted_friends, buttons, badges)
    gate = tick.state.setdefault('trusted_invite_input', InputGate())
    if sender is None:
        gate.previous = None
    elif not tick.state.get('trusted_invite_accepted') and gate.target(tick, sender, buttons[0]):
        tick.state['trusted_invite_accepted'] = sender
        return True
    return False


@dataclass
class FriendInvitation:
    gate: InputGate = field(default_factory=InputGate)
    selected: str = ''
    opened: bool = False
    sent: dict = field(default_factory=dict)
    swipes: int = 0
    tabs: set = field(default_factory=set)
    next_swipe: float = 0

    def step(self, tick, config, *, qiling=False, panel=False):
        if not config.trusted_friends or not (config.auto_invite or config.invite_friends):
            return False
        cooldown = max(1000, getattr(config, 'teammate_wait_seconds', 60) * 1000)
        if not panel:
            self.selected = ''
            targets = (('qiling_team_room', '点击加号'),) if qiling else (
                ('team_room', '第一队友空位'), ('team_room', '第二队友空位'))
            if not qiling and config.size == 2:
                targets = targets[:1]
            for group, key in targets:
                if tick.match(locator(group, key)):
                    can_invite = any(now(tick) >= self.sent.get(n, -cooldown) + cooldown for n in config.trusted_friends)
                    if can_invite and self.gate.click(tick, group, key):
                        self.opened = True
                        self.swipes = 0
                        self.tabs.clear()
                    return True
            return False
        if not self.opened:
            return False
        rows = ocr_rows(tick.match(RecentFriendsUI.好友名单)) or ocr_rows(tick.match(RecentFriendsUI.昵称))
        names = [self.selected] if self.selected else config.trusted_friends
        checks = boxes(tick.match(locator('team_friend_invite', '组队对勾')))
        for name in names:
            matches = [box for text, box in rows if text == name]
            if len(matches) != 1 or now(tick) < self.sent.get(name, -cooldown) + cooldown:
                continue
            row = matches[0]
            if not self.selected:
                if not checks and self.gate.target(tick, ('friend', name), row):
                    self.selected = name
            elif len(checks) == 1:
                # Two recent-friend cards share a row. Require the check on the selected card.
                cx = checks[0][0] + checks[0][2] / 2
                nx = row[0] + row[2] / 2
                if (cx < 640) != (nx < 640) or abs(checks[0][1] - row[1]) > 92:
                    return True
                action = ('qiling_friend_invite', '邀请') if qiling else ('team_friend_invite', '组队邀请')
                if self.gate.click(tick, *action):
                    self.sent[name] = now(tick)
                    tick.state.setdefault('team_invited_nicknames', set()).add(name)
                    self.selected = ''
                    self.opened = False
            break
        else:
            if self.selected or checks or now(tick) < self.next_swipe:
                return True
            if self.swipes < 4 and rows:
                tick.swipe([(620,474),(620,218)], duration=450)
                self.swipes += 1
                self.next_swipe = now(tick) + 1300
            else:
                headings = ocr_rows(tick.match(RecentFriendsUI.邀请页签))
                for tab in ('好友','最近','寮友'):
                    box = unique_text_row(headings,tab)
                    if box and tab not in self.tabs:
                        if self.gate.target(tick, ('好友页签',tab), box):
                            self.tabs.add(tab)
                            self.swipes = 0
                        break
        return True
