from pydantic import BaseModel, Field


class RepoInspectRequest(BaseModel):
    repo_url: str = Field(..., min_length=5)
    refresh: bool = False

