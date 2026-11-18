"""每日一签。"""
from .claims import FreeRowHandler


class SigninHandler(FreeRowHandler):
    key = 'signin'
    allowed_rows = ('每日一签', '每日签到')
    stop_when_completed = True
