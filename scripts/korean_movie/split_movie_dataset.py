import argparse
import hashlib
import json
import zipfile
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

SPLITS = ("train", "validation", "test")
EXPECTED_FIELDS = {"movie_id", "review_id", "sentence_index", "text", "label"}


def choose_split(movie_id, review_id):
    # Explicitly serialize both IDs, avoiding accidental concatenation collisions.
    key = json.dumps([str(movie_id), str(review_id)], ensure_ascii=False, separators=(",", ":"))
    bucket = int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest()[:8], "big") % 100
    return "train" if bucket < 80 else "validation" if bucket < 90 else "test"


def open_source(stack, path):
    if zipfile.is_zipfile(path):
        zf = stack.enter_context(zipfile.ZipFile(path))
        members = [n for n in zf.namelist()
                   if n.lower().endswith(".jsonl") and not n.startswith("__MACOSX/")
                   and not Path(n).name.startswith("._")]
        if len(members) != 1:
            raise ValueError(f"ZIP 안에 JSONL이 정확히 한 개 있어야 합니다: {members}")
        import io
        return stack.enter_context(io.TextIOWrapper(stack.enter_context(zf.open(members[0])), encoding="utf-8-sig"))
    return stack.enter_context(path.open("r", encoding="utf-8-sig"))


def main():
    parser = argparse.ArgumentParser(description="영화 리뷰 단위 80/10/10 JSONL 분할")
    parser.add_argument("input", nargs="?", default="merged_sentence_dataset.jsonl",
                        help="입력 JSONL (기본: merged_sentence_dataset.jsonl)")
    parser.add_argument("--output-dir", default="movie_sentence_splits",
                        help="결과 폴더 (기본: movie_sentence_splits)")
    args = parser.parse_args()
    source_path = Path(args.input)
    output_dir = Path(args.output_dir)
    if not source_path.is_file():
        parser.error(f"입력 파일을 찾을 수 없습니다: {source_path.resolve()}")
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs = {name: output_dir / f"{name}.jsonl" for name in SPLITS}
    for path in outputs.values():
        if path.exists():
            parser.error(f"기존 출력 파일이 있습니다 (덮어쓰기 방지): {path}")
    stats_path = output_dir / "split_statistics.json"
    if stats_path.exists():
        parser.error(f"기존 통계 파일이 있습니다: {stats_path}")

    sentence_counts = Counter()
    label_counts = {s: Counter() for s in SPLITS}
    review_keys = {s: set() for s in SPLITS}
    total = 0
    try:
        with ExitStack() as stack:
            source = open_source(stack, source_path)
            targets = {s: stack.enter_context((output_dir / (s + ".jsonl.part")).open("w", encoding="utf-8"))
                       for s in SPLITS}
            for line_no, line in enumerate(source, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError as e:
                    raise ValueError(f"{line_no}번째 줄 JSON 오류: {e}") from e
                if not isinstance(row, dict) or not EXPECTED_FIELDS.issubset(row):
                    raise ValueError(f"{line_no}번째 줄 필수 필드 누락/객체 아님")
                if row["movie_id"] is None or row["review_id"] is None:
                    raise ValueError(f"{line_no}번째 줄 영화/리뷰 ID 누락")
                if type(row["label"]) is not int or row["label"] not in (0, 1):
                    raise ValueError(f"{line_no}번째 줄 잘못된 label: {row['label']!r}")
                if not isinstance(row["text"], str) or not isinstance(row["sentence_index"], int):
                    raise ValueError(f"{line_no}번째 줄 text/sentence_index 형식 오류")

                split = choose_split(row["movie_id"], row["review_id"])
                targets[split].write(json.dumps(row, ensure_ascii=False) + "\n")
                sentence_counts[split] += 1
                label_counts[split][row["label"]] += 1
                review_keys[split].add((str(row["movie_id"]), str(row["review_id"])))
                total += 1
                if total % 500000 == 0:
                    print(f"진행: {total:,}개 문장 처리", flush=True)
        overlaps = (review_keys["train"] & review_keys["validation"] |
                    review_keys["train"] & review_keys["test"] |
                    review_keys["validation"] & review_keys["test"])
        if overlaps:
            raise ValueError(f"리뷰 누수 발견: {len(overlaps)}건")
        if total == 0:
            raise ValueError("입력 데이터가 비어 있습니다.")
        statistics = {"input": str(source_path), "total_sentences": total,
                      "total_reviews": sum(map(len, review_keys.values())),
                      "review_overlap": len(overlaps), "splits": {}}
        for s in SPLITS:
            count = sentence_counts[s]
            statistics["splits"][s] = {
                "reviews": len(review_keys[s]), "sentences": count,
                "sentence_percent": round(count / total * 100, 4),
                "label_0": label_counts[s][0], "label_1": label_counts[s][1],
                "spoiler_percent": round(label_counts[s][1] / count * 100, 4) if count else 0}
        stats_path.write_text(json.dumps(statistics, ensure_ascii=False, indent=2), encoding="utf-8")
        for s in SPLITS:
            (output_dir / (s + ".jsonl.part")).rename(outputs[s])
        print("\n===== 분할 결과 =====")
        print(json.dumps(statistics, ensure_ascii=False, indent=2))
        print("PASS: 리뷰 중복 없이 전체 문장 분할 완료")
    except Exception:
        for s in SPLITS:
            (output_dir / (s + ".jsonl.part")).unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    main()
