import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

logger = logging.getLogger("cnic_reader")


def clean_line(line: str) -> str:
    return " ".join(line.strip().split())


def non_empty_lines(text: str):
    return [clean_line(l) for l in text.splitlines() if clean_line(l)]
