"""Transactional SQLite index of queue attempts and standalone native traces."""
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
import json
import logging
import os
import sqlite3
import threading
import time

from ..paths import _comparison_path

from .models import read_json


logger = logging.getLogger(__name__)
_init_lock = threading.Lock()
_SCHEMA_VERSION = 2
_BACKOFF = (.01, .025, .05, .10)
_WAL_MAGIC = (b'\x37\x7f\x06\x82', b'\x37\x7f\x06\x83')
_BUSY = (getattr(sqlite3, 'SQLITE_BUSY', 5), getattr(sqlite3, 'SQLITE_LOCKED', 6))
_CORRUPT = (getattr(sqlite3, 'SQLITE_CORRUPT', 11), getattr(sqlite3, 'SQLITE_NOTADB', 26))
_DDL = (
    'CREATE TABLE IF NOT EXISTS records (source TEXT NOT NULL, id TEXT NOT NULL, run_id TEXT NOT NULL, '
    'device TEXT NOT NULL, task TEXT NOT NULL, stamp REAL NOT NULL, payload TEXT NOT NULL, '
    'PRIMARY KEY (source,id))',
    'CREATE INDEX IF NOT EXISTS chronological ON records(stamp DESC)',
    'CREATE INDEX IF NOT EXISTS device_history ON records(device,stamp DESC)',
    'CREATE INDEX IF NOT EXISTS task_history ON records(task,stamp DESC)',
    'CREATE INDEX IF NOT EXISTS run_owner ON records(source,run_id)',
    'CREATE TABLE IF NOT EXISTS meta (name TEXT PRIMARY KEY, value TEXT NOT NULL)',
)


def _stamp(value):
    try:
        return datetime.fromisoformat(str(value)).timestamp()
    except (ValueError, OverflowError, OSError):
        return -1e15


def _incomplete(entry):
    return not entry.get('finished_at') or entry.get('outcome') in ('recorded', 'unknown')


def _error_code(error):
    return getattr(error, 'sqlite_errorcode', 0) & 0xff


def _is_corruption(error):
    return (_error_code(error) in _CORRUPT
            or any(detail in str(error).lower() for detail in
                   ('not a database', 'database disk image is malformed', 'malformed database schema')))


def _retry_busy(operation):
    for delay in (*_BACKOFF, None):
        try:
            return operation()
        except sqlite3.OperationalError as error:
            busy = _error_code(error) in _BUSY or 'is locked' in str(error).lower()
            if not busy or delay is None:
                raise
            time.sleep(delay)


def _begin_write(db):
    if not db.in_transaction:
        _retry_busy(lambda: db.execute('BEGIN IMMEDIATE'))


def put(db, source, entry):
    _begin_write(db)
    payload = json.dumps(entry, ensure_ascii=False, separators=(',', ':'))
    identity = entry.get('id') or sha256(payload.encode()).hexdigest()
    stamp = entry.get('timestamp') or entry.get('finished_at') or entry.get('started_at') or entry.get('created_at')
    db.execute('INSERT INTO records(source,id,run_id,device,task,stamp,payload,incomplete) VALUES (?,?,?,?,?,?,?,?) '
               'ON CONFLICT(source,id) DO UPDATE SET run_id=excluded.run_id,device=excluded.device,task=excluded.task,'
               'stamp=excluded.stamp,payload=excluded.payload,incomplete=excluded.incomplete '
               'WHERE records.payload != excluded.payload AND (records.incomplete=1 OR excluded.incomplete=0)',
               (source, identity, entry.get('run_id') or '', entry.get('device_id') or '', entry.get('task') or '',
                _stamp(stamp), payload, int(source == 'run_dir' and _incomplete(entry))))


@contextmanager
def _initializing(path):
    """Serialize file-level recovery across consoles and standalone task processes."""
    with _init_lock, path.with_suffix('.lock').open('a+b') as handle:
        for delay in (*_BACKOFF, .2, .4, .8, None):
            try:
                handle.seek(0)
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error:
                if delay is None:
                    raise sqlite3.OperationalError('执行记录索引正在初始化') from error
                time.sleep(delay)
            else:
                break
        yield


def _invalid_wal(path):
    try:
        with path.with_name(path.name + '-wal').open('rb') as handle:
            header = handle.read(32)
    except FileNotFoundError:
        return False
    return bool(header) and (len(header) != 32 or header[:4] not in _WAL_MAGIC)


