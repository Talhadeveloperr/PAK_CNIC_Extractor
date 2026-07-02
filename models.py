from dataclasses import dataclass, field


@dataclass
class CnicResult:
    candidate_name: str = "Unknown"
    father_name: str = "Unknown"
    identity_number: str = "Unknown"
    date_of_birth: str = "Unknown"
    date_of_issue: str = "Unknown"
    date_of_expiry: str = "Unknown"
    gender: str = "Unknown"
    country_of_stay: str = "Unknown"
    has_chip: bool = False
    has_photo: bool = False
    looks_genuine: bool = False
    confidence: int = 0
    reason: str = ""

    def to_dict(self):
        return {
            "candidate_name": self.candidate_name,
            "father_name": self.father_name,
            "identity_number": self.identity_number,
            "date_of_birth": self.date_of_birth,
            "date_of_issue": self.date_of_issue,
            "date_of_expiry": self.date_of_expiry,
            "gender": self.gender,
            "country_of_stay": self.country_of_stay,
            "has_chip": bool(self.has_chip),
            "has_photo": bool(self.has_photo),
            "looks_genuine": bool(self.looks_genuine),
            "confidence": self.confidence,
            "reason": self.reason,
        }
