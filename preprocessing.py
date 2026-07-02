import cv2
import numpy as np

from config import (
    RESIZE_WIDTH,
    CLAHE_CLIP_LIMIT,
    CLAHE_TILE_GRID_SIZE,
    GAUSSIAN_BLUR_KERNEL,
    ADAPTIVE_THRESH_BLOCK_SIZE,
    ADAPTIVE_THRESH_C,
)


def resize_image(image, width=RESIZE_WIDTH):
    h, w = image.shape[:2]
    if w == width:
        return image
    ratio = width / float(w)
    new_size = (width, int(h * ratio))
    return cv2.resize(image, new_size, interpolation=cv2.INTER_CUBIC)


def to_grayscale(image):
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)


def apply_clahe(gray):
    clahe = cv2.createCLAHE(clipLimit=CLAHE_CLIP_LIMIT, tileGridSize=CLAHE_TILE_GRID_SIZE)
    return clahe.apply(gray)


def denoise(gray):
    return cv2.GaussianBlur(gray, GAUSSIAN_BLUR_KERNEL, 0)


def adaptive_threshold(gray):
    return cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        ADAPTIVE_THRESH_BLOCK_SIZE,
        ADAPTIVE_THRESH_C,
    )


def preprocess_pipeline(image):
    resized = resize_image(image)
    gray = to_grayscale(resized)
    enhanced = apply_clahe(gray)
    blurred = denoise(enhanced)
    thresh = adaptive_threshold(blurred)
    return {
        "resized": resized,
        "gray": gray,
        "enhanced": enhanced,
        "blurred": blurred,
        "thresh": thresh,
    }
