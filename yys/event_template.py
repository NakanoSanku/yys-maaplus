"""Native template matching with image overrides scoped to the recognition context."""
from base64 import b64decode
from functools import lru_cache
from io import BytesIO
import json

from maa.custom_recognition import CustomRecognition
from maa.pipeline import JRecognitionType, JTemplateMatch
import numpy as np
from PIL import Image


@lru_cache(maxsize=16)
def _pixels(encoded):
    with Image.open(BytesIO(b64decode(encoded, validate=True)), formats=('PNG',)) as image:
        if image.width > 1280 or image.height > 720:
            raise ValueError('活动模板尺寸超出限制')
        return np.asarray(image.convert('RGB'))[:, :, ::-1].copy()


class EventTemplate(CustomRecognition):
    def analyze(self, context, argv):
        params = json.loads(argv.custom_recognition_param)
        template = _pixels(params['png'])
        roi = tuple(argv.roi)
        if template.shape[1] > roi[2] or template.shape[0] > roi[3]:
            return None
        local = context.clone()
        name = params['name']
        if not local.override_image(name, template):
            raise RuntimeError('无法加载本次识别的活动模板')
        detail = local.run_recognition_direct(
            JRecognitionType.TemplateMatch,
            JTemplateMatch(roi=roi, template=[name], threshold=[params['threshold']]), argv.image,
        )
        if detail is None or not detail.hit or detail.box is None:
            return None
        return self.AnalyzeResult(box=detail.box, detail={'template': name})
