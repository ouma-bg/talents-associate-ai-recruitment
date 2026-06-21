"""Tests for lightweight matching (LinkedIn CSV candidates without parsed CV)."""

import pytest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

from app.services.matching_service import (
    calculate_lightweight_match,
    match_candidate_to_job,
    MatchingError,
    _title_keyword_score,
    _company_match_score,
    _tokenize_title,
    LIGHTWEIGHT_MODEL_NAME,
)


# ── _tokenize_title ─────────────────────────────────────────────

class TestTokenizeTitle:
    def test_basic_tokenization(self):
        tokens = _tokenize_title("Développeur Full-Stack")
        assert "developpeur" in tokens
        assert "full" in tokens
        assert "stack" in tokens

    def test_noise_words_removed(self):
        tokens = _tokenize_title("Responsable de la gestion")
        assert "de" not in tokens
        assert "la" not in tokens
        assert "responsable" in tokens
        assert "gestion" in tokens

    def test_empty_string(self):
        assert _tokenize_title("") == set()

    def test_single_char_tokens_removed(self):
        tokens = _tokenize_title("A B developer")
        assert "developer" in tokens
        # single-char tokens should be filtered out (len > 1)


# ── _title_keyword_score ─────────────────────────────────────────

class TestTitleKeywordScore:
    def test_exact_title_match(self):
        score = _title_keyword_score(
            "Développeur Full-Stack",
            "dev full stack",
            [],
        )
        assert score > 0

    def test_full_stack_developer_vs_full_stack_job(self):
        score = _title_keyword_score(
            "Développeur Full-Stack",
            "Développeur Full-Stack",
            ["Python", "React"],
        )
        # candidate title has: developpeur, full, stack
        # job tokens: developpeur, full, stack, python, react
        # matched: developpeur, full, stack → 3/5 = 60
        assert score == 60

    def test_no_overlap(self):
        score = _title_keyword_score(
            "Responsable agence",
            "Développeur Full-Stack",
            ["Python", "React"],
        )
        assert score == 0

    def test_empty_candidate_title(self):
        score = _title_keyword_score("", "dev full stack", ["Python"])
        assert score == 0

    def test_empty_job_title_and_skills(self):
        score = _title_keyword_score("developer", "", [])
        assert score == 100  # nothing to compare against

    def test_partial_overlap(self):
        score = _title_keyword_score(
            "Backend Developer",
            "Full Stack Developer",
            [],
        )
        # candidate: backend, developer. job: full, stack, developer
        # matched: developer → 1/3 ≈ 33
        assert score == 33

    def test_skills_contribute_to_target(self):
        score = _title_keyword_score(
            "Python Developer",
            "Developer",
            ["Python", "React"],
        )
        # candidate: python, developer. job+skills: developer, python, react
        # matched: python, developer → 2/3 ≈ 67
        assert score == 67


# ── _company_match_score ────────────────────────────────────────

class TestCompanyMatchScore:
    def test_exact_match(self):
        assert _company_match_score("HPS", "HPS") == 100

    def test_case_insensitive_match(self):
        assert _company_match_score("hps", "HPS") == 100

    def test_partial_match(self):
        assert _company_match_score("HPS", "HPS Morocco") == 75

    def test_no_match(self):
        assert _company_match_score("Attijariwafa bank", "HPS") == 0

    def test_none_candidate_company(self):
        assert _company_match_score(None, "HPS") == 0

    def test_none_job_company(self):
        assert _company_match_score("HPS", None) == 0

    def test_both_none(self):
        assert _company_match_score(None, None) == 0


# ── calculate_lightweight_match ──────────────────────────────────

