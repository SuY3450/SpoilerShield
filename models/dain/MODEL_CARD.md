# dain — Korean Boundary-aware Ours

- **모델 버전:** `boundary_rank_v1`
- **작업:** 한국 영화 리뷰의 문장별 스포일러 분류
- **구조:** mDeBERTa encoder + ±1 문장 문맥 + Boundary-aware scoring head

## 체크포인트

- [GitHub Release 페이지](https://github.com/SuY3450/SpoilerShield/releases/tag/boundary_rank_v1)
- [체크포인트 다운로드 — `best_boundary_rank.pt`](https://github.com/SuY3450/SpoilerShield/releases/download/boundary_rank_v1/best_boundary_rank.pt)
- 파일 크기: **1,123,574,383 bytes (약 1.12 GB / 1.05 GiB)**
- SHA-256: `AB320F1D95CE9C6663FF6054CEE1F7CFA2535371D145D66460705402E4EADC7C`

Release에는 체크포인트만 포함됩니다. 토크나이저, 학습·추론 코드, 원본 데이터는 포함되지 않습니다. 모델을 로컬에서 실행하려면 이에 필요한 구현 파일과 토크나이저를 별도로 준비해야 합니다.

## 학습 데이터와 방법

Goodreads로 사전학습한 Boundary-aware Ours를 Lovit·Mendeley에서 수집한 한국 영화 리뷰의 문장 라벨 표본(`sentence_sample_seed42`, 2026-11-22 생성)으로 추가 파인튜닝했습니다. 리뷰 단위로 split을 분리했습니다. BoundaryRank 단계에서는 Train 라벨만으로 스포일러 문장과 바로 인접한 일반 문장 쌍을 구성해 ranking loss를 적용했습니다. Validation/Test 표본이나 예측을 학습 쌍 구성에 사용하지 않았습니다.

| Split | 문장 수 | 용도 |
|---|---:|---|
| Train | 80,282 | 학습 |
| Validation | 10,004 | 체크포인트·임계값 선택 |
| Test | 10,255 | 최종 평가 |

원문 리뷰와 라벨은 저장소 및 Release에 포함하지 않았습니다. 데이터 재사용 시 원본 출처의 이용 조건을 확인해야 합니다.

## Validation 결과

BoundaryRank 후속 실험의 Validation 결과입니다. 이 수치를 Test 성능으로 해석하지 마세요.

| 지표 | BoundaryRank (`dain`) | 이전 한국어 Ours |
|---|---:|---:|
| 문장 F1 | **0.9456** | 0.9392 |
| Average Precision | **0.9781** | 0.9633 |
| 스포일러 리뷰 적중률 | **97.86%** | — |
| 인접 일반 문장 FPR | **2.05%** | — |
| 비스포일러 리뷰 오경고율 | **9.97%** | — |
| 인접 스포일러/일반 쌍 정확도 | **99.49%** | — |

운영 임계값은 Validation에서 선택했습니다.

- 문장 임계값: `0.4483163655`
- 리뷰 경고 임계값: `0.0501167066`
- 리뷰 경고는 인접 문장을 자동으로 마스킹하지 않습니다.

## API 입력과 출력

배포 API는 한 리뷰의 문장들을 원래 순서대로 받습니다. 문장 분리와 순서 보존은 호출하는 백엔드가 담당합니다.

- `GET /health`
- `POST /predict`
- 요청 예시: `{"review_id":"optional-id","sentences":["첫 문장", "다음 문장"]}` (1–256개 문장)
- 인증: `Authorization: Bearer <SPOILERSHIELD_API_KEY>`
- 응답: 문장별 `spoiler_probability`와 `spoiler` 판정, `review_score`, `review_warning`

API 키는 코드나 README에 기록하지 말고 승인된 Secret 저장소에서 관리합니다.

## 사용 조건

이 Release에는 별도의 모델 라이선스가 선언되어 있지 않습니다. 사용·재배포 전에 프로젝트 팀의 허가와 원본 데이터의 이용 조건을 확인하세요.