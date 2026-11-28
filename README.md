# SpoilerShield

영화 리뷰에서 스포일러 문장을 분류하고, 사용자가 해당 문장을 선택해 가려 볼 수 있도록 하는 프로젝트입니다. 프론트엔드, 백엔드 API, 문장 분류 모델을 연결해 리뷰 입력부터 문장별 판정과 선택적 공개까지 처리합니다.

## 프로젝트 소개

SpoilerShield는 리뷰 전체를 숨기는 대신, 스포일러로 판정된 문장만 가리고 사용자가 원할 때 공개하는 흐름을 구현합니다. 사용자는 리뷰를 입력하고 문장별 분류 결과를 확인할 수 있습니다.

Ours(Boundary-aware)는 Goodreads 사전학습 모델을 한국 영화 리뷰 표본으로 추가 파인튜닝한 모델입니다. 대상 문장과 앞뒤 문맥을 활용하며, 모델 버전은 `boundary_rank_v1`입니다. 체크포인트는 GitHub Release에서 받을 수 있습니다.

## 문제 정의

영화 리뷰에는 줄거리나 결말을 드러내는 문장이 포함될 수 있습니다. 리뷰 전체를 가리면 스포일러가 없는 감상까지 읽기 어렵기 때문에, SpoilerShield는 문장 단위로 스포일러를 분류하고 필요한 문장만 선택적으로 공개하는 방식을 구현합니다.

## 주요 기능

### FE — Frontend

