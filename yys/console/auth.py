"""In-memory LAN pairing, session management, and loopback checks for console."""
from __future__ import annotations

from dataclasses import dataclass
import ipaddress
import secrets
import socket
import threading
import time
from typing import Any, Callable, Sequence
from urllib.parse import urlsplit


SESSION_COOKIE_NAME = 'yys_console_session'
SESSION_IDLE_TTL_SECONDS = 7 * 24 * 60 * 60
PAIR_RATE_LIMIT_WINDOW_SECONDS = 60.0
PAIR_RATE_LIMIT_MAX_FAILURES = 10
ADMIN_ONLY_DETAIL = '当前为手机远程控制会话，涉及设备管理、配置修改与安全开关的操作请在电脑上操作'

_LOOPBACK_HOSTNAMES = ('127.0.0.1', 'localhost', '::1', 'testserver')
_RFC1918_NETWORKS = (
    ipaddress.IPv4Network('10.0.0.0/8'),
    ipaddress.IPv4Network('172.16.0.0/12'),
    ipaddress.IPv4Network('192.168.0.0/16'),
)
_IPV6_ULA_NETWORK = ipaddress.IPv6Network('fc00::/7')
_MAX_SESSIONS = 256
_MAX_FAILURE_CLIENTS = 4096


def is_private_ip(addr: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return True for RFC 1918 IPv4 addresses or IPv6 ULA addresses."""
    if isinstance(addr, ipaddress.IPv4Address):
        return any(addr in net for net in _RFC1918_NETWORKS)
    if addr.ipv4_mapped is not None:
        return any(addr.ipv4_mapped in net for net in _RFC1918_NETWORKS)
    return addr in _IPV6_ULA_NETWORK


def is_private_ipv4_str(host: str | None) -> bool:
    if not host:
        return False
    try:
        addr = ipaddress.ip_address(host.strip())
    except ValueError:
        return False
    return isinstance(addr, ipaddress.IPv4Address) and any(addr in net for net in _RFC1918_NETWORKS)


def is_loopback_client(host: str | None) -> bool:
    """Return True only when the direct ASGI peer address is loopback (or TestClient sentinel)."""
    if not host:
        return False
    cleaned = host.strip().lower()
    if not cleaned:
        return False
    cleaned = cleaned.strip('[]').split('%', 1)[0]
    if cleaned == 'testclient':
        return True
    try:
        addr = ipaddress.ip_address(cleaned)
    except ValueError:
        return False
    if addr.is_loopback:
        return True
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        return addr.ipv4_mapped.is_loopback
    return False


def resolve_bind_host(host: str | None, *, lan: bool) -> str:
    """Resolve and validate the bind address for local-only vs `--lan` mode."""
    if host is None:
        return '0.0.0.0' if lan else '127.0.0.1'
    cleaned = host.strip()
    if not cleaned:
        raise ValueError('--host 不能为空')
    if not lan:
        return cleaned

    normalized = cleaned.strip('[]').split('%', 1)[0].lower()
    if normalized == 'localhost':
        return cleaned
    try:
        addr = ipaddress.ip_address(normalized)
    except ValueError as exc:
        raise ValueError(f'启用 --lan 时禁止绑定非私网或未知主机地址: {cleaned}') from exc

    if addr.is_unspecified or addr.is_loopback or is_private_ip(addr):
        return cleaned
    raise ValueError(f'启用 --lan 时禁止绑定公网或非私网地址 ({cleaned})，仅允许私网 IP、回环地址或 0.0.0.0')


def discover_private_ipv4_addresses(*, bind_host: str | None = None) -> list[str]:
    """Discover private RFC 1918 IPv4 addresses on this machine using stdlib only."""
    if bind_host:
        normalized = bind_host.strip().strip('[]').split('%', 1)[0]
        if normalized.lower() == 'localhost':
            return []
        try:
            addr = ipaddress.ip_address(normalized)
        except ValueError:
            return []
        if isinstance(addr, ipaddress.IPv4Address) and is_private_ip(addr):
            return [str(addr)]
        if not addr.is_unspecified:
            return []

    candidates: list[str] = []

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(('192.0.2.1', 80))
        route_ip = sock.getsockname()[0]
        if is_private_ipv4_str(route_ip):
            candidates.append(route_ip)
    except OSError:
        pass
    finally:
        sock.close()

    try:
        infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        infos = []
    for info in infos:
        ip_str = str(info[4][0])
        if is_private_ipv4_str(ip_str):
            candidates.append(ip_str)

    return list(dict.fromkeys(candidates))


def format_pairing_urls(ips: Sequence[str], port: int, token: str) -> list[str]:
    return [f'http://{ip}:{port}/?pair={token}' for ip in ips]


def is_allowed_origin(origin: str | None, *, host_header: str | None, lan: bool,
                      scheme: str = 'http') -> bool:
    """Validate Origin header: loopback origins, or in LAN mode same-origin matching Host."""
    if not origin:
        return True
    try:
        parsed = urlsplit(origin)
    except ValueError:
        return False
    if not parsed.scheme or not parsed.netloc:
        return False
    if parsed.username is not None or parsed.password is not None:
        return False

    if lan:
        # Origin is a serialized HTTP origin, not an arbitrary URL. Parse ports
        # before accepting even loopback origins (urlsplit defers validation).
        try:
            origin_port = parsed.port
        except ValueError:
            return False
        if (parsed.scheme not in ('http', 'https') or parsed.path or parsed.query
                or parsed.fragment or any(c.isspace() for c in origin)):
            return False

    hostname = (parsed.hostname or '').strip().lower()
    if hostname in _LOOPBACK_HOSTNAMES:
        return True

    if not lan:
        return False

    if parsed.scheme.lower() not in ('http', 'https'):
        return False
    host_val = (host_header or '').strip().lower()
    if not host_val:
        return False
    try:
        target = urlsplit(f'//{host_val}')
        target_port = target.port
    except ValueError:
        return False
    scheme = {'ws': 'http', 'wss': 'https'}.get(scheme, scheme)
    default_port = 443 if scheme == 'https' else 80
    return (parsed.scheme == scheme and hostname == target.hostname
            and (origin_port if origin_port is not None else (443 if parsed.scheme == 'https' else 80))
            == (target_port if target_port is not None else default_port))


@dataclass(frozen=True, slots=True)
class PairAttemptResult:
    ok: bool
    status_code: int
    session_id: str | None = None
    detail: str = ''


class LanAuthManager:
    """Thread-safe in-memory store for pairing token, active sessions, and rate limits."""

    def __init__(
        self,
        *,
        lan: bool,
        pairing_token: str | None = None,
        idle_ttl_seconds: float = SESSION_IDLE_TTL_SECONDS,
        rate_limit_window_seconds: float = PAIR_RATE_LIMIT_WINDOW_SECONDS,
        rate_limit_max_failures: int = PAIR_RATE_LIMIT_MAX_FAILURES,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._lan = bool(lan)
        self._pairing_token = pairing_token if pairing_token is not None else secrets.token_urlsafe(32)
        self._idle_ttl_seconds = float(idle_ttl_seconds)
        self._rate_limit_window = float(rate_limit_window_seconds)
        self._rate_limit_max_failures = int(rate_limit_max_failures)
        self._clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._sessions: dict[str, float] = {}
        self._failures: dict[str, list[float]] = {}

    @property
    def lan_enabled(self) -> bool:
        return self._lan

    @property
    def pairing_token(self) -> str:
        with self._lock:
            return self._pairing_token

    def _prune_sessions_locked(self, now: float) -> None:
        cutoff = now - self._idle_ttl_seconds
        expired = [sid for sid, last_seen in self._sessions.items() if last_seen < cutoff]
        for sid in expired:
            del self._sessions[sid]

    def _prune_failures_locked(self, client_key: str, now: float) -> list[float]:
        cutoff = now - self._rate_limit_window
        recent = [ts for ts in self._failures.get(client_key, ()) if ts >= cutoff]
        if recent:
            self._failures[client_key] = recent
        else:
            self._failures.pop(client_key, None)
        return recent

    def attempt_pair(self, token: Any, client_host: str | None) -> PairAttemptResult:
        if not self._lan:
            return PairAttemptResult(
                ok=False,
                status_code=403,
                detail='当前未启用局域网访问（请使用 yys console --lan 启动）',
            )

        client_key = (client_host or '').strip() or '__unknown__'
        with self._lock:
            now = self._clock()
            self._prune_sessions_locked(now)
            recent_failures = self._prune_failures_locked(client_key, now)
            if len(recent_failures) >= self._rate_limit_max_failures:
                return PairAttemptResult(
                    ok=False,
                    status_code=429,
                    detail='配对尝试过于频繁，请 1 分钟后再试',
                )

            candidate = token if isinstance(token, str) else ''
            # compare_digest(str, str) raises on non-ASCII user input. Bytes
            # keep all malformed/unicode attempts on the ordinary failure path.
            matched = bool(candidate) & secrets.compare_digest(
                candidate.encode('utf-8', errors='replace'), self._pairing_token.encode('utf-8'))
            if not matched:
                if client_key not in self._failures and len(self._failures) >= _MAX_FAILURE_CLIENTS:
                    oldest_key = next(iter(self._failures))
                    self._failures.pop(oldest_key, None)
                self._failures.setdefault(client_key, []).append(now)
                return PairAttemptResult(
                    ok=False,
                    status_code=401,
                    detail='配对令牌无效或已失效',
                )

            self._failures.pop(client_key, None)
            if len(self._sessions) >= _MAX_SESSIONS:
                oldest_sid = min(self._sessions, key=self._sessions.__getitem__)
                del self._sessions[oldest_sid]
            session_id = secrets.token_urlsafe(32)
            self._sessions[session_id] = now
            return PairAttemptResult(ok=True, status_code=200, session_id=session_id)

    def validate_session(self, session_id: str | None, *, touch: bool = True) -> bool:
        if not self._lan or not session_id:
            return False
        with self._lock:
            now = self._clock()
            last_seen = self._sessions.get(session_id)
            if last_seen is None:
                return False
            if now - last_seen > self._idle_ttl_seconds:
                del self._sessions[session_id]
                return False
            if touch:
                self._sessions[session_id] = now
            return True

    def session_count(self) -> int:
        if not self._lan:
            return 0
        with self._lock:
            self._prune_sessions_locked(self._clock())
            return len(self._sessions)

    def revoke_all(self) -> str:
        with self._lock:
            self._sessions.clear()
            self._failures.clear()
            self._pairing_token = secrets.token_urlsafe(32)
            return self._pairing_token
