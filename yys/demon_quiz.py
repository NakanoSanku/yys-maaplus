"""Validated offline question banks and conservative OCR matching for Demon Encounter."""
from functools import lru_cache
from importlib.resources import files
import json
from pathlib import Path
import re
import unicodedata

from .atomic_io import atomic_write_bytes
from .paths import within_project


def normalize(value):
    return ''.join(c for c in unicodedata.normalize('NFKC', value).casefold() if c.isalnum())


def validate_bank(data):
    rows = data.get('questions') if isinstance(data, dict) else data
    if not isinstance(rows, list) or not 1 <= len(rows) <= 10000:
        raise ValueError('密信题库须包含 1 至 10000 道题')
    indexed = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('密信题目格式无效')
        question = row.get('question')
        aliases = row.get('aliases', [])
        if not isinstance(aliases, list) or aliases and question is None:
            raise ValueError('别名须和完整密信题干一起登记')
        words = [question, *aliases] if question is not None else row.get('contains')
        answers = row.get('answers', [row.get('answer')])
        if not all(isinstance(values, list) and 1 <= len(values) <= 24 and all(
                isinstance(text, str) and len(text) <= 256 and normalize(text) for text in values) for values in (words, answers)):
            raise ValueError('每道题须含题干或关键词和至少一个有效答案')
        values = frozenset(normalize(a) for a in answers)
        normalized = tuple(normalize(w) for w in words)
        keys = [(True, (word,)) for word in normalized] if question else [(False, tuple(sorted(set(normalized))))]
        for key in keys:
            if key in indexed and indexed[key] != values:
                raise ValueError('同一道密信题包含冲突答案')
            indexed[key] = values
    return indexed


def read_bank(path):
    limit = 4 * 1024 * 1024
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError('密信题库超过 4 MiB')
    return json.loads(data.decode('utf-8-sig'))


def custom_path(workspace):
    root = Path(workspace).resolve()
    return within_project(root / '.maaplus/data/demon_quiz.json', root)


def bank_summary(data):
    indexed = validate_bank(data)
    rows = data['questions'] if isinstance(data, dict) else data
    questions = {(True, (normalize(row['question']),)) if 'question' in row and row['question'] is not None else
                 (False, tuple(sorted({normalize(word) for word in row['contains']}))) for row in rows}
    return {'questions': len(questions), 'aliases': len(indexed.keys() - questions)}


def import_bank(source, workspace):
    data = read_bank(Path(source))
    count = bank_summary(data)['questions']
    path = custom_path(workspace)
    atomic_write_bytes(path, json.dumps(data, ensure_ascii=False, allow_nan=False).encode('utf-8'))
    return count


@lru_cache(maxsize=32)
def _load(path, mtime, size):
    source = files('yys').joinpath('data', 'demon_quiz.json')
    base = validate_bank(json.loads(source.read_text(encoding='utf-8')))
    if mtime is not None:
        base.update(validate_bank(read_bank(path)))
    return base


def load_bank(workspace):
    path = custom_path(workspace)
    try:
        stat = path.stat()
    except FileNotFoundError:
        base = _load(path, None, 0)
    else:
        base = _load(path, stat.st_mtime_ns, stat.st_size)
    from .pack_format import PackStore

    store = PackStore(workspace)
    try:
        sources = store.installed(kind='quiz')
    except (ValueError, OSError):
        return base
    if not sources:
        return base
    added, ambiguous = {}, set()
    for identifier in sources:
        try:
            pack = store.active(identifier, kind='quiz')
            rows = validate_bank(json.loads(pack.assets['questions.json'])) if pack else {}
        except (ValueError, OSError):
            continue
        for key, values in rows.items():
            previous = added.setdefault(key, values)
            if previous != values:
                ambiguous.add(key)
    return {**{key: value for key, value in added.items() if key not in ambiguous}, **base}


def distance(left, right, limit):
    if abs(len(left) - len(right)) > limit:
        return limit + 1
    previous = list(range(len(right) + 1))
    for i, ch in enumerate(left, 1):
        current = [i] + [limit + 1] * len(right)
        for j in range(max(1, i - limit), min(len(right), i + limit) + 1):
            current[j] = min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ch != right[j - 1]))
        if min(current) > limit:
            return limit + 1
        previous = current
    return previous[-1]


def answers_for(question, bank):
    text = normalize(question)
    if not text or len(text) > 300:
        return frozenset()
    exact = bank.get((True, (text,)))
    if exact is not None:
        return exact
    digits = re.findall(r'\d+', text)
    matches = []
    for (full, words), answers in bank.items():
        if full:
            size = len(words[0])
            bound = min(2, size // 7)
            if not bound or re.findall(r'\d+', words[0]) != digits:
                continue
            score = distance(text, words[0], bound)
        else:
            size = sum(map(len, words))
            bound = min(2, size // 7)
            score = 0
            for word in words:
                if word in text:
                    continue
                if len(word) < 3 or not bound:
                    score = bound + 1
                    break
                if re.search(r'\d', word):
                    score = bound + 1
                    break
                # An intact independent anchor is required before relaxing a legacy substring.
                if not any(w != word and w in text for w in words):
                    score = bound + 1
                    break
                score += min((distance(word, text[i:i+n], bound) for n in range(max(1,len(word)-bound),len(word)+bound+1)
                              for i in range(len(text)-n+1)), default=bound+1)
                if score > bound:
                    break
        if score <= bound:
            matches.append((score, answers))
    if not matches:
        return frozenset()
    best = min(score for score, _ in matches)
    candidates = {answers for score, answers in matches if score == best}
    return candidates.pop() if len(candidates) == 1 else frozenset()
