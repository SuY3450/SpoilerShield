
import json
import re
from pathlib import Path
from collections import Counter

# ===== 파일 경로 =====
INPUT_FILE = Path("./data/raw/korean_movie_reviews.jsonl")

OUTPUT_DIR = Path("./data/processed")
SINGLE_FILE = OUTPUT_DIR / "single_sentence_reviews.jsonl"
MULTI_FILE = OUTPUT_DIR / "multi_sentence_reviews.jsonl"

# 기존 분석과 동일한 문장 분리 기준
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def count_sentences(text):
    if not isinstance(text, str):
        return 0

    text = text.strip()

    if not text:
        return 0

    sentences = [
        s.strip()
        for s in SENTENCE_SPLIT.split(text)
        if s.strip()
    ]

    return len(sentences)


def main():
    if not INPUT_FILE.exists():
        print(f"파일을 찾을 수 없습니다: {INPUT_FILE}")
        return

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    stats = Counter()

    print("===== 리뷰 분리 시작 =====")

    with (
        open(INPUT_FILE, "r", encoding="utf-8") as fin,
        open(SINGLE_FILE, "w", encoding="utf-8") as fsingle,
        open(MULTI_FILE, "w", encoding="utf-8") as fmulti,
    ):
        for line in fin:
            if not line.strip():
                continue

            data = json.loads(line)
            text = data.get("text", "")
            label = data.get("label")

            n = count_sentences(text)
            stats["total"] += 1

            if n == 1:
                fsingle.write(line)
                stats["single"] += 1

                if label == 1:
                    stats["single_spoiler"] += 1

            elif n >= 2:
                fmulti.write(line)
                stats["multi"] += 1

                if label == 1:
                    stats["multi_spoiler"] += 1

            else:
                stats["empty"] += 1

            if stats["total"] % 1_000_000 == 0:
                print(f"{stats['total']:,}개 처리 완료")

    print("\n========== 분리 결과 ==========")

    print(f"전체 리뷰: {stats['total']:,}")
    print(f"한 문장 리뷰: {stats['single']:,}")
    print(f"여러 문장 리뷰: {stats['multi']:,}")
    print(f"빈 텍스트 리뷰: {stats['empty']:,}")

    print("\n===== 스포일러 비율 =====")

    for name, key, spoiler_key in [
        ("한 문장", "single", "single_spoiler"),
        ("여러 문장", "multi", "multi_spoiler"),
    ]:
        count = stats[key]
        spoiler = stats[spoiler_key]

        ratio = spoiler / count * 100 if count else 0

        print(f"\n[{name}]")
        print(f"전체: {count:,}")
        print(f"스포일러: {spoiler:,}")
        print(f"비스포일러: {count - spoiler:,}")
        print(f"스포일러 비율: {ratio:.4f}%")

    print("\n===== 저장 완료 =====")
    print(f"한 문장 리뷰: {SINGLE_FILE}")
    print(f"여러 문장 리뷰: {MULTI_FILE}")


if __name__ == "__main__":
    main()
