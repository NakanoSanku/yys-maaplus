"""Read an observed six-star equipped soul without touching inventory."""

from dataclasses import asdict, dataclass

from .soul_scoring import FIXED, stat_row
from .ui.screens.inventory.soul_inventory import SoulDetailUI as UI, _DETAIL_STATS

_SLOTS = dict(zip('壹贰叁肆伍陆', range(1, 7), strict=True)) | {'参': 3}


@dataclass(frozen=True)
class EquippedSoul:
    set_name: str
    stars: int
    slot: int
    level: int
    main: tuple[str, float]
    substats: tuple[tuple[str, float], ...]
    equipped: bool = True


class SoulDetailReader:
    def read(self, tick):
        if not tick.match(UI.装配详情卷边) or not tick.match(UI.装配详情六星):
            return None
        slot_label = tick.match(UI.装配详情位).text or ''
        name = tick.match(UI.装配详情套装).text
        level = tick.match(UI.装配详情强化等级).text
        slot = _SLOTS.get(slot_label[:1])
        if slot is None or not name or not level:
            return None
        stats = []
        for name_marker, value_marker in _DETAIL_STATS:
            field = tick.match(name_marker).text
            number = tick.match(value_marker).text
            if not field or not number or not (parsed := stat_row(f'{field} {number}')):
                return None
            stats.append(parsed)
        main, *substats = stats
        if FIXED.get(slot, main[0]) != main[0] or len({field for field, _ in substats}) != len(substats):
            return None
        return EquippedSoul(name, 6, slot, int(level[1:]), main, tuple(substats))


def read_soul_frame(path):
    from maaplus import Tick

    from .diagnostics import image_runtime
    from .replay_device import load_frame

    image = load_frame(path)
    if image.shape != (720, 1280, 3):
        raise ValueError('御魂详情需要 1280×720 的游戏截图')
    with image_runtime(compact=True) as runtime:
        runtime.observe_frame(image, '御魂详情')
        soul = SoulDetailReader().read(Tick(runtime, image))
    if soul is None:
        raise ValueError('未确认六星装配御魂的完整详情')
    return asdict(soul)
