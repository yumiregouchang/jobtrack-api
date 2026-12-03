"""Turn the bytes of an uploaded CSV file into validated rows. No database here."""

import csv
import io
from dataclasses import dataclass, field
from datetime import datetime

from pydantic import ValidationError

from app.schemas import ApplicationCreate, ImportRowError

REQUIRED_COLUMNS = {"company", "role"}
KNOWN_COLUMNS = {
    "company",
    "role",
    "location",
    "url",
    "source",
    "status",
    "applied_on",
    "deadline",
    "notes",
}
DATE_COLUMNS = {"applied_on", "deadline"}


class CsvFormatError(ValueError):
    """The file as a whole cannot be used (empty, wrong encoding, missing columns)."""


@dataclass
class ParseResult:
    rows: list[ApplicationCreate] = field(default_factory=list)
    errors: list[ImportRowError] = field(default_factory=list)


def decode(data: bytes) -> str:
    # "utf-8-sig" also removes the invisible BOM that Excel puts at the start.
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise CsvFormatError("File must be saved as UTF-8 (in Excel: CSV UTF-8)") from None


def detect_delimiter(header_line: str) -> str:
    # Excel with Finnish settings uses ";" because "," is the decimal separator.
    return ";" if header_line.count(";") > header_line.count(",") else ","


def parse_date(column: str, value: str) -> str:
    """Accept 2026-11-24 or the Finnish 24.11.2026. Return ISO text for Pydantic."""
    if "." not in value:
        return value
    try:
        return datetime.strptime(value, "%d.%m.%Y").date().isoformat()
    except ValueError:
        raise ValueError(
            f"{column}: '{value}' is not a valid date (use YYYY-MM-DD or DD.MM.YYYY)"
        ) from None


def parse_row(raw: dict) -> ApplicationCreate:
    cleaned: dict[str, str] = {}
    for key, value in raw.items():
        if key is None:
            raise ValueError("row has more cells than the header")
        name = key.strip().lower()
        if name not in KNOWN_COLUMNS:
            continue  # ignore extra columns such as "Fit" or "Contact"
        text = (value or "").strip()
        if text == "":
            continue  # empty cell = not given, so the schema default applies
        if name in DATE_COLUMNS:
            text = parse_date(name, text)
        if name == "status":
            text = text.lower()
        cleaned[name] = text
    return ApplicationCreate.model_validate(cleaned)


def describe(exc: ValueError) -> str:
    if isinstance(exc, ValidationError):
        return "; ".join(
            f"{'.'.join(str(part) for part in error['loc']) or 'row'}: {error['msg']}"
            for error in exc.errors()
        )
    return str(exc)


def parse_csv(data: bytes) -> ParseResult:
    text = decode(data)
    lines = text.splitlines()
    if not lines or not lines[0].strip():
        raise CsvFormatError("File is empty")

    reader = csv.DictReader(io.StringIO(text), delimiter=detect_delimiter(lines[0]))
    headers = {name.strip().lower() for name in reader.fieldnames or []}
    missing = REQUIRED_COLUMNS - headers
    if missing:
        raise CsvFormatError(f"Missing required column(s): {', '.join(sorted(missing))}")

    result = ParseResult()
    for row_number, raw in enumerate(reader, start=2):  # line 1 is the header
        try:
            result.rows.append(parse_row(raw))
        except ValueError as exc:  # Pydantic's ValidationError is a ValueError too
            result.errors.append(ImportRowError(row=row_number, message=describe(exc)))
    return result
