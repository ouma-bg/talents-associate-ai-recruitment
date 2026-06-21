from app.services.import_service import (
    COMPANY_COLUMNS,
    EMAIL_COLUMNS,
    FIRST_NAME_COLUMNS,
    LAST_NAME_COLUMNS,
    LINKEDIN_COLUMNS,
    TITLE_COLUMNS,
    _build_csv_reader,
    _get_first,
    _normalize_key,
    _update_candidate_from_row,
)


def test_semicolon_delimited_linkedin_csv_maps_columns():
    content = (
        "First Name;Last Name;URL;Email Address;Company;Position;Connected On\r\n"
        "Fares;Mustapha;https://www.linkedin.com/in/fares-mustapha;fares@example.com;"
        "Attijariwafa bank;Responsable agence;06-juin-26\r\n"
    ).encode("utf-8")

    reader = _build_csv_reader(content)
    row = next(reader)
    normalized_row = {_normalize_key(key): (value or "").strip() for key, value in row.items() if key is not None}

    assert _get_first(normalized_row, FIRST_NAME_COLUMNS) == "Fares"
    assert _get_first(normalized_row, LAST_NAME_COLUMNS) == "Mustapha"
    assert _get_first(normalized_row, LINKEDIN_COLUMNS) == "https://www.linkedin.com/in/fares-mustapha"
    assert _get_first(normalized_row, EMAIL_COLUMNS) == "fares@example.com"
    assert _get_first(normalized_row, COMPANY_COLUMNS) == "Attijariwafa bank"
    assert _get_first(normalized_row, TITLE_COLUMNS) == "Responsable agence"


def test_linkedin_csv_without_email_uses_profile_url():
    content = (
        "First Name;Last Name;URL;Email Address;Company;Position;Connected On\r\n"
        "Mehdi;Srimti;https://www.linkedin.com/in/mehdi-srimti;;Maroc Numeric Cluster;Responsable admin;06-juin-26\r\n"
    ).encode("utf-8")

    reader = _build_csv_reader(content)
    row = next(reader)
    normalized_row = {_normalize_key(key): (value or "").strip() for key, value in row.items() if key is not None}

    assert _get_first(normalized_row, EMAIL_COLUMNS) == ""
    assert _get_first(normalized_row, LINKEDIN_COLUMNS).startswith("https://www.linkedin.com/in/")


def test_update_candidate_from_row_only_fills_empty_fields():
    class StubCandidate:
        def __init__(self) -> None:
            self.first_name = "Fares"
            self.last_name = "Mustapha"
            self.email = "existing@example.com"
            self.linkedin_url = "https://www.linkedin.com/in/fares-mustapha"
            self.phone = None
            self.location = None
            self.current_title = "Manager"
            self.current_company = "Attijariwafa bank"

    candidate = StubCandidate()
    row = {
        "first name": "Other",
        "last name": "Person",
        "email address": "new@example.com",
        "url": "https://www.linkedin.com/in/other-person",
        "phone": "+212600000000",
        "position": "Director",
        "company": "Other bank",
    }

    changed_fields = _update_candidate_from_row(candidate, row)

    assert changed_fields == ["phone"]
    assert candidate.phone == "+212600000000"
    assert candidate.first_name == "Fares"
    assert candidate.email == "existing@example.com"
    assert candidate.current_title == "Manager"

