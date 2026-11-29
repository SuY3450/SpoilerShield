# SpoilerShield - Backend

> **대규모 스포일러 학습 데이터 구축 파이프라인과 문장 단위 스포일러 판별 FastAPI 서버**

## 목차

- [프로젝트 소개](#프로젝트-소개)
- [문제 정의](#문제-정의)
- [주요 기능](#주요-기능)
- [기술 스택](#기술-스택)
- [아키텍처 및 구조](#아키텍처-및-구조)
- [데이터 구축 및 검증 결과](#데이터-구축-및-검증-결과)
- [트러블슈팅 및 기술적 고민](#트러블슈팅-및-기술적-고민)
- [로컬 실행 방법](#로컬-실행-방법)
- [API](#api)
- [웹 배포](#웹-배포)
- [폴더 구조](#폴더-구조)
- [배운 점](#배운-점)
- [향후 개선 사항](#향후-개선-사항)


## 프로젝트 소개

SpoilerShield의 백엔드는 영화·도서 리뷰에서 **스포일러 문장만 선택적으로 가려 표시하기 위한 학습 데이터 구축과 온라인 추론 API 서빙**을 담당합니다.

- **오프라인 데이터 파이프라인 (`scripts/`):** 영어 도서 리뷰(UCSD Goodreads)와 한국어 영화 리뷰(lovit·Mendeley 통합)를 정제·라벨링·분할·검증해 AI 학습용 데이터셋을 구축했습니다.
- **온라인 추론 서빙 API (`backend/`):** 프론트엔드로부터 리뷰 원문을 받아 문장 단위로 분리하고, 외부 AI 모델 API(`boundary-rank-v1`)의 판정 결과를 프론트엔드 규격(`is_spoiler`)으로 변환해 반환합니다.

대용량 원본 및 분할 데이터셋은 GitHub 파일 용량 제한(100MB)과 재배포 규정을 준수하기 위해 팀 공유 드라이브(`SpoilerShield/Data/`)에서 별도 관리합니다.


## 문제 정의

- **리뷰 단위 라벨링 노이즈:** 다문장 스포일러 리뷰 안에도 일반 감상 문장이 섞여 있어, 리뷰 라벨을 모든 문장에 그대로 복사하면 학습 품질이 저하됩니다.
- **비정형 텍스트의 문장 분리 왜곡:** 실제 사용자 리뷰는 마침표 누락·오기재와 구어체가 빈번해 단순 구분자나 자동 분리기만으로는 문장 경계가 정확히 나뉘지 않습니다.
- **이기종 데이터 통합 및 데이터 누수 위험:** `lovit`과 `Mendeley` 통합 시 `movie_id` 누락과 라벨 충돌이 발생하며, 동일 리뷰나 영화가 Train·Validation·Test에 섞이면 평가 신뢰도가 훼손됩니다.
- **클라이언트-AI 모델 간 결합도 및 보안 문제:** 프론트엔드가 외부 AI 모델의 인증 키(`SPOILER_API_KEY`)나 요청·응답 예외를 직접 처리하지 않도록 문장 분리·중계·변환을 전담하는 API 계층이 필요합니다.


## 주요 기능

| 영역 | 기능 | 설명 | 관련 코드 |
| --- | --- | --- | --- |
| **데이터 파이프라인** | 영어 도서 리뷰 EDA·전처리·분할 | 결측·분포 분석, 스트리밍 문장 추출(`is_long` 보존), `review_id` SHA-256 해시 80:10:10 분할 및 검증 | `scripts/goodreads/` (5종) |
| **데이터 파이프라인** | 한국어 영화 리뷰 통합·문장 분리 | 분산 JSONL 병합, `movie_id` 매핑, 문장부호·KSS 기반 문장 분리 및 경계 오류 보정 | `scripts/korean_movie/` |
| **데이터 파이프라인** | 다단계 스포일러 라벨링·균형 분할 | 3단계 의심 문장 탐지, 수동 검수(HITL) 라벨 반영, Move/Swap 80:10:10 균형 분할 및 검증 | `scripts/korean_movie/` (12종) |
| **추론 서빙 API** | 문장 분리 및 입력 검증 | 상태 확인(`GET /`, `/health`), 공백 검증(400), 정규식 문장 분리, 최대 256문장·12,000자 제한(413) | `backend/main.py`, `schemas.py` |
| **추론 서빙 API** | 외부 AI 모델 연동 및 예외 처리 | `httpx`로 Modal `boundary-rank-v1` API 호출, 오류·타임아웃 처리(500·502·504) 및 `spoiler` → `is_spoiler` 변환 | `backend/main.py` |

**현재 구현 범위:** 백엔드는 비상태(Stateless) 추론 중계 구조로 구현되어 있으며, **댓글 영속 저장용 데이터베이스(DB)와 사용자 인증 기능은 포함하지 않습니다.**


## 기술 스택

| 구분 | 기술 | 사용 목적 |
| --- | --- | --- |
| **Backend (Serving)** | Python 3, FastAPI (`v0.3.0`), Uvicorn, Pydantic | REST API 구축, 입출력 스키마 검증, Swagger UI(`/docs`) 문서화 |
| **HTTP / AI 연동** | `httpx`, 외부 `boundary-rank-v1` 모델 API | 외부 AI 모델 API HTTP POST 통신 및 응답 파싱 |
| **Data Pipeline** | Python (`re`, `json`, `hashlib`, `uuid`), KSS | 대용량 JSONL 스트리밍 전처리, 한국어 문장 분리, 해시·Move/Swap 분할 및 검증 |
| **데이터 관리 / 배포** | JSONL, CSV, Google Drive, Render (Web Service) | `.gitignore` 기반 대용량 데이터 분리 운영 및 백엔드 공개 배포 |


## 아키텍처 및 구조

```mermaid
flowchart TD
    RawData[원본 리뷰 데이터] --> Goodreads[영어 도서 파이프라인]
    RawData --> Korean[한국어 영화 파이프라인]
    Goodreads --> SplitData[분할 학습 데이터셋]
    Korean --> SplitData
    Frontend[프론트엔드] --> FastAPI[FastAPI 백엔드 서버]
    FastAPI --> Splitter[문장 분리 및 입력 검증]
    Splitter --> ModelAPI[외부 AI 모델 API]
    ModelAPI --> Mapper[응답 검증 및 필드 변환]
    Mapper --> FastAPI
    FastAPI --> Frontend
```

- **원본 / 분할 데이터셋:** `.gitignore` 제외 규칙(`data/`, `Data/`, `*.jsonl`) 및 팀 공유 드라이브(`SpoilerShield/Data/`) 근거
- **오프라인 파이프라인:** `scripts/goodreads/`(5종) 및 `scripts/korean_movie/`(12종) 근거
- **온라인 서빙 계층:** `backend/main.py`, `backend/schemas.py`, `backend/requirements.txt` 근거

**온라인 판별 흐름:** 프론트엔드가 `POST /api/check-spoiler`로 리뷰 텍스트를 전송하면, 백엔드는 입력 크기 검증 후 정규식(`[.!?。！？]`, `\n+`)으로 문장을 분리해 원래 순서를 유지한 채 외부 AI 모델 API(`boundary-rank-v1`)에 전달합니다. 이후 반환된 문장 수·타입을 검증하고 `spoiler` 필드를 `is_spoiler`로 변환해 응답합니다.


## 데이터 구축 및 검증 결과

두 데이터셋 모두 **동일 리뷰의 문장이 서로 다른 세트에 섞이지 않도록 분할(중복 0건)**하여 데이터 누수(Data Leakage)를 차단했습니다.

### 1. 영어 도서 리뷰 (UCSD Goodreads)

| 구분 | 리뷰 수 | 문장 수 | 분할 비율 | 일반 문장(0) | 스포일러 문장(1) | 스포일러 비율 | 읽기 오류 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Train** | 1,089,722 | 13,968,313 | 79.04% | 13,519,636 | 448,677 | 3.21% | 0 |
| **Validation** | 143,881 | 1,830,800 | 10.36% | 1,774,094 | 56,706 | 3.10% | 0 |
| **Test** | 144,430 | 1,873,542 | 10.60% | 1,809,201 | 64,341 | 3.43% | 0 |
| **합계** | **1,378,033** | **17,672,655** | **100%** | **17,102,931** | **569,724** | **3.22%** | **0** |

- `review_id` SHA-256 해시 기반 결정적 분할로 누락·중복 0건을 확보했고, 500자 이상 장문은 삭제하지 않고 `is_long` 플래그로 보존했습니다.

### 2. 한국어 영화 리뷰 (lovit + Mendeley 통합)

| 구분 | 리뷰 수 | 문장 수 | 분할 비율 | 비스포일러(0) | 스포일러(1) | 스포일러 비율 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Train** | 1,583,228 | 3,818,524 | 80.04% | 3,027,577 | 790,947 | 20.71% |
| **Validation** | 197,507 | 475,841 | 9.97% | 377,401 | 98,440 | 20.69% |
| **Test** | 197,349 | 476,613 | 9.99% | 378,156 | 98,457 | 20.66% |
| **합계** | **1,978,084** | **4,770,978** | **100%** | **3,783,134** | **987,844** | **20.71%** |

- 두 데이터셋의 스키마(`movie_id`, `review_id`, `text`, `label`)를 통일하고, 동일 영화·본문에서 라벨이 충돌하는 리뷰 48,145건(1% 미만)을 별도 분리했습니다.


## 트러블슈팅 및 기술적 고민

- **`movie_id` 초기 분할 편차(약 8.5%p) 해소:** 약 800만 건 리뷰를 영화 ID 기준으로 1차 분할할 때 단순 그리디 배정만 사용해 Train(23.45%)과 Validation/Test(각 31.96%) 간 편차가 발생했습니다. 초기 배정 후 세트 간 영화를 이동(Move)하거나 교환(Swap)하며 리뷰 수와 스포일러 비율 오차를 동시에 줄이는 알고리즘(`split_movie_dataset.py`)을 적용해 편차를 `0.0001%p` 수준(24.9327% / 24.9328% / 24.9328%)까지 해소했고, 최종 문장 단위 분할에서도 최대 편차 `0.05%p` 이내를 유지했습니다.
- **비정형 문장 경계 보정 및 Human-in-the-Loop(HITL) 검수:** 마침표 누락·오기재 리뷰에서 KSS 자동 분리가 왜곡되는 사례를 추출(`review_sentences_boundaries.py`)해 수천 건의 문장 경계를 수동 보정(`finalize_sentence_corrections.py`)했습니다. 또한 3단계 의심 문장 탐지(`detect_*.py`)와 10,000건 이상의 수동 스포일러 라벨 검수를 결합해 자동 라벨링 노이즈를 줄였습니다.
- **서빙 시 무구두점 다문장 처리 및 Train-Serving Skew 고민:** 오프라인 학습 파이프라인은 KSS와 경계 보정을 활용했으나, 온라인 FastAPI 서버(`split_sentences()`)는 Render 무료 환경의 메모리 제약과 자동 분리기의 오분리 리스크를 고려해 정규식 기반 경량 분리를 선택했습니다. 문장부호 없이 여러 문장을 이어 쓴 리뷰는 단일 문장으로 묶여 전체 마스킹될 수 있는 한계를 인지하고 있으며, 이를 향후 개선 과제로 도출했습니다.


## 로컬 실행 방법

### 1. 사전 준비

- Git
- Python 3
- 외부 AI 모델 API Key

저장소를 내려받습니다.

```powershell
git clone https://github.com/SuY3450/SpoilerShield.git
cd SpoilerShield
git checkout feat/backend-api
```

이미 저장소를 내려받았다면 프로젝트 폴더에서 아래 명령을 실행합니다.

### 2. 백엔드 환경 설정

PowerShell에서 백엔드 폴더로 이동하고 가상환경을 생성합니다.

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

필요한 패키지를 설치합니다.

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 3. AI API Key 설정

백엔드가 외부 AI 모델 API를 호출하려면 `SPOILER_API_KEY` 환경 변수가 필요합니다.

```powershell
$env:SPOILER_API_KEY = "여기에_실제_API_KEY"
```

실제 API Key를 README, GitHub 저장소, 프론트엔드 코드에 입력하거나 커밋하지 마세요. 위 환경 변수는 현재 PowerShell 터미널 세션에 적용됩니다. 터미널을 새로 열었다면 다시 설정해야 합니다.

### 4. 백엔드 실행

`backend` 폴더에서 다음 명령을 실행합니다.

```powershell
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

정상 실행 확인 주소:

- API 기본 경로: <http://127.0.0.1:8000/>
- 상태 확인: <http://127.0.0.1:8000/health>
- API 문서: <http://127.0.0.1:8000/docs>

백엔드 터미널은 실행 중인 상태로 유지합니다.

### 5. 프론트엔드와 백엔드 연결 설정

로컬 백엔드까지 함께 테스트하려면 `frontend/script.js` 상단의 `API_URL`을 로컬 주소로 설정합니다.

```javascript
const API_URL = 'http://127.0.0.1:8000/api/check-spoiler';
```

배포된 백엔드를 이용해 로컬 프론트엔드만 확인하려면 아래 공개 주소를 사용할 수 있습니다.

```javascript
const API_URL = 'https://spoilershield.onrender.com/api/check-spoiler';
```

두 주소 중 하나만 사용합니다. 로컬 백엔드를 테스트한 뒤 GitHub에 배포용 코드를 올릴 때는 `API_URL`이 공개 백엔드 주소를 가리키는지 확인하세요.

### 6. 프론트엔드 실행

새 PowerShell 터미널을 열고 프로젝트의 `frontend` 폴더로 이동합니다.

```powershell
cd 경로\SpoilerShield\frontend
py -m http.server 5500
```

브라우저에서 아래 주소를 엽니다.

<http://127.0.0.1:5500>

프론트엔드와 백엔드 터미널을 모두 실행 상태로 유지해야 합니다.

## API

### `GET /`

백엔드 기본 경로 확인용입니다.

예시 응답:

```json
{
  "message": "Welcome to SpoilerShield API"
}
```

### `GET /health`

백엔드 상태 확인용입니다.

예시 응답:

```json
{
  "status": "ok"
}
```

### `POST /api/check-spoiler`

입력한 리뷰를 문장 단위로 분리하고 외부 AI 모델을 통해 문장별 스포일러 여부를 판별합니다.

요청 본문:

```json
{
  "text": "배우들의 연기가 좋았다. 마지막에 주인공이 죽는다. 음악도 좋았다."
}
```

응답 형식:

```json
{
  "sentences": [
    {
      "text": "배우들의 연기가 좋았다.",
      "is_spoiler": false
    },
    {
      "text": "마지막에 주인공이 죽는다.",
      "is_spoiler": true
    },
    {
      "text": "음악도 좋았다.",
      "is_spoiler": false
    }
  ]
}
```

`is_spoiler`가 `true`인 문장은 프론트엔드에서 기본적으로 가려집니다. 위 응답은 형식 예시이며, 실제 판별 결과는 모델 응답에 따라 달라집니다.

API 문서는 백엔드 주소 뒤에 `/docs`를 붙여 확인할 수 있습니다.

## 웹 배포 

현재 프로젝트는 Render에서 백엔드와 프론트엔드를 별도로 배포합니다.

### 배포 구성

| 구분 | Render 서비스 | 설정 |
|---|---|---|
| Backend | Web Service | Root Directory: `backend` |
| Frontend | Static Site | Root Directory: `frontend` |

GitHub 저장소: <https://github.com/SuY3450/SpoilerShield>

배포 브랜치: `feat/backend-api`

**Environment Variables**에 다음 값을 추가합니다.

| Key | Value |
|---|---|
| `SPOILER_API_KEY` | 발급받은 실제 외부 AI 모델 API Key |

API Key는 Render의 환경 변수에만 등록하고 GitHub에 업로드하지 않습니다.

최종 배포 사이트는 다음과 같습니다.

<https://spoilershield-frontend.onrender.com/>


## 폴더 구조

```text
SpoilerShield/
├── .gitignore                 # 대용량 데이터(data/, Data/, *.jsonl), 캐시, .env 제외
├── CONTRIBUTING.md            # 브랜치·커밋·PR 협업 규칙
├── backend/                   # FastAPI 추론 서빙 API 서버
│   ├── main.py                # FastAPI 앱, 문장 분리, 외부 AI API 호출, 예외 처리, CORS
│   ├── schemas.py             # Pydantic 요청/응답 데이터 모델
│   ├── requirements.txt       # Python 패키지 (fastapi, uvicorn[standard], httpx)
│   └── README.md              # 백엔드 설명 문서
└── scripts/                   # 오프라인 대규모 학습 데이터 구축 파이프라인
    ├── goodreads/             # 영어 도서 리뷰 EDA·전처리·해시 분할·검증 (5종)
    └── korean_movie/          # 한국어 영화 리뷰 병합·분리·보정·탐지·분할·검증 (12종)
        └── review_merging/    # 원본 JSONL 병합 스크립트
```


## 배운 점

- **대용량 배치 처리와 무결성 검증 설계:** 약 2,244만 문장 규모의 JSONL 데이터를 메모리 제약 내에서 스트리밍 처리하고, 중복·누락·파싱 오류 0건을 코드로 자동 검증하는 파이프라인 설계 역량을 익혔습니다.
- **알고리즘 기반 문제 해결과 HITL 품질 관리:** 단순 분할의 분포 왜곡을 SHA-256 해시 분할과 Move/Swap 최적화 알고리즘으로 정량 개선하고, 자동화 도구의 한계를 수동 검수와 경계 보정으로 보완하는 데이터 엔지니어링 워크플로우를 경험했습니다.
- **방어적 API 설계와 운영 트레이드오프 판단:** FastAPI·Pydantic·`httpx` 기반 외부 모델 연동 예외 처리와 환경 변수 보안 격리를 구현하며, 배포 환경의 메모리 제약과 문장 분리 정확도 간 트레이드오프를 고려하는 관점을 길렀습니다.


## 향후 개선 사항

- **문장부호 미포함 다문장 입력 대응:** 정규식 1차 분리 후 문장부호 없이 긴 조각에 한해 경량 형태소 기반 2차 분리기(`kiwipiepy` 등)를 조건부 적용해 무구두점 리뷰 전체 마스킹과 Train-Serving Skew를 개선할 예정입니다.
- **비동기 전환·테스트 및 보안 강화:** `httpx.AsyncClient` 비동기 전환, `pytest` API 테스트 도입, 댓글 영속 저장용 DB 연동 및 `CORSMiddleware` 허용 Origin 도메인 제한을 추진할 계획입니다.
- **라벨 신뢰도 정량 검증:** 복수 검수자 간 교차 검수(Cohen's Kappa)를 도입해 수동 검수 라벨의 일치도를 정량 검증할 예정입니다.

---

### 문서 작성 범위

본 문서는 `backend/` (`main.py`, `schemas.py`, `requirements.txt`) 및 `scripts/` (`goodreads/`, `korean_movie/`) 코드와 프로젝트 데이터 검증 기록을 근거로 작성했습니다. **프론트엔드 UI 구현 상세와 AI 모델 내부 구조·학습·성능 평가 결과는 각 파트 문서에서 별도로 다룹니다.**

---

© SpoilerShield Project
