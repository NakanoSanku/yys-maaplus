"""Reviewed live overrides; generated migration output remains untouched."""
from maa.pipeline import JTemplateMatch
from maaplus import UI


class LiveUI(UI):
    spirit_three_selected = JTemplateMatch(
        template=['live/spirit_three_selected.png'], roi=(90, 355, 125, 55), threshold=[0.95]
    )
    spirit_title = JTemplateMatch(
        template=['live/spirit_title.png'], roi=(145, 12, 85, 55), threshold=[0.9]
    )
    sougenbi_title = JTemplateMatch(
        template=['live/sougenbi_title.png'], roi=(920, 90, 210, 90), threshold=[0.9]
    )
    explore_back = JTemplateMatch(
        template=['live/explore_back.png'], roi=(0, 0, 80, 80), threshold=[0.9]
    )
    skin_promotion = JTemplateMatch(
        template=['live/skin_promotion_title.png'], roi=(460, 10, 390, 90), threshold=[0.9]
    )
    skin_promotion_close = JTemplateMatch(
        template=['live/skin_promotion_close.png'], roi=(1165, 20, 80, 75), threshold=[0.85]
    )
    # 2026-11-13: the legacy 契灵之境 template (brown title bar) no longer matches the
    # current navy title bar.
    qiling_title = JTemplateMatch(
        template=['live/qiling_title.png'], roi=(130, 10, 190, 60), threshold=[0.85]
    )
    # The legacy hero lock markers match the generic 阵容 lock icon shown on many pages
    # (契灵之境 was detected as 英杰经验本). Each hero scene also needs its own page label.
    hero_experience_label = JTemplateMatch(
        template=['live/hero_experience_label.png'], roi=(10, 385, 230, 65), threshold=[0.85]
    )
    # New 契灵之境 map: 探查 button (6 体力 per search battle).
    qiling_search = JTemplateMatch(
        template=['live/qiling_search.png'], roi=(1120, 570, 140, 90), threshold=[0.85]
    )
    # 「下载插画」dialog shown when entering 图鉴 (live 2026-11-13).
    illustration_download_title = JTemplateMatch(
        template=['live/illustration_download_title.png'], roi=(560, 160, 160, 70), threshold=[0.9]
    )
    illustration_download_cancel = JTemplateMatch(
        template=['live/illustration_download_cancel.png'], roi=(400, 470, 175, 80), threshold=[0.9]
    )
    illustration_download_unchecked = JTemplateMatch(
        template=['live/illustration_download_unchecked.png'], roi=(515, 365, 65, 65), threshold=[0.9]
    )
    # 图鉴 hall bottom bar: the 首领 icon art changed (legacy colour points miss live
    # 2026-11-13); its text label is stable. Wide ROI because the bar can scroll.
    gallery_boss_label = JTemplateMatch(
        template=['live/gallery_boss_label.png'], roi=(380, 680, 860, 40), threshold=[0.85]
    )
    gallery_back = JTemplateMatch(
        template=['live/gallery_back.png'], roi=(0, 0, 90, 85), threshold=[0.9]
    )
    hero_skill_label = JTemplateMatch(
        template=['live/hero_skill_label.png'], roi=(15, 405, 115, 95), threshold=[0.85]
    )


def close_skin_promotion(tick):
    # Never click a generic cross: both the reviewed title and close must be visible.
    if tick.match(LiveUI.skin_promotion):
        close = tick.match(LiveUI.skin_promotion_close)
        if close:
            return close.click()
    return False
