from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Annotated, Any, Literal, Optional

from typing_extensions import NotRequired, TypedDict

from pydantic import BaseModel, Field, HttpUrl, field_validator


def merge_list(left: list[Any] | None, right: list[Any] | None) -> list[Any]:
    return [*(left or []), *(right or [])]


def merge_dict(left: dict[str, Any] | None, right: dict[str, Any] | None) -> dict[str, Any]:
    return {**(left or {}), **(right or {})}


class SkillCategory(str, Enum):
    language = "language"
    framework = "framework"
    data = "data"
    cloud = "cloud"
    ai = "ai"
    product = "product"
    process = "process"


class EvidenceType(str, Enum):
    repo = "repo"
    commit = "commit"
    pr = "pr"
    blog = "blog"
    demo = "demo"
    benchmark = "benchmark"
    doc = "doc"
    metric = "metric"


class CandidateSkill(BaseModel):
    name: str
    category: SkillCategory = SkillCategory.framework
    years: float = 0
    confidence: float = Field(default=0.7, ge=0, le=1)


class EvidenceItem(BaseModel):
    id: str
    type: EvidenceType
    title: str
    url: Optional[HttpUrl] = None
    summary: str
    skills: list[str] = Field(default_factory=list)
    impact_score: float = Field(default=0.5, ge=0, le=1)


class ProjectArtifact(BaseModel):
    name: str
    role: str
    summary: str
    outcomes: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class CandidateProfile(BaseModel):
    name: str
    target_roles: list[str] = Field(default_factory=list)
    location: str = "Remote"
    years_experience: float = 0
    headline: str
    skills: list[CandidateSkill] = Field(default_factory=list)
    projects: list[ProjectArtifact] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)

    def skill_names(self) -> set[str]:
        return {skill.name.lower() for skill in self.skills}


class JobPosting(BaseModel):
    id: str
    company: str
    title: str
    location: str = "Remote"
    description: str
    requirements: list[str] = Field(default_factory=list)
    nice_to_have: list[str] = Field(default_factory=list)
    seniority: Literal["intern", "junior", "mid", "senior", "staff"] = "mid"
    source_url: Optional[HttpUrl] = None

    @field_validator("requirements", "nice_to_have", mode="before")
    @classmethod
    def split_lines(cls, value: Any) -> Any:
        if isinstance(value, str):
            return [line.strip("- ").strip() for line in value.splitlines() if line.strip()]
        return value


class NormalizedJob(BaseModel):
    job: JobPosting
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)


class MatchScore(BaseModel):
    job_id: str
    score: float = Field(ge=0, le=1)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    rationale: str


class ResumeBullet(BaseModel):
    text: str
    evidence_ids: list[str] = Field(default_factory=list)
    target_skills: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0, le=1)


class ResumeVariant(BaseModel):
    job_id: str
    summary: str
    bullets: list[ResumeBullet] = Field(default_factory=list)
    ats_keywords: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class RecruiterPersona(str, Enum):
    ats = "ats"
    recruiter = "recruiter"
    hiring_manager = "hiring_manager"
    skeptical_engineer = "skeptical_engineer"


class RecruiterFeedback(BaseModel):
    persona: RecruiterPersona
    job_id: str
    score: float = Field(ge=0, le=1)
    strengths: list[str] = Field(default_factory=list)
    concerns: list[str] = Field(default_factory=list)
    decision: Literal["advance", "maybe", "reject"] = "maybe"


class InterviewQuestion(BaseModel):
    job_id: str
    question: str
    skill: str
    difficulty: Literal["warmup", "practical", "deep"] = "practical"
    rubric: list[str] = Field(default_factory=list)


class CampaignPlan(BaseModel):
    job_id: str
    priority: Literal["high", "medium", "low"]
    strategy: str
    next_actions: list[str] = Field(default_factory=list)


class ApplicationPacket(BaseModel):
    job_id: str
    status: Literal["draft", "needs_approval", "approved"] = "draft"
    resume: ResumeVariant
    plan: CampaignPlan
    feedback: list[RecruiterFeedback] = Field(default_factory=list)
    interview_questions: list[InterviewQuestion] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class MemoryRecord(BaseModel):
    kind: Literal["preference", "weakness", "application", "feedback"]
    key: str
    value: str
    weight: float = Field(default=0.5, ge=0, le=1)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class OfferGraphState(TypedDict):
    profile: NotRequired[CandidateProfile]
    raw_jobs: NotRequired[list[JobPosting]]
    normalized_jobs: NotRequired[Annotated[list[NormalizedJob], merge_list]]
    match_scores: NotRequired[Annotated[list[MatchScore], merge_list]]
    campaign_plans: NotRequired[Annotated[list[CampaignPlan], merge_list]]
    resume_variants: NotRequired[Annotated[list[ResumeVariant], merge_list]]
    recruiter_feedback: NotRequired[Annotated[list[RecruiterFeedback], merge_list]]
    interview_questions: NotRequired[Annotated[list[InterviewQuestion], merge_list]]
    application_packets: NotRequired[Annotated[list[ApplicationPacket], merge_list]]
    memory_records: NotRequired[Annotated[list[MemoryRecord], merge_list]]
    approvals: NotRequired[Annotated[dict[str, bool], merge_dict]]
    audit_log: NotRequired[Annotated[list[str], merge_list]]
