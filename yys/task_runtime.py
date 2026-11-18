"""Compact task tracing and recognition on the current frame."""
from time import perf_counter

from maaplus import MatchResult, Runtime
from maaplus.locator import locator_name
from .recognition import match_fixed_multi_color


class TaskRuntime(Runtime):
    __slots__ = ('_recognizer',)

    def __init__(self, *, tasker, controller, resource, debug, trace, interaction=None):
        super().__init__(tasker=tasker, controller=controller, resource=resource,
                         debug=debug, trace=trace, interaction=interaction)
        # Borrow the bound tasker for recognition. Input and resource ownership stay here.
        self._recognizer = Runtime(tasker=tasker, controller=controller, resource=resource, debug=debug)

    def match(self, locator, image, *, label=None):
        started = perf_counter()
        name = locator_name(locator)
        detail = match_fixed_multi_color(image, locator, name)
        if detail is None:
            result = self._recognizer.match(locator, image, label=label)
            match = MatchResult(result.detail, self.click_area, result.debug_path)
        else:
            match = MatchResult(detail, self.click_area)
            match.debug_path = self.debug._match(image, locator, match, name if label is None else label)
        self._trace('recognition', name=name, hit=match.hit, box=match.box,
                    debug_path=match.debug_path, image_sha256=self.debug.image_digest(image),
                    elapsed_ms=round((perf_counter() - started) * 1000, 3))
        return match