def _quarantine(path):
    suffix = f'.corrupt-{time.time_ns()}'
    moved = []
    try:
        # Preserve every original alongside the fresh index for recovery.
        for extension in ('', '-wal', '-shm'):
            old = path.with_name(path.name + extension)
            archived = old.with_name(old.name + suffix)
            try:
                old.rename(archived)
            except FileNotFoundError:
                continue
            moved.append((old, archived))
    except OSError:
        for old, archived in reversed(moved):
            archived.rename(old)
        raise
    logger.warning('执行记录索引已隔离，正在从运行目录重建')
    return moved[0][1] if moved and moved[0][0] == path else None


def _connect(path):
    return sqlite3.connect(path, timeout=1.25)


def _version(db):
    return _retry_busy(lambda: db.execute('PRAGMA user_version').fetchone()[0])


def _migrate(db):
    version = _version(db)
    if version > _SCHEMA_VERSION:
        raise sqlite3.OperationalError('执行记录索引来自较新的版本')
    if version == _SCHEMA_VERSION:
        return
    mode, = _retry_busy(lambda: db.execute('PRAGMA journal_mode=WAL').fetchone())
    if mode != 'wal':
        raise sqlite3.OperationalError('无法启用执行记录 WAL')
    with db:
        _begin_write(db)
        version = _version(db)
        if version == 0:
            for statement in _DDL:
                db.execute(statement)
        if version < 2:
            db.execute('ALTER TABLE records ADD COLUMN incomplete INTEGER NOT NULL DEFAULT 0')
            db.execute("UPDATE records SET incomplete=1 WHERE source='run_dir' AND "
                       "(COALESCE(json_extract(payload,'$.finished_at'),'')='' OR "
                       "json_extract(payload,'$.outcome') IN ('recorded','unknown'))")
            db.execute("CREATE INDEX IF NOT EXISTS runs_incomplete ON records(incomplete) WHERE source='run_dir'")
            db.execute(f'PRAGMA user_version={_SCHEMA_VERSION}')


def _open_initialized(path, verify):
    if not verify:
        db = _connect(path)
        try:
            if _version(db) == _SCHEMA_VERSION:
                return db
        except sqlite3.DatabaseError as error:
            if not _is_corruption(error):
                db.close()
                raise
        db.close()
    with _initializing(path):
        invalid_wal = _invalid_wal(path)
        db = None
        try:
            if invalid_wal:
                raise sqlite3.DatabaseError('database disk image is malformed')
            db = _connect(path)
            if verify and _version(db):
                result = _retry_busy(lambda: db.execute('PRAGMA quick_check').fetchmany(2))
                if result != [('ok',)]:
                    raise sqlite3.DatabaseError('database disk image is malformed')
            _migrate(db)
            return db
        except (sqlite3.Error, OSError) as error:
            if db is not None:
                db.close()
            if not _is_corruption(error):
                raise
            # Retry against a freshly created index while retaining damaged files.
            archived = _quarantine(path)
            db = _connect(path)
            try:
                _migrate(db)
                if archived is not None and invalid_wal:
                    _restore_checkpointed_queue(db, archived)
                return db
            except BaseException:
                db.close()
                raise


def _restore_checkpointed_queue(db, archived):
    """An invalid WAL may leave a readable main database containing completed attempts."""
    try:
        with _read_checkpoint(archived) as read, db:
            for identity, payload in read.execute("SELECT id,payload FROM records WHERE source='queue'"):
                try:
                    entry = json.loads(payload)
                except ValueError:
                    continue
                if isinstance(entry, dict):
                    put(db, 'queue', {**entry, 'id': identity})
    except sqlite3.DatabaseError as error:
        if not _is_corruption(error) and 'no such table' not in str(error).lower():
            raise


@contextmanager
def _read_checkpoint(path):
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)
    try:
        yield db
    finally:
        db.close()


