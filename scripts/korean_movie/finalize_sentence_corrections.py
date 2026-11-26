
import csv
import json
import random
import re
from pathlib import Path
from collections import Counter

# ===== 파일 설정 =====
PROJECT_DIR = Path(__file__).resolve().parent
BASE_DIR = PROJECT_DIR / "data/processed/sentence_correction"

INPUT_FILE = BASE_DIR / "sentence_corrections_v2_500k.jsonl"

OUTPUT_FILE = BASE_DIR / "corrected_single_500k.jsonl"
CHECK_FILE = BASE_DIR / "correction_check_sample_300.csv"
SUMMARY_FILE = BASE_DIR / "correction_final_summary.txt"

EXPECTED_COUNT = 500_000
RANDOM_SEED = 42

APPLY_STATUSES = {
    "candidate",
    "sample_manual_review",
}

# 공백과 문장부호를 제외한 원문 비교
IGNORE_PATTERN = re.compile(r"[.!?。！？,，…‥\s]")


def normalize(text):
    return IGNORE_PATTERN.sub("", text)


def main():
    if not INPUT_FILE.exists():
        print(f"파일 없음: {INPUT_FILE}")
        return

    BASE_DIR.mkdir(parents=True, exist_ok=True)
    random.seed(RANDOM_SEED)

    stats = Counter()
    samples = {
        "candidate": [],
        "sample_manual_review": [],
    }

    sample_limits = {
        "candidate": 200,
        "sample_manual_review": 100,
    }

    seen = Counter()

    print("===== 문장부호 수정 결과 반영 시작 =====")

    with (
        open(INPUT_FILE, "r", encoding="utf-8") as fin,
        open(OUTPUT_FILE, "w", encoding="utf-8") as fout,
    ):
        for line in fin:
            if not line.strip():
                continue

            data = json.loads(line)

            original = data.get("text", "")
            correction = data.get("sentence_correction_v2", {})

            status = correction.get("status", "unknown")
            proposed = correction.get("proposed_text", original)

            stats["total"] += 1

            applied = False
            final_text = original
            final_status = status

            # 지정한 상태만 보정안 적용
            if status in APPLY_STATUSES:
                if (
                    isinstance(original, str)
                    and isinstance(proposed, str)
                    and normalize(original) == normalize(proposed)
                ):
                    final_text = proposed
                    applied = final_text != original
                else:
                    stats["invalid_correction"] += 1
                    final_status = "invalid_correction"

            # 실제 수정 여부 기록
            if applied:
                stats["modified"] += 1
            else:
                stats["unchanged"] += 1

            stats[f"status_{final_status}"] += 1

            # 원본 필드 유지, 최종 보정 텍스트 추가
            data["corrected_text"] = final_text
            data["correction_applied"] = applied
            data["correction_status"] = final_status

            fout.write(
                json.dumps(data, ensure_ascii=False) + "\n"
            )

            # 확인용 무작위 표본 추출
            if status in sample_limits:
                seen[status] += 1
                bucket = samples[status]
                limit = sample_limits[status]

                item = {
                    "review_index": stats["total"],
                    "label": data.get("label"),
                    "status": final_status,
                    "original_text": original,
                    "corrected_text": final_text,
                    "applied": int(applied),
                }

                if len(bucket) < limit:
                    bucket.append(item)
                else:
                    idx = random.randrange(seen[status])
                    if idx < limit:
                        bucket[idx] = item

            if stats["total"] % 50_000 == 0:
                print(f"{stats['total']:,}개 처리 완료")

    # ===== 검토용 CSV 저장 =====
    fields = [
        "review_index",
        "label",
        "status",
        "original_text",
        "corrected_text",
        "applied",
        "manual_valid",
        "manual_corrected_text",
    ]

    check_rows = samples["candidate"] + samples["sample_manual_review"]
    random.shuffle(check_rows)

    with open(
        CHECK_FILE, "w", encoding="utf-8-sig", newline=""
    ) as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()

        for row in check_rows:
            row["manual_valid"] = ""
            row["manual_corrected_text"] = ""
            writer.writerow(row)

    # ===== 결과 요약 =====
    summary = [
        "===== 최종 문장부호 보정 결과 =====",
        f"전체 리뷰: {stats['total']:,}",
        f"실제 텍스트 수정: {stats['modified']:,}",
        f"원문 유지: {stats['unchanged']:,}",
        f"수정 검증 실패: {stats['invalid_correction']:,}",
        "",
        "===== 상태별 리뷰 수 =====",
    ]

    for key, count in sorted(stats.items()):
        if key.startswith("status_"):
            summary.append(
                f"{key.removeprefix('status_')}: {count:,}"
            )

    summary.extend([
        "",
        f"검토용 표본: {len(check_rows):,}개",
        "",
        "주의: candidate 보정은 검토 전 자동 제안입니다.",
        "원본 text 및 label은 변경하지 않았습니다.",
    ])

    if stats["total"] != EXPECTED_COUNT:
        summary.append(
            f"경고: 예상 {EXPECTED_COUNT:,}개와 다릅니다."
        )

    summary_text = "\n".join(summary)

    SUMMARY_FILE.write_text(
        summary_text, encoding="utf-8"
    )

    print("\n" + summary_text)
    print("\n===== 저장 파일 =====")
    print(OUTPUT_FILE)
    print(CHECK_FILE)
    print(SUMMARY_FILE)


if __name__ == "__main__":
    main()
