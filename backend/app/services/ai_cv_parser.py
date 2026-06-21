import logging
import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

from app.core.config import settings
from app.services.cv_parser import parse_cv_text
from app.services.llm_client import LLMClientError, chat_completion_json


logger = logging.getLogger(__name__)
MAX_LLM_CV_TEXT_CHARS = 12000
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
LINKEDIN_PATTERN = re.compile(r"https?://(?:www\.)?linkedin\.com/[^\s,;]+|(?:www\.)?linkedin\.com/[^\s,;]+", re.IGNORECASE)

SYSTEM_PROMPT = """You are a precise resume/CV information-extraction engine for a recruitment platform.
Extract structured data from the CV text the user provides.
Respond with ONLY a single valid JSON object matching the schema you are given - no markdown
fences, no commentary, no extra keys, no explanations.
If a field cannot be determined from the text, use null for strings/numbers or an empty array
for lists. Never invent information that is not present in the text. Do not hallucinate dates,
employers, or degrees.

Some CVs organize skills in a table or list grouped under category labels, for example
"Cloud & DevOps: AWS, Docker, CI/CD" or "Backend | Python, Django, PostgreSQL". When this happens,
extract the individual skill names listed under each category - never return the category label
itself as a skill. For example, given "IA & Deep Learning: TensorFlow, Keras, PyTorch, CNN", the
skills array must contain "TensorFlow", "Keras", "PyTorch", "CNN" - not "IA & Deep Learning".

Return certifications as separate certification items. Never bundle multiple certificates into one
string. For example, return ["Cloud Foundations - AWS Academy (2025)", "Machine Learning
Foundations - AWS Academy (2025)"] instead of "Certifications AWS Academy (2025): Cloud
Foundations - Machine Learning Foundations".

Always extract total_years_experience as a number when experience dates are available. Compute it
from dated experience entries by summing durations, including internships and part-time roles. Use
month precision when months are present, year precision when only years are present, and use the
current date for "present"/"en cours" roles. Only return null when no experience duration can be
estimated from the CV.

Extract linkedin_url if present. Set current_title and current_company from the most recent
experience entry. Infer gender as "M" or "F" only from clear name/pronoun evidence; otherwise
return null."""


@dataclass(frozen=True)
class ParsedCV:
    data: dict[str, Any]
    confidence_score: float
    parser_model: str


