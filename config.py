import os

TESSERACT_CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assests")

RESIZE_WIDTH = 1800

CLAHE_CLIP_LIMIT = 3.0
CLAHE_TILE_GRID_SIZE = (8, 8)

GAUSSIAN_BLUR_KERNEL = (3, 3)

ADAPTIVE_THRESH_BLOCK_SIZE = 31
ADAPTIVE_THRESH_C = 11

OCR_LANG = "eng"
OCR_OEM = 3
OCR_PSM = 6
OCR_WHITELIST = (
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "abcdefghijklmnopqrstuvwxyz"
    "0123456789.-/"
)

FIELD_WEIGHTS = {
    "identity_number": 30,
    "candidate_name": 20,
    "father_name": 20,
    "date_of_birth": 10,
    "date_of_issue": 5,
    "date_of_expiry": 5,
    "gender": 5,
    "country_of_stay": 5,
}

MIN_GENUINE_CONFIDENCE = 80
