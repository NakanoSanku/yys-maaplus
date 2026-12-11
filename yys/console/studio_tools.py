"""Console Studio operations, using observed screenshots without sending game input."""
from base64 import b64decode, b64encode
from io import BytesIO
from math import isfinite

import numpy as np
from PIL import Image

from ..bootstrap import QueueResourceCache
from ..persistence import Journal
from ..ui.skin_calibration import LABELS, PROFILE_LOCK, invalidate_skin_profiles

_STUDIO_RESOURCES = QueueResourceCache()


def observed_image(service, device_id, timestamp=None):
    pixels, captured = service.get_screenshot_png(device_id)
    if not pixels:
        raise ValueError('请先刷新设备截图')
    if timestamp is not None and timestamp != captured:
        raise ValueError('截图已更新，请在新画面上重新标定')
    with Image.open(BytesIO(pixels)) as source:
        if source.width * 9 != source.height * 16:
            raise ValueError('请使用 16:9 横屏截图')
        return source.convert('RGB').resize((1280, 720), Image.Resampling.BILINEAR)


def skin_store(service, device_id, account_id):
    service._ensure_device(device_id)
    key = service._account_for(device_id, account_id)
    root = service._device_state_root(device_id, key)
    if root is None:
        raise ValueError('未找到账号或设备目录')
    return Journal('skin_profile', root)


def skin_profile(service, device_id, account_id, *, payload=None, remove=None):
    store = skin_store(service, device_id, account_id)
    with PROFILE_LOCK:
        labels = store.read().get('labels', {})
        if remove is not None:
            if remove not in LABELS:
                raise ValueError('请选择可标定的入口')
            labels.pop(remove, None)
            store.write({'labels': labels})
            invalidate_skin_profiles()
        if payload is not None:
            if set(payload) != {'label', 'box', 'threshold', 'captured_at'} or payload['label'] not in LABELS:
                raise ValueError('须选择入口、截图和识别范围')
            from ..plugins import Marker
            rule = Marker.parse({'roi': payload['box'], 'text': payload['label'], 'threshold': payload['threshold']})
            if not isinstance(payload['captured_at'], str) or not payload['captured_at']:
                raise ValueError('缺少截图时间')
            img = observed_image(service, device_id, payload['captured_at'])
            x, y, w, h = rule.roi
            sample = img.crop((x, y, x+w, y+h))
            if np.asarray(sample).std() < 15:
                raise ValueError('选区缺少可区分的图像特征')
            output = BytesIO()
            sample.save(output, format='PNG')
            labels[payload['label']] = {'box': list(rule.roi), 'threshold': rule.threshold,
                                        'png': b64encode(output.getvalue()).decode('ascii')}
            store.write({'labels': labels})
            invalidate_skin_profiles()
        return {'labels': {label: {'box': data['box'], 'threshold': data.get('threshold', .94)}
                           for label, data in labels.items() if label in LABELS and isinstance(data, dict) and 'box' in data}}


def skin_test(service, device_id, account_id, label):
    if label not in LABELS:
        raise ValueError('请选择可标定的入口')
    entry = skin_store(service, device_id, account_id).read().get('labels', {}).get(label)
    if not entry:
        raise ValueError('请先保存入口标定')
    x, y, w, h = entry['box']
    frame = observed_image(service, device_id).crop((x, y, x+w, y+h))
    with Image.open(BytesIO(b64decode(entry['png'], validate=True))) as template:
        target = np.array(template.convert('RGB'), dtype=float)
    observed = np.array(frame, dtype=float)
    if target.shape != observed.shape:
        raise ValueError('模板尺寸无效')
    if 'threshold' in entry:
        target -= target.mean()
        observed -= observed.mean()
        norm = np.linalg.norm(target) * np.linalg.norm(observed)
        score = float((target * observed).sum() / norm) if norm > 0 else 0.
        hit = score + 1e-8 >= entry['threshold']
    else:
        mean = np.abs(target - observed).mean()
        score, hit = 1. - float(mean)/255., mean <= 6.
    return {'items': [{'name': label, 'hit': bool(hit), 'box': entry['box'], 'score': round(score, 4)}]}


