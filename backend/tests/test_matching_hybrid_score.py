from types import SimpleNamespace

from app.services.matching_service import calculate_match


def test_calculate_match_blends_heuristic_and_semantic_scores():
    parsed_candidate = {
        "skills": ["Python", "SQL"],
        "experience": ["Software Engineer 3 years"],
        "total_years_experience": 3,
        "education": ["Master Computer Science"],
        "languages": ["French"],
    }
    job = SimpleNamespace(
        required_skills=["Python", "SQL"],
        preferred_skills=["Docker"],
        required_experience_years=3,
        education_level="master",
        description="French-speaking backend role",
        embedding=[1.0, 0.0],
    )

    output = calculate_match(parsed_candidate, job, candidate_embedding=[1.0, 0.0])

    assert output.skill_score == 75
    assert output.semantic_score == 100
    assert output.used_semantic_embedding is True
    assert output.score == 93
    assert "semantic_score" not in output.model_dump()["matched_skills"]


def test_calculate_match_missing_embedding_keeps_heuristic_score():
    parsed_candidate = {
        "skills": ["Python", "SQL"],
        "experience": ["Software Engineer 3 years"],
        "total_years_experience": 3,
        "education": ["Master Computer Science"],
        "languages": ["French"],
    }
    job = SimpleNamespace(
        required_skills=["Python", "SQL"],
        preferred_skills=["Docker"],
        required_experience_years=3,
        education_level="master",
        description="French-speaking backend role",
        embedding=None,
    )

    output = calculate_match(parsed_candidate, job, candidate_embedding=[1.0, 0.0])

    assert output.semantic_score == 90
    assert output.used_semantic_embedding is False
    assert output.score == 90


def test_calculate_match_uses_highest_degree_for_education_score():
    parsed_candidate = {
        "skills": ["Python"],
        "experience": [],
        "education": ["Cycle Ingenieur - ISIC"],
        "highest_degree": "master",
        "languages": [],
    }
    job = SimpleNamespace(
        required_skills=[],
        preferred_skills=[],
        required_experience_years=None,
        education_level="master",
        description="",
        embedding=None,
    )

    output = calculate_match(parsed_candidate, job)

    assert output.education_score == 100


def test_calculate_match_treats_engineer_requirement_as_master_level():
    parsed_candidate = {
        "skills": [],
        "experience": [],
        "education": [],
        "highest_degree": "master",
        "languages": [],
    }
    job = SimpleNamespace(
        required_skills=[],
        preferred_skills=[],
        required_experience_years=None,
        education_level="engineer",
        description="",
        embedding=None,
    )

    output = calculate_match(parsed_candidate, job)

    assert output.education_score == 100


def test_experience_score_zero_years_against_three_year_requirement_is_low():
    parsed_candidate = {
        "skills": [],
        "experience": [],
        "total_years_experience": 0,
        "education": [],
        "highest_degree": None,
        "languages": [],
    }
    job = SimpleNamespace(
        required_skills=[],
        preferred_skills=[],
        required_experience_years=3,
        education_level=None,
        description="",
        embedding=None,
    )

    output = calculate_match(parsed_candidate, job)

    assert output.experience_score == 0


def test_experience_score_one_year_against_one_year_requirement_is_full():
    parsed_candidate = {
        "skills": [],
        "experience": [],
        "total_years_experience": 1,
        "education": [],
        "highest_degree": None,
        "languages": [],
    }
    job = SimpleNamespace(
        required_skills=[],
        preferred_skills=[],
        required_experience_years=1,
        education_level=None,
        description="",
        embedding=None,
    )

    output = calculate_match(parsed_candidate, job)

    assert output.experience_score == 100


def test_master_degree_satisfies_bac_plus_four_requirement():
    parsed_candidate = {
        "skills": [],
        "experience": [],
        "total_years_experience": 0,
        "education": [],
        "highest_degree": "master",
        "languages": [],
    }
    job = SimpleNamespace(
        required_skills=[],
        preferred_skills=[],
        required_experience_years=None,
        education_level="bac+4",
        description="",
        embedding=None,
    )

    output = calculate_match(parsed_candidate, job)

    assert output.education_score == 100


def test_experience_score_estimates_month_ranges_when_total_missing():
    parsed_candidate = {
        "skills": [],
        "experience": [
            "Stage - Developpement Web (Juillet 2025-Aout 2025)",
            "Developpeur backend (2020-2023)",
        ],
        "total_years_experience": None,
        "education": [],
        "highest_degree": None,
        "languages": [],
    }
    job = SimpleNamespace(
        required_skills=[],
        preferred_skills=[],
        required_experience_years=3,
        education_level=None,
        description="",
        embedding=None,
        contract_type="CDI",
    )

    output = calculate_match(parsed_candidate, job)

    assert output.experience_score == 100


def test_experience_score_stage_contract_requires_no_experience():
    parsed_candidate = {
        "skills": [],
        "experience": [],
        "total_years_experience": None,
        "education": [],
        "highest_degree": None,
        "languages": [],
    }
    job = SimpleNamespace(
        required_skills=[],
        preferred_skills=[],
        required_experience_years=3,
        education_level=None,
        description="",
        embedding=None,
        contract_type="stage",
    )

    output = calculate_match(parsed_candidate, job)

    assert output.experience_score == 100
