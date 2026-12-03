import codecs
import re
from datetime import date
from pathlib import Path

import pytest

from app.csv_import import CsvFormatError, parse_csv
from app.models import Status

FIXTURE = Path(__file__).parent / "fixtures" / "applications.csv"


def test_parses_the_sample_file():
    result = parse_csv(FIXTURE.read_bytes())

    assert result.errors == []
    nokia, metso, danfoss = result.rows
    assert nokia.status == Status.applied
    assert nokia.applied_on == date(2026, 11, 10)
    assert nokia.deadline is None  # empty cell becomes None
    assert metso.status == Status.saved  # empty status uses the default
    assert metso.url is None
    assert danfoss.role == "Summer Trainee, Embedded Software"  # comma inside quotes
    assert danfoss.notes == "Second round, bring C questions"


def test_reads_excel_style_files():
    # BOM at the start, ";" between cells, capitalised headers, Finnish dates.
    data = codecs.BOM_UTF8 + (
        b"Company;Role;Status;Applied_on;Deadline\n"
        b"Valmet;Automation Trainee;Applied;12.11.2026;\n"
        b"KONE;Software Trainee;;;5.1.2027\n"
    )

    result = parse_csv(data)

    assert result.errors == []
    valmet, kone = result.rows
    assert valmet.company == "Valmet"
    assert valmet.status == Status.applied
    assert valmet.applied_on == date(2026, 11, 12)
    assert kone.deadline == date(2027, 1, 5)


def test_ignores_unknown_columns():
    result = parse_csv(b"company,role,fit\nNokia,Trainee,3 stars\n")

    assert result.errors == []
    assert result.rows[0].company == "Nokia"


@pytest.mark.parametrize(
    "data, message",
    [
        (b"", "File is empty"),
        (b"company,location\nNokia,Espoo\n", "Missing required column(s): role"),
        ("company,role\nKärcher,Trainee\n".encode("latin-1"), "UTF-8"),
    ],
)
def test_rejects_unusable_files(data, message):
    with pytest.raises(CsvFormatError, match=re.escape(message)):
        parse_csv(data)


@pytest.mark.parametrize(
    "row, expected",
    [
        (",Trainee,", "company: Field required"),
        ("Nokia,Trainee,31.02.2026", "applied_on: '31.02.2026' is not a valid date"),
        ("Nokia,Trainee,2026-13-01", "applied_on:"),
        ("Nokia,Trainee,,ghosted", "status: Input should be"),
        ("Nokia,Trainee,,,extra", "more cells than the header"),
    ],
)
def test_reports_bad_rows_with_their_row_number(row, expected):
    data = f"company,role,applied_on,status\nGood Oy,Trainee,,\n{row}\n".encode()

    result = parse_csv(data)

    assert len(result.rows) == 1  # the good row still parses
    assert len(result.errors) == 1
    assert result.errors[0].row == 3  # header = 1, good row = 2
    assert expected in result.errors[0].message
