"""Explicit reviewed Round 3 promotions; never auto-label recognition output."""
import json
from pathlib import Path
from tools.promote_fixture import promote


def reviewed(path, scene, hits, misses=(), crop=None, review='Round 3 manually reviewed game screen'):
    annotation = Path('.maaplus/round3_annotation.json')
    annotation.write_text(json.dumps({
        'scene': scene, 'review': review,
        'locators': {**{name: {'hit': True} for name in hits}, **{name: {'hit': False} for name in misses}},
    }, ensure_ascii=False), encoding='utf-8')
    promote(path, annotation, 'round3_' + scene.lower(), crop)


if __name__ == '__main__':
    reviewed('.maaplus/captures/courtyard/20261112T163420_179180.png', 'COURTYARD',
             ('庭院灯笼/加成', '庭院事务/庭院事务', '领取邮箱/邮箱入口图片'), (),
             review='Final Round 3 courtyard visually confirmed at 16:34:20; no device inputs afterward.')
    reviewed('.maaplus/captures/courtyard_agency/20261112T163000_486155.png', 'COURTYARD_AGENCY',
             ('庭院事务/日常已点击', '庭院事务/庭院事务完成', '庭院事务/一键完成', '庭院事务/返回'), (),
             review='PRE-INCIDENT: generic 完成 is on a free-summon row; pet feeding explicitly costs 2000 gold/55 stamina. This marker is not authorization to bulk complete.')
    reviewed('.maaplus/captures/round3_step_after/20261112T163346_655033.png', 'COURTYARD_AGENCY',
             ('庭院事务/日常已点击', '庭院事务/庭院事务完成'), (), crop=(260, 110, 980, 560),
             review='SAFETY INCIDENT: bulk completion performed a forbidden free summon and pet feeding. Completed/claimed summon card and feeding stamp visible. Never use 完成 as proof of free reward-only action.')
    reviewed('.maaplus/captures/courtyard_agency/20261112T163033_105752.png', 'COURTYARD_AGENCY',
             ('庭院事务/领取成功界面',), ('庭院事务/返回',),
             review='Agency bulk reward summary AFTER SAFETY INCIDENT; not evidence of safe reward-only operation. Buff items are rewards, not activation. Jade/stamina rewards visible.')
    reviewed('.maaplus/captures/courtyard_agency/20261112T162927_556451.png', 'COURTYARD_AGENCY',
             ('庭院事务/日常已点击', '庭院事务/一键完成', '庭院事务/返回'),
             ('庭院事务/庭院事务完成', '庭院事务/领取成功界面'),
             review='Agency daily tab selected; empty task list says no delegated tasks. Completion button visible but no free completion marker; never pressed settings.')
    reviewed('.maaplus/captures/mail/20261112T162819_373382.png', 'MAIL',
             ('领取邮箱/一键已读', '领取邮箱/删除已读', '领取邮箱/红叉'),
             ('领取邮箱/一键领取', '领取邮箱/全部领取确定'),
             review='Mail contains messages; read and delete controls visible but never pressed; no claim button. Close visually reviewed.')
