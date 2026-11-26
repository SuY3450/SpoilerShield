
import json
import csv
from pathlib import Path
from collections import Counter, defaultdict

# ==========================================
# 1. 경로 설정
# ==========================================

BASE = Path(__file__).resolve().parent

DATA_FILE = BASE / "korean_movie_reviews.jsonl"

OUTPUT_DIR = BASE / "validation_results"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

EXPECTED_MOVIE_COUNT = 172

REQUIRED = ("movie_id", "review_id", "text", "label")


# ==========================================
# 2. 검증 결과 저장 변수
# ==========================================

movie_stats = defaultdict(Counter)
movie_issue_counts = Counter()

issues = []
issue_types = Counter()

# review_id 중복 검사
seen_ids = {}

# 오류가 있는 리뷰 수 계산
invalid_review_count = 0

# 전체 통계
total_reviews = 0
total_lines = 0
total_labels = Counter()
valid_label_count = 0

# 고유 movie_id
movie_ids = set()


# ==========================================
# 3. 오류 기록 함수
# ==========================================

def add_issue(line_no, issue, review_id="", movie_id=""):
    issues.append({
        "file": DATA_FILE.name,
        "line": line_no,
        "movie_id": str(movie_id),
        "review_id": str(review_id),
        "issue": issue
    })

    issue_types[issue] += 1

    if movie_id is not None and str(movie_id).strip():
        movie_issue_counts[str(movie_id)] += 1


# ==========================================
# 4. CSV 저장 함수
# ==========================================

def save_csv(filename, rows, fields):
    output_path = OUTPUT_DIR / filename

    with output_path.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=fields
        )

        writer.writeheader()
        writer.writerows(rows)

    print(f"저장 완료: {output_path.name}")


# ==========================================
# 5. 파일 존재 여부 확인
# ==========================================

if not DATA_FILE.is_file():
    raise FileNotFoundError(
        f"JSONL 파일을 찾을 수 없습니다:\n{DATA_FILE}"
    )

print("=" * 60)
print("3차 라벨링 - 1단계 데이터 무결성 검증")
print("=" * 60)
print(f"검증 파일: {DATA_FILE.name}")
print()


# ==========================================
# 6. JSONL 검증
# ==========================================

with DATA_FILE.open("r", encoding="utf-8-sig") as f:

    for line_no, line in enumerate(f, 1):

        total_lines += 1
        current_issues_before = len(issues)

        # ----------------------------------
        # 빈 줄 검사
        # ----------------------------------

        if not line.strip():
            add_issue(line_no, "empty_line")
            continue

        # ----------------------------------
        # JSON 파싱
        # ----------------------------------

        try:
            row = json.loads(line)

        except json.JSONDecodeError:
            add_issue(line_no, "json_parse_error")
            continue

        # ----------------------------------
        # JSON 객체 여부 확인
        # ----------------------------------

        if not isinstance(row, dict):
            add_issue(line_no, "not_json_object")
            continue

        total_reviews += 1

        mid = row.get("movie_id")
        rid = row.get("review_id")
        text = row.get("text")
        label = row.get("label")

        # ----------------------------------
        # 필수 필드 누락 검사
        # ----------------------------------

        missing = [
            key for key in REQUIRED
            if key not in row
        ]

        if missing:
            add_issue(
                line_no,
                "missing_fields:" + ",".join(missing),
                rid,
                mid
            )

        # ----------------------------------
        # 빈 값 검사
        # ----------------------------------

        for key in REQUIRED:

            if key not in row:
                continue

            value = row[key]

            if value is None or (
                isinstance(value, str)
                and not value.strip()
            ):
                add_issue(
                    line_no,
                    "empty_" + key,
                    rid,
                    mid
                )

        # ----------------------------------
        # movie_id 유효성 검사
        # ----------------------------------

        valid_mid = False

        if type(mid) is int:
            valid_mid = mid >= 0

        elif isinstance(mid, str):
            valid_mid = mid.strip().isdigit()

        if not valid_mid:
            add_issue(
                line_no,
                "invalid_movie_id",
                rid,
                mid
            )

        else:
            mid_key = str(mid).strip()

            movie_ids.add(mid_key)
            movie_stats[mid_key]["reviews"] += 1

        # ----------------------------------
        # review_id 유효성 검사
        # ----------------------------------

        valid_rid = False

        if type(rid) is int:
            valid_rid = rid >= 0

        elif isinstance(rid, str):
            valid_rid = bool(rid.strip())

        if not valid_rid:
            add_issue(
                line_no,
                "invalid_review_id",
                rid,
                mid
            )

        # ----------------------------------
        # review_id 중복 검사
        # ----------------------------------

        if valid_rid:

            rid_key = str(rid).strip()
            mid_key = str(mid).strip()

            if rid_key in seen_ids:

                first_mid, first_line = seen_ids[rid_key]

                if first_mid == mid_key:
                    issue = "duplicate_review_id_same_movie"

                else:
                    issue = "duplicate_review_id_cross_movie"

                add_issue(
                    line_no,
                    issue,
                    rid,
                    mid
                )

            else:
                seen_ids[rid_key] = (
                    mid_key,
                    line_no
                )

        # ----------------------------------
        # text 자료형 검사
        # ----------------------------------

        if "text" in row and not isinstance(text, str):

            add_issue(
                line_no,
                "invalid_text_type",
                rid,
                mid
            )

        # ----------------------------------
        # label 검사
        # ----------------------------------

        if type(label) is int and label in (0, 1):

            total_labels[label] += 1
            valid_label_count += 1

            if valid_mid:
                movie_stats[mid_key][f"label_{label}"] += 1

        else:

            add_issue(
                line_no,
                "invalid_label",
                rid,
                mid
            )

        # ----------------------------------
        # 오류 리뷰 수 계산
        # ----------------------------------

        if len(issues) > current_issues_before:
            invalid_review_count += 1

        # ----------------------------------
        # 진행 상황 출력
        # ----------------------------------

        if total_lines % 100000 == 0:

            print(
                f"검증 진행: {total_lines:,}줄 / "
                f"리뷰 {total_reviews:,}개 / "
                f"오류 {len(issues):,}건"
            )


