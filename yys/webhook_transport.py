"""Resolve and pin user-configured HTTP destinations before connecting."""
from contextlib import closing
from http.client import HTTPConnection, HTTPSConnection
from ipaddress import ip_address, ip_network
import socket
from time import monotonic
from urllib.parse import urlsplit


_LAN = tuple(map(ip_network, ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', 'fc00::/7')))
_TRANSLATION = tuple(map(ip_network, ('64:ff9b::/96', '64:ff9b:1::/48', '2002::/16', '2001::/32')))


class WebhookAddressError(ValueError):
    """A destination is outside the addresses the local operator approved."""


def _allowed(value, allow_private):
    address = ip_address(value)
    address = getattr(address, 'ipv4_mapped', None) or address
    if (address.is_loopback or address.is_link_local or address.is_multicast or address.is_unspecified
            or address.is_reserved or any(address in network for network in _TRANSLATION)):
        return False
    return address.is_global or (allow_private and any(address in network for network in _LAN))


def validate_host(host, allow_private):
    if not isinstance(host, str) or not host or '%' in host or host.lower().rstrip('.') == 'localhost':
        raise WebhookAddressError('Webhook 不允许访问本机或受限制的网络地址')
    try:
        address = ip_address(host)
    except ValueError:
        return  # A hostname is checked against all DNS answers at send time.
    if not _allowed(address, allow_private):
        raise WebhookAddressError('Webhook 不允许访问本机或受限制的网络地址')


def _destination(host, port, allow_private, *, all_addresses=False):
    validate_host(host, allow_private)
    rows = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    addresses = tuple(dict.fromkeys(info[4][0] for info in rows))
    if (not addresses or any(len(info[4]) == 4 and info[4][3] for info in rows)
            or any(not _allowed(addr, allow_private) for addr in addresses)):
        raise WebhookAddressError('Webhook 目标解析为受限制的网络地址')
    return addresses if all_addresses else addresses[0]


def _connect(addresses, port, timeout, wrap=None):
    deadline = monotonic() + timeout
    for index, address in enumerate(addresses):
        stream = None
        try:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError('连接远端超时')
            stream = socket.create_connection((address, port), remaining / (len(addresses) - index))
            connection = wrap(stream) if wrap is not None else stream
            connection.settimeout(timeout)
            return connection
        except OSError:
            if stream is not None:
                stream.close()
            if index + 1 == len(addresses):
                raise


class _PinnedHTTP(HTTPConnection):
    def __init__(self, hostname, addresses, port, timeout):
        super().__init__(hostname, port, timeout=timeout)
        self.addresses = addresses

    def connect(self):
        self.sock = _connect(self.addresses, self.port, self.timeout)


class _PinnedTLS(HTTPSConnection):
    def __init__(self, hostname, addresses, port, timeout, context=None):
        super().__init__(hostname, port, timeout=timeout, context=context)
        self.addresses = addresses

    def connect(self):
        self.sock = _connect(self.addresses, self.port, self.timeout,
                             lambda stream: self._context.wrap_socket(stream, server_hostname=self.host))


def send(request, *, timeout, allow_private=False):
    return exchange(request, timeout=timeout, allow_private=allow_private)[0]


def exchange(request, *, timeout, allow_private=False, max_bytes=0, context=None):
    parts = urlsplit(request.full_url)
    if parts.scheme not in ('http', 'https') or parts.username is not None or parts.fragment:
        raise WebhookAddressError('目标须为无内嵌凭据的 HTTP(S) 地址')
    port = parts.port or (443 if parts.scheme == 'https' else 80)
    addresses = _destination(parts.hostname, port, allow_private, all_addresses=True)
    connection = (_PinnedTLS(parts.hostname, addresses, port, timeout, context=context) if parts.scheme == 'https'
                  else _PinnedHTTP(parts.hostname, addresses, port, timeout))
    # Keep the original authority for virtual hosting. Only the socket uses the pinned address.
    headers = {name: value for name, value in request.header_items() if name.lower() != 'host'}
    headers['Host'] = parts.netloc
    path = parts.path or '/'
    if parts.query:
        path = f'{path}?{parts.query}'
    with closing(connection):
        connection.request(request.get_method(), path, body=request.data, headers=headers)
        with connection.getresponse() as response:
            content = response.read(max_bytes + 1) if max_bytes else b''
            if len(content) > max_bytes:
                raise ValueError('远端响应超出大小限制')
            return response.status, {key.lower(): value for key, value in response.getheaders()}, content