def config_change(service, payload, *, migrate):
    from dataclasses import asdict
    from difflib import unified_diff
    from hashlib import sha256
    from ..config_migrations import migrate_file, migration_preview
    from ..profiles import apply_profile
    device_id, account_id = payload.get('device_id', ''), payload.get('account_id', '')
    if account_id and not device_id:
        raise ValueError('选择账号时必须指定模拟器')
    config = payload.get('config_file', '')
    apply = payload.get('dry_run') is False
    if apply and payload.get('confirmed') is not True:
        raise ValueError('请先预览并明确确认')
    with service._config_lock, service._lock:
        if device_id:
            device = service._ensure_device(device_id)
            if account_id:
                account_id = service._account_for(device_id, account_id)
                config = device.accounts[account_id].config_file
        path = service._config_path_for(config_file=config, device_id=device_id)
        previous = path.read_bytes() if path.is_file() else b''
        revision = sha256(previous).hexdigest()
        if apply and revision != payload.get('revision'):
            raise ValueError('配置已改变，请重新预览')
        if migrate:
            before, after, report = migration_preview(path)
            diff = ''.join(unified_diff(before.splitlines(True), after.splitlines(True), fromfile=path.name, tofile=path.name))
            if apply:
                migrate_file(path, dry_run=False)
                service.broadcaster.publish({'type': 'task_defaults_updated'})
            return {'saved': apply, 'revision': revision, 'diff': diff, 'warnings': [], **asdict(report)}
        if not device_id:
            raise ValueError('导入配套定时规则需要选择模拟器')
        name = payload.get('profile')
        preview = apply_profile(path, name, dry_run=True)
        suffix = sha256((device_id + '/' + account_id).encode()).hexdigest()[:12]
        plan = {**preview['plan'], 'id': preview['plan']['id'] + '-' + suffix}
        schedule = {**preview['schedule'], 'id': plan['id'] + '-daily', 'device_id': device_id,
                    'account_id': account_id, 'target_key': plan['id'], 'auto_start': False}
        result = {**preview, 'revision': revision, 'plan': plan, 'schedule': schedule}
        if not apply:
            return result
        existing_schedule = any(row['id'] == schedule['id'] for row in service.list_schedules()['rules'])
        created_plan = created_schedule = False
        try:
            if plan['id'] not in service._presets:
                service.save_preset(plan['name'], plan['items'], preset_id=plan['id'], rounds=plan['rounds'], rest=plan['rest'])
                created_plan = True
            if not existing_schedule:
                service.upsert_schedule(schedule)
                created_schedule = True
            applied = apply_profile(path, name, dry_run=False, confirmed=True)
            if not applied['saved']:
                raise ValueError('配置未保存')
        except Exception:
            if created_schedule:
                service.delete_schedule(schedule['id'])
            if created_plan:
                service.delete_preset(plan['id'])
            raise
        service.broadcaster.publish({'type': 'task_defaults_updated'})
        return {**result, 'saved': True}


def test_event(service, events, event_id, device_id):
    from maaplus import Tick
    from ..diagnostics import image_runtime
    from ..ui.screens.activities.monthly_challenge_1 import declarative_markers
    pack = events.load(event_id)
    image = np.asarray(observed_image(service, device_id))[..., ::-1].copy()
    with image_runtime(compact=True, resource_loader=_STUDIO_RESOURCES) as runtime:
        tick = Tick(runtime, image)
        result = []
        for name, marker in declarative_markers(pack).items():
            match = tick.match(marker)
            score = match.score if match and match.score is not None else 0
            result.append({'name': name, 'hit': bool(match), 'box': list(match.box) if match and match.box else None,
                           'score': float(score) if isfinite(score) else 0.})
    return {'items': result}
