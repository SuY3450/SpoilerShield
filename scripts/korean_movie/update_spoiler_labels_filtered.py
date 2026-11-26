import csv
import json
import re
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent
# 기존 _4는 이전 자동 변경 결과이므로 재판정은 변경 전 원본(_3)에서 시작
INPUT_FILE = BASE / 'movies_001_172_merged_updated_3.jsonl'
OUTPUT_FILE = BASE / 'movies_001_172_merged_updated_5.jsonl'
AUDIT_FILE = BASE / 'label_change_audit_5.csv'
REVIEW_FILE = BASE / 'label_manual_review_5.csv'

# 프로젝트에서 반전의 존재 자체도 스포일러로 보는 기준을 유지
DIRECT_SPOILER = re.compile(
    r'반전|(?:열린|오픈|해피|새드|배드)\s*(?:엔딩|결말)', re.I
)

# 사망과 무관한 관용 표현 / 영화 품질에 대한 감상. 리뷰 전체가 아니라 표현만 가림.
IDIOMS = [
    r'시간(?:을|이나|만)?\s*죽이(?:기|기에|려고|러|며|면서|는|다|고|자|기용|기엔)?',
    r'(?:웃겨서?|웃다가|웃다|웃겨|재밌어서?|재미있어서?|좋아서?|무서워서?|놀라서?|슬퍼서?|'
    r'지루해서?|심심해서?|졸려서?|답답해서?|오글거려서?|짜증나서?|화나서?|'
    r'힘들어서?|피곤해서?|귀여워서?|멋있어서?|웃겨가지고)\s*죽(?:겠|을|는|어|었|음|도록|을뻔|을\s*뻔|을거|을\s*것)?\w*',
    r'(?:연기력?|연출|영상미|음악|ost|액션(?:씬)?|비주얼|몰입감|분위기|캐스팅|대사|'
    r'사운드|노래|연기씬|연기\s*합)\s*(?:가|이|은|는|도|만|하나는)?\s*'
    r'죽이(?:네|네요|다|고|는|더라|더군|겠|지|ㅁ|음)?\w*',
    r'죽여\s*주(?:는|네|네요|더라|다|는구나|는군)?\w*\s*'
    r'(?:연기|연출|영상미|음악|액션|비주얼|몰입감|분위기|캐스팅|대사)',
    r'(?:재미|몰입감|긴장감|분위기|기대감|영화|작품|캐릭터성)\s*(?:를|을|도)?\s*'
    r'죽이(?:네|다|는|고|더라|ㅁ|음)?\w*',
    r'폭발적(?:인|으로)?\s*(?:연기|연기력|재미|매력|몰입감|감정|에너지)',
    r'(?:연기|연기력|매력|재미|몰입감|감정|텐션|에너지)\s*(?:가|이|은|는|도)?\s*폭발(?:함|했다|한다|하는|적)?',
]
IDIOM_RE = re.compile('|'.join('(?:' + p + ')' for p in IDIOMS), re.I)

# 인물/대상 + 사건의 결과가 명확한 경우만 자동 변경
SUBJECT = r'(?:주인공|주연|남주|여주|남자\s*주인공|여자\s*주인공|범인|진범|악당|빌런|흑막|그\s*사람|그\s*인물|아버지|어머니|엄마|아빠|아들|딸|친구|형|동생|남편|아내|모두|전부|다들|아무도)'
DEATH = r'(?:죽(?:는|는다|었(?:다|음|어|는데|지만)?|어서|고|지\s*않(?:는|았다|아|고)|지\s*않고|지\s*않음)|사망(?:했|한|하|함)|살해(?:당했|당한|했|한)|살아남(?:았|는다|은)|살아(?:있|났)|생존(?:했|한|함)|부활(?:했|한|함))'

# 가정·희망·후회형 간접 스포일러
HYPOTHETICAL_SPOILER = re.compile(
    rf'{SUBJECT}(?:이|가|은|는|도|까지|마저)?\s*'
    r'(?:차라리\s*)?'
    r'(?:죽었으면|죽었어야|죽지\s*않았으면|'
    r'살았으면|살아남았으면|살아있었으면|'
    r'죽였으면|죽였어야)'
)

STRONG_PATTERNS = [
    re.compile(rf'{SUBJECT}(?:이|가|은|는|도|까지|마저)?\s*(?:결국|마지막에|끝에|엔딩에|끝내|사실|알고\s*보니|안\s*)?\s*{DEATH}'),
    re.compile(rf'(?:결국|마지막에|끝에|엔딩에|끝내)\s*{SUBJECT}(?:이|가|은|는|도)?\s*{DEATH}'),
    re.compile(r'(?:범인|진범|흑막|배신자)\s*(?:은|는|이|가)\s*(?:사실|바로|알고\s*보니)\s*\S+'),
    re.compile(r'(?:죽은|사망한|살해당한)\s*줄\s*알았(?:는데|더니)\s*(?:살아|생존|부활)'),
]

