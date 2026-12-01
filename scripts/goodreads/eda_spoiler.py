import json
import gzip
import random
import statistics
from pathlib import Path
from collections import Counter

DATA_PATH = Path("data/raw/goodreads_reviews_spoiler.json")
random.seed(42)


def open_data(path):
    """일반 JSONL과 gzip 파일 모두 읽기"""
    with open(path, "rb") as f:
        is_gzip = f.read(2) == b"\x1f\x8b"

    if is_gzip:
        return gzip.open(path, "rt", encoding="utf-8")
    return open(path, "r", encoding="utf-8")


def get_sentences(review):
    """review_sentences에서 (라벨, 문장) 추출"""
    result = []

    for item in review.get("review_sentences") or []:
        try:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                label, sentence = item[0], item[1]

            elif isinstance(item, dict):
                label = item.get("label")
                sentence = item.get("sentence", item.get("text"))

            else:
                continue

            if label in (0, 1, False, True) and isinstance(sentence, str):
                result.append((int(label), sentence))

        except (TypeError, ValueError):
            continue

    return result


if not DATA_PATH.exists():
    raise FileNotFoundError(
        f"파일을 찾을 수 없어: {DATA_PATH.resolve()}"
    )

print("데이터 분석을 시작합니다.")
print(f"파일 크기: {DATA_PATH.stat().st_size / (1024**3):.2f} GB")


review_count = 0
review_label_counts = Counter()
sentence_label_counts = Counter()
sentence_lengths = {0: [], 1: []}
sentence_samples = {0: [], 1: []}

missing_fields = Counter()
invalid_sentence_reviews = 0
empty_sentences = 0

seen_review_ids = set()
duplicate_review_ids = 0
sentence_text_counts = Counter()

reviews_with_spoilers = 0
reviews_without_spoilers = 0
reviews_with_both_labels = 0

with open_data(DATA_PATH) as f:
    for line in f:
        if not line.strip():
            continue

        try:
            review = json.loads(line)
        except json.JSONDecodeError:
            continue

        review_count += 1

        for field in [
            "review_id",
            "user_id",
            "book_id",
            "review_sentences",
            "has_spoiler",
            "rating",
        ]:
            if field not in review or review[field] is None:
                missing_fields[field] += 1

        review_id = review.get("review_id")
        if review_id is not None:
            if review_id in seen_review_ids:
                duplicate_review_ids += 1
            seen_review_ids.add(review_id)

        has_spoiler = review.get("has_spoiler")
        if has_spoiler is True or has_spoiler == 1:
            review_label_counts["스포일러 리뷰"] += 1
        elif has_spoiler is False or has_spoiler == 0:
            review_label_counts["일반 리뷰"] += 1

        sentences = get_sentences(review)

        if not sentences:
            invalid_sentence_reviews += 1

        labels_in_review = set()

        for label, sentence in sentences:
            sentence = sentence.strip()

            if not sentence:
                empty_sentences += 1
                continue

            sentence_label_counts[label] += 1
            sentence_lengths[label].append(len(sentence))
            sentence_text_counts[sentence] += 1
            labels_in_review.add(label)

            if len(sentence_samples[label]) < 10:
                sentence_samples[label].append(sentence)

        if labels_in_review == {0, 1}:
            reviews_with_both_labels += 1


print("\n" + "=" * 50)
print("1. 기본 데이터 통계")
print("=" * 50)
print(f"전체 리뷰 수: {review_count:,}")
print(f"고유 리뷰 ID 수: {len(seen_review_ids):,}")
print(f"중복 리뷰 ID 수(첫 등장 이후): {duplicate_review_ids:,}")
print(f"문장 추출에 실패했거나 문장이 없는 리뷰: {invalid_sentence_reviews:,}")
print(f"빈 문장 수: {empty_sentences:,}")

print("\n[필드 누락 수]")
for field, count in missing_fields.items():
    print(f"{field}: {count:,}")


print("\n" + "=" * 50)
print("2. 라벨 분포")
print("=" * 50)

print("\n[리뷰 단위]")
for label, count in review_label_counts.items():
    print(f"{label}: {count:,}")

print("\n[문장 단위]")
total_sentences = sum(sentence_label_counts.values())

for label, name in [(0, "일반 문장"), (1, "스포일러 문장")]:
    count = sentence_label_counts[label]
    ratio = count / total_sentences * 100 if total_sentences else 0
    print(f"{name}: {count:,}개 ({ratio:.2f}%)")

print(f"문장 라벨이 모두 0 또는 1인 문장 수: {total_sentences:,}")
print(f"서로 다른 라벨의 문장이 모두 포함된 리뷰: {reviews_with_both_labels:,}")


print("\n" + "=" * 50)
print("3. 문장 길이 비교 (글자 수)")
print("=" * 50)

for label, name in [(0, "일반 문장"), (1, "스포일러 문장")]:
    lengths = sentence_lengths[label]

    if lengths:
        print(f"\n{name}")
        print(f"문장 수: {len(lengths):,}")
        print(f"평균 길이: {statistics.mean(lengths):.1f}")
        print(f"중앙값 길이: {statistics.median(lengths):.1f}")
        print(f"최솟값: {min(lengths)}")
        print(f"최댓값: {max(lengths)}")

print("\n" + "=" * 50)
print("4. 실제 문장 샘플")
print("=" * 50)

for label, name in [(0, "일반 문장"), (1, "스포일러 문장")]:
    print(f"\n[{name}]")
    for i, sentence in enumerate(sentence_samples[label], 1):
        print(f"{i}. {sentence[:300]}")


print("\n" + "=" * 50)
print("5. 중복 문장 확인")
print("=" * 50)

duplicate_texts = [
    (sentence, count)
    for sentence, count in sentence_text_counts.items()
    if count > 1
]

print(f"중복으로 등장하는 서로 다른 문장 수: {len(duplicate_texts):,}")

for sentence, count in sorted(
    duplicate_texts, key=lambda item: item[1], reverse=True
)[:10]:
    print(f"\n등장 횟수: {count}")
    print(sentence[:200])

print("\n분석이 끝났습니다.")
