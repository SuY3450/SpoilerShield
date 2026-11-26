import csv
import json
import re
from pathlib import Path
from collections import Counter

# 기존 detect_suspicious_3rd.py를 바탕으로 '추가 기준'만 검사하는 버전
# 기존 JSONL은 읽기 전용이며, 라벨을 변경하지 않습니다.
BASE = Path(__file__).resolve().parent
INPUT_FILE = BASE / 'movies_001_172_merged_updated_5.jsonl'
OUT_DIR = BASE / 'suspicious_additional'
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_CSV = OUT_DIR / 'additional_suspicious_label_0.csv'
STATS_CSV = OUT_DIR / 'additional_rule_statistics.csv'
SUMMARY_TXT = OUT_DIR / 'additional_detection_summary.txt'

# '비밀이 밝혀진다' 등 실제 플롯이 기술된 표현은 상대적으로 높은 점수.
# 단어만으로 사실을 확정하지 않으며, 후보를 추출하는 목적입니다.
RULES = {
    'relationship_secret': (5, [
        r'(?:알고\s*보니|사실은?|실은)\s*.{0,28}(?:친아버지|친엄마|친어머니|친아들|친딸|친남매|이복형제|남매|형제|부부|부모|자식)(?:였|이었|인\s*것|라는)',
        r'(?:친아버지|친엄마|친어머니|친아들|친딸|친남매|이복형제|혈연).{0,18}(?:밝혀|드러|알게\s*되|였다는|이었단)',
        r'(?:둘|두\s*사람|그\s*사람).{0,20}(?:같은\s*사람|동일인물)(?:이었|였|이라는)',
    ]),
    'hidden_truth': (5, [
        r'(?:알고\s*보니|사실은?|실은|결국).{0,35}(?:가짜였|조작(?:된|했|이었)|속이고\s*있었|계획(?:이었|이었단|했다)|실험(?:이었|이었다)|꾸민\s*일)',
        r'(?:비밀|진실|정체|배후|흑막).{0,22}(?:밝혀|드러|알게\s*되|알아냈)',
        r'(?:모든\s*(?:게|것이|일이)).{0,18}(?:꿈이었|환상이었|상상이었|조작(?:된|이었)|계획이었|실험이었)',
    ]),
    'plot_outcome': (5, [
        r'(?:결국|마지막(?:에|에는)?|끝내|마침내).{0,24}(?:탈출|구출|복수|체포|계획|작전).{0,14}(?:성공|실패|못했|해냈|했다|한다)',
        r'(?:탈출|구출|복수|체포|계획|작전).{0,16}(?:실패했|성공했|실패하|성공하|못했|해냈)',
        r'(?:범인|진범|범행).{0,18}(?:잡혔|잡았|못\s*잡|밝혀졌|드러났|알아냈)',
    ]),
    'relationship_outcome': (4, [
        r'(?:결국|마지막에|끝내).{0,24}(?:헤어졌|결혼했|이어졌|이별했|재회했|혼자\s*남)',
        r'(?:둘이|두\s*사람이|주인공이).{0,20}(?:헤어졌|결혼했|이어지지\s*않|재회했)',
    ]),
    'hypothetical_outcome': (4, [
        r'(?:차라리|그냥|왜|마지막에|결말에서)?.{0,18}(?:주인공|남주|여주|악역|빌런|범인|둘이|둘은|그\s*사람).{0,18}(?:죽었으면|죽었어야|살았으면|살아남았으면|죽지\s*않았으면|이겼으면|이겼어야|헤어졌으면|이어졌으면|결혼했으면|성공했으면|잡혔으면)',
        r'(?:해피\s*엔딩|새드\s*엔딩|결말).{0,14}(?:이었으면|였으면|이었어야|였어야)',
        r'(?:차라리|그냥).{0,20}(?:탈출|구출|복수|계획|작전).{0,12}(?:성공했으면|실패했으면|했어야)',
    ]),
    'story_structure_secret': (4, [
        r'(?:알고\s*보니|사실|결국).{0,30}(?:꿈이었|환상이었|상상이었|가상현실이었|과거였|미래였)',
        r'(?:주인공|인물|사람|친구).{0,22}(?:죽은\s*척|살아있는\s*척|다른\s*사람인\s*척|변장하고\s*있었)',
        r'(?:과거로\s*돌아가|미래에서\s*왔).{0,25}(?:밝혀|알고\s*보니|드러)',
    ]),
    'plot_twist_sentence': (3, [
        r'(?:알고\s*보니|사실은?|실은).{0,32}(?:아니었|아니라|였던\s*것|이었던\s*것|였다는|이었단)',
        r'(?:인\s*줄\s*알았는데|인줄\s*알았는데).{0,28}(?:범인|배신|죽|살아|가짜|거짓|정체|친아|계획|조작)',
        r'(?:배신|범인|정체|친아들|친딸|친아버지).{0,22}(?:줄은\s*몰랐|줄\s*몰랐)',
    ]),
}

