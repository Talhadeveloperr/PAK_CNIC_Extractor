import sys
import json
import os

import cv2

from config import ASSETS_DIR, MIN_GENUINE_CONFIDENCE
from perspective import auto_correct_perspective
from preprocessing import preprocess_pipeline
from ocr import run_ocr, run_ocr_full_text
from parser import parse_cnic_text
from validator import validate_fields, is_valid_cnic, is_issue_before_expiry
from confidence import calculate_confidence
from detector import detect_chip, detect_photo, detect_pakistan_text, detect_nic_title
from models import CnicResult
from utils import logger


def _ocr_gender_region(resized_image):
    """The 'Gender | Country of Stay' value row is thin and often dropped by
    full-card OCR passes; cropping it in isolation recovers the 'M'/'F'."""
    h, w = resized_image.shape[:2]
    crop = resized_image[int(h * 0.53):int(h * 0.66), int(w * 0.02):int(w * 0.55)]
    return run_ocr(crop, psm=6, whitelist=None)


def extract_cnic(image_path: str) -> CnicResult:
    if not os.path.exists(image_path):
        return CnicResult(reason=f"Image not found: {image_path}")

    image = cv2.imread(image_path)
    if image is None:
        return CnicResult(reason=f"Could not read image: {image_path}")

    logger.info("Correcting perspective...")
    corrected = auto_correct_perspective(image)

    logger.info("Preprocessing image...")
    stages = preprocess_pipeline(corrected)

    logger.info("Running OCR...")
    color_text = run_ocr_full_text(stages["resized"])
    gray_text = run_ocr_full_text(stages["gray"])
    gender_region_text = _ocr_gender_region(stages["resized"])
    combined_text = color_text + "\n" + gray_text + "\n" + gender_region_text

    logger.info("Parsing fields...")
    fields = parse_cnic_text(combined_text)

    logger.info("Validating fields...")
    validation = validate_fields(fields)

    logger.info("Detecting security features...")
    has_chip = detect_chip(stages["resized"])
    has_photo = detect_photo(stages["resized"])
    pakistan_present = detect_pakistan_text(combined_text)
    nic_title_present = detect_nic_title(combined_text)

    confidence = calculate_confidence(fields, validation)

    valid_cnic = is_valid_cnic(fields["identity_number"])
    valid_dates = is_issue_before_expiry(fields["date_of_issue"], fields["date_of_expiry"])

    looks_genuine = bool(
        has_chip
        and has_photo
        and valid_cnic
        and valid_dates
        and pakistan_present
        and nic_title_present
        and confidence >= MIN_GENUINE_CONFIDENCE
    )

    reason_parts = []
    if not has_chip:
        reason_parts.append("chip not detected")
    if not has_photo:
        reason_parts.append("photo not detected")
    if not valid_cnic:
        reason_parts.append("invalid CNIC number")
    if not valid_dates:
        reason_parts.append("issue/expiry dates invalid or out of order")
    if not pakistan_present:
        reason_parts.append("'Pakistan' text not found")
    if not nic_title_present:
        reason_parts.append("'National Identity Card' title not found")
    if confidence < MIN_GENUINE_CONFIDENCE:
        reason_parts.append(f"confidence below threshold ({confidence}%)")

    reason = "OK" if not reason_parts else "; ".join(reason_parts)

    return CnicResult(
        candidate_name=fields["candidate_name"],
        father_name=fields["father_name"],
        identity_number=fields["identity_number"],
        date_of_birth=fields["date_of_birth"],
        date_of_issue=fields["date_of_issue"],
        date_of_expiry=fields["date_of_expiry"],
        gender=fields["gender"],
        country_of_stay=fields["country_of_stay"],
        has_chip=has_chip,
        has_photo=has_photo,
        looks_genuine=looks_genuine,
        confidence=confidence,
        reason=reason,
    )


def main():
    image_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ASSETS_DIR, "cnic.jpg")
    result = extract_cnic(image_path)
    print(json.dumps(result.to_dict(), indent=4, ensure_ascii=False))


if __name__ == "__main__":
    main()
