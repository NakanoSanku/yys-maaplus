"""Resolve configured game channels without selecting an account or contacting a device."""

import re


NETEASE = 'netease'
TENCENT = 'tencent_yingyongbao'
CHANNELS = frozenset(('auto', NETEASE, TENCENT))
EXPLICIT_CHANNELS = CHANNELS - {'auto'}
_LABELS = {NETEASE: ('网易官服', '官服', '网易账号', '网易通行证'), TENCENT: ('腾讯应用宝', '应用宝', '腾讯渠道')}
_NETEASE_PACKAGE = re.compile(r'com\.netease\.onmyoji[\w.]*')
_TENCENT_PACKAGE = 'com.tencent.tmgp.yys.zqb'
GAME_PACKAGE = re.compile(_NETEASE_PACKAGE.pattern + '|' + re.escape(_TENCENT_PACKAGE))


def package_channel(package):
    if package == _TENCENT_PACKAGE:
        return TENCENT
    if _NETEASE_PACKAGE.fullmatch(package or ''):
        return NETEASE
    return 'auto'


def configured_channel(device_channel, account_channel=''):
    if device_channel in EXPLICIT_CHANNELS and account_channel in EXPLICIT_CHANNELS and device_channel != account_channel:
        raise ValueError('设备渠道与已选择账号渠道不一致')
    return account_channel if account_channel in EXPLICIT_CHANNELS else device_channel


def resolved_channel(settings, package=''):
    choice = configured_channel(settings.device.channel, settings.account_switch.channel)
    return package_channel(package or settings.device.package) if choice == 'auto' else choice


def channel_labels(value, package):
    if value and value not in CHANNELS:
        return (value,)
    choice = package_channel(package) if value in ('', 'auto') else value
    return _LABELS.get(choice, ())