class LLMExtractedCV(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None
    phone: str | None = None
    linkedin_url: str | None = None
    current_title: str | None = None
    current_company: str | None = None
    gender: Literal["M", "F"] | None = None
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    education: list[str] = Field(default_factory=list)
    experience: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    total_years_experience: float | None = Field(default=None, ge=0)
    highest_degree: Literal["phd", "master", "bachelor", "associate", "high_school", "other"] | None = None

    @field_validator("skills", "languages", mode="before")
    @classmethod
    def coerce_flat_list(cls, value: Any) -> list[str]:
        return _coerce_flat_list(value)

    @field_validator("education", mode="before")
    @classmethod
    def coerce_education(cls, value: Any) -> list[str]:
        return _coerce_structured_list(value, _format_education_item)

    @field_validator("experience", mode="before")
    @classmethod
    def coerce_experience(cls, value: Any) -> list[str]:
        return _coerce_structured_list(value, _format_experience_item)

    @field_validator("certifications", mode="before")
    @classmethod
    def coerce_certifications(cls, value: Any) -> list[str]:
        return _coerce_structured_list(value, _format_certification_item)

    @field_validator("email", mode="before")
    @classmethod
    def extract_email(cls, value: Any) -> str | None:
        if value is None:
            return None
        raw_value = str(value).strip()
        raw_value = re.sub(r"envel.*?pe(?=[A-Za-z0-9._%+\-]+@)", "", raw_value, flags=re.IGNORECASE)
        match = EMAIL_PATTERN.search(raw_value)
        return match.group(0) if match else None

    @field_validator("linkedin_url", mode="before")
    @classmethod
    def extract_linkedin_url(cls, value: Any) -> str | None:
        if value is None:
            return None
        match = LINKEDIN_PATTERN.search(str(value).strip())
        if not match:
            return None
        url = match.group(0).rstrip("./)")
        return url if url.startswith("http") else f"https://{url}"

    @field_validator("gender", mode="before")
    @classmethod
    def normalize_gender(cls, value: Any) -> str | None:
        if value is None:
            return None
        normalized = str(value).strip().upper()
        if normalized in {"M", "MALE", "MAN", "HOMME"}:
            return "M"
        if normalized in {"F", "FEMALE", "WOMAN", "FEMME"}:
            return "F"
        return None

    @field_validator("first_name", "last_name", "phone", "summary", "highest_degree", "current_title", "current_company", mode="before")
    @classmethod
    def empty_string_to_none(cls, value: Any) -> str | None:
        if value is None:
            return None
        value = str(value).strip()
        return value or None


def extract_structured_cv_data(raw_text: str) -> ParsedCV:
    if not raw_text or not raw_text.strip() or not _ai_parsing_available():
        return _fallback_parse(raw_text)

    try:
        normalized_text = _sanitize_text(raw_text)[:MAX_LLM_CV_TEXT_CHARS]
        response = chat_completion_json(SYSTEM_PROMPT, _build_user_prompt(normalized_text))
        if not isinstance(response, dict):
            raise ValueError("LLM response is not a JSON object.")
        extracted = LLMExtractedCV.model_validate(_normalize_llm_enums(response))
        data = extracted.model_dump()
        return ParsedCV(
            data=data,
            confidence_score=_estimate_confidence(data),
            parser_model=f"{settings.LLM_PROVIDER}:{settings.LLM_MODEL_NAME}",
        )
    except (ValidationError, LLMClientError, ValueError) as exc:
        logger.warning("AI CV parsing failed; falling back to heuristic parser: %s", exc)
        return _fallback_parse(raw_text)


def _ai_parsing_available() -> bool:
    return bool(settings.AI_PARSING_ENABLED and settings.LLM_API_KEY)


def _fallback_parse(raw_text: str) -> ParsedCV:
    fallback = parse_cv_text(raw_text or "")
    return ParsedCV(
        data=fallback.data,
        confidence_score=fallback.confidence_score,
        parser_model="heuristic-v1",
    )


def _sanitize_text(raw_text: str) -> str:
    printable = "".join(char if char.isprintable() or char in "\n\t" else " " for char in raw_text)
    lines = [re.sub(r"\s+", " ", line).strip() for line in printable.replace("\r", "\n").splitlines()]
    return "\n".join(line for line in lines if line)


def _build_user_prompt(raw_text: str) -> str:
    return (
        "Extract structured candidate data from the following CV text and return ONLY a JSON object with\n"
        "exactly these keys: first_name, last_name, email, phone, linkedin_url, current_title, current_company, gender, summary, skills, languages, education,\n"
        "experience, certifications, total_years_experience, highest_degree.\n\n"
        "Skill extraction rule: if skills are grouped under category labels such as 'Cloud & DevOps: AWS, "
        "Docker, CI/CD' or 'Backend | Python, Django, PostgreSQL', return the individual skills only. "
        "Do not return category labels like 'Cloud & DevOps', 'Backend', 'IA & Deep Learning', or "
        "'Full-Stack & Mobile' as skills.\n\n"
        "Experience duration rule: always set total_years_experience to a numeric estimate when dated "
        "experience entries are present. Sum durations across internships/jobs using month precision when "
        "available, year precision otherwise, and treat 'present'/'en cours' as current. Return null only "
        "when no duration can be estimated.\n\n"
        "--- CV TEXT START ---\n"
        f"{raw_text}\n"
        "--- CV TEXT END ---"
    )


def _coerce_flat_list(value: Any) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("Expected a list.")
    items = []
    for item in value:
        if isinstance(item, str):
            clean_item = item.strip()
        elif isinstance(item, dict):
            clean_item = _join_scalar_values(item)
        else:
            logger.debug("Coercing unexpected list item type from LLM response: %s", type(item).__name__)
            clean_item = str(item).strip()
        if clean_item:
            items.append(clean_item)
    return items


def _coerce_structured_list(value: Any, formatter) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("Expected a list.")
    items = []
    for item in value:
        if isinstance(item, str):
            clean_items = _format_certification_string(item) if formatter is _format_certification_item else [item.strip()]
        elif isinstance(item, dict):
            clean_items = formatter(item)
        else:
            logger.debug("Coercing unexpected list item type from LLM response: %s", type(item).__name__)
            clean_items = [str(item).strip()]
        items.extend(clean_item for clean_item in clean_items if clean_item)
    return items


def _format_education_item(item: dict[str, Any]) -> list[str]:
    degree = _first_scalar(item, "degree", "title", "diploma")
    institution = _first_scalar(item, "institution", "school", "university", "establishment")
    date_range = _format_date_range(_first_scalar(item, "start_date", "start", "from"), _first_scalar(item, "end_date", "end", "to"))
    line = _combine_title_place_date(degree, institution, date_range, separator=" - ")
    return [line] if line else [_join_scalar_values(item)]


def _format_experience_item(item: dict[str, Any]) -> list[str]:
    title = _first_scalar(item, "job_title", "title", "role", "position")
    employer = _first_scalar(item, "employer", "company", "organization", "organisation")
    location = _first_scalar(item, "location", "city")
    date_range = _format_date_range(_first_scalar(item, "start_date", "start", "from"), _first_scalar(item, "end_date", "end", "to"))

    if title and employer:
        line = f"{title} at {employer}"
    else:
        line = title or employer
    if date_range:
        line = f"{line} ({date_range})" if line else f"({date_range})"
    if location:
        line = f"{line}, {location}" if line else location
    return [line] if line else [_join_scalar_values(item)]




def _format_certification_string(value: str) -> list[str]:
    clean_value = _clean_output_text(value)
    if not clean_value:
        return []

    match = re.match(
        r"^(?:certifications?\s+)?(?P<issuer>.+?)\s*\((?P<year>\d{4})\)\s*:\s*(?P<names>.+)$",
        clean_value,
        flags=re.IGNORECASE,
    )
    if not match:
        return [clean_value]

    issuer = _clean_output_text(match.group("issuer"))
    year = _clean_output_text(match.group("year"))
    names = [
        _clean_output_text(name)
        for name in re.split(r"\s+[—–-]\s+", match.group("names"))
        if _clean_output_text(name)
    ]
    if len(names) <= 1:
        return [clean_value]
    return [_combine_title_place_date(name, issuer, year, separator=" — ") for name in names]

def _format_certification_item(item: dict[str, Any]) -> list[str]:
    name = _first_scalar(item, "name", "title", "certification")
    issuer = _first_scalar(item, "issuer", "authority", "organization", "organisation")
    year = _first_scalar(item, "year", "date", "issued")
    nested_certifications = item.get("certifications")

    if isinstance(nested_certifications, list):
        program_or_issuer = name or issuer
        nested_items = []
        for nested_item in nested_certifications:
            if isinstance(nested_item, dict):
                nested_name = _first_scalar(nested_item, "name", "title", "certification") or _join_scalar_values(nested_item)
            else:
                nested_name = str(nested_item).strip()
            line = _combine_title_place_date(nested_name, program_or_issuer, year, separator=" - ")
            if line:
                nested_items.append(line)
        if nested_items:
            return nested_items

    line = _combine_title_place_date(name, issuer, year, separator=" - ")
    return [line] if line else [_join_scalar_values(item)]



def _clean_output_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("'", " ")).strip()
def _combine_title_place_date(title: str, place: str, date_range: str, separator: str) -> str:
    line = title
    if place:
        line = f"{line}{separator}{place}" if line else place
    if date_range:
        line = f"{line} ({date_range})" if line else f"({date_range})"
    return line.strip()


