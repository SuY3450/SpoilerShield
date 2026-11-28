# 생성형AI 플젝 - SpoilerShield

## 모델

### dain — 한국 영화 리뷰 Boundary-aware 모델

Goodreads 사전학습 Boundary-aware Ours를 한국 영화 리뷰 문장 라벨로 추가 파인튜닝한 모델입니다.

- [모델 카드와 성능·사용 방법](models/dain/MODEL_CARD.md)
- [체크포인트 다운로드 — `best_boundary_rank.pt` (1.12 GB)](https://github.com/SuY3450/SpoilerShield/releases/download/boundary_rank_v1/best_boundary_rank.pt)
- [Release 정보와 SHA-256](https://github.com/SuY3450/SpoilerShield/releases/tag/boundary_rank_v1)

대용량 가중치는 Git 이력을 키우지 않도록 GitHub Release로 배포합니다. 원본 리뷰 데이터는 저장소와 Release에 포함하지 않았습니다.