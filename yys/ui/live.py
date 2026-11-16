"""Compatibility aliases only. New code imports the owning screen module."""
from .screens.courtyard.explore import ExploreUI
from .screens.daily.gallery import GalleryUI
from .screens.hero.hero_experience_challenge import HeroExperienceChallengeUI
from .screens.hero.hero_skill_challenge import HeroSkillChallengeUI
from .screens.daily.illustration_download_dialog import IllustrationDownloadDialogUI
from .screens.qiling.qiling_map import QilingMapUI
from .screens.courtyard.skin_promotion import SkinPromotionUI
from .screens.soul.sougenbi_challenge import SougenbiChallengeUI
from .screens.spirit.spirit_challenge import SpiritChallengeUI
from .screens.courtyard.skin_promotion import close_skin_promotion

class LiveUI:
    spirit_three_selected = SpiritChallengeUI.spirit_three_selected
    spirit_title = SpiritChallengeUI.spirit_title
    sougenbi_title = SougenbiChallengeUI.sougenbi_title
    explore_back = ExploreUI.explore_back
    skin_promotion = SkinPromotionUI.skin_promotion
    skin_promotion_close = SkinPromotionUI.skin_promotion_close
    qiling_title = QilingMapUI.qiling_title
    hero_experience_label = HeroExperienceChallengeUI.hero_experience_label
    qiling_search = QilingMapUI.qiling_search
    illustration_download_title = IllustrationDownloadDialogUI.illustration_download_title
    illustration_download_cancel = IllustrationDownloadDialogUI.illustration_download_cancel
    illustration_download_unchecked = IllustrationDownloadDialogUI.illustration_download_unchecked
    gallery_boss_label = GalleryUI.gallery_boss_label
    gallery_back = GalleryUI.gallery_back
    hero_skill_label = HeroSkillChallengeUI.hero_skill_label

    @classmethod
    def locators(cls):
        return {name: getattr(cls, name) for name in ('spirit_three_selected', 'spirit_title', 'sougenbi_title', 'explore_back', 'skin_promotion', 'skin_promotion_close', 'qiling_title', 'hero_experience_label', 'qiling_search', 'illustration_download_title', 'illustration_download_cancel', 'illustration_download_unchecked', 'gallery_boss_label', 'gallery_back', 'hero_skill_label')}
