"""Request/response schemas for the /genai endpoints (chat, summarise, RAG).
"""
from pydantic import BaseModel, Field


class GenAIChatRequest(BaseModel):
    message: str = Field(
        ...,
        min_length=1,
        max_length=10000,
        description="The user's message",
    )


class GenAIChatResponse(BaseModel):
    response: str
    model: str


class GenAISummarizeRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=1,
        max_length=20000,
        description="Text to summarize",
    )


class GenAISummarizeResponse(BaseModel):
    summary: str
    model: str

class GenAIRAGRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