@contextmanager
def connection(workspace, *, verify=False):
    directory = workspace / '.maaplus/console'
    directory.mkdir(parents=True, exist_ok=True)
    db = _open_initialized(directory / 'history.db', verify)
    try:
        with db:
            legacy = directory / 'history.json'
            if legacy.is_file() and not db.execute("SELECT 1 FROM meta WHERE name='imported_legacy'").fetchone():
                # A restored archive can also first appear after console startup.
                _begin_write(db)
                if not db.execute("SELECT 1 FROM meta WHERE name='imported_legacy'").fetchone():
                    raw = read_json(legacy, {'items': []})
                    if not isinstance(raw, dict) or not isinstance(raw.get('items', []), list):
                        raise ValueError('执行记录文件格式无效')
                    for item in reversed(raw.get('items', [])):
                        if isinstance(item, dict) and not db.execute(
                                "SELECT 1 FROM records WHERE source='queue' AND id=?", (item.get('id') or '',)).fetchone():
                            put(db, 'queue', item)
                    db.execute("INSERT INTO meta VALUES ('imported_legacy','1')")
                db.commit()
            yield db
    finally:
        db.close()


def queues(workspace, *, device='', since=None, run_id=None):
    filters, params = ["source='queue'"], []
    if device:
        filters.append('device=?')
        params.append(device)
    if since is not None:
        filters.append('stamp>=?')
        params.append(since)
    if run_id is not None:
        filters.append('run_id=?')
        params.append(run_id)
    with connection(workspace) as db:
        return [json.loads(row[0]) for row in db.execute(
            'SELECT payload FROM records WHERE ' + ' AND '.join(filters) + ' ORDER BY rowid DESC', params)]


def trim_queue_history(workspace, cutoff, *, dry_run=False):
    """Apply retention without removing incomplete traces or attempts with unknown dates."""
    path = workspace / '.maaplus/console/history.db'
    if not path.is_file():
        return 0
    predicate = "source='queue' AND stamp>? AND stamp<?"
    parameters = (-1e15, cutoff)
    if dry_run:
        uri = path.resolve().as_uri() + '?mode=ro'
        db = sqlite3.connect(uri, uri=True, timeout=1.25)
        try:
            return db.execute(f'SELECT COUNT(*) FROM records WHERE {predicate}', parameters).fetchone()[0]
        finally:
            db.close()
    with connection(workspace) as db:
        with db:
            _begin_write(db)
            removed = db.execute(f'DELETE FROM records WHERE {predicate}', parameters).rowcount
        free = db.execute('PRAGMA freelist_count').fetchone()[0]
        pages = db.execute('PRAGMA page_count').fetchone()[0]
        if free >= 2 and free * 4 >= pages:
            _retry_busy(lambda: db.execute('VACUUM'))
        _retry_busy(lambda: db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone())
        return removed


def queue_page(workspace, *, device='', task='', reason='', limit=50, offset=0):
    from .history_stats import failure_group
    filters, args = ["source='queue'"], []
    for name, value in (('device', device), ('task', task)):
        if value:
            filters.append(name + '=?')
            args.append(value)
    with connection(workspace) as db:
        if reason:
            def group(payload):
                row = json.loads(payload)
                return failure_group(row).casefold() if row.get('status') == 'failed' else ''
            db.create_function('failure_group', 1, group)
            filters.append('failure_group(payload)=?')
            args.append(reason.casefold())
        rows = db.execute('SELECT payload FROM records WHERE ' + ' AND '.join(filters)
                          + ' ORDER BY stamp DESC, rowid DESC LIMIT ? OFFSET ?', [*args, limit, offset])
        return [json.loads(payload) for (payload,) in rows]


def queue_attempt(workspace, device, item_id, result_id):
    with connection(workspace) as db:
        rows = db.execute("SELECT payload FROM records WHERE source='queue' AND device=? AND id IN (?,?)",
                          (device, f'{item_id}-{result_id}', f'{item_id}-interrupted'))
        for (payload,) in rows:
            entry = json.loads(payload)
            if entry.get('queue_item_id') == item_id and (entry.get('attempt_id') or entry.get('run_id') or entry.get('finished_at')) == result_id:
                return entry
    return None


