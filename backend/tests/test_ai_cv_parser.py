from app.services import ai_cv_parser
from app.services.llm_client import LLMClientError


def test_extract_structured_cv_data_uses_llm_response(monkeypatch):
    monkeypatch.setattr(ai_cv_parser.settings, "AI_PARSING_ENABLED", True)
    monkeypatch.setattr(ai_cv_parser.settings, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(ai_cv_parser.settings, "LLM_MODEL_NAME", "llama-3.3-70b-versatile")

    def fake_chat_completion_json(system_prompt: str, user_prompt: str) -> dict:
        return {
            "first_name": "Sara",
            "last_name": "Martin",
            "email": "sara@example.com",
            "phone": "+33123456789",
            "summary": "Backend engineer.",
            "skills": ["Python", "SQL"],
            "languages": ["French", "English"],
            "education": ["MSc Computer Science - University X (2020)"],
            "experience": ["Software Engineer at Acme (2021-2024)"],
            "certifications": [],
            "total_years_experience": 3,
            "highest_degree": "master",
        }

    monkeypatch.setattr(ai_cv_parser, "chat_completion_json", fake_chat_completion_json)

    parsed = ai_cv_parser.extract_structured_cv_data("Sara Martin\nsara@example.com\nPython SQL")

    assert parsed.parser_model == "groq:llama-3.3-70b-versatile"
    assert parsed.data["first_name"] == "Sara"
    assert parsed.data["total_years_experience"] == 3
    assert parsed.confidence_score > 0.8


def test_extract_structured_cv_data_falls_back_on_llm_error(monkeypatch):
    monkeypatch.setattr(ai_cv_parser.settings, "AI_PARSING_ENABLED", True)
    monkeypatch.setattr(ai_cv_parser.settings, "LLM_API_KEY", "test-key")

    def fake_chat_completion_json(system_prompt: str, user_prompt: str) -> dict:
        raise LLMClientError("rate limited")

    monkeypatch.setattr(ai_cv_parser, "chat_completion_json", fake_chat_completion_json)

    parsed = ai_cv_parser.extract_structured_cv_data("Jean Dupont\njean@example.com\nSkills\nPython, SQL")

    assert parsed.parser_model == "heuristic-v1"
    assert parsed.data["email"] == "jean@example.com"
    assert "Python" in parsed.data["skills"]


def test_extract_structured_cv_data_falls_back_on_malformed_response(monkeypatch):
    monkeypatch.setattr(ai_cv_parser.settings, "AI_PARSING_ENABLED", True)
    monkeypatch.setattr(ai_cv_parser.settings, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(ai_cv_parser, "chat_completion_json", lambda *_args: "not-json")

    parsed = ai_cv_parser.extract_structured_cv_data("Nadia Ali\nnadia@example.com\nLanguages\nArabic, French")

    assert parsed.parser_model == "heuristic-v1"
    assert parsed.data["email"] == "nadia@example.com"


def test_extract_structured_cv_data_normalizes_verbose_highest_degree(monkeypatch):
    monkeypatch.setattr(ai_cv_parser.settings, "AI_PARSING_ENABLED", True)
    monkeypatch.setattr(ai_cv_parser.settings, "LLM_API_KEY", "test-key")

    def fake_chat_completion_json(system_prompt: str, user_prompt: str) -> dict:
        return {
            "first_name": "Oumaima",
            "last_name": "Bg",
            "email": "oumaima@example.com",
            "phone": "+212632767075",
            "summary": "Engineering student.",
            "skills": ["Python", "SQL"],
            "languages": ["French"],
            "education": ["Cycle d'ingenieur - Ingenierie des Systemes d'Information et de Communication"],
            "experience": ["Stage ingenieur"],
            "certifications": [],
            "total_years_experience": 1,
            "highest_degree": "Cycle d'ingenieur - Ingenierie des Systemes d'Information et de Communication (ISIC)",
        }

    monkeypatch.setattr(ai_cv_parser, "chat_completion_json", fake_chat_completion_json)

    parsed = ai_cv_parser.extract_structured_cv_data("Oumaima Bg\noumaima@example.com\nPython SQL")

    assert parsed.parser_model.startswith("groq:")
    assert parsed.data["highest_degree"] == "master"


def _validate_llm_payload(**overrides):
    payload = {
        "first_name": "Oumaima",
        "last_name": "Baghadi",
        "email": "oumaimabaghadi@gmail.com",
        "phone": "+212-632767075",
        "summary": "Engineering student.",
        "skills": ["Python", "SQL"],
        "languages": ["French", "English"],
        "education": [],
        "experience": [],
        "certifications": [],
        "total_years_experience": 1,
        "highest_degree": "master",
    }
    payload.update(overrides)
    return ai_cv_parser.LLMExtractedCV.model_validate(ai_cv_parser._normalize_llm_enums(payload)).model_dump()


def test_education_dict_is_formatted_without_raw_repr():
    data = _validate_llm_payload(
        education=[
            {
                "degree": "Cycle Ingenieur - Ingenierie des Systemes d'Information et de Communication (ISIC)",
                "institution": "ENSA El Jadida",
                "start_date": "2024",
                "end_date": None,
            }
        ]
    )

    assert data["education"] == [
        "Cycle Ingenieur - Ingenierie des Systemes d Information et de Communication (ISIC) - ENSA El Jadida (2024-Present)"
    ]
    assert "{" not in data["education"][0]
    assert "'" not in data["education"][0]
    assert "None" not in data["education"][0]


def test_experience_dict_is_formatted_with_location_without_raw_repr():
    data = _validate_llm_payload(
        experience=[
            {
                "job_title": "Stage - Developpement et Architecture Web",
                "employer": "HPS (High Payment Solutions)",
                "start_date": "Juillet 2025",
                "end_date": "Aout 2025",
                "location": "Casablanca, Maroc",
            }
        ]
    )

    assert data["experience"] == [
        "Stage - Developpement et Architecture Web at HPS (High Payment Solutions) (Juillet 2025-Aout 2025), Casablanca, Maroc"
    ]
    assert "{" not in data["experience"][0]
    assert "'" not in data["experience"][0]
    assert "None" not in data["experience"][0]


def test_certification_dict_with_nested_certifications_is_flattened():
    data = _validate_llm_payload(
        certifications=[
            {
                "name": "AWS Academy",
                "issuer": "AWS",
                "year": "2025",
                "certifications": [
                    "Cloud Foundations",
                    "Machine Learning Foundations",
                    "Generative AI Foundations",
                    "Engineering Operations Technician",
                ],
            }
        ]
    )

    assert data["certifications"] == [
        "Cloud Foundations - AWS Academy (2025)",
        "Machine Learning Foundations - AWS Academy (2025)",
        "Generative AI Foundations - AWS Academy (2025)",
        "Engineering Operations Technician - AWS Academy (2025)",
    ]


def test_email_with_decorative_icon_prefix_extracts_actual_address():
    data = _validate_llm_payload(email="envel\u00e2\u0152\u00a2peoumaimabaghadi@gmail.com")

    assert data["email"] == "oumaimabaghadi@gmail.com"


def test_email_without_recoverable_address_becomes_none():
    data = _validate_llm_payload(email="N/A")

    assert data["email"] is None


def test_skills_dict_falls_back_to_scalar_join_not_raw_repr():
    data = _validate_llm_payload(skills=[{"category": "Backend", "skill": "Python"}])

    assert data["skills"] == ["Backend - Python"]
    assert "{" not in data["skills"][0]
    assert "'" not in data["skills"][0]


def test_bundled_certification_string_is_split():
    data = _validate_llm_payload(
        certifications=[
            "Certifications AWS Academy (2025) :Cloud Foundations — Machine Learning Foundations — Generative AI Foundations — Engineering Operations Technician"
        ]
    )

    assert data["certifications"] == [
        "Cloud Foundations — AWS Academy (2025)",
        "Machine Learning Foundations — AWS Academy (2025)",
        "Generative AI Foundations — AWS Academy (2025)",
        "Engineering Operations Technician — AWS Academy (2025)",
    ]


def test_profile_fields_are_validated():
    data = _validate_llm_payload(
        linkedin_url="linkedin.com/in/oumaima-baghadi",
        current_title="Stage - Developpement Web",
        current_company="HPS",
        gender="female",
    )

    assert data["linkedin_url"] == "https://linkedin.com/in/oumaima-baghadi"
    assert data["current_title"] == "Stage - Developpement Web"
    assert data["current_company"] == "HPS"
    assert data["gender"] == "F"
