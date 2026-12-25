"""Pydantic models. The LLM has to answer in the CompanyInfo shape."""
from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    # strict structured output needs "no extra fields"
    model_config = ConfigDict(extra="forbid")


class Leader(Strict):
    name: str
    role: str
    linkedin_url: str | None


class CompanyInfo(Strict):
    company_overview: str = Field(description="Exactly 2 sentences on what the company does")
    target_audience: str = Field(description="Who the product is built for")
    contact_emails: list[str]
    leadership: list[Leader]
    confidence_score: float = Field(description="0.0 to 1.0, how complete the data is")