def seed_runs(db, root, describe):
    """Discover directory changes and revisit traces that have no final event yet."""
    root = root.resolve()
    try:
        signature = str(root.stat().st_mtime_ns)
    except FileNotFoundError:
        signature = 'absent'
    prior = db.execute("SELECT value FROM meta WHERE name='runs_mtime'").fetchone()
    pending = {row[0] for row in db.execute("SELECT run_id FROM records WHERE source='run_dir' AND incomplete=1")}
    unchanged = bool(prior and prior[0] == signature)
    if unchanged and not pending:
        return
    known = pending if unchanged else {row[0] for row in db.execute("SELECT run_id FROM records WHERE source='run_dir'")}
    candidates = (root / name for name in pending) if unchanged else (root.iterdir() if signature != 'absent' else ())
    try:
        dirs = {path.name: path for path in candidates
                if path.is_dir() and _comparison_path(path.resolve().parent) == _comparison_path(root)
                and _comparison_path(path.resolve()) == _comparison_path(path)}
    except FileNotFoundError:
        dirs = {}
    entries = []
    missing = known - dirs.keys()
    for name in sorted((dirs.keys() - known) | (dirs.keys() & pending)):
        try:
            if entry := describe(dirs[name]):
                entries.append(entry)
            elif name in known:
                missing.add(name)
        except FileNotFoundError:
            continue
    if entries or missing or not unchanged:
        _begin_write(db)
        for entry in entries:
            put(db, 'run_dir', entry)
        db.executemany("DELETE FROM records WHERE source='run_dir' AND run_id=?", [(name,) for name in missing])
        if not unchanged:
            db.execute("INSERT OR REPLACE INTO meta VALUES ('runs_mtime',?)", (signature,))


def select(db, tasks, device, limit, offset):
    filters = ["(r.source='queue' OR NOT EXISTS (SELECT 1 FROM records q "
               "WHERE q.source='queue' AND q.run_id=r.run_id))"]
    args = []
    if tasks:
        filters.append('r.task IN (' + ','.join('?' for _ in tasks) + ')')
        args.extend(tasks)
    if device and device != 'all':
        filters.append("r.device IN ('',?)")
        args.append(device)
    query = ('SELECT r.source,r.payload,(SELECT COUNT(*) FROM records q WHERE q.run_id=r.run_id '
             "AND q.source='queue') FROM records r WHERE " + ' AND '.join(filters)
             + ' ORDER BY r.stamp DESC,r.rowid DESC LIMIT ? OFFSET ?')
    return [(source, json.loads(row), count) for source, row, count in db.execute(
        query, [*args, -1 if limit is None else limit, offset])]



def _anomaly_runs(db, *, device, since, until=None):
    filters = ["r.source='run_dir'", 'r.stamp>=?']
    params = [since]
    if device:
        filters.append("(r.device=? OR (r.device='' AND r.run_id<>'' AND EXISTS(SELECT 1 FROM records q "
                       "WHERE q.source='queue' AND q.run_id=r.run_id AND q.device=?)))")
        params.extend((device, device))
    if until is not None:
        filters.append('r.stamp<=?')
        params.append(until)
    for run_id, stamp, payload in db.execute("SELECT r.run_id,r.stamp,json_extract(r.payload,'$.anomalies') "
                                            'FROM records r WHERE ' + ' AND '.join(filters)
                                            + ' ORDER BY r.stamp DESC', params):
        rows = json.loads(payload or '[]')
        if isinstance(rows, list) and rows:
            yield run_id, stamp, rows


def read_anomaly_runs(workspace, *, device, since, until):
    """Read an existing history index without creating it or applying migrations."""
    from ..paths import within_project

    path = within_project(workspace / '.maaplus/console/history.db', workspace)
    if not path.is_file():
        return None
    database = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=.2)
    try:
        return list(_anomaly_runs(database, device=device, since=since, until=until))
    finally:
        database.close()


def anomaly_counts(workspace, *, device, since):
    by_type, cells, scenes = {}, {}, {}
    with connection(workspace) as db:
        for _, _, rows in _anomaly_runs(db, device=device, since=since):
            for row in rows:
                if not isinstance(row, dict) or type(row.get('count')) is not int:
                    continue
                kind, count = row.get('type'), row['count']
                by_type[kind] = by_type.get(kind, 0) + count
                if kind == 'INPUT_INEFFECTIVE' and isinstance(row.get('tile'), list) and len(row['tile']) == 2:
                    tile = tuple(row['tile'])
                    cells[tile] = cells.get(tile, 0) + count
                elif kind == 'UNRECOGNIZED_SCENE_OR_POPUP':
                    scene = str(row.get('scene') or 'unknown')
                    scenes[scene] = scenes.get(scene, 0) + count
    return {'classifications': by_type, 'ineffective_clicks': [
        {'x': x*80, 'y': y*80, 'width': 80, 'height': 80, 'count': count}
        for (x, y), count in sorted(cells.items())], 'unrecognized_scenes': scenes}