# 관용어가 있는 리뷰 전체를 버리지 않고, 해당 구간만 공백 처리.
# '주인공 죽었으면'처럼 의미 있는 표현은 마스킹하지 않음.
IDIOMS = re.compile(
    r'시간\s*(?:을\s*)?죽이(?:기|기에|려고|면서|는|다|고|기엔)?'
    r'|(?:웃겨|웃다가|웃다|심심해|지루해|졸려|답답해|무서워|놀라|슬퍼|짜증나|화나|좋아|재밌어|재미있어|오글거려)\s*(?:서\s*)?죽(?:겠|을\s*뻔|는\s*줄|을\s*것|었|음|네)'
    r'|(?:연기|연기력|연출|영상미|음악|OST|액션|비주얼|분위기|캐스팅|몰입감)\s*(?:가|이|은|는|도)?\s*죽(?:인|이네|인다|여|여주|여준|여준다)',
    re.I
)
COMPILED = {
    name: (weight, [re.compile(p, re.I | re.S) for p in patterns])
    for name, (weight, patterns) in RULES.items()
}
FIELDS = ['movie_id', 'review_id', 'text', 'original_label', 'risk_score', 'risk_level', 'matched_rules', 'matched_evidence']


def mask_idioms(text):
    return IDIOMS.sub(lambda m: ' ' * len(m.group()), text)


def classify(text):
    cleaned = mask_idioms(text)
    matches = []
    evidence = []
    score = 0
    for name, (weight, patterns) in COMPILED.items():
        found = next((m for pattern in patterns if (m := pattern.search(cleaned))), None)
        if found:
            matches.append(name)
            evidence.append(f'{name}:{text[found.start():found.end()].replace(chr(10), " ")}')
            score += weight
    if not matches:
        return None
    # 우선순위용 상대점수일 뿐 확률이나 확정 라벨이 아님
    risk = 'HIGH' if score >= 10 else 'MEDIUM' if score >= 5 else 'LOW'
    return score, risk, '|'.join(matches), '|'.join(evidence)


def main():
    if not INPUT_FILE.is_file():
        raise FileNotFoundError(f'입력 파일 없음: {INPUT_FILE}')
    totals = Counter()
    rule_counts = Counter()
    risk_counts = Counter()
    with INPUT_FILE.open('r', encoding='utf-8-sig') as fin, OUTPUT_CSV.open('w', newline='', encoding='utf-8-sig') as fout:
        writer = csv.DictWriter(fout, fieldnames=FIELDS)
        writer.writeheader()
        for line_no, line in enumerate(fin, 1):
            totals['lines'] += 1
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                totals['json_errors'] += 1
                continue
            if not isinstance(row, dict):
                totals['non_objects'] += 1
                continue
            totals['reviews'] += 1
            if str(row.get('label')) != '0':
                continue
            totals['label_0'] += 1
            review = row.get('text')
            if not isinstance(review, str):
                totals['invalid_text'] += 1
                continue
            result = classify(review)
            if result is None:
                continue
            score, risk, rules, evidence = result
            totals['candidates'] += 1
            risk_counts[risk] += 1
            rule_counts.update(rules.split('|'))
            writer.writerow({
                'movie_id': row.get('movie_id'),
                'review_id': row.get('review_id'),
                'text': review,
                'original_label': 0,
                'risk_score': score,
                'risk_level': risk,
                'matched_rules': rules,
                'matched_evidence': evidence,
            })
            if line_no % 100000 == 0:
                print(f'진행: {line_no:,}줄')

    with STATS_CSV.open('w', newline='', encoding='utf-8-sig') as f:
        writer = csv.writer(f)
        writer.writerow(['rule', 'matched_reviews'])
        writer.writerows(rule_counts.most_common())
    report = (
        '추가 스포일러 의심 후보 탐지 (라벨 변경 없음)\n\n'
        f"전체 리뷰: {totals['reviews']:,}\n"
        f"비스포일러(0): {totals['label_0']:,}\n"
        f"추가 규칙 의심 리뷰: {totals['candidates']:,}\n"
        f"HIGH: {risk_counts['HIGH']:,}\n"
        f"MEDIUM: {risk_counts['MEDIUM']:,}\n"
        f"LOW: {risk_counts['LOW']:,}\n"
        f"JSON 파싱 오류: {totals['json_errors']:,}\n"
        f"0라벨 text 자료형 오류: {totals['invalid_text']:,}\n"
    )
    SUMMARY_TXT.write_text(report, encoding='utf-8')
    print(report)
    print('후보:', OUTPUT_CSV)
    print('규칙별 통계:', STATS_CSV)
    print('요약:', SUMMARY_TXT)


if __name__ == '__main__':
    main()