# ==========================================
# 7. 영화별 통계 생성
# ==========================================

stats = []

for mid in sorted(
    movie_stats.keys(),
    key=lambda x: (0, int(x)) if x.isdigit() else (1, x)
):

    counts = movie_stats[mid]

    label_0 = counts["label_0"]
    label_1 = counts["label_1"]

    valid_labels = label_0 + label_1

    spoiler_ratio = (
        round(label_1 / valid_labels * 100, 4)
        if valid_labels else 0
    )

    stats.append({
        "movie_id": mid,
        "reviews": counts["reviews"],
        "label_0": label_0,
        "label_1": label_1,
        "spoiler_ratio_percent": spoiler_ratio,
        "issues": movie_issue_counts[mid]
    })


# ==========================================
# 8. 영화 개수 검증
# ==========================================

unique_movie_count = len(movie_ids)

movie_count_valid = (
    unique_movie_count == EXPECTED_MOVIE_COUNT
)


# ==========================================
# 9. CSV 저장
# ==========================================

save_csv(
    "movie_statistics_2.csv",
    stats,
    [
        "movie_id",
        "reviews",
        "label_0",
        "label_1",
        "spoiler_ratio_percent",
        "issues"
    ]
)

save_csv(
    "validation_issues_2.csv",
    issues,
    [
        "file",
        "line",
        "movie_id",
        "review_id",
        "issue"
    ]
)


# ==========================================
# 10. 전체 통계 계산
# ==========================================

total_issue_count = len(issues)

spoiler_ratio_total = (
    total_labels[1] / valid_label_count * 100
    if valid_label_count else 0
)

issue_summary = "\n".join(
    f"{issue}: {count:,}"
    for issue, count in issue_types.most_common()
)

if not issue_summary:
    issue_summary = "발견된 문제 없음"


# ==========================================
# 11. 최종 검증 요약
# ==========================================

summary = f"""
============================================================
3차 라벨링 - 1단계 데이터 무결성 검증
============================================================

[파일 정보]

파일명: {DATA_FILE.name}
전체 줄 수: {total_lines:,}
전체 리뷰 수: {total_reviews:,}

[영화 정보]

고유 영화 수: {unique_movie_count:,}
예상 영화 수: {EXPECTED_MOVIE_COUNT:,}
영화 수 검증: {"PASS" if movie_count_valid else "FAIL"}

[라벨 분포]

비스포일러(0): {total_labels[0]:,}
스포일러(1): {total_labels[1]:,}
유효 라벨 수: {valid_label_count:,}
전체 스포일러 비율: {spoiler_ratio_total:.4f}%

[데이터 오류]

전체 오류 건수: {total_issue_count:,}
오류가 존재하는 리뷰 수: {invalid_review_count:,}

[문제 유형별 건수]

{issue_summary}

[최종 결과]

데이터 검증: {
    "PASS"
    if total_issue_count == 0 and movie_count_valid
    else "FAIL"
}

============================================================
"""

summary_path = OUTPUT_DIR / "validation_summary.txt"

summary_path.write_text(
    summary,
    encoding="utf-8"
)


# ==========================================
# 12. 검증 결과 출력
# ==========================================

print("\n" + summary)

print("검증 결과 저장 위치:")
print(OUTPUT_DIR)

print("\n생성 파일:")
print("1. movie_statistics_2.csv")
print("2. validation_issues_2.csv")
print("3. validation_summary.txt")

print("\n원본 JSONL 파일은 수정되지 않았습니다.")
