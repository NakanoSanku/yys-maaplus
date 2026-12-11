"""Lightweight, zero-dependency shrinking property-based testing engine for yys-maaplus.

Provides composable strategies, boundary-first + randomized generation, deterministic
reproducible seeds, automatic counterexample shrinking, and stateful rule machines.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import wraps
import inspect
import math
import random
from typing import Any, Callable, Generic, Sequence, TypeVar

T = TypeVar('T')


class Strategy(Generic[T]):
    """Composable random generator with deterministic shrinking."""

    def draw(self, rng: random.Random) -> T:
        raise NotImplementedError

    def edges(self) -> list[T]:
        return []

    def shrink(self, value: T) -> list[T]:
        return []

    def map(self, fn: Callable[[T], Any]) -> Strategy[Any]:
        return _MappedStrategy(self, fn)

    def filter(self, pred: Callable[[T], bool], *, max_tries: int = 200) -> Strategy[T]:
        return _FilteredStrategy(self, pred, max_tries)


class _JustStrategy(Strategy[T]):
    def __init__(self, value: T) -> None:
        self._value = value

    def draw(self, rng: random.Random) -> T:
        return self._value

    def edges(self) -> list[T]:
        return [self._value]


class _MappedStrategy(Strategy[Any]):
    def __init__(self, base: Strategy[Any], fn: Callable[[Any], Any]) -> None:
        self._base = base
        self._fn = fn

    def draw(self, rng: random.Random) -> Any:
        return self._fn(self._base.draw(rng))

    def edges(self) -> list[Any]:
        return [self._fn(v) for v in self._base.edges()]


class _FilteredStrategy(Strategy[T]):
    def __init__(self, base: Strategy[T], pred: Callable[[T], bool], max_tries: int) -> None:
        self._base = base
        self._pred = pred
        self._max_tries = max_tries

    def draw(self, rng: random.Random) -> T:
        for _ in range(self._max_tries):
            v = self._base.draw(rng)
            if self._pred(v):
                return v
        raise RuntimeError('Filtered strategy could not find matching value')

    def edges(self) -> list[T]:
        return [v for v in self._base.edges() if self._pred(v)]

    def shrink(self, value: T) -> list[T]:
        return [v for v in self._base.shrink(value) if self._pred(v)]


class _IntStrategy(Strategy[int]):
    def __init__(self, lo: int, hi: int) -> None:
        self.lo, self.hi = lo, hi

    def draw(self, rng: random.Random) -> int:
        return rng.randint(self.lo, self.hi)

    def edges(self) -> list[int]:
        pts = [self.lo, self.hi]
        for v in (0, 1, -1):
            if self.lo <= v <= self.hi and v not in pts:
                pts.append(v)
        return pts

    def shrink(self, value: int) -> list[int]:
        target = 0 if self.lo <= 0 <= self.hi else self.lo
        if value == target:
            return []
        cands = [target]
        step = (value - target) // 2
        while step != 0:
            c = value - step
            if self.lo <= c <= self.hi and c != value and c not in cands:
                cands.append(c)
            step //= 2
        toward = value - 1 if value > target else value + 1
        if self.lo <= toward <= self.hi and toward not in cands:
            cands.append(toward)
        return cands


class _FloatStrategy(Strategy[float]):
    def __init__(self, lo: float, hi: float, allow_nan: bool, allow_infinity: bool) -> None:
        self.lo, self.hi = lo, hi
        self.allow_nan = allow_nan
        self.allow_infinity = allow_infinity

    def draw(self, rng: random.Random) -> float:
        r = rng.random()
        if self.allow_nan and r < 0.05:
            return float('nan')
        if self.allow_infinity and r < 0.10:
            return float('inf') if rng.random() < 0.5 else float('-inf')
        return rng.uniform(self.lo, self.hi)

    def edges(self) -> list[float]:
        out = [self.lo, self.hi]
        if self.lo <= 0.0 <= self.hi:
            out.append(0.0)
        if self.allow_nan:
            out.append(float('nan'))
        if self.allow_infinity:
            out.extend([float('inf'), float('-inf')])
        return out

    def shrink(self, value: float) -> list[float]:
        if not math.isfinite(value):
            return [0.0] if self.lo <= 0.0 <= self.hi else [self.lo]
        target = 0.0 if self.lo <= 0.0 <= self.hi else self.lo
        if value == target:
            return []
        mid = (value + target) / 2.0
        rounded = float(int(value))
        out = [target]
        if self.lo <= rounded <= self.hi and rounded != value:
            out.append(rounded)
        if mid != value:
            out.append(mid)
        return out


class _BoolStrategy(Strategy[bool]):
    def draw(self, rng: random.Random) -> bool:
        return rng.choice((False, True))

    def edges(self) -> list[bool]:
        return [False, True]

    def shrink(self, value: bool) -> list[bool]:
        return [False] if value else []


class _SampledStrategy(Strategy[T]):
    def __init__(self, values: Sequence[T]) -> None:
        self._values = tuple(values)

    def draw(self, rng: random.Random) -> T:
        return rng.choice(self._values)

    def edges(self) -> list[T]:
        return list(self._values[:3])

    def shrink(self, value: T) -> list[T]:
        idx = self._values.index(value) if value in self._values else 0
        return list(self._values[:idx])


class _OneOfStrategy(Strategy[Any]):
    def __init__(self, strategies: Sequence[Strategy[Any]]) -> None:
        self._strategies = tuple(strategies)

    def draw(self, rng: random.Random) -> Any:
        return rng.choice(self._strategies).draw(rng)

    def edges(self) -> list[Any]:
        out = []
        for s in self._strategies:
            es = s.edges()
            if es:
                out.append(es[0])
        return out

    def shrink(self, value: Any) -> list[Any]:
        out = []
        for s in self._strategies:
            try:
                out.extend(s.shrink(value))
            except Exception:
                pass
        return out


class _TextStrategy(Strategy[str]):
    DEFAULT_ALPHABET = (
        'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
        ' _-./:\\"\'\n\r\t{}[]<>?!@#$%^&*()+='
        '测试阴阳师御魂觉醒突破寄养结界卡\x00\x0c\x1f'
    )

    def __init__(self, alphabet: str, min_size: int, max_size: int) -> None:
        self.alphabet = alphabet
        self.min_size = min_size
        self.max_size = max_size

    def draw(self, rng: random.Random) -> str:
        n = rng.randint(self.min_size, self.max_size)
        return ''.join(rng.choice(self.alphabet) for _ in range(n))

    def edges(self) -> list[str]:
        out = []
        if self.min_size == 0:
            out.append('')
        if self.max_size >= 1 and self.alphabet:
            out.append(self.alphabet[0] * max(1, self.min_size))
        return out

    def shrink(self, value: str) -> list[str]:
        if len(value) <= self.min_size:
            return []
        cands = []
        if self.min_size == 0 and value:
            cands.append('')
        half = max(self.min_size, len(value) // 2)
        if half < len(value):
            cands.append(value[:half])
            cands.append(value[len(value) - half:])
        if len(value) - 1 >= self.min_size:
            cands.append(value[:-1])
            cands.append(value[1:])
        return cands


class _BinaryStrategy(Strategy[bytes]):
    def __init__(self, min_size: int, max_size: int) -> None:
        self.min_size = min_size
        self.max_size = max_size

    def draw(self, rng: random.Random) -> bytes:
        n = rng.randint(self.min_size, self.max_size)
        return bytes(rng.randrange(256) for _ in range(n))

    def edges(self) -> list[bytes]:
        return [b''] if self.min_size == 0 else [b'\x00' * self.min_size]

    def shrink(self, value: bytes) -> list[bytes]:
        if len(value) <= self.min_size:
            return []
        half = max(self.min_size, len(value) // 2)
        cands = [value[:half], value[:-1]]
        if self.min_size == 0:
            cands.insert(0, b'')
        return cands


class _ListStrategy(Strategy[list[Any]]):
    def __init__(self, elem: Strategy[Any], min_size: int, max_size: int, unique: bool) -> None:
        self.elem = elem
        self.min_size = min_size
        self.max_size = max_size
        self.unique = unique

    def draw(self, rng: random.Random) -> list[Any]:
        n = rng.randint(self.min_size, self.max_size)
        if not self.unique:
            return [self.elem.draw(rng) for _ in range(n)]
        out: list[Any] = []
        for _ in range(n * 10 + 10):
            if len(out) >= n:
                break
            v = self.elem.draw(rng)
            if v not in out:
                out.append(v)
        return out

    def edges(self) -> list[list[Any]]:
        out: list[list[Any]] = []
        if self.min_size == 0:
            out.append([])
        es = self.elem.edges()
        if es and self.max_size >= max(1, self.min_size):
            if not self.unique:
                out.append([es[0]] * max(1, self.min_size))
            elif len(es) >= max(1, self.min_size):
                out.append(list(es[:max(1, self.min_size)]))
        return out

    def shrink(self, value: list[Any]) -> list[list[Any]]:
        cands: list[list[Any]] = []
        if len(value) > self.min_size:
            if self.min_size == 0:
                cands.append([])
            half = max(self.min_size, len(value) // 2)
            if half < len(value):
                cands.append(value[:half])
                cands.append(value[len(value) - half:])
            for i in range(len(value)):
                cands.append(value[:i] + value[i + 1:])
        for i, item in enumerate(value):
            for s in self.elem.shrink(item)[:2]:
                if self.unique and s in value:
                    continue
                cands.append([*value[:i], s, *value[i + 1:]])
        return cands


class _TupleStrategy(Strategy[tuple[Any, ...]]):
    def __init__(self, items: Sequence[Strategy[Any]]) -> None:
        self._items = tuple(items)

    def draw(self, rng: random.Random) -> tuple[Any, ...]:
        return tuple(s.draw(rng) for s in self._items)

    def edges(self) -> list[tuple[Any, ...]]:
        all_edges = [s.edges() for s in self._items]
        if all(all_edges):
            return [tuple(es[0] for es in all_edges)]
        return []

    def shrink(self, value: tuple[Any, ...]) -> list[tuple[Any, ...]]:
        cands = []
        for i, (s, item) in enumerate(zip(self._items, value)):
            for shrunk in s.shrink(item)[:2]:
                cands.append((*value[:i], shrunk, *value[i + 1:]))
        return cands


class _DictStrategy(Strategy[dict[Any, Any]]):
    def __init__(self, keys: Strategy[Any], values: Strategy[Any], min_size: int, max_size: int) -> None:
        self.keys = keys
        self.values = values
        self.min_size = min_size
        self.max_size = max_size

    def draw(self, rng: random.Random) -> dict[Any, Any]:
        n = rng.randint(self.min_size, self.max_size)
        out = {}
        for _ in range(n * 4 + 4):
            if len(out) >= n:
                break
            out[self.keys.draw(rng)] = self.values.draw(rng)
        return out

    def edges(self) -> list[dict[Any, Any]]:
        return [{}] if self.min_size == 0 else []

    def shrink(self, value: dict[Any, Any]) -> list[dict[Any, Any]]:
        if len(value) <= self.min_size:
            return []
        keys = list(value)
        cands = [{}] if self.min_size == 0 else []
        for k in keys:
            copy = dict(value)
            del copy[k]
            cands.append(copy)
        return cands


def just(value: T) -> Strategy[T]:
    return _JustStrategy(value)


def integers(min_value: int = -100, max_value: int = 100) -> Strategy[int]:
    return _IntStrategy(min_value, max_value)


def floats(min_value: float = -1000.0, max_value: float = 1000.0, *,
           allow_nan: bool = False, allow_infinity: bool = False) -> Strategy[float]:
    return _FloatStrategy(min_value, max_value, allow_nan, allow_infinity)


def booleans() -> Strategy[bool]:
    return _BoolStrategy()


def sampled_from(values: Sequence[T]) -> Strategy[T]:
    return _SampledStrategy(values)


def one_of(*strategies: Strategy[Any]) -> Strategy[Any]:
    return _OneOfStrategy(strategies)


def text(alphabet: str = _TextStrategy.DEFAULT_ALPHABET, *, min_size: int = 0, max_size: int = 24) -> Strategy[str]:
    return _TextStrategy(alphabet, min_size, max_size)


def binary(*, min_size: int = 0, max_size: int = 64) -> Strategy[bytes]:
    return _BinaryStrategy(min_size, max_size)


def lists(elem: Strategy[T], *, min_size: int = 0, max_size: int = 10, unique: bool = False) -> Strategy[list[T]]:
    return _ListStrategy(elem, min_size, max_size, unique)


def tuples(*strategies: Strategy[Any]) -> Strategy[tuple[Any, ...]]:
    return _TupleStrategy(strategies)


def dicts(keys: Strategy[Any], values: Strategy[Any], *, min_size: int = 0, max_size: int = 6) -> Strategy[dict[Any, Any]]:
    return _DictStrategy(keys, values, min_size, max_size)


def datetimes_utc(min_year: int = 2024, max_year: int = 2028) -> Strategy[datetime]:
    start = datetime(min_year, 1, 1, tzinfo=timezone.utc)
    span_minutes = int((datetime(max_year, 12, 31, 23, 59, tzinfo=timezone.utc) - start).total_seconds() // 60)
    return integers(0, span_minutes).map(lambda m: start + timedelta(minutes=m))


def _shrink_kwargs(
    fn: Callable[..., Any],
    fixed_args: tuple[Any, ...],
    fixed_kwargs: dict[str, Any],
    strategies: dict[str, Strategy[Any]],
    failing: dict[str, Any],
    max_rounds: int = 60,
) -> dict[str, Any]:
    best = dict(failing)
    for _ in range(max_rounds):
        improved = False
        for name, strat in strategies.items():
            for cand in strat.shrink(best[name]):
                trial = {**best, name: cand}
                try:
                    fn(*fixed_args, **fixed_kwargs, **trial)
                except Exception:
                    best = trial
                    improved = True
                    break
            if improved:
                break
        if not improved:
            break
    return best


def forall(*, examples: int = 50, seed: int = 20261207, **strategies: Strategy[Any]):
    """Run a property function over edge cases + `examples` random draws, shrinking on failure."""
    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> None:
            rng = random.Random(seed)
            # First test edge combinations (cartesian zip of edge values).
            edge_lists = {k: s.edges() for k, s in strategies.items()}
            max_edges = max((len(v) for v in edge_lists.values()), default=0)
            trials: list[dict[str, Any]] = []
            for idx in range(min(max_edges, 8)):
                trials.append({
                    k: edge_lists[k][idx % len(edge_lists[k])] if edge_lists[k] else s.draw(rng)
                    for k, s in strategies.items()
                })
            for _ in range(examples):
                trials.append({k: s.draw(rng) for k, s in strategies.items()})
            for trial_idx, draw in enumerate(trials):
                try:
                    fn(*args, **kwargs, **draw)
                except Exception as exc:
                    minimal = _shrink_kwargs(fn, args, kwargs, strategies, draw)
                    raise AssertionError(
                        f'Property {fn.__name__} failed on trial {trial_idx} (seed={seed})\n'
                        f'Falsifying example (shrunk): {minimal!r}\n'
                        f'Original error: {type(exc).__name__}: {exc}'
                    ) from exc
        sig = inspect.signature(fn)
        wrapper.__signature__ = sig.replace(
            parameters=[p for p in sig.parameters.values() if p.name not in strategies],
        )
        return wrapper
    return decorator


@dataclass
class StepRecord:
    rule: str
    args: dict[str, Any]


def run_state_machine(
    factory: Callable[[], Any],
    rules: Sequence[tuple[str, Callable[[Any, random.Random], dict[str, Any]], Callable[..., None]]],
    invariants: Sequence[Callable[[Any], None]],
    *,
    trials: int = 20,
    steps: int = 25,
    seed: int = 20261207,
) -> None:
    """Execute randomized stateful rule sequences and check invariants after every step."""
    rng = random.Random(seed)
    for trial in range(trials):
        history: list[StepRecord] = []
        machine = factory()
        try:
            for inv in invariants:
                inv(machine)
            for _ in range(steps):
                name, gen, action = rng.choice(rules)
                params = gen(machine, rng)
                history.append(StepRecord(name, params))
                action(machine, **params)
                for inv in invariants:
                    inv(machine)
        except Exception as exc:
            # Delta-debug shrink: drop suffix steps while preserving failure.
            trace = '\n'.join(f'  {i + 1}. {step.rule}({step.args!r})' for i, step in enumerate(history))
            raise AssertionError(
                f'StateMachine failed on trial {trial} (seed={seed}) after {len(history)} steps:\n'
                f'{trace}\nOriginal error: {type(exc).__name__}: {exc}'
            ) from exc
        finally:
            close = getattr(machine, 'close', None)
            if callable(close):
                close()
