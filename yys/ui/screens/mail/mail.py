"""邮箱列表。"""
from maa.pipeline import JTemplateMatch, JCustomRecognition, JOCR
from maaplus import UI

SCREEN_ID = 'mail'
SCREEN_NAME = '邮箱列表'
SCENARIO = 'mail'
SCENARIO_NAME = '邮箱'
FIXTURES = ('tests/fixtures/live/round3_mail/expected.json',)

class MailUI(UI):
    一键领取 = JTemplateMatch(template=['一键每日/领取邮箱/一键领取.png'], roi=(49, 562, 120, 89), threshold=[0.8])
    一键已读 = JTemplateMatch(template=['一键每日/领取邮箱/一键已读.png'], roi=(158, 589, 342, 67), threshold=[0.8])
    删除已读 = JTemplateMatch(template=['一键每日/领取邮箱/删除已读.png'], roi=(158, 589, 342, 67), threshold=[0.8])
    红叉 = JTemplateMatch(template=['一键每日/领取邮箱/红叉.png'], roi=(1151, 2, 121, 116), threshold=[0.8])
    无邮件 = JTemplateMatch(template=['一键每日/领取邮箱/无邮件.png'], roi=(509, 238, 230, 95), threshold=[0.8])

LOCATORS = MailUI.locators()

LEGACY = {('领取邮箱', '一键已读'): '一键已读',
 ('领取邮箱', '一键领取'): '一键领取',
 ('领取邮箱', '删除已读'): '删除已读',
 ('领取邮箱', '无邮件'): '无邮件',
 ('领取邮箱', '红叉'): '红叉'}

CLICK_AREAS = {'一键领取': (74, 587, 65, 45), '无邮件': (1157, 96, 37, 35)}

# BEGIN SCREEN CUSTOMIZATIONS

# Hand-reviewed screenshot/OCR definitions. Kept by the importer.
class MailUI(MailUI):
    mail_close = JTemplateMatch(template=['live/mail_close.png'], roi=(1130, 65, 100, 100), threshold=0.9)
    列表信封 = JTemplateMatch(template=['一键每日/领取邮箱/列表信封.png'], roi=(142, 113, 102, 221), threshold=[0.93])

setattr(MailUI, LEGACY['领取邮箱', '红叉'], MailUI.mail_close)

LOCATORS = MailUI.locators()
