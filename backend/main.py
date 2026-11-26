import re
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from schemas import ReviewRequest, SentenceResult, SpoilerCheckResponse

app = FastAPI(
    title="SpoilerShield API",
    description="SpoilerShield backend API",
    version="0.2.0",
)

# 프론트엔드와 백엔드의 주소/포트가 다를 때 브라우저의 CORS 차단을 방지합니다.
# 배포할 때는 allow_origins에 실제 프론트엔드 주소만 지정하는 것이 좋습니다.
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
    """마침표·물음표·느낌표 또는 줄바꿈을 기준으로 댓글을 문장 단위로 나눕니다."""
    parts = re.split(r"(?<=[.!?。！？])\s*|\n+", text.strip())
    return [part.strip() for part in parts if part.strip()]


def predict_spoiler(sentence: str) -> bool:
    """기존 스포일러 AI 모델의 예측 함수를 이곳에 연결하세요.

    예시:
        result = 기존_모델_판별함수(sentence)
        return bool(result)

    현재 업로드된 파일에는 실제 AI 모델/판별 코드가 포함되어 있지 않으므로,
    모델을 연결하기 전에는 임시로 False를 반환합니다.
    """
    # TODO: 기존에 만들어 둔 스포일러 판별 모델 호출 코드로 교체
    return False


@app.post("/api/check-spoiler", response_model=SpoilerCheckResponse)
def check_spoiler(request: ReviewRequest):
    """댓글 원문을 받아 문장별 스포일러 판별 결과를 반환합니다."""
    if not request.text.strip():
        raise HTTPException(status_code=400, detail="리뷰 내용이 비어 있습니다.")

    sentence_list = split_sentences(request.text)
    results = [
        SentenceResult(
            text=sentence,
            is_spoiler=predict_spoiler(sentence),
        )
        for sentence in sentence_list
    ]

    return SpoilerCheckResponse(sentences=results)
