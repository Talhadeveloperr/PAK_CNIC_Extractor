import pytesseract
from PIL import Image
import numpy as np

from config import TESSERACT_CMD, OCR_OEM, OCR_PSM, OCR_WHITELIST, OCR_LANG

pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD


def _build_config(psm=OCR_PSM, whitelist=OCR_WHITELIST):
    cfg = f"--oem {OCR_OEM} --psm {psm}"
    if whitelist:
        cfg += f" -c tessedit_char_whitelist={whitelist}"
    return cfg


def run_ocr(image, psm=OCR_PSM, whitelist=OCR_WHITELIST):
    if isinstance(image, np.ndarray):
        pil_image = Image.fromarray(image)
    else:
        pil_image = image

    config = _build_config(psm=psm, whitelist=whitelist)
    text = pytesseract.image_to_string(pil_image, lang=OCR_LANG, config=config)
    return text


def run_ocr_full_text(image):
    return run_ocr(image, psm=6, whitelist=None)


def get_ocr_confidence(image):
    if isinstance(image, np.ndarray):
        pil_image = Image.fromarray(image)
    else:
        pil_image = image

    config = _build_config()
    data = pytesseract.image_to_data(
        pil_image, lang=OCR_LANG, config=config, output_type=pytesseract.Output.DICT
    )
    confidences = [int(c) for c in data.get("conf", []) if c not in ("-1", -1)]
    if not confidences:
        return 0.0
    return sum(confidences) / len(confidences)
