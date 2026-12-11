"""Pure destination and header policy checks. Every socket operation is mocked."""
import pytest

from yys import webhook_transport
from yys.notifications import PushConfig, PushError, send_push


@pytest.mark.parametrize('host', ['127.0.0.1', '[::1]', '169.254.169.254', '0.0.0.0', '224.0.0.1'])
def test_special_networks_remain_blocked_with_local_lan_opt_in(host):
    with pytest.raises(ValueError, match='受限制'):
        PushConfig(provider='webhook', url=f'https://{host}/', allow_private_webhook=True)


@pytest.mark.parametrize('header', ['HOST', 'Cookie', 'Transfer-Encoding', 'Connection'])
def test_transport_headers_cannot_replace_request_boundary(header):
    with pytest.raises(ValueError, match='传输控制'):
        PushConfig(provider='webhook', url='https://notify.example/', headers={header: 'test'})


def test_all_returned_dns_addresses_must_be_permitted(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail('blocked destination must never connect')

    monkeypatch.setattr(webhook_transport.socket, 'getaddrinfo', lambda *a, **kw: [
        (2, 1, 6, '', ('1.1.1.1', 443)), (2, 1, 6, '', ('192.168.2.3', 443)),
    ])
    monkeypatch.setattr(webhook_transport, '_PinnedTLS', unexpected)
    with pytest.raises(PushError, match='受限制'):
        send_push(PushConfig(provider='webhook', url='https://notify.example/'), 'title', 'content')
    assert webhook_transport._destination('notify.example', 443, allow_private=True) == '1.1.1.1'
