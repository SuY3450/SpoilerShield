from pydantic import BaseModel, Field
from typing import List


class ReviewRequest(BaseModel):
    text: str = Field(..., min_length=1, description="사용자가 입력한 리뷰 원문")


class SentenceResult(BaseModel):
    text: str
    is_spoiler: bool


class SpoilerCheckResponse(BaseModel):
    sentences: List[SentenceResult]
