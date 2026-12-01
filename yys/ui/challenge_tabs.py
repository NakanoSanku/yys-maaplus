"""Coordinates and colors shared by the dungeon tabs and floor lists."""


TAB_TOPS = (90, 246, 403, 560)
CHALLENGE_TAB_AREAS = tuple((27, top + 36, 38, 64) for top in TAB_TOPS)


def selected_challenge_tab_params(index):
    # Sample the lit paper above the lettering, where the color is shared by all tabs.
    return {
        'roi': (26, TAB_TOPS[index] + 13, 8, 9),
        'custom_recognition': 'LegacyMultiColor',
        'custom_recognition_param': {
            'first': '#BC9E60', 'points': [(3, 0, '#BC9E60'), (0, 3, '#BC9E60'), (3, 3, '#BC9E60')],
            'tolerance': 18,
        },
    }


def selected_challenge_row_params():
    return {
        'roi': (187, 96, 34, 589),
        'custom_recognition': 'LegacyMultiColor',
        'custom_recognition_param': {
            'first': '#812718', 'points': [(12, 0, '#812718'), (0, 12, '#812718'),
                                         (12, 12, '#812718'), (6, 6, '#812718')],
            'tolerance': 21,
        },
    }
