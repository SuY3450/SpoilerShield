#!/usr/bin/env python3
"""Run the two original spoiler-candidate rule sets on sentence-level labels.

Inputs (put in the same folder):
    detect_suspicious_3rd.py
    detect_additional_suspicious.py
    final_sentence_dataset_spoiler_stage2_provisional.jsonl
Optional:
    final_sentence_dataset_manual_review_applied.jsonl  (pre-spoiler relabeling baseline)

Outputs (suspicious_sentence_rules/):
    suspicious_label0_sentence_all.csv
    suspicious_label0_sentence_high_medium.csv
    suspicious_label0_previous_1to0.csv
    rule_statistics.csv
    detection_summary.txt

No JSONL labels or text are changed.
"""

import ast
import csv
import json
import re
from collections import Counter
from itertools import zip_longest
from pathlib import Path

BASE = Path(__file__).resolve().parent
INPUT = BASE / "final_sentence_dataset_spoiler_stage2_provisional.jsonl"
BASELINE = BASE / "final_sentence_dataset_manual_review_applied.jsonl"
OLD_GENERAL = BASE / "detect_suspicious_3rd.py"
OLD_ADDITIONAL = BASE / "detect_additional_suspicious.py"
OUT = BASE / "suspicious_sentence_rules"
OUT.mkdir(parents=True, exist_ok=True)

# Conservative *candidate* rules for the user's original definition;
# matches require review and are NOT spoiler labels.
NEW_SENTENCE_RULES = {
    "twist_mention": (4, [r"반전"]),
    "ending_type": (4, [r"(?:해피|새드)\s*엔딩", r"열린\s*결말"]),
}

# From the second uploaded script: remove ONLY the idiom span, not the review.
IDIOMS = re.compile(
    r"시간\s*(?:을\s*)?죽이(?:기|기에|려고|면서|는|다|고|기엔)?"
    r"|(?:웃겨|웃다가|웃다|심심해|지루해|졸려|답답해|무서워|놀라|슬퍼|짜증나|화나|좋아|재밌어|재미있어|오글거려)\s*(?:서\s*)?죽(?:겠|을\s*뻔|는\s*줄|을\s*것|었|음|네)"
    r"|(?:연기|연기력|연출|영상미|음악|OST|액션|비주얼|분위기|캐스팅|몰입감)\s*(?:가|이|은|는|도)?\s*죽(?:인|이네|인다|여|여주|여준|여준다)",
    re.I,
)


def read_rule_dict(source):
    if not source.is_file():
        raise FileNotFoundError(f"원본 규칙 파일 없음: {source}")
    tree = ast.parse(source.read_text(encoding="utf-8-sig"), filename=str(source))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "RULES"
            for target in node.targets
        ):
            # Read a static literal dictionary WITHOUT executing the original scripts.
            return ast.literal_eval(node.value)
    raise ValueError(f"RULES를 찾지 못했습니다: {source}")


def compile_rules():
    general = read_rule_dict(OLD_GENERAL)
    additional = read_rule_dict(OLD_ADDITIONAL)
    combined = {}
    for name, (weight, pattern) in general.items():
        combined["general:" + name] = (weight, [re.compile(pattern, re.I | re.S)])
    for name, (weight, patterns) in additional.items():
        combined["additional:" + name] = (
            weight, [re.compile(p, re.I | re.S) for p in patterns]
        )
    for name, (weight, patterns) in NEW_SENTENCE_RULES.items():
        combined["sentence:" + name] = (
            weight, [re.compile(p, re.I | re.S) for p in patterns]
        )
    return combined


def score_sentence(text, rules):
    # One hit per rule; avoid score inflation by repetitions within one sentence.
    cleaned = IDIOMS.sub(lambda match: " " * len(match.group()), text)
    names, evidence, score = [], [], 0
    for name, (weight, patterns) in rules.items():
        hit = next((m for p in patterns if (m := p.search(cleaned))), None)
        if hit is not None:
            names.append(name)
            excerpt = text[max(0, hit.start() - 12): min(len(text), hit.end() + 12)]
            evidence.append(f"{name}: {excerpt.replace(chr(10), ' ')}")
            score += weight
    if not names:
        return None
    risk = "HIGH" if score >= 10 else "MEDIUM" if score >= 5 else "LOW"
    return score, risk, "|".join(names), "|".join(evidence), names


def data_iter(path):
    with path.open("r", encoding="utf-8-sig") as fin:
        for line_no, raw in enumerate(fin, 1):
            if not raw.strip():
                continue
            try:
                record = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path.name} {line_no}행 JSON 오류") from exc
            if not isinstance(record, dict):
                raise ValueError(f"{path.name} {line_no}행이 JSON 객체가 아닙니다")
            yield record


def key(record):
    return (str(record["movie_id"]), str(record["review_id"]), int(record["sentence_index"]))


