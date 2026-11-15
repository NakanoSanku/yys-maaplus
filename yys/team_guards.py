"""Task-scoped social dialogs, installed globally; UNVERIFIED live markers."""
from maaplus import GuardResult
from .ui import any_hit, click, click_any
from .steps.common import now


def social_policy(tick, settings):
    name = tick.context.task_name
    if name == '组队战斗':
        return settings.team, '副本组队', settings.team.role == 'leader'
    if name == '契灵':
        return settings.qiling, '契灵', settings.qiling.mode == 'leader'
    return None


def team_dialog_guard(tick, settings):
    policy = social_policy(tick, settings)
    pending = tick.state.get('team_confirm_until', 0) > now(tick)
    if policy is None or (tick.state.get('battle_phase') == 'BATTLE'
                         and not tick.state.get('default_invite_visible') and not pending):
        return GuardResult.IGNORE
    config, group, leader = policy
    if group == '副本组队':
        invite_keys = ('御魂邀请', '御魂邀请1', '觉醒邀请', '日轮邀请', '永生之海邀请')
        confirm = any_hit(tick, group, ('组队确认',)) and (pending or any_hit(tick, group, ('默认邀请', '不再提醒')))
    else:
        invite_keys = ('契灵邀请', '契灵邀请1')
        confirm = any_hit(tick, group, ('不再提醒1', '不再提醒2'))
    invitation = any_hit(tick, group, invite_keys)
    if confirm:
        allowed = config.auto_invite if leader else config.accept_invites
        if not allowed or tick.state.get('team_finishing'):
            # No source-backed refusal control exists for this modal. Never guess.
            return GuardResult.ABORT
        if group == '契灵':
            click_any(tick, group, ('不再提醒1', '不再提醒2'))
        elif click(tick, group, '不再提醒'):
            tick.state['team_confirm_until'] = now(tick) + 5000
        else:
            click(tick, group, '组队确认')
            tick.state.pop('team_confirm_until', None)
        return GuardResult.HANDLED
    if invitation:
        if not config.accept_invites or tick.state.get('team_finishing'):
            return GuardResult.ABORT
        click_any(tick, group, ('自动接受邀请', '自动接受邀请1', '接受邀请1', '接受邀请2'))
        tick.state['team_confirm_until'] = now(tick) + 5000
        return GuardResult.HANDLED
    if tick.state.get('default_invite_visible'):
        return GuardResult.ABORT
    return GuardResult.IGNORE
