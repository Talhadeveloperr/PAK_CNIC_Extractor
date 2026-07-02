import re
from datetime import datetime

CNIC_REGEX = re.compile(r"^\d{5}-\d{7}-\d$")


def is_valid_cnic(identity_number: str) -> bool:
    if not identity_number or identity_number == "Unknown":
        return False
    return bool(CNIC_REGEX.match(identity_number))


def parse_date(date_str: str):
    if not date_str or date_str == "Unknown":
        return None
    normalized = date_str.replace("/", ".").replace("-", ".")
    try:
        return datetime.strptime(normalized, "%d.%m.%Y")
    except ValueError:
        return None


def is_valid_date(date_str: str) -> bool:
    return parse_date(date_str) is not None


def is_valid_gender(gender: str) -> bool:
    return gender in ("M", "F")


def is_valid_country(country: str) -> bool:
    return bool(country) and country.lower() == "pakistan"


def is_issue_before_expiry(issue_str: str, expiry_str: str) -> bool:
    issue_date = parse_date(issue_str)
    expiry_date = parse_date(expiry_str)
    if not issue_date or not expiry_date:
        return False
    return issue_date < expiry_date


def is_adult(dob_str: str, min_age: int = 18) -> bool:
    dob = parse_date(dob_str)
    if not dob:
        return False
    today = datetime.today()
    age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    return age >= min_age


def validate_fields(fields: dict) -> dict:
    return {
        "identity_number": is_valid_cnic(fields.get("identity_number")),
        "date_of_birth": is_valid_date(fields.get("date_of_birth")),
        "date_of_issue": is_valid_date(fields.get("date_of_issue")),
        "date_of_expiry": is_valid_date(fields.get("date_of_expiry")),
        "gender": is_valid_gender(fields.get("gender")),
        "country_of_stay": is_valid_country(fields.get("country_of_stay")),
        "dates_ordered": is_issue_before_expiry(
            fields.get("date_of_issue"), fields.get("date_of_expiry")
        ),
        "candidate_name": bool(fields.get("candidate_name")) and fields.get("candidate_name") != "Unknown",
        "father_name": bool(fields.get("father_name")) and fields.get("father_name") != "Unknown",
    }
