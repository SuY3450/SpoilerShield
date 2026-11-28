# dain — Korean Boundary-aware Ours

- **Model name:** `dain`
- **Model version:** `boundary_rank_v1`
- **Task:** 한국 영화 리뷰의 문장별 스포일러 분류
- **Architecture:** mDeBERTa encoder + ±1 문장 문맥 Boundary-aware scoring head

## Model lineage and data

Goodreads에서 사전학습한 Boundary-aware Ours를 한국 영화 리뷰 라벨 데이터로 추가 파인튜닝했습니다. BoundaryRank 단계에서는 Train 라벨로 확인한 스포일러 문장과 바로 인접한 일반 문장 쌍에 ranking loss를 적용했습니다. Validation/Test 표본이나 예측 결과로 학습 쌍을 만들지 않았습니다.

**데이터 출처/버전:** Lovit·Mendeley에서 수집한 한국 영화 리뷰의 문장 단위 라벨 표본(sentence_sample_seed42, 2026-11-22 생성)을 사용했습니다. 원문 데이터는 저장소에 재배포하지 않으며, 재사용자는 원본 출처의 이용 조건과 프로젝트 접근 권한을 확인해야 합니다.

| Split | 문장 수 | 용도 |
|---|---:|---|
| Train | 80,282 | 학습 |
| Validation | 10,004 | 체크포인트·임계값 선택 |
| Test | 10,255 | 최종 평가 |

표본은 리뷰 단위로 분리했습니다. 원문 데이터와 라벨은 이 저장소에 포함하지 않습니다.

## Checkpoint and tokenizer

CONTRIBUTING 규칙에 따라 대용량 가중치와 토크나이저는 Git에 추가하지 않았습니다. 프로젝트 Drive에 저장된 체크포인트 파일은 **1,123,574,383 bytes (약 1.12 GB / 1.05 GiB)**입니다.

- [dain 체크포인트 `best_boundary_rank.pt`](https://drive.google.com/file/d/1xuBcBig5b6QQU1jB8Ou-UthwoQrUdkkZ/view)
- [모델·토크나이저·encoder 설정·학습 기록이 있는 Drive 폴더](https://drive.google.com/drive/folders/1OkAzF57_3R-bDm_hknAOINenGvNCYvkS)
- [Modal 배포 코드와 운영 설정](https://drive.google.com/drive/folders/1kdURLHUsd6lIexKw4IN_o1tbSawGtz1O)

Drive 접근 권한이 필요합니다. 데이터와 모델 파일을 재배포하려면 프로젝트 팀의 허가를 받으세요.

## Inference interface

배포 API는 한 리뷰의 문장들을 원래 순서대로 전달받아 문장별 확률과 리뷰 경고를 반환합니다. API는 원문 리뷰를 문장으로 나누지 않으므로, 호출하는 백엔드가 문장 분리와 순서 보존을 담당해야 합니다.

- `GET /health`
- `POST /predict`
- Request: `{"review_id":"optional-id","sentences":["첫 문장", "다음 문장"]}` (1–256개 문장)
- Authentication: `Authorization: Bearer <SPOILERSHIELD_API_KEY>`
- Response: 문장별 `spoiler_probability`와 `spoiler` 판정, `review_score`, `review_warning`
- Validation에서 정한 운영 임계값: 문장 `0.4483163655`, 리뷰 경고 `0.0501167066`
- 리뷰 경고는 인접 문장을 자동으로 마스킹하지 않습니다.

API key는 코드·README·Git에 넣지 말고 승인된 Secret 저장소에서 관리합니다.

## Validation results

BoundaryRank 후속 실험의 Validation 결과:

- Sentence F1: **0.9456** (이전 한국어 Ours Validation **0.9392**)
- Average Precision: **0.9781** (이전 **0.9633**)
- Spoiler review hit: **97.86%**
- Adjacent non-spoiler FPR: **2.05%**
- Non-spoiler review warning rate: **9.97%**
- Adjacent spoiler/normal pair accuracy: **99.49%**

이 표는 Validation 결과입니다. 이 BoundaryRank 후속 실험의 Test 결과로 해석하지 마세요.

## Reproduction

실행 노트북과 설정은 [모델 Drive 폴더](https://drive.google.com/drive/folders/1OkAzF57_3R-bDm_hknAOINenGvNCYvkS)에 있습니다. 재현에는 Train/Validation 데이터, 체크포인트, 토크나이저, encoder 설정과 해당 노트북의 환경 설정이 필요합니다. 원본 데이터는 이 저장소에 포함되어 있지 않습니다.
