"""Common settings, preset references, and device validation."""
from __future__ import annotations

from ..dungeon_choices import AWAKENING_KIRINS, SOUGENBI_FORMATIONS
from dataclasses import dataclass
from typing import ClassVar
from unicodedata import normalize
import re


BUFFS = ('觉醒加成', '御魂加成', '经验加成', '金币加成', '金币经验加成', '封魔加成')
MAX_PAGE_TITLE_LENGTH = 80
MAX_ROSTER_GROUP_LENGTH = 80
ROSTER_READ_MODES = {'all': '全部分组', 'group': '指定分组'}


def valid_preset_reference(value):
    # Only the first slash separates the group. A team name may have its own slash.
    return isinstance(value, str) and bool(re.fullmatch(r'[1-8]-[1-4]|[^/\s][^/\r\n]*/[^/\s][^\r\n]*', value))


def validate_six_paths_presets(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError('六道需要两套御魂方案，可使用编号或分组名/队伍名')
    references = tuple(item.strip() if isinstance(item, str) else item for item in value)
    if not all(valid_preset_reference(item) for item in references):
        raise ValueError('六道需要两套御魂方案，可使用编号或分组名/队伍名')
    keys = [tuple(map(preset_name, item.split('/', 1))) if '/' in item else item for item in references]
    if keys[0] == keys[1]:
        raise ValueError('六道的两套御魂方案必须引用不同的预设，同名时可按编号选择')
    return references


def preset_name(text):
    text = normalize('NFKC', text)
    # OCR can put the row number in the same result as the name.
    if '【' in text and text.split('【', 1)[0].strip().isdigit():
        text = text[text.index('【'):]
    return ''.join(char for char in text.casefold() if char.isalnum())


def validate_page_title(value, *, label='挑战页标题'):
    if not isinstance(value, str) or len(value) > MAX_PAGE_TITLE_LENGTH:
        raise ValueError(f'{label}最多 {MAX_PAGE_TITLE_LENGTH} 个字符')
    if value and (len(value.strip()) < 2 or value.strip() in ('活动', '挑战', '确定', '准备')):
        raise ValueError(f'请填写具体的{label}')


def validate_roster_group(value):
    if not isinstance(value, str) or len(value.strip()) > MAX_ROSTER_GROUP_LENGTH or any(char in value for char in '/\r\n'):
        raise ValueError(f'请填写单行分组名，最多 {MAX_ROSTER_GROUP_LENGTH} 个字符')
    name = value.strip()
    if name and not preset_name(name):
        raise ValueError('请填写有效的预设分组名')
    return name


@dataclass(frozen=True)
class BattleSettings:
    _min_difficulty: ClassVar[int] = 1
    times: int = 10
    timeout_ms: int = 3_600_000
    wait_timeout_ms: int = 30_000
    battle_timeout_ms: int = 300_000
    prepare_stable_ms: int = 1200
    lock_team: bool = True
    buffs: tuple[str, ...] = ()
    difficulty: int = 3
    formation: str = '痴之阵'
    kirin: str = '火麒麟'

    def __post_init__(self):
        for name in ('times', 'timeout_ms', 'wait_timeout_ms', 'battle_timeout_ms', 'prepare_stable_ms'):
            value = getattr(self, name)
            minimum = 0 if name == 'prepare_stable_ms' else 1
            if type(value) is not int or value < minimum:
                raise ValueError(f'{name} 必须为 >= {minimum} 的整数')
        if type(self.difficulty) is not int or self.difficulty < self._min_difficulty:
            raise ValueError(f'difficulty 必须为 >= {self._min_difficulty} 的整数')
        if type(self.lock_team) is not bool:
            raise ValueError('lock_team 必须为布尔值')
        if not isinstance(self.buffs, (list, tuple)) or any(b not in BUFFS for b in self.buffs):
            raise ValueError(f'buffs 只能包含 {BUFFS}')
        if len(set(self.buffs)) != len(self.buffs):
            raise ValueError('buffs 不能重复')
        object.__setattr__(self, 'buffs', tuple(self.buffs))
        if self.formation not in SOUGENBI_FORMATIONS:
            raise ValueError('formation 必须为 贪之阵/嗔之阵/痴之阵')
        if self.kirin not in AWAKENING_KIRINS:
            raise ValueError('kirin 必须为 火/风/水/雷麒麟')


def booleans(obj, *names):
    for name in names:
        if type(getattr(obj, name)) is not bool:
            raise ValueError(f'{name} must be boolean')


def text_choices(value, label):
    if (not isinstance(value, (list, tuple)) or any(not isinstance(item, str) or not item
            or item != item.strip() or '\n' in item or '\r' in item for item in value)):
        raise ValueError(f'{label}必须为完整名称列表')
    return tuple(dict.fromkeys(value))


def _validate_preset(obj):
    booleans(obj, 'preset_enabled')
    if not valid_preset_reference(obj.preset):
        raise ValueError('preset must be 1-1 .. 8-4 or 分组名/队伍名')


@dataclass(frozen=True)
class PresetSettings(BattleSettings):
    preset_enabled: bool = False
    preset: str = '1-1'

    def __post_init__(self):
        super().__post_init__()
        _validate_preset(self)


SOLO_START_WAIT_SECONDS = (0, 5, 10, 15, 30, 60)


def _validate_start_wait_seconds(value: int):
    if type(value) is not int or value not in SOLO_START_WAIT_SECONDS:
        raise ValueError('入战等待请选择默认值，或 5、10、15、30、60 秒')


@dataclass(frozen=True)
class GuardSettings:
    invitations: str = 'refuse'
    bounty_trusted_friends: tuple[str, ...] = ()
    auto_login: bool = True
    push_login_verification_image: bool = False
    auto_confirm_kicked: bool = False
    kick_delay_ms: int = 300_000
    restart_on_disconnect: bool = True
    network_timeout_ms: int = 180_000
    recovery_timeout_ms: int = 180_000
    maintenance_check: bool = True
    close_buffs_on_abort: bool = True
    on_no_stamina: str = 'stop'
    auto_cleanup_on_soul_full: bool = False
    auto_preemptive_soul_cleanup: bool = False
    soul_cleanup_threshold_ratio: float = 0.92
    confirmed_unverified_cut_ins: tuple[str, ...] = ()

    def __post_init__(self):
        confirmed = text_choices(self.confirmed_unverified_cut_ins, '明确允许插队的未校准任务')
        if any(not key.isascii() or not key.isidentifier() for key in confirmed):
            raise ValueError('未校准插队许可须逐项提供任务 key')
        object.__setattr__(self, 'confirmed_unverified_cut_ins', confirmed)
        if self.on_no_stamina not in ('stop', 'skip_stamina_tasks', 'refill_from_stamina_box'):
            raise ValueError('on_no_stamina 体力策略无效')
        booleans(self, 'auto_cleanup_on_soul_full', 'auto_preemptive_soul_cleanup')
        ratio = self.soul_cleanup_threshold_ratio
        if type(ratio) not in (int, float) or not 0 < ratio <= 1:
            raise ValueError('御魂库容预警比例必须大于 0 且不超过 1')
        if self.invitations not in ('accept', 'refuse', 'jade_only', 'jade_and_stamina'):
            raise ValueError('invitations 必须为 accept/refuse/jade_only/jade_and_stamina')
        object.__setattr__(self, 'bounty_trusted_friends', text_choices(self.bounty_trusted_friends, '悬赏协作好友'))
        for name in ('auto_login', 'push_login_verification_image', 'auto_confirm_kicked', 'restart_on_disconnect',
                     'maintenance_check', 'close_buffs_on_abort'):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f'{name} 必须为布尔值')
        for name in ('kick_delay_ms', 'network_timeout_ms', 'recovery_timeout_ms'):
            value = getattr(self, name)
            if type(value) is not int or value < (0 if name == 'kick_delay_ms' else 1):
                raise ValueError(f'{name} 必须为有效毫秒整数')


