from types import SimpleNamespace

from app.services.embedding_service import (
    build_candidate_embedding_text,
    build_job_embedding_text,
    cosine_similarity,
)


def test_cosine_similarity_handles_common_cases():
    assert abs(cosine_similarity([1.0, 2.0], [1.0, 2.0]) - 1.0) < 0.0001
    assert abs(cosine_similarity([1.0, 0.0], [0.0, 1.0])) < 0.0001
    assert cosine_similarity([0.0, 0.0], [1.0, 2.0]) == 0.0


def test_build_candidate_embedding_text_includes_relevant_cv_fields():
    extracted_data = SimpleNamespace(
        summary="Backend engineer",
        parsed_json=None,
        ai_output={
            "summary": "Python developer",
            "skills": ["Python", "SQL"],
            "experience": ["Developer at Acme"],
            "education": ["Master Computer Science"],
            "languages": ["French"],
        },
    )

    text = build_candidate_embedding_text(extracted_data)

    assert "Python developer" in text
    assert "Python" in text
    assert "Developer at Acme" in text
    assert "Master Computer Science" in text
    assert "French" in text


def test_build_job_embedding_text_includes_relevant_job_fields():
    job = SimpleNamespace(
        title="Backend Engineer",
        department="Engineering",
        description="Build APIs",
        requirements="Required skills: Python",
        required_skills=["Python", "SQL"],
        preferred_skills=["Docker"],
        required_experience_years=3,
        education_level="master",
    )

    text = build_job_embedding_text(job)

    assert "Backend Engineer" in text
    assert "Engineering" in text
    assert "Build APIs" in text
    assert "Python" in text
    assert "Docker" in text
    assert "3 years experience" in text
    assert "master" in text
