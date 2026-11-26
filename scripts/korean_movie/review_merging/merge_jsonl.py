

import json
import csv
import zipfile
from pathlib import Path
from collections import Counter

# 파일명 설정
my_file = Path("movies_001_172_merged_updated_5.jsonl")
team_file = Path("Mendeley_Reviews_Relabeled_ContentRelated.jsonl")
conflict_file = Path("conflicting_movie_text_17158.csv")

output_zip = Path("korean_movie_merged_without_conflicts.zip")
output_name = "korean_movie_merged_without_conflicts.jsonl"

# 1. 충돌 조합 불러오기
conflicts = set()

with conflict_file.open("r", encoding="utf-8-sig", newline="") as f:
    for row in csv.DictReader(f):
        conflicts.add((str(row["movie_id"]), row["text"]))

print(f"충돌 조합: {len(conflicts):,}개")

# 2. 두 파일 병합 및 ZIP 압축
total = 0
excluded = 0
labels = Counter()

with zipfile.ZipFile(
    output_zip, "w", compression=zipfile.ZIP_DEFLATED,
    compresslevel=6, allowZip64=True
) as zf:
    with zf.open(output_name, "w", force_zip64=True) as out:

        for path in [my_file, team_file]:
            kept = 0
            removed = 0

            with path.open("r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue

                    data = json.loads(line)

                    key = (str(data["movie_id"]), data["text"])

                    if key in conflicts:
                        excluded += 1
                        removed += 1
                        continue

                    out.write(
                        (json.dumps(data, ensure_ascii=False) + "\n")
                        .encode("utf-8")
                    )

                    kept += 1
                    total += 1
                    labels[int(data["label"])] += 1

            print(f"\n{path.name}")
            print(f"유지: {kept:,}개")
            print(f"제외: {removed:,}개")

print("\n===== 최종 결과 =====")
print(f"제외: {excluded:,}개")
print(f"병합: {total:,}개")
print(f"비스포일러: {labels[0]:,}개")
print(f"스포일러: {labels[1]:,}개")
print(f"스포일러 비율: {labels[1] / total * 100:.2f}%")

assert len(conflicts) == 17158
assert excluded == 48145
assert total == 8000631

print(f"\n검증 완료! 저장 파일: {output_zip}")
