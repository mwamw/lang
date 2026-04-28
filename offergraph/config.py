from functools import lru_cache
import os
from pathlib import Path

from pydantic import BaseModel, Field

from offergraph.env import load_project_env

load_project_env()


class Settings(BaseModel):
    app_name: str = "OfferGraph"
    database_url: str = "sqlite:///data/offergraph.sqlite3"
    sample_profile_path: Path = Path("samples/profile.json")
    sample_jobs_path: Path = Path("samples/jobs.json")
    require_human_approval: bool = Field(default=True)


@lru_cache
def get_settings() -> Settings:
    return Settings(
        database_url=os.getenv("OFFERGRAPH_DATABASE_URL", Settings().database_url),
        sample_profile_path=Path(os.getenv("OFFERGRAPH_SAMPLE_PROFILE_PATH", Settings().sample_profile_path)),
        sample_jobs_path=Path(os.getenv("OFFERGRAPH_SAMPLE_JOBS_PATH", Settings().sample_jobs_path)),
        require_human_approval=os.getenv("OFFERGRAPH_REQUIRE_HUMAN_APPROVAL", "true").lower()
        in {"1", "true", "yes"},
    )
