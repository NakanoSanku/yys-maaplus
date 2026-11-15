# Native OCR model

PP-OCRv6_small, reused byte-for-byte from the read-only MaaYYS resource bundle.
`source.json` records the pinned MaaCommonAssets commit, URLs, sizes and SHA-256.
The two ONNX hashes and character dictionary were verified against that manifest.
The accompanying upstream license is retained. No Python dependency was upgraded.

Official sources checked on 2026-11-12 before choosing this model:

- [PaddleOCR production OCR pipeline](https://github.com/PaddlePaddle/PaddleOCR/blob/main/docs/version3.x/pipeline_usage/OCR.en.md): PP-OCRv6 family; small is the mobile/efficiency tier compatible with this native workload.
- [MaaCommonAssets pinned models](https://github.com/MaaXYZ/MaaCommonAssets/tree/dabcd4681ac990dc4361de26416d986abd80e4aa/OCR/ppocr_v6/small).

`JOCR(model="")` loads this directory through the existing MaaFramework resource.
Foster OCR goes through `tick.match(OCR.foster_time)`; two readings must parse and
agree within three minutes. Empty/ambiguous OCR is an error, never zero remaining.
The native synthetic test passed. No live foster countdown was captured in Round 3.
These model files are runtime assets, not curated screenshot fixtures.
