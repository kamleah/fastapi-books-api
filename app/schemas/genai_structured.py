
"""Schemas for 'structured output' from Gemini.

`BookMetadataAnalysis` is given to Gemini as the required JSON schema, so the
model must reply with exactly these fields.
"""
from pydantic import BaseModel, Field


class BookMetadataAnalysis(BaseModel):
    overview: str = Field(
        description="A concise overview of the supplied book metadata."
    )
    content_available: bool = Field(
        description="Whether the actual book content was provided."
    )
    missing_information: list[str] = Field(
        description="Information needed for a reliable content summary."
    )
    can_summarize_content: bool = Field(
        description="Whether a reliable summary of the actual book content is possible."
    )


class StructuredBookAnalysisResponse(BaseModel):
    book_id: int
    title: str
    author: str | None
    analysis: BookMetadataAnalysis
    model: str
