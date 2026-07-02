from config import FIELD_WEIGHTS


def calculate_confidence(fields: dict, validation: dict) -> int:
    total_weight = sum(FIELD_WEIGHTS.values())
    earned = 0

    for field_name, weight in FIELD_WEIGHTS.items():
        if validation.get(field_name):
            earned += weight

    score = int(round((earned / total_weight) * 100))
    return max(0, min(100, score))
