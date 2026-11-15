"""Read-only native OCR of a saved image."""
import argparse
import json
import numpy as np
from PIL import Image
from maa.pipeline import JOCR
from maaplus import Tick
from yys.diagnostics import image_runtime


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('image')
    parser.add_argument('--roi', type=int, nargs=4, default=(0, 0, 1280, 720))
    args = parser.parse_args()
    with Image.open(args.image) as source:
        pixels = np.asarray(source.convert('RGB'))[:, :, ::-1].copy()
    with image_runtime() as runtime:
        hit = Tick(runtime, pixels).match(JOCR(roi=tuple(args.roi), expected=['.*'], threshold=0.7))
        print(json.dumps({'texts': hit.texts, 'boxes': hit.boxes}, ensure_ascii=False))