# 단어 단독으로는 자동 스포일러 확정하지 않고 원문 검토 대상으로만 저장
REVIEW_TERMS = re.compile(
    r'폭파|폭발|죽(?:는|다|은|었다|음|어서|지\s*않)|사망|살해|자살|희생|'
    r'살아남|생존|부활|진범|흑막|배신자|정체가\s*밝혀|정체가\s*드러|'
    r'정체는\s*사실|정체가\s*사실|정체를\s*알(?:게|아)|최후'
)


def analyze(text):
    # 관용 표현과 단순 감상만 가림
    cleaned = IDIOM_RE.sub(
        lambda m: ' ' * len(m.group()),
        text
    )

    # 1. 반전·엔딩 표현
    direct = DIRECT_SPOILER.search(cleaned)

    if direct:
        return 'change', 'reversal_or_ending', direct.group()

    # 2. 가정·희망·후회형 간접 스포일러
    hypothetical = HYPOTHETICAL_SPOILER.search(cleaned)

    if hypothetical:
        # 후속편에 대한 단순 희망은 우선 검토
        if re.search(r'(?:다음\s*편|후속편|\d+탄에서는)', cleaned):
            return 'review', 'future_hypothetical', hypothetical.group()

        return 'change', 'implied_plot_outcome', hypothetical.group()

    # 3. 명확한 사건 결과
    for pattern in STRONG_PATTERNS:
        found = pattern.search(cleaned)

        if found:
            return 'change', 'explicit_plot_outcome', found.group()

    # 4. 문맥 확인이 필요한 표현
    possible = REVIEW_TERMS.search(cleaned)

    if possible:
        return 'review', 'context_needed', possible.group()

    return 'keep', 'no_evidence', ''


def main():
    if not INPUT_FILE.is_file():
        raise FileNotFoundError(f'입력 파일이 없습니다: {INPUT_FILE}')
    if INPUT_FILE.resolve() == OUTPUT_FILE.resolve():
        raise ValueError('입력과 출력 경로가 같습니다.')

    counts = Counter()
    with INPUT_FILE.open('r', encoding='utf-8-sig') as src, \
         OUTPUT_FILE.open('w', encoding='utf-8') as dst, \
         AUDIT_FILE.open('w', newline='', encoding='utf-8-sig') as af, \
         REVIEW_FILE.open('w', newline='', encoding='utf-8-sig') as rf:
        fields = ['line', 'movie_id', 'review_id', 'text', 'old_label', 'new_label', 'reason', 'matched']
        audit = csv.DictWriter(af, fieldnames=fields)
        review = csv.DictWriter(rf, fieldnames=fields)
        audit.writeheader()
        review.writeheader()

        for line_no, line in enumerate(src, 1):
            if not line.strip():
                counts['blank_lines'] += 1
                continue
            data = json.loads(line)
            if not isinstance(data, dict):
                raise ValueError(f'{line_no}줄: JSON 객체가 아닙니다.')
            counts['total'] += 1
            label = data.get('label')
            if type(label) is not int or label not in (0, 1):
                counts['invalid_labels'] += 1
                # 데이터 원형 유지. 수정하지 않고 출력.
            elif label == 1:
                counts['original_1'] += 1
            else:
                counts['original_0'] += 1
                text = data.get('text')
                text = text if isinstance(text, str) else ''
                decision, reason, matched = analyze(text)
                if decision != 'keep':
                    entry = {
                        'line': line_no, 'movie_id': data.get('movie_id'),
                        'review_id': data.get('review_id'), 'text': text,
                        'old_label': 0,
                        'new_label': 1 if decision == 'change' else 0,
                        'reason': reason, 'matched': matched,
                    }
                    if decision == 'change':
                        data['label'] = 1
                        audit.writerow(entry)
                        counts['changed'] += 1
                    else:
                        review.writerow(entry)
                        counts['manual_review'] += 1
                else:
                    counts['kept_0'] += 1
            dst.write(json.dumps(data, ensure_ascii=False) + '\n')
            if counts['total'] % 100000 == 0:
                print(f"{counts['total']:,}개 검사 / 자동 변경 {counts['changed']:,}개 / 검토 후보 {counts['manual_review']:,}개")

    print('\n=== 결과 ===')
    print(f"전체 리뷰: {counts['total']:,}")
    print(f"기존 스포일러(1): {counts['original_1']:,}")
    print(f"자동 변경(0→1): {counts['changed']:,}")
    print(f"원문 검토 후보(라벨 0 유지): {counts['manual_review']:,}")
    print(f"최종 스포일러(1): {counts['original_1'] + counts['changed']:,}")
    print(f"새 스포일러 비율: {(counts['original_1'] + counts['changed'])/counts['total']*100:.4f}%" if counts['total'] else '자료 없음')
    print('저장 파일:', OUTPUT_FILE, AUDIT_FILE, REVIEW_FILE, sep='\n- ')


if __name__ == '__main__':
    main()
