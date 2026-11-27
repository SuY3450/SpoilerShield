import os
import re
import uuid
from typing import List

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from schemas import ReviewRequest, SentenceResult, SpoilerCheckResponse

MODEL_PREDICT_URL = "https://sopilershield--boundary-rank-v1-fastapi-app.us-east.modal.run/predict"
MODEL_TIMEOUT_SECONDS = 60.0
MAX_SENTENCES = 256
MAX_SENTENCE_LENGTH = 12000

app = FastAPI(title="SpoilerShield API", description="SpoilerShield backend API", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {"message": "Welcome to SpoilerShield API"}


@app.get("/health")
def health_check():
    return {"status": "ok"}


def split_sentences(text: str) -> List[str]:
    """문장 단위로 분리하고 원래 순서를 유지합니다."""
    parts = re.split(r"(?<=[.!?。！？])\s*|\n+", text.strip())
    return [part.strip() for part in parts if part.strip()]


def call_spoiler_model(review_id: str, sentences: List[str]) -> List[bool]:
    """외부 AI 모델 API를 호출해 문장별 spoiler 판정을 가져옵니다."""
    api_key = os.getenv("SPOILER_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="서버 환경변수 SPOILER_API_KEY가 설정되지 않았습니다.",
        )

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {"review_id": review_id, "sentences": sentences}

    try:
        response = httpx.post(
            MODEL_PREDICT_URL,
            json=payload,
            headers=headers,
            timeout=MODEL_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        data = response.json()
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="AI 모델 응답 시간이 초과되었습니다.")
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"AI 모델 API 요청 실패 (HTTP {exc.response.status_code})",
        )
    except (httpx.RequestError, ValueError):
        raise HTTPException(
            status_code=502,
            detail="AI 모델 API에 연결할 수 없거나 응답 형식이 올바르지 않습니다.",
        )

    model_sentences = data.get("sentences") if isinstance(data, dict) else None
    if not isinstance(model_sentences, list):
        raise HTTPException(status_code=502, detail="AI 모델 응답에 sentences 배열이 없습니다.")
    if len(model_sentences) != len(sentences):
        raise HTTPException(status_code=502, detail="요청과 응답의 문장 개수가 일치하지 않습니다.")

    flags = []
    for index, item in enumerate(model_sentences):
        if not isinstance(item, dict) or not isinstance(item.get("spoiler"), bool):
            raise HTTPException(
                status_code=502,
                detail=f"AI 모델 응답의 {index + 1}번째 문장 spoiler 값이 올바르지 않습니다.",
            )
        flags.append(item["spoiler"])
    return flags


@app.post("/api/check-spoiler", response_model=SpoilerCheckResponse)
def check_spoiler(request: ReviewRequest):
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="리뷰 내용이 비어 있습니다.")

    sentence_list = split_sentences(request.text)
    if not sentence_list:
        raise HTTPException(status_code=400, detail="판별할 문장이 없습니다.")
    if len(sentence_list) > MAX_SENTENCES:
        raise HTTPException(status_code=413, detail=f"최대 {MAX_SENTENCES}개 문장까지 처리할 수 있습니다.")

    for i, sentence in enumerate(sentence_list):
        if len(sentence) > MAX_SENTENCE_LENGTH:
            raise HTTPException(
                status_code=413,
                detail=f"{i + 1}번째 문장이 {MAX_SENTENCE_LENGTH}자를 초과했습니다.",
            )

    review_id = str(uuid.uuid4())
    spoiler_flags = call_spoiler_model(review_id, sentence_list)

    # 외부 API의 sentences[].spoiler를 기존 프론트엔드 형식 is_spoiler로 변환합니다.
    results = [
        SentenceResult(text=sentence, is_spoiler=flag)
        for sentence, flag in zip(sentence_list, spoiler_flags)
    ]
    return SpoilerCheckResponse(sentences=results)
