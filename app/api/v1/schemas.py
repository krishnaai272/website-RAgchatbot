from pydantic import BaseModel, Field
from typing import List


class AskRequest(BaseModel):
    question: str = Field(..., min_length=5, max_length=1000)


class AskResponse(BaseModel):
    answer: str
    sources: List[str] = []


class ErrorResponse(BaseModel):
    error: dict
