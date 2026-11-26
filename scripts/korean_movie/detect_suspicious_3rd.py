
import json
import csv
import re
from pathlib import Path
from collections import Counter

# ===== 파일 설정 =====
BASE = Path(__file__).resolve().parent

INPUT_FILE = BASE / "korean_movie_reviews.jsonl"

OUT_DIR = BASE / "suspicious_total"
OUT_DIR.mkdir(exist_ok=True)

OUTPUT_CSV = OUT_DIR / "suspicious_label_0_total.csv"
STATS_CSV = OUT_DIR / "rule_statistics_total.csv"
SUMMARY_TXT = OUT_DIR / "detection_summary_total.txt"

# ===== 스포일러 의심 규칙 =====
# 점수가 높을수록 우선 검토
# 여러 규칙에 걸리면 점수 합산

RULES = {
    # 결말 및 마지막 전개
    "ending_detail": (
        5,
        r"(결말|엔딩|마지막|끝부분|후반부|최후)"
        r".{0,25}"
        r"(죽|살|범인|정체|밝혀|드러|배신|반전|"
        r"사망|생존|체포|도망|폭파|폭발|승리|패배)"
    ),

    # 인물의 죽음과 생존
    "death_survival": (
        5,
        r"(주인공|남주|여주|악당|빌런|친구|동생|"
        r"형|누나|언니|아버지|어머니|부모|경찰|형사)"
        r".{0,20}"
        r"(죽|살|사망|생존|희생|살해|부활)"
    ),

    # 숨겨진 정체 및 비밀
    "identity_reveal": (
        5,
        r"(알고\s*보니|사실은|실제로는|"
        r"실체|비밀|정체)"
        r".{0,25}"
        r"(였다|이었|이다|였음|밝혀|드러|"
        r"숨겨|속였|거짓|가짜)"
    ),

    # 배신 및 관계 변화
    "betrayal": (
        4,
        r"배신|뒤통수|한패|공범|내통|"
        r"적이었다|아군이었다|편이었다"
    ),

    # 주요 사건 및 전개
    "plot_event": (
        4,
        r"납치|감금|탈출|구출|체포|도주|"
        r"도망|총격|폭탄|폭파|폭발|"
        r"살인|살해|자살|실종|납치범"
    ),

    # 결말의 구체적인 결과
    "ending_outcome": (
        5,
        r"(결국|마침내|끝내|마지막에는|"
        r"결말은|엔딩은)"
        r".{0,25}"
        r"(된다|됐다|되었다|죽|살|"
        r"밝혀|드러|잡|떠나|돌아|"
        r"헤어|만나|성공|실패)"
    ),

    # 사건의 반전이나 폭로
    "revelation": (
        5,
        r"사실은|알고보니|알고 보니|"
        r"실은|진실은|드러나는|밝혀지는|"
        r"숨겨진 비밀|충격적인 사실"
    ),

    # 인물 관계에 관한 정보
    "relationship_reveal": (
        4,
        r"(아버지|어머니|엄마|아빠|형제|자매|"
        r"아들|딸|남편|아내|연인)"
        r".{0,20}"
        r"(사실|정체|죽|살|배신|범인|"
        r"친|가짜|비밀)"
    ),

    # 구체적 장면 언급
    "scene_detail": (
        2,
        r"장면에서|장면에선|씬에서|"
        r"중간에|후반에|초반에|마지막에"
    ),

    # 전개나 결말의 암시
    "plot_hint": (
        2,
        r"복선|떡밥|회수|스포|스포일러|"
        r"예상 못한|예상치 못한|충격적인 전개"
    ),
}

# ===== 통계 =====
total = 0
nonspoiler = 0
suspicious = 0
rule_counts = Counter()
score_counts = Counter()

fields = [
    "movie_id",
    "review_id",
    "text",
    "original_label",
    "risk_score",
    "risk_level",
    "matched_rules"
]

with open(INPUT_FILE, "r", encoding="utf-8-sig") as fin, \
     open(OUTPUT_CSV, "w", newline="", encoding="utf-8-sig") as fout:

    writer = csv.DictWriter(fout, fieldnames=fields)
    writer.writeheader()

    for line in fin:
        if not line.strip():
            continue

        row = json.loads(line)
        total += 1

        # 비스포일러(0)만 검사
        if str(row.get("label")) != "0":
            continue

        nonspoiler += 1

        review = row.get("text") or ""

        if not isinstance(review, str):
            continue

        matches = []
        score = 0

        for name, (weight, pattern) in RULES.items():
            if re.search(pattern, review, re.I | re.S):
                matches.append(name)
                score += weight
                rule_counts[name] += 1

        if not matches:
            continue

        suspicious += 1

        # 검토 우선순위
        if score >= 10:
            risk_level = "HIGH"
        elif score >= 5:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"

        score_counts[risk_level] += 1

        writer.writerow({
            "movie_id": row.get("movie_id"),
            "review_id": row.get("review_id"),
            "text": review,
            "original_label": 0,
            "risk_score": score,
            "risk_level": risk_level,
            "matched_rules": "|".join(matches)
        })

        if total % 100000 == 0:
            print(f"진행: {total:,}개 처리")

# ===== 규칙별 통계 CSV =====
with open(STATS_CSV, "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.writer(f)
    writer.writerow(["rule", "matched_reviews"])

    for rule, count in rule_counts.most_common():
        writer.writerow([rule, count])

# ===== 결과 요약 =====
report = f"""
===== 3차 라벨링 의심 사례 탐지 결과 =====

전체 리뷰 수: {total:,}
비스포일러(0): {nonspoiler:,}

의심 비스포일러 리뷰: {suspicious:,}

HIGH: {score_counts['HIGH']:,}
MEDIUM: {score_counts['MEDIUM']:,}
LOW: {score_counts['LOW']:,}

의심 리뷰 비율:
{suspicious / nonspoiler * 100:.2f}% 
""" if nonspoiler else "비스포일러 리뷰 없음"

SUMMARY_TXT.write_text(report, encoding="utf-8")

print(report)
print("결과 CSV:", OUTPUT_CSV)
print("규칙 통계:", STATS_CSV)
