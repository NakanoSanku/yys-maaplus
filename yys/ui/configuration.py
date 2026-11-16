"""Typed workbench configuration. Page modules own the actual saved definitions."""
from copy import deepcopy
from dataclasses import asdict, fields
import math
from pathlib import Path
import re

from maa.pipeline import JTemplateMatch, JOCR, JCustomRecognition

TYPES = {'template': JTemplateMatch, 'ocr': JOCR, 'custom': JCustomRecognition}
IMAGE_ROOT = Path(__file__).resolve().parents[2] / 'resource/image'


def describe(marker, area=None):
    kind = next((name for name, cls in TYPES.items() if isinstance(marker, cls)), None)
    if kind is None:
        raise ValueError('工作台暂不支持此识别类型')
    return {'kind': kind, 'params': asdict(marker), 'click_area': list(area) if area is not None else None}


def rectangle(value, *, allow_empty=False):
    if not isinstance(value, (list, tuple)) or len(value) != 4 or any(type(x) is not int for x in value):
        raise ValueError('区域必须是四个整数：x、y、宽、高')
    x, y, width, height = value
    minimum = 0 if allow_empty else 1
    if x < 0 or y < 0 or width < minimum or height < minimum or x+width > 1280 or y+height > 720:
        raise ValueError('区域必须位于 1280×720 截图内')
    return tuple(value)


def image_path(name, root=IMAGE_ROOT):
    if not isinstance(name, str) or not name or '\\' in name or ':' in name:
        raise ValueError('模板路径必须是 resource/image 下的相对路径')
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()) or path.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.bmp'):
        raise ValueError('模板路径超出图片目录或格式不支持')
    if not path.is_file():
        raise ValueError(f'模板图片不存在：{name}')
    return path


def _threshold(value):
    values = value if isinstance(value, list) else [value]
    if not values or len(values) > 32 or any(type(v) not in (float, int) or not math.isfinite(v) or not 0 <= v <= 1 for v in values):
        raise ValueError('识别阈值必须在 0 到 1 之间')


def validate_definition(value, *, image_root=IMAGE_ROOT):
    if not isinstance(value, dict) or set(value) != {'kind', 'params', 'click_area'}:
        raise ValueError('识别配置需要 kind、params、click_area')
    kind, params = value['kind'], deepcopy(value['params'])
    if kind not in TYPES or not isinstance(params, dict):
        raise ValueError('未知的识别类型或参数')
    if set(params) - {f.name for f in fields(TYPES[kind])}:
        raise ValueError('包含未知识别参数')
    params['roi'] = rectangle(params.get('roi', [0, 0, 1280, 720]), allow_empty=True)
    if 'threshold' in params:
        _threshold(params['threshold'])
    templates = params.get('template', [])
    if kind == 'ocr':
        expected = params.get('expected', [])
        if not isinstance(expected, list) or not expected or len(expected) > 32:
            raise ValueError('请填写至少一个 OCR 文字或正则表达式')
        for item in expected:
            if not isinstance(item, str) or len(item) > 500:
                raise ValueError('OCR 表达式过长或类型错误')
            try:
                re.compile(item)
            except re.error as exc:
                raise ValueError(f'OCR 正则表达式无效：{exc}') from exc
    elif kind == 'custom':
        algorithm = params.get('custom_recognition')
        custom = params.get('custom_recognition_param')
        if not isinstance(custom, dict) or algorithm not in ('LegacyMultiColor', 'LegacyColorTemplate'):
            raise ValueError('仅支持已注册的多点颜色和颜色模板识别')
        tolerance = custom.get('tolerance', 30)
        if type(tolerance) is not int or not 0 <= tolerance <= 255:
            raise ValueError('颜色容差必须是 0 到 255 的整数')
        if algorithm == 'LegacyColorTemplate':
            templates = custom.get('templates', [])
            _threshold(custom.get('thresholds', [.8]))
        else:
            color = lambda v: isinstance(v, str) and re.fullmatch(r'#[0-9A-Fa-f]{6}', v)
            points = custom.get('points', [])
            if not color(custom.get('first')) or not isinstance(points, list) or len(points) > 256:
                raise ValueError('多点颜色需要 #RRGGBB 主颜色和有效采样点')
            for point in points:
                if (not isinstance(point, (list, tuple)) or len(point) != 3 or
                        any(type(n) is not int or abs(n) > 1280 for n in point[:2]) or not color(point[2])):
                    raise ValueError('颜色采样点格式应为 [dx, dy, "#RRGGBB"]')
    if kind == 'template' or kind == 'custom' and params['custom_recognition'] == 'LegacyColorTemplate':
        if not isinstance(templates, list) or not 1 <= len(templates) <= 32:
            raise ValueError('请选择至少一张模板图片')
        for template in templates:
            image_path(template, image_root)
    area = value['click_area']
    if area is not None:
        area = rectangle(area)
    try:
        marker = TYPES[kind](**params)
    except (TypeError, ValueError) as exc:
        raise ValueError(f'识别参数无效：{exc}') from exc
    return marker, area


def apply_configuration(namespace, config):
    """Called at the end of a page on process startup, before tasks are registered.

    Existing marker identities are preserved so page classes and compatibility
    aliases observe the same parameters. Never called by a running workbench save.
    """
    locators, areas = namespace['LOCATORS'], namespace['CLICK_AREAS']
    for key, value in config.items():
        marker, area = validate_definition(value)
        if key in locators:
            old = locators[key]
            if type(old) is not type(marker):
                raise ValueError(f'不能改变已有识别项类型：{key}')
            for field in fields(marker):
                setattr(old, field.name, deepcopy(getattr(marker, field.name)))
        else:
            from maaplus import UI
            named = type(namespace['SCREEN_ID'].title() + 'WorkbenchUI', (UI,), {key: marker})
            locators[key] = getattr(named, key)
        if area is None:
            areas.pop(key, None)
        else:
            areas[key] = area
