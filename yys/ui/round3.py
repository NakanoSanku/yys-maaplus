"""Round 3 evidence-based overrides; generated source assets stay untouched."""
from maa.pipeline import JTemplateMatch
from maaplus import UI


class Round3UI(UI):
    mail_close = JTemplateMatch(template=['live/mail_close.png'], roi=(1130, 65, 100, 100), threshold=0.9)
