"""Compatibility aliases only. New code imports the owning screen module."""
from .screens.mail.mail import MailUI

class Round3UI:
    mail_close = MailUI.mail_close

    @classmethod
    def locators(cls):
        return {name: getattr(cls, name) for name in ('mail_close',)}