class TestCalculateLightweightMatch:
    def _make_candidate(self, **overrides):
        candidate = SimpleNamespace(
            current_title=overrides.get("current_title", "Développeur Full-Stack"),
            current_company=overrides.get("current_company", "HPS"),
        )
        return candidate

    def _make_job(self, **overrides):
        job = SimpleNamespace(
            title=overrides.get("title", "Développeur Full-Stack"),
            required_skills=overrides.get("required_skills", ["Python", "React"]),
            company_name=overrides.get("company_name", "HPS"),
            contract_type=overrides.get("contract_type", "CDI"),
        )
        return job

    def test_good_title_match_with_company(self):
        candidate = self._make_candidate()
        job = self._make_job()
        result = calculate_lightweight_match(candidate, job)
        assert result.score > 0
        assert result.experience_score == 50  # CDI, unknown experience
        assert result.education_score == 0
        assert result.language_score == 0
        assert "no CV available" in result.recommendation

    def test_title_no_overlap(self):
        candidate = self._make_candidate(
            current_title="Responsable agence",
            current_company="Attijariwafa bank",
        )
        job = self._make_job(title="dev full stack", company_name="HPS")
        result = calculate_lightweight_match(candidate, job)
        # No title overlap, no company match → very low score
        assert result.score < 30
        assert "Lightweight matching" in result.explanation

    def test_internship_gives_full_experience(self):
        candidate = self._make_candidate(current_title="Stagiaire Dev")
        job = self._make_job(contract_type="Stage")
        result = calculate_lightweight_match(candidate, job)
        assert result.experience_score == 100

    def test_company_bonus_included(self):
        candidate = self._make_candidate(
            current_title="Developer",
            current_company="TechCorp",
        )
        job_with_match = self._make_job(
            title="Developer",
            required_skills=[],
            company_name="TechCorp",
        )
        job_without_match = self._make_job(
            title="Developer",
            required_skills=[],
            company_name="OtherCorp",
        )
        result_with = calculate_lightweight_match(candidate, job_with_match)
        result_without = calculate_lightweight_match(candidate, job_without_match)
        # Company match should add bonus points
        assert result_with.score > result_without.score

    def test_recommendation_note_present(self):
        candidate = self._make_candidate()
        job = self._make_job()
        result = calculate_lightweight_match(candidate, job)
        assert "no CV available" in result.recommendation
        assert "Based on job title only" in result.recommendation

    def test_explanation_includes_all_scores(self):
        candidate = self._make_candidate()
        job = self._make_job()
        result = calculate_lightweight_match(candidate, job)
        assert "title similarity" in result.explanation
        assert "company match" in result.explanation
        assert "experience estimate" in result.explanation
        assert "60%" in result.explanation
        assert "10%" in result.explanation
        assert "30%" in result.explanation

    def test_used_semantic_embedding_is_false(self):
        candidate = self._make_candidate()
        job = self._make_job()
        result = calculate_lightweight_match(candidate, job)
        assert result.used_semantic_embedding is False
        assert result.semantic_score == 0

    def test_score_within_valid_range(self):
        candidate = self._make_candidate()
        job = self._make_job()
        result = calculate_lightweight_match(candidate, job)
        assert 0 <= result.score <= 100


# ── match_candidate_to_job fallback ──────────────────────────────

class TestMatchCandidateToJobLightweight:
    """Test that match_candidate_to_job falls back to lightweight matching
    when no parsed CV is available but current_title exists."""

    def test_linkedin_candidate_uses_lightweight(self):
        """A LinkedIn CSV candidate with current_title but no CV should
        use lightweight matching instead of raising MatchingError."""
        db = MagicMock()
        candidate = MagicMock()
        candidate.id = uuid4()
        candidate.current_title = "Développeur Full-Stack"
        candidate.current_company = "HPS"

        job = MagicMock()
        job.id = uuid4()
        job.title = "Développeur Full-Stack"
        job.required_skills = ["Python", "React"]
        job.company_name = "HPS"
        job.contract_type = "CDI"

        # db.get returns candidate first, then job
        db.get.side_effect = [candidate, job]
        # No parsed CV data
        db.scalar.return_value = None
        # No existing matching result
        db.scalar.side_effect = [None, None]

        result = match_candidate_to_job(db, candidate.id, job.id)

        assert result.model_name == LIGHTWEIGHT_MODEL_NAME
        db.add.assert_any_call(result)
        db.commit.assert_called_once()

    def test_no_cv_no_title_raises_error(self):
        """A candidate with neither CV nor current_title should raise."""
        db = MagicMock()
        candidate = MagicMock()
        candidate.current_title = None
        candidate.current_company = None

        job = MagicMock()
        job.id = uuid4()

        db.get.side_effect = [candidate, job]
        db.scalar.return_value = None

        with pytest.raises(MatchingError, match="parsed CV data or a current job title"):
            match_candidate_to_job(db, uuid4(), uuid4())


# ── Scenario: Fares Mustapha vs "dev full stack - hps" ───────────

class TestScenarioFaresMustapha:
    """The specific scenario requested by the user:
    LinkedIn candidate 'Fares Mustapha' — Responsable agence at Attijariwafa bank
    vs job 'dev full stack - hps'."""

    def test_fares_vs_dev_full_stack(self):
        candidate = SimpleNamespace(
            current_title="Responsable agence",
            current_company="Attijariwafa bank",
        )
        job = SimpleNamespace(
            title="dev full stack",
            required_skills=["Python", "React", "Node.js"],
            company_name="hps",
            contract_type="CDI",
        )
        result = calculate_lightweight_match(candidate, job)

        # "Responsable agence" has zero overlap with "dev full stack" + skills
        assert result.skill_score == 0  # title_score mapped to skill_score
        assert result.experience_score == 50  # CDI, unknown
        # Total: 0*0.6 + 0*0.1 + 50*0.3 = 15
        assert result.score == 15
        assert result.recommendation.startswith("weak_match")
        assert "no CV available" in result.recommendation

        # Print the score and explanation for visibility
        print(f"\n{'='*60}")
        print(f"Candidate: Fares Mustapha — Responsable agence at Attijariwafa bank")
        print(f"Job: dev full stack - hps")
        print(f"Score: {result.score}/100")
        print(f"Recommendation: {result.recommendation}")
        print(f"Explanation: {result.explanation}")
        print(f"{'='*60}")
