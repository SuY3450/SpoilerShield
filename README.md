# 생성형AI 플젝 - SpoilerShield

## Ours (Boundary-aware) — 한국 영화 리뷰 모델

Goodreads에서 사전학습한 Boundary-aware Ours를 한국 영화 리뷰 문장 라벨로 추가 파인튜닝한 모델입니다.

- **모델 버전:** `boundary_rank_v1`
- **구조:** mDeBERTa encoder + ±1 문장 문맥 + Boundary-aware scoring head
- [체크포인트 다운로드 — `best_boundary_rank.pt` (1.12 GB)](https://github.com/SuY3450/SpoilerShield/releases/download/boundary_rank_v1/best_boundary_rank.pt)
- [Release 정보](https://github.com/SuY3450/SpoilerShield/releases/tag/boundary_rank_v1)
- **SHA-256:** `AB320F1D95CE9C6663FF6054CEE1F7CFA2535371D145D66460705402E4EADC7C`

체크포인트는 Git 이력을 불필요하게 키우지 않도록 GitHub Release로 배포합니다. Release에는 모델 가중치만 있고, 토크나이저·학습/추론 코드·원본 데이터는 포함되지 않았습니다.

## 데이터와 학습

Lovit·Mendeley에서 수집한 한국 영화 리뷰의 문장 라벨 표본(`sentence_sample_seed42`, 2026-11-22 생성)을 사용했습니다. Goodreads 사전학습 모델에서 시작해 Boundary-aware 구조를 유지하며 추가 파인튜닝했습니다. BoundaryRank 단계는 Train 라벨만으로 스포일러 문장과 바로 인접한 일반 문장 쌍을 구성해 ranking loss를 적용했습니다. Validation/Test 표본이나 예측으로 학습 쌍을 구성하지 않았습니다.

| Split | 문장 수 | 용도 |
|---|---:|---|
| Train | 80,282 | 학습 |
| Validation | 10,004 | 체크포인트·임계값 선택 |
| Test | 10,255 | 최종 평가 |

원문 리뷰와 라벨은 저장소 및 Release에 포함하지 않았습니다. 재사용 시 원본 데이터 출처의 이용 조건을 확인해야 합니다.

## 성능 평가

Validation을 체크포인트·임계값 선택에 사용하고, Test에서 최종 성능을 평가했습니다.

| 지표 | Validation | Test |
|---|---:|---:|
| F1 | 94.56% | **93.61%** |
| Precision | 93.02% | **93.10%** |
| Spoiler Recall | 96.15% | **94.13%** |
| 인접 일반 문장 오탐률 (Adjacent FPR) | 0.97% | **1.33%** |
| Safe Retention | 99.03% | **98.67%** |
| ROC-AUC | 0.9933 | **0.9910** |
| AP | 0.9781 | **0.9696** |

Adjacent FPR은 스포일러 인접 일반 문장을 스포일러로 잘못 분류한 비율이며, Safe Retention은 해당 일반 문장을 정상으로 유지한 비율입니다.

Validation에서 선택한 운영 임계값:

- 문장 임계값: `0.4483163655`
- 리뷰 경고 임계값: `0.0501167066`
- 리뷰 경고만으로 인접 문장을 자동 마스킹하지 않습니다.
## API 사용

배포 API는 한 리뷰의 문장들을 원래 순서대로 받습니다. 문장 분리와 순서 보존은 호출하는 백엔드가 담당합니다.

- `GET /health`
- `POST /predict`
- 요청 예시: `{"review_id":"optional-id","sentences":["첫 문장", "다음 문장"]}` (1–256개 문장)
- 인증: `Authorization: Bearer <SPOILERSHIELD_API_KEY>`
- 응답: 문장별 `spoiler_probability`와 `spoiler` 판정, `review_score`, `review_warning`

API 키는 코드나 README에 기록하지 말고 승인된 Secret 저장소에서 관리합니다.

## 실행·사용 조건

현재 GitHub Release에는 체크포인트만 있습니다. 로컬 추론에는 모델 구조 구현, 호환되는 토크나이저와 실행 코드가 추가로 필요합니다. 원본 데이터나 학습 재현 파일은 공개하지 않았습니다.

이 모델에는 별도 라이선스가 선언되어 있지 않습니다. 사용·재배포 전에 프로젝트 팀의 허가와 원본 데이터의 이용 조건을 확인하세요.