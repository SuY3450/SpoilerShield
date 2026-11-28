# SpoilerShield

영화 리뷰를 문장 단위로 분석하고, 스포일러로 판별된 문장을 사용자가 선택해서 확인할 수 있도록 마스킹하는 웹 프로젝트입니다.

## 목차

- [프로젝트 소개](#프로젝트-소개)
- [주요 기능](#주요-기능)
- [동작 구조](#동작-구조)
- [기술 스택](#기술-스택)
- [프로젝트 구조](#프로젝트-구조)
- [로컬 실행 방법](#로컬-실행-방법)
- [API](#api)
- [웹 배포 방법](#웹-배포-방법)
- [현재 구현 범위 및 제한 사항](#현재-구현-범위-및-제한-사항)
- [보안 및 주의 사항](#보안-및-주의-사항)

## 프로젝트 소개

SpoilerShield는 사용자가 작성한 영화 리뷰를 문장 단위로 분리한 뒤, 외부 AI 모델 API를 통해 각 문장의 스포일러 여부를 판별합니다. 판별 결과를 프론트엔드에 전달하여 스포일러 문장만 기본적으로 가리고, 사용자가 버튼을 눌렀을 때 내용을 확인할 수 있도록 합니다.

## 주요 기능

- 리뷰 입력 및 등록
- 리뷰를 문장 단위로 분리
- 외부 AI 모델 API를 이용한 문장별 스포일러 판별
- 스포일러로 판별된 문장 마스킹 및 클릭 시 내용 공개
- FastAPI 기반 백엔드 API 제공
- Render를 통한 프론트엔드 및 백엔드 배포

## 동작 구조

```text
사용자
  │ 리뷰 입력
  ▼
Frontend (HTML / CSS / JavaScript)
  │ POST /api/check-spoiler
  ▼
Backend (FastAPI)
  │ 문장 분리 및 요청 데이터 구성
  ▼
External AI Model API (boundary-rank-v1)
  │ 문장별 spoiler 결과 반환
  ▼
Backend
  │ spoiler 값을 is_spoiler로 변환
  ▼
Frontend
  │ 스포일러 문장 마스킹
  ▼
사용자
```

### 판별 처리 과정

1. 사용자가 리뷰 원문을 입력합니다.
2. 프론트엔드가 백엔드의 `POST /api/check-spoiler`로 리뷰 텍스트를 전송합니다.
3. 백엔드는 정규식을 이용해 마침표, 물음표, 느낌표 및 줄바꿈을 기준으로 문장을 분리하고 원래 순서를 유지합니다.
4. 백엔드는 분리한 문장 전체를 외부 AI 모델 API에 한 번의 요청으로 전달합니다.
5. 외부 모델이 반환한 각 문장의 `spoiler` 값을 확인합니다.
6. 백엔드는 이를 프론트엔드에서 사용하는 `is_spoiler` 필드로 변환해 반환합니다.
7. 프론트엔드는 `is_spoiler: true`인 문장을 마스킹합니다.

> 정규식은 백엔드에서 문장을 나누는 용도입니다. 실제 스포일러 판별은 외부 AI 모델 API가 반환하는 결과를 사용합니다. 프론트엔드에는 API 주소가 비어 있을 때 사용하는 키워드 기반 데모 함수도 포함되어 있습니다. 일반적인 로컬/배포 실행에서는 `API_URL`을 설정해 백엔드 API를 호출합니다.

## 기술 스택

| 구분 | 기술 |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI |
| HTTP 통신 | httpx |
| AI 판별 | 외부 `boundary-rank-v1` 모델 API |
| 배포 | Render (Web Service + Static Site) |

## 프로젝트 구조

```text
SpoilerShield/
├── README.md            # 프로젝트 안내 및 실행/배포 방법
├── backend/
│   ├── main.py            # FastAPI 앱, 문장 분리, 외부 AI API 호출
│   ├── schemas.py         # 요청/응답 데이터 모델
│   └── requirements.txt   # Python 패키지
│
└── frontend/
    ├── index.html         # 웹 페이지 구조
    ├── style.css          # 화면 스타일
    ├── script.js          # 댓글 처리 및 백엔드 API 호출
    └── poster.jpg         # 화면 이미지 리소스
```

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



---

© SpoilerShield Project
