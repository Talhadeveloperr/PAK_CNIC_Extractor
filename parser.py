import re

from utils import non_empty_lines

CNIC_REGEX = re.compile(r"\d{5}-\d{7}-\d")
DATE_REGEX = re.compile(r"\d{2}[./-]\d{2}[./-]\d{4}")
GENDER_REGEX = re.compile(r"\bGender\b.{0,20}?\b([MF])\b", re.IGNORECASE)
GENDER_STANDALONE_REGEX = re.compile(r"(?<![A-Za-z])([MF])(?![A-Za-z])")
COUNTRY_REGEX = re.compile(r"Pakistan", re.IGNORECASE)

NAME_LABEL_REGEX = re.compile(r"\bName\b", re.IGNORECASE)
FATHER_LABEL_REGEX = re.compile(r"Father\s*Name", re.IGNORECASE)
DOB_LABEL_REGEX = re.compile(r"Date\s*of\s*Birth", re.IGNORECASE)
ISSUE_LABEL_REGEX = re.compile(r"Date\s*of\s*[Ii]ssue", re.IGNORECASE)
EXPIRY_LABEL_REGEX = re.compile(r"Date\s*of\s*Expiry", re.IGNORECASE)
IDENTITY_LABEL_REGEX = re.compile(r"Identity\s*Number", re.IGNORECASE)
GENDER_LABEL_REGEX = re.compile(r"\bGender\b", re.IGNORECASE)
COUNTRY_STAY_LABEL_REGEX = re.compile(r"Country\s*of\s*Stay", re.IGNORECASE)

NON_NAME_WORDS_REGEX = re.compile(
    r"Father|Gender|Identity|Country|Date|Holder|Signature|Islamic|Republic|Pakistan",
    re.IGNORECASE,
)

# Matches non-Latin (e.g. Urdu/Arabic) scripts to filter out translated names.
NON_LATIN_REGEX = re.compile(r"[؀-ۿݐ-ݿ]")


def _is_clean_latin_name(candidate: str) -> bool:
    if not candidate:
        return False
    if NON_LATIN_REGEX.search(candidate):
        return False
    if NON_NAME_WORDS_REGEX.search(candidate):
        return False
    letters = re.findall(r"[A-Za-z]", candidate)
    if len(letters) < 4:
        return False
    return True


def _extract_name_token(text: str) -> str:
    """Pull the leading run of real capitalized Latin words (the actual name)
    out of a noisy OCR line, stopping at short (<3 char) OCR-junk tokens."""
    words = re.findall(r"[A-Z][a-zA-Z]*", text)
    name_words = []
    for word in words:
        if len(word) < 3 and len(name_words) >= 2:
            break
        name_words.append(word)
        if len(name_words) == 4:
            break
    return " ".join(name_words)


def _find_name_after_label(lines, label_regex):
    for i, line in enumerate(lines):
        label_match = label_regex.search(line)
        if not label_match:
            continue

        remainder = line[label_match.end():].strip(" :-|")
        token = _extract_name_token(remainder)
        if _is_clean_latin_name(token):
            return token

        for j in range(i + 1, min(i + 3, len(lines))):
            candidate = lines[j].strip()
            token = _extract_name_token(candidate)
            if _is_clean_latin_name(token):
                return token
    return None


def _find_paired_dates(lines, left_label_regex, right_label_regex):
    """CNIC often prints two labels on one line (e.g. 'Date of Issue | Date of
    Expiry') with both values on the following line separated by '|'. Several
    lines can match the label pair (duplicate OCR passes), so every match is
    checked and the first one with a value line that isn't itself a label
    line (i.e. doesn't also match the other date-pair labels) wins."""
    for i, line in enumerate(lines):
        if left_label_regex.search(line) and right_label_regex.search(line):
            if i + 1 >= len(lines):
                continue
            candidate = lines[i + 1]
            if ISSUE_LABEL_REGEX.search(candidate) or EXPIRY_LABEL_REGEX.search(candidate):
                continue
            dates = DATE_REGEX.findall(candidate)
            if len(dates) >= 2:
                return dates[0], dates[1]
    return None, None


