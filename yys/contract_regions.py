from dataclasses import dataclass, field

from .steps import InputGate, ocr_rows
from .ui.screens.qiling.qiling_map import QilingMapUI, observed_map_region


@dataclass
class ContractRegion:
    current: str | None = None
    submitted: str | None = None
    gate: InputGate = field(default_factory=InputGate)

    def select(self, tick, region, *, map_visible):
        if tick.match(QilingMapUI.地域页标题):
            choices = [box for text, box in ocr_rows(tick.match(QilingMapUI.地域列表)) if text == region]
            if len(choices) == 1:
                box = choices[0]
            elif not choices:
                marker = getattr(QilingMapUI, region)
                box = tick.match(marker).box
            else:
                box = None
            if box and self.gate.target(tick, ('地域', region), box):
                self.submitted = region
            return False
        if not map_visible:
            return False
        observed = self.observed(tick)
        if observed and (observed != self.current or self.submitted):
            self.current, self.submitted = observed, None
            self.gate.reset()
        if self.submitted:
            return False
        if self.current == region:
            return True
        self.gate.click(tick, 'qiling_map', '地域入口')
        return False

    observed = staticmethod(observed_map_region)