def run():
    if not INPUT.is_file():
        raise FileNotFoundError(f"입력 JSONL 없음: {INPUT}")
    rules = compile_rules()
    with_baseline = BASELINE.is_file()
    print(f"탐지 규칙 {len(rules)}개: 원본 17개 + 문장용 2개")
    print("이전 라벨과 비교:", "사용" if with_baseline else "파일 없음(생략)")

    all_path = OUT / "suspicious_label0_sentence_all.csv"
    priority_path = OUT / "suspicious_label0_sentence_high_medium.csv"
    reverted_path = OUT / "suspicious_label0_previous_1to0.csv"
    columns = [
        "movie_id", "review_id", "sentence_index", "text", "current_label",
        "before_sentence_label", "was_changed_1_to_0", "risk_score", "risk_level",
        "matched_rules", "matched_evidence", "action",
    ]
    cnt = Counter()
    by_rule = Counter()
    by_level = Counter()
    before_stream = data_iter(BASELINE) if with_baseline else None

    with all_path.open("w", encoding="utf-8-sig", newline="") as fa, \
         priority_path.open("w", encoding="utf-8-sig", newline="") as fp, \
         reverted_path.open("w", encoding="utf-8-sig", newline="") as fr:
        wa, wp, wr = [csv.DictWriter(f, fieldnames=columns) for f in (fa, fp, fr)]
        for writer in (wa, wp, wr):
            writer.writeheader()

        for i, row in enumerate(data_iter(INPUT), 1):
            cnt["total_sentences"] += 1
            label = int(row["label"])
            if label not in (0, 1):
                raise ValueError(f"{i}행 잘못된 라벨: {label}")

            old_label = None
            if with_baseline:
                try:
                    older = next(before_stream)
                except StopIteration:
                    raise ValueError("이전 JSONL의 문장 수가 더 적습니다")
                if key(row) != key(older) or row["text"] != older["text"]:
                    raise ValueError(f"{i}행 비교 불일치: 문장 내용/순서가 다릅니다")
                old_label = int(older["label"])

            cnt[f"label_{label}"] += 1
            if label != 0:
                continue
            text = row.get("text", "")
            if not isinstance(text, str):
                continue
            result = score_sentence(text, rules)
            if result is None:
                continue
            score, risk, matched, evidence, names = result
            was_changed = old_label == 1 if old_label is not None else None
            output = {
                "movie_id": str(row["movie_id"]),
                "review_id": str(row["review_id"]),
                "sentence_index": int(row["sentence_index"]),
                "text": text,
                "current_label": 0,
                "before_sentence_label": old_label if old_label is not None else "",
                "was_changed_1_to_0": (
                    "YES" if was_changed else "NO" if was_changed is False else "UNKNOWN"
                ),
                "risk_score": score,
                "risk_level": risk,
                "matched_rules": matched,
                "matched_evidence": evidence,
                "action": "REVIEW_ONLY",
            }
            wa.writerow(output)
            cnt["candidates"] += 1
            by_level[risk] += 1
            by_rule.update(names)
            if risk in ("HIGH", "MEDIUM"):
                wp.writerow(output)
                cnt["priority"] += 1
            if was_changed:
                wr.writerow(output)
                cnt["recheck_changed_1_to_0"] += 1
            if i % 100000 == 0:
                print(f"전체 {i:,}문장 검사 · 후보 {cnt['candidates']:,}개", flush=True)

    if with_baseline:
        try:
            next(before_stream)
        except StopIteration:
            pass
        else:
            raise ValueError("이전 JSONL의 문장 수가 더 많습니다")

    with (OUT / "rule_statistics.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rule", "matched_label0_sentences"])
        w.writerows(by_rule.most_common())

    summary = (
        "문장 단위 스포일러 의심 후보 탐지 (라벨 자동 변경 없음)\n"
        f"입력: {INPUT.name}\n"
        f"전체 문장: {cnt['total_sentences']:,}\n"
        f"현재 라벨 0: {cnt['label_0']:,}\n"
        f"현재 라벨 1: {cnt['label_1']:,}\n"
        f"라벨 0 중 의심 후보: {cnt['candidates']:,}\n"
        f"HIGH: {by_level['HIGH']:,}\n"
        f"MEDIUM: {by_level['MEDIUM']:,}\n"
        f"LOW: {by_level['LOW']:,}\n"
        f"HIGH+MEDIUM: {cnt['priority']:,}\n"
        f"이전 1 -> 현재 0인 의심 후보: {cnt['recheck_changed_1_to_0']:,}\n"
        f"이전 라벨 비교 사용: {with_baseline}\n"
    )
    (OUT / "detection_summary.txt").write_text(summary, encoding="utf-8")
    print("\n" + summary)
    print("결과 폴더:", OUT)


if __name__ == "__main__":
    run()
