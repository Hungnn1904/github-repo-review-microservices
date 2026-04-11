from pydantic import BaseModel, Field


class ReportCreateRequest(BaseModel):
    repo_url: str = Field(..., min_length=5)
    snapshot: dict
    analysis: dict

