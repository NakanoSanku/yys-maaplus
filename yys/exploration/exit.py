"""Exit decisions: map -> confirmation -> chapter -> chapter list."""
from enum import Enum
from maaplus import NavigationState


class ExitAction(Enum):
    MAP_BACK = 'map_back'
    CONFIRM = 'confirm'
    CHAPTER_BACK = 'chapter_back'
    DONE = 'done'
    WAIT = 'wait'


def choose(scene):
    return {
        'EXPLORE_MAP': ExitAction.MAP_BACK,
        'EXPLORE_EXIT_CONFIRM': ExitAction.CONFIRM,
        'EXPLORE_CHAPTER': ExitAction.CHAPTER_BACK,
        'EXPLORE': ExitAction.DONE,
    }.get(scene, ExitAction.WAIT)


def step(tick, navigator):
    """Only ask the graph to exit a recognized exploration page."""
    from ..navigation import Scene
    scene = navigator.detect(tick)
    action = choose(scene.name if scene else None)
    if action is ExitAction.DONE:
        return NavigationState.READY
    if action is ExitAction.WAIT:
        return None
    return navigator.ensure(Scene.EXPLORE, tick)
