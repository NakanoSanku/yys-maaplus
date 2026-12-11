"""Detect a failed 3D render while the game's independent HUD is still available."""

import numpy as np


VIEWPORT_BLACK = 'VIEWPORT_3D_BLACK'
VIEWPORT_RECOVERED = 'VIEWPORT_3D_RECOVERED'

# The live black frame still draws the floating activity and agency widgets in the
# middle of the window. Sample separate 3D regions outside those HUD positions.
_RENDER_PATCHES = ((312, 276, 205, 210), (550, 144, 125, 365),
                   (840, 182, 178, 190), (882, 474, 148, 80))


def dark_viewport(image):
    """Low-cost candidate test. The caller must also confirm the game HUD."""
    if not isinstance(image, np.ndarray) or image.shape != (720, 1280, 3):
        return False
    for x, y, width, height in _RENDER_PATCHES:
        pixels = image[y:y + height:10, x:x + width:10]
        if pixels.mean() >= 8 or pixels.std() >= 4:
            return False
    return True


class ViewportRecoveryRequired(RuntimeError):
    """The queue needs an operator after bounded viewport recovery attempts."""