- 리뷰 입력 후 문장별 분류 결과 표시
- 스포일러 문장을 개별적으로 가리고, 사용자가 선택하면 공개
- 시연용 샘플 리뷰 표시
- [Frontend 구현](https://github.com/SuY3450/SpoilerShield/tree/feat/backend-api/frontend)

### BE — Backend

- `POST /api/check-spoiler`로 리뷰 텍스트를 받고 문장 단위로 분리
- 문장 목록을 모델 API에 전달하고 판정 결과를 프론트엔드 응답 형식으로 변환
- 빈 리뷰, 최대 문장 수, 문장 길이 및 모델 API 오류 처리
- API 키를 프론트엔드에 두지 않고 백엔드 환경변수로 관리
- [Backend 구현](https://github.com/SuY3450/SpoilerShield/tree/feat/backend-api/backend)

### AI — Models

- Goodreads 사전학습 Boundary-aware 모델을 한국 영화 리뷰 문장 표본으로 추가 파인튜닝
- 대상 문장과 같은 리뷰의 앞뒤 문맥을 사용
- Train split의 라벨로 스포일러 문장과 바로 인접한 일반 문장 쌍을 구성해 BoundaryRank loss 적용
- Validation으로 체크포인트와 임계값을 선택하고 Test로 최종 평가
- [Ours 모델 설명 및 평가](https://github.com/SuY3450/SpoilerShield/blob/feat/ours_model/README.md)
- [체크포인트 다운로드 — `best_boundary_rank.pt` (약 1.12 GB)](https://github.com/SuY3450/SpoilerShield/releases/download/boundary_rank_v1/best_boundary_rank.pt)
- [모델 Release 정보](https://github.com/SuY3450/SpoilerShield/releases/tag/boundary_rank_v1)

## 기술 스택

| 영역 | 기술 | 저장소 근거 |
|---|---|---|
| 프론트엔드 | HTML, CSS, JavaScript | `frontend/index.html`, `style.css`, `script.js` |
| 백엔드 | Python, FastAPI, Pydantic, HTTPX, Uvicorn | `backend/`, `backend/requirements.txt` |
| 모델 API 연동 | HTTP 기반 추론 API 호출 | `backend/main.py` |
| 모델 | mDeBERTa 기반 Boundary-aware 분류 모델 | Ours 모델 문서 및 Release |
| 데이터 처리 | Python, KSS 문장 분리 | `scripts/korean_movie/` |
| 학습 코드 | Transformers, PyTorch, NumPy | `model_setup/`, `training/train.py`; 일부 패키지 버전은 고정되어 있지 않음 |

## 아키텍처 및 구조

```mermaid
flowchart TD
    User[사용자] --> FE[프론트엔드]
    FE -->|리뷰 텍스트| BE[FastAPI 백엔드]
    BE -->|문장 목록과 review_id| Model[Modal 모델 API]
    Model -->|문장별 판정| BE
    BE -->|is_spoiler 결과| FE
    FE -->|선택한 문장 공개| User

    Data[한국 영화 리뷰 데이터] --> Prep[문장 처리와 데이터 분할]
    Prep --> Train[Boundary-aware 추가 학습]
    Train --> Checkpoint[boundary_rank_v1]
    Checkpoint --> Model
```

- `프론트엔드`: `feat/backend-api/frontend/`의 HTML, CSS, JavaScript
- `FastAPI 백엔드`: `feat/backend-api/backend/main.py`, `schemas.py`
- `Modal 모델 API`: 백엔드의 모델 API 요청 구현과 모델 문서의 API 사용 안내
- `문장 처리와 데이터 분할`: `feat/preprocess-data/scripts/korean_movie/`
- `Boundary-aware 추가 학습`: `feat/ours_model/README.md`의 모델·학습 설명

백엔드는 리뷰 텍스트를 문장 목록으로 나누고 `review_id`와 함께 모델 API에 전달합니다. 모델 응답의 문장별 판정을 `is_spoiler` 필드로 변환해 반환합니다. 프론트엔드는 판정 결과에 따라 문장만 가리고, 사용자가 선택하면 해당 문장을 공개합니다.

## 핵심 구현 포인트

1. **문장 순서 유지**
   리뷰를 문장 목록으로 분리해 모델 API에 전달하고, 응답의 문장별 판정을 원래 문장과 같은 순서로 결합합니다.

2. **문장 단위 선택적 공개**
   프론트엔드는 `is_spoiler: true`인 문장을 개별적으로 가립니다. 리뷰 경고를 근거로 인접 문장을 자동 마스킹하지 않습니다.

3. **서비스 간 응답 계약 변환**
   모델 API의 `spoiler` 판정을 프론트엔드가 사용하는 `is_spoiler`로 변환합니다. 요청·응답 문장 수가 다르거나 응답 형식이 올바르지 않으면 오류를 반환합니다.

4. **경계 정보를 반영한 학습**
   한국 영화 리뷰 추가 학습에서 스포일러 문장 주변의 일반 문장을 경계 학습에 활용합니다. Validation에서 문장 임계값과 리뷰 경고 임계값을 각각 선택합니다.

## 설치 및 실행 방법

백엔드 의존성은 `backend/requirements.txt`를 기준으로 설치합니다. 백엔드에서 모델 API를 호출하려면 승인된 Secret 저장소에서 관리하는 `SPOILER_API_KEY`가 필요합니다.

```powershell
git clone --branch feat/backend-api https://github.com/SuY3450/SpoilerShield.git
cd SpoilerShield\backend

py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

$env:SPOILER_API_KEY = "<승인된 키 입력>"
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

새 터미널에서 프론트엔드를 실행합니다.

```powershell
cd SpoilerShield\frontend
py -m http.server 5500
```

브라우저에서 `http://127.0.0.1:5500`에 접속합니다. 로컬 백엔드를 연결하려면 `frontend/script.js`의 `API_URL`을 `http://127.0.0.1:8000/api/check-spoiler`로 설정해야 합니다. 현재 파일에는 Render 주소가 설정되어 있으므로, 해당 서비스의 실제 가용성은 별도로 확인해야 합니다.

## 폴더 구조

구현은 기능별 브랜치에 나뉘어 있습니다.

```text
feat/backend-api/
├── backend/                 # FastAPI 요청 처리 및 모델 API 연동
└── frontend/                # 리뷰 입력, 결과 표시, 문장 공개 UI

feat/model-setup/
└── model_setup/              # 토크나이저, 데이터셋, 모델 입력 구성

feat/model-training/
└── training/                 # XLM-RoBERTa 학습 코드와 학습 기록

feat/preprocess-data/
└── scripts/
    ├── goodreads/            # Goodreads 전처리 및 분할 코드
    └── korean_movie/         # 한국 영화 리뷰 처리·분할·검증 코드

feat/ours_model/
└── README.md                 # Boundary-aware 모델 설명과 평가 결과
```

## 배운 점

- 모델 출력을 실제 UI에 연결하려면 프론트엔드와 백엔드의 요청·응답 계약을 명확히 해야 합니다.
- 문장 순서와 리뷰 식별자를 유지하는 일이 문맥 기반 분류와 결과 표시 모두에 중요합니다.
- 문장 분류 성능과 인접 일반 문장 오탐률을 함께 봐야 스포일러 탐지와 정상 문장 보존을 함께 평가할 수 있습니다.
- Validation에서 모델과 임계값을 정하고 Test에서 최종 성능을 평가하는 절차를 적용했습니다.

## 향후 개선 사항

- 프론트엔드와 백엔드의 문장 분리 기준 일관성 강화
- 프론트엔드·모델 API 주소를 환경 설정으로 분리
- 백엔드 API 계약에 대한 자동화 테스트 추가
- 모델 및 원본 데이터의 재사용·배포 조건 명시
- 모델 학습 환경과 재현 절차 문서화

## 모델 평가 결과

한국 영화 리뷰 표본으로 추가 파인튜닝한 Ours 모델의 평가 결과입니다. Validation에서 모델과 임계값을 선택하고 Test에서 최종 평가했습니다.

| 지표 | Validation | Test |
|---|---:|---:|
| 문장 F1 | 94.56% | **93.61%** |
| Precision | 93.02% | **93.10%** |
| Spoiler Recall | 96.15% | **94.13%** |
| 인접 일반 문장 오탐률 | 0.97% | **1.33%** |
| Safe Retention | 99.03% | **98.67%** |
| ROC-AUC | 0.9933 | **0.9910** |
| Average Precision | 0.9781 | **0.9696** |

- **인접 일반 문장 오탐률**: 스포일러에 인접한 일반 문장을 스포일러로 잘못 분류한 비율
- **Safe Retention**: 평가 대상 인접 일반 문장을 일반 문장으로 유지한 비율
- Validation에서 선택한 문장 임계값: `0.4483163655`
- Validation에서 선택한 리뷰 경고 임계값: `0.0501167066`

## 참고 링크

- [Backend API 브랜치](https://github.com/SuY3450/SpoilerShield/tree/feat/backend-api)
- [전처리 브랜치](https://github.com/SuY3450/SpoilerShield/tree/feat/preprocess-data)
- [모델 학습 브랜치](https://github.com/SuY3450/SpoilerShield/tree/feat/model-training)
- [Ours 모델 브랜치](https://github.com/SuY3450/SpoilerShield/tree/feat/ours_model)
- [Boundary-aware 모델 Release](https://github.com/SuY3450/SpoilerShield/releases/tag/boundary_rank_v1)
