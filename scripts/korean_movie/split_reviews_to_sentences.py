
import json
from pathlib import Path
from collections import Counter

import kss

BASE = Path(__file__).resolve().parent

SOURCE = BASE / "final_500k_verified.jsonl"
OUTPUT = BASE / "final_sentence_dataset.jsonl"

EXPECTED_FIELDS = {
    "movie_id", "review_id", "text", "label"
}

total_reviews = 0
total_sentences = 0
single_reviews = 0
multi_reviews = 0
empty_reviews = 0
label_counts = Counter()
sentence_counts = Counter()

# 리뷰 단위로 순차 처리하여 메모리 절약
with SOURCE.open("r", encoding="utf-8") as src, \
     OUTPUT.open("w", encoding="utf-8") as dst:

    for line_number, line in enumerate(src, 1):
        review = json.loads(line)
        total_reviews += 1

        assert set(review) == EXPECTED_FIELDS, (
            f"{line_number}행: 필드 구성 오류"
        )

        movie_id = str(review["movie_id"])
        review_id = str(review["review_id"])
        text = review["text"].strip()
        label = review["label"]

        assert type(label) is int and label in (0, 1)

        if not text:
            empty_reviews += 1
            continue

        # KSS를 이용한 한국어 문장 분리
        sentences = kss.split_sentences(text)

        # 빈 문장 제외
        sentences = [
            sentence.strip()
            for sentence in sentences
            if sentence.strip()
        ]

        # 분리 실패 시 원문을 한 문장으로 유지
        if not sentences:
            sentences = [text]

        sentence_counts[len(sentences)] += 1

        if len(sentences) == 1:
            single_reviews += 1
        else:
            multi_reviews += 1

        # 같은 리뷰의 모든 문장에 기존 label 상속
        for sentence_index, sentence in enumerate(sentences):
            row = {
                "movie_id": movie_id,
                "review_id": review_id,
                "sentence_index": sentence_index,
                "text": sentence,
                "label": label
            }

            dst.write(
                json.dumps(row, ensure_ascii=False) + "\n"
            )

            total_sentences += 1
            label_counts[label] += 1

        if total_reviews % 10000 == 0:
            print(
                f"진행: {total_reviews:,}개 리뷰 / "
                f"{total_sentences:,}개 문장",
                flush=True
            )


print("\n===== 문장 단위 변환 결과 =====")
print("전체 리뷰:", total_reviews)
print("전체 문장:", total_sentences)
print("한 문장 리뷰:", single_reviews)
print("여러 문장 리뷰:", multi_reviews)
print("빈 리뷰:", empty_reviews)

print("\n===== 상속된 문장 라벨 분포 =====")
print("비스포일러(0):", label_counts[0])
print("스포일러(1):", label_counts[1])

print("\n===== 리뷰당 문장 수 분포 =====")
for count in sorted(sentence_counts):
    print(f"{count}문장: {sentence_counts[count]:,}개 리뷰")

assert total_reviews == 499983, total_reviews
assert empty_reviews == 0
assert single_reviews + multi_reviews == total_reviews
assert sum(label_counts.values()) == total_sentences

print("\n최종 파일:", OUTPUT.name)
print("문장 분리 및 기존 리뷰 라벨 상속 완료")
