"""Seeded regression properties for the state and safety boundaries added in Wave 1."""
from base64 import b64encode
from dataclasses import replace
from hashlib import sha256
import hmac
import json
import random
import string

import pytest

from yys.accounts import account_id
from yys.config_migrations import migrate_config_dict, patch_document
from yys.console.models import QueueItem
from yys.console.plans import admission, settle_budget
from yys.handlers.soul_cleanup import Soul, eligible
from yys.notifications import PushConfig
from yys.notification_channels import provider_request
from yys.persistence import device_state_root
from yys.plugins import _asset, event_id
from yys.settings import Settings


@pytest.mark.parametrize('seed', range(512))
def test_wave1_safety_and_resource_invariants(seed, tmp_path):
    rng = random.Random(seed)
    cap, cost = rng.randrange(1, 2000), rng.randrange(3, 50)
    free = rng.randrange(cap + 1)
    run = {'items': [{'task': 'secret', 'stamina_cost': cost}], 'max_stamina_budget': cap,
           'budget_reserved': cap - free}
    first = run['budget_reserved']
    item = QueueItem('demo-job', 'secret', times=rng.randrange(1, 50), plan_index=0)
    note, _, battles = admission(run, item)
    assert 0 <= run['budget_reserved'] <= cap
    if note:
        assert run['budget_reserved'] == first
    else:
        assert battles and run['budget_reserved'] == first + battles * cost
        spent = rng.randrange(battles + 1)
        item.budget_battle_limit = battles
        settle_budget(run, item, {'stamina_battles': spent})
        assert run['budget_reserved'] == first + spent * cost

    cleanup = replace(Settings().soul_cleanup, mode=rng.choice(('feed', 'offer', 'discard')),
                      max_stars=rng.randrange(1, 6), main_stats=('攻击',))
    soul = Soul('测试', 6, False, False, '攻击', ())
    assert not eligible(soul, cleanup)
    assert not eligible(replace(soul, stars=rng.randrange(1, 7), locked=True, discarded=True), cleanup)

    suffix = ''.join(rng.choices(string.ascii_lowercase + string.digits, k=rng.randrange(1, 28)))
    player = account_id('g' + suffix)
    other = account_id('h' + suffix)
    path = device_state_root(tmp_path, 'offline-device', player)
    assert path.is_relative_to(tmp_path) and path != device_state_root(tmp_path, 'offline-device', other)
    with pytest.raises(ValueError):
        account_id(player + rng.choice((' ', ':', '/', '\\', '\n', '\x00')))
    assert _asset(event_id(player) + '.png').endswith('.png')
    with pytest.raises(ValueError):
        _asset(player + rng.choice((' jpg', '.gif', '.PNG ', '\n', '\x00')))

    decimal = rng.randrange(1, 100)
    original = f'\ufeff# 配置 {suffix}\r\n[device]\r\ninterval_ms = {decimal} # 保留\r\n'
    patched = patch_document(original, {'device': {'interval_ms': decimal + 1}})
    assert patched == original.replace(f'= {decimal} ', f'= {decimal + 1} ')
    assert patch_document(patched, {'device': {'interval_ms': decimal + 1}}) == patched
    migrated, _ = migrate_config_dict({'shop': {'one_click': False}, 'team': {'max_attacks': decimal}})
    assert migrate_config_dict(migrated)[0] == migrated

    secret, token = 'offline-secret-' + suffix, 'offline-token-' + suffix
    config = PushConfig(provider='feishu', token=token, signing_secret=secret)
    request = provider_request(config, '标题', '消息', timestamp=decimal)
    signature = hmac.new(f'{decimal}\n{secret}'.encode(), b'', sha256).digest()
    assert json.loads(request.data)['sign'] == b64encode(signature).decode()
    public = str(config.public_view()) + repr(config)
    assert secret not in public and token not in public