def _format_date_range(start_date: str, end_date: str) -> str:
    if start_date and end_date:
        return f"{start_date}-{end_date}"
    if start_date:
        return f"{start_date}-Present"
    if end_date:
        return end_date
    return ""


def _first_scalar(item: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = item.get(key)
        if isinstance(value, (str, int, float)):
            clean_value = _clean_output_text(str(value).strip())
            if clean_value:
                return clean_value
    return ""


def _join_scalar_values(item: dict[str, Any]) -> str:
    values = []
    for value in item.values():
        if isinstance(value, (str, int, float)):
            clean_value = _clean_output_text(str(value).strip())
            if clean_value:
                values.append(clean_value)
    return " - ".join(values)


def _normalize_llm_enums(data: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(data)
    normalized["highest_degree"] = _normalize_highest_degree(normalized.get("highest_degree"))
    return normalized


def _normalize_highest_degree(value: Any) -> str | None:
    if value is None:
        return None

    normalized_value = _strip_accents(str(value).strip().lower())
    if not normalized_value:
        return None

    if normalized_value in {"phd", "master", "bachelor", "associate", "high_school", "other"}:
        return normalized_value

    if any(term in normalized_value for term in ("doctorat", "doctorate", "phd")):
        return "phd"
    if any(term in normalized_value for term in ("ingenieur", "engineer", "master", "msc", "ms")):
        return "master"
    if any(term in normalized_value for term in ("licence", "bachelor", "bsc", "bs", "ba")):
        return "bachelor"
    if any(term in normalized_value for term in ("associate", "dut", "deug", "bts")):
        return "associate"
    if any(term in normalized_value for term in ("high school", "secondary", "lycee", "baccalaureat", "bac")):
        return "high_school"
    return "other"


def _strip_accents(value: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFKD", value)
        if not unicodedata.combining(char)
    )


def _estimate_confidence(parsed: dict[str, Any]) -> float:
    score = 0.0
    if parsed.get("first_name") and parsed.get("last_name"):
        score += 0.2
    if parsed.get("email"):
        score += 0.2
    if parsed.get("phone"):
        score += 0.15
    if parsed.get("skills"):
        score += 0.2
    if parsed.get("education"):
        score += 0.1
    if parsed.get("experience"):
        score += 0.1
    if parsed.get("languages"):
        score += 0.05
    return round(min(score, 1.0), 2)


