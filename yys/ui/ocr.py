"""Compatibility aliases only. New code imports the owning screen module."""
from .screens.daily.agency import AgencyUI
from .screens.common.confirmation_dialog import ConfirmationDialogUI
from .screens.foster.foster_countdown import FosterCountdownUI
from .screens.qiling.qiling_map import QilingMapUI
from .screens.daily.signin import SigninUI

class OCR:
    foster_time = FosterCountdownUI.foster_time
    signin = SigninUI.signin
    cancel = ConfirmationDialogUI.cancel
    agency_rows = AgencyUI.agency_rows
    qiling_count_0 = QilingMapUI.qiling_count_0
    qiling_count_1 = QilingMapUI.qiling_count_1
    qiling_count_2 = QilingMapUI.qiling_count_2
    qiling_count_3 = QilingMapUI.qiling_count_3

    @classmethod
    def locators(cls):
        return {name: getattr(cls, name) for name in ('foster_time', 'signin', 'cancel', 'agency_rows', 'qiling_count_0', 'qiling_count_1', 'qiling_count_2', 'qiling_count_3')}

def remaining_text(tick):
    hit = tick.match(FosterCountdownUI.foster_time)
    if not hit:
        raise ValueError('Foster countdown OCR did not recognize text')
    return ''.join(hit.texts) if hit.texts else hit.text or ''