def _find_value_after_label(lines, label_regex, value_regex):
    for i, line in enumerate(lines):
        label_match = label_regex.search(line)
        if not label_match:
            continue

        remainder = line[label_match.end():]
        match = value_regex.search(remainder)
        if match:
            return match.group(0)

        for j in range(i + 1, min(i + 3, len(lines))):
            match = value_regex.search(lines[j])
            if match:
                return match.group(0)
    return None


def parse_cnic_text(text: str) -> dict:
    lines = non_empty_lines(text)
    full_text = "\n".join(lines)

    identity_number = None
    m = CNIC_REGEX.search(full_text)
    if m:
        identity_number = m.group(0)

    date_of_issue, date_of_expiry = _find_paired_dates(lines, ISSUE_LABEL_REGEX, EXPIRY_LABEL_REGEX)

    date_of_birth = None
    for i, line in enumerate(lines):
        if IDENTITY_LABEL_REGEX.search(line) and DOB_LABEL_REGEX.search(line):
            if i + 1 >= len(lines):
                continue
            candidate = lines[i + 1]
            if ISSUE_LABEL_REGEX.search(candidate) or EXPIRY_LABEL_REGEX.search(candidate):
                continue
            dates = DATE_REGEX.findall(candidate)
            if dates:
                date_of_birth = dates[-1]
                break
    if not date_of_birth:
        date_of_birth = _find_value_after_label(lines, DOB_LABEL_REGEX, DATE_REGEX)

    if not date_of_issue:
        date_of_issue = _find_value_after_label(lines, ISSUE_LABEL_REGEX, DATE_REGEX)
    if not date_of_expiry:
        date_of_expiry = _find_value_after_label(lines, EXPIRY_LABEL_REGEX, DATE_REGEX)

    remaining_dates = [
        d for d in DATE_REGEX.findall(full_text)
        if d not in (date_of_birth, date_of_issue, date_of_expiry)
    ]
    if not date_of_birth and remaining_dates:
        date_of_birth = remaining_dates.pop(0)
    if not date_of_issue and remaining_dates:
        date_of_issue = remaining_dates.pop(0)
    if not date_of_expiry and remaining_dates:
        date_of_expiry = remaining_dates.pop(0)

    gender = None
    m = GENDER_REGEX.search(full_text)
    if m:
        gender = m.group(1).upper()

    if not gender:
        for i, line in enumerate(lines):
            if GENDER_LABEL_REGEX.search(line):
                for j in range(i + 1, min(i + 3, len(lines))):
                    m = GENDER_STANDALONE_REGEX.match(lines[j].strip())
                    if m:
                        gender = m.group(1).upper()
                        break
            if gender:
                break

    if not gender:
        # "Gender" label itself is sometimes dropped by OCR; a standalone
        # M/F immediately before a "Country of Stay" line is a strong signal.
        for i, line in enumerate(lines):
            if COUNTRY_STAY_LABEL_REGEX.search(line):
                for j in range(max(0, i - 2), i + 2):
                    if j == i or j >= len(lines):
                        continue
                    m = GENDER_STANDALONE_REGEX.match(lines[j].strip())
                    if m:
                        gender = m.group(1).upper()
                        break
            if gender:
                break

    country_of_stay = "Pakistan" if COUNTRY_REGEX.search(full_text) else None

    candidate_name = _find_name_after_label(lines, NAME_LABEL_REGEX)
    father_name = _find_name_after_label(lines, FATHER_LABEL_REGEX)

    return {
        "candidate_name": candidate_name or "Unknown",
        "father_name": father_name or "Unknown",
        "identity_number": identity_number or "Unknown",
        "date_of_birth": date_of_birth or "Unknown",
        "date_of_issue": date_of_issue or "Unknown",
        "date_of_expiry": date_of_expiry or "Unknown",
        "gender": gender or "Unknown",
        "country_of_stay": country_of_stay or "Unknown",
    }
