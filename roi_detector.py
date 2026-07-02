FIELD_REGIONS = {
    "name": (0.20, 0.15, 0.65, 0.24),
    "father_name": (0.20, 0.33, 0.65, 0.42),
    "gender_country": (0.20, 0.50, 0.65, 0.58),
    "identity_dob": (0.20, 0.62, 0.65, 0.72),
    "issue_expiry": (0.20, 0.74, 0.65, 0.84),
}


def crop_region(image, region):
    h, w = image.shape[:2]
    x1, y1, x2, y2 = region
    return image[int(y1 * h):int(y2 * h), int(x1 * w):int(x2 * w)]


def extract_all_regions(image):
    return {name: crop_region(image, region) for name, region in FIELD_REGIONS.items()}