@dataclass(frozen=True)
class HumanizationSettings:
    level: str = 'off'
    seed: int = 0
    fatigue_after_minutes: int = 90

    def __post_init__(self):
        from ..humanization import LEVELS
        if self.level not in LEVELS:
            raise ValueError('humanization.level 必须为 off、subtle 或 standard')
        if type(self.seed) is not int or self.seed < 0:
            raise ValueError('humanization.seed 必须为非负整数，0 表示每次随机')
        if type(self.fatigue_after_minutes) is not int or not 0 <= self.fatigue_after_minutes <= 720:
            raise ValueError('humanization.fatigue_after_minutes 必须为 0..720 的整数，0 表示关闭疲劳节律')


@dataclass(frozen=True)
class DeviceSettings:
    serial: str = ''
    live_check_serials: tuple[str, ...] = ()
    auto_repair_display: bool = False
    auto_start_emulator: bool = False
    adb_path: str = 'adb'
    package: str = ''
    interval_ms: int = 300
    channel: str = 'auto'

    def __post_init__(self):
        from ..login_channels import CHANNELS

        if any(not isinstance(value, str) for value in (self.serial, self.package, self.adb_path)):
            raise ValueError('serial/package/adb_path 必须为字符串')
        if not isinstance(self.channel, str) or self.channel not in CHANNELS:
            raise ValueError('device.channel 必须为 auto、netease 或 tencent_yingyongbao')
        booleans(self, 'auto_repair_display', 'auto_start_emulator')
        if (not isinstance(self.live_check_serials, (tuple, list))
                or any(not isinstance(item, str) or not item.strip() for item in self.live_check_serials)):
            raise ValueError('live_check_serials 必须是设备地址列表')
        object.__setattr__(self, 'live_check_serials', tuple(dict.fromkeys(item.strip() for item in self.live_check_serials)))
        if not self.adb_path.strip():
            raise ValueError('adb_path 不得为空')
        if type(self.interval_ms) is not int or self.interval_ms < 0:
            raise ValueError('interval_ms 必须为非负整数')


@dataclass(frozen=True)
class TaskTimingSettings:
    timeout_ms: int = 180_000
    wait_timeout_ms: int = 30_000

    def __post_init__(self):
        for name in ('timeout_ms', 'wait_timeout_ms'):
            if type(getattr(self, name)) is not int or getattr(self, name) <= 0:
                raise ValueError(f'{name} must be a positive integer')


@dataclass(frozen=True)
class EngineSettings:
    inference_ep: str = 'auto'
    ocr_threads: int = 2
    failure_image_format: str = 'webp'

    def __post_init__(self):
        if self.failure_image_format not in ('webp', 'png'):
            raise ValueError('engine.failure_image_format 必须为 webp 或 png')
        if self.inference_ep not in ('auto', 'cpu', 'directml'):
            raise ValueError('engine.inference_ep 必须为 auto、cpu 或 directml')
        if type(self.ocr_threads) is not int or not 1 <= self.ocr_threads <= 32:
            raise ValueError('engine.ocr_threads 必须为 1..32 的整数')
