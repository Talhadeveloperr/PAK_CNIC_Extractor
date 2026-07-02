import cv2
import numpy as np
import re

# NADRA CNIC chip is a gold/tan smart-card contact plate located in the
# left column, roughly between the header and the "Father Name" row. This is
# a formality check, not a security-critical one, so it just confirms the
# region isn't blank rather than doing strict shape matching.
CHIP_ROI = (0.02, 0.24, 0.30, 0.46)  # x1, y1, x2, y2 as fractions of image size
CHIP_MIN_STD_DEV = 8


def _crop_roi(image, roi):
    h, w = image.shape[:2]
    x1, y1, x2, y2 = roi
    return image[int(y1 * h):int(y2 * h), int(x1 * w):int(x2 * w)]


def detect_chip(image) -> bool:
    roi = _crop_roi(image, CHIP_ROI)
    if roi.size == 0:
        return False

    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    return bool(np.std(gray) > CHIP_MIN_STD_DEV)



def detect_photo(image) -> bool:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]

    right_region = gray[:, int(w * 0.6):]
    if right_region.size == 0:
        return False

    std_dev = np.std(right_region)
    return std_dev > 25


def detect_pakistan_text(text: str) -> bool:
    return bool(re.search(r"PAKISTAN", text, re.IGNORECASE))


def detect_nic_title(text: str) -> bool:
    return bool(re.search(r"National\s*Identity\s*Card", text, re.IGNORECASE))
