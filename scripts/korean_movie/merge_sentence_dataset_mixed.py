#!/usr/bin/env python3
"""Merge JSONL, a JSON array, or gzip-compressed forms into one validated JSONL ZIP.

Usage:
    python3 merge_sentence_dataset_mixed.py a.jsonl b.json.gz
    python3 merge_sentence_dataset_mixed.py a.jsonl b.json -o output.zip

Keys are (movie_id, review_id, sentence_index). Identical duplicates are skipped;
conflicting duplicate keys STOP with an error instead of silently overwriting.
Original input files are never edited. IDs are normalized to strings.
"""

import argparse
import gzip
import hashlib
import json
import sqlite3
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

REQUIRED = {'movie_id', 'review_id', 'sentence_index', 'text', 'label'}


def open_text(path):
    if path.suffix.lower() == '.gz':
        return gzip.open(path, 'rt', encoding='utf-8-sig')
    return path.open('r', encoding='utf-8-sig')


def iter_array(fin, filename, chunk_size=1 << 20):
    decoder = json.JSONDecoder()
    buf = ''
    pos = 0
    eof = False

    def ensure_data():
        nonlocal buf, pos, eof
        if pos > (1 << 18):
            buf = buf[pos:]
            pos = 0
        if not eof and len(buf) - pos < 4096:
            block = fin.read(chunk_size)
            if block:
                buf += block
            else:
                eof = True

    ensure_data()
    while True:
        while True:
            ensure_data()
            while pos < len(buf) and buf[pos].isspace():
                pos += 1
            if pos < len(buf):
                break
            if eof:
                raise ValueError(f'{filename}: JSON 배열이 닫히지 않았습니다')
        if buf[pos] == ']':
            pos += 1
            remaining = buf[pos:] + fin.read()
            if remaining.strip():
                raise ValueError(f'{filename}: JSON 배열 뒤에 예상치 못한 내용이 있습니다')
            return
        if buf[pos] == ',':
            pos += 1
            continue
        while True:
            try:
                row, next_pos = decoder.raw_decode(buf, pos)
                pos = next_pos
                yield row
                break
            except json.JSONDecodeError as exc:
                if eof:
                    raise ValueError(f'{filename}: JSON 배열 파싱 오류: {exc}') from exc
                # The current element may straddle the chunk boundary.
                buf = buf[pos:]
                pos = 0
                new_block = fin.read(chunk_size)
                if new_block:
                    buf += new_block
                else:
                    eof = True


def iter_records(path):
    with open_text(path) as fin:
        head = fin.read(2048)
        fin.seek(0)
        first = head.lstrip()[:1]
        if first == '[':
            initial = fin.read(1)
            while initial and initial.isspace():
                initial = fin.read(1)
            if initial != '[':
                raise ValueError(f'{path}: 배열 시작 문자 오류')
            yield from iter_array(fin, str(path))
        elif first == '{':
            # A JSONL file: one complete object per line.
            for line_no, line in enumerate(fin, 1):
                if not line.strip():
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f'{path}:{line_no}: JSONL 파싱 실패: {exc}') from exc
        else:
            raise ValueError(f'{path}: JSON 배열이나 JSONL이 아닙니다 (시작={first!r})')


def normalize(row, path, n):
    if not isinstance(row, dict) or set(row) != REQUIRED:
        raise ValueError(f'{path} {n}번: 필드 불일치: {list(row) if isinstance(row, dict) else type(row)}')
    if not isinstance(row['text'], str):
        raise ValueError(f'{path} {n}번: text가 문자열이 아닙니다')
    for col in ('movie_id', 'review_id'):
        if row[col] is None or str(row[col]).strip() == '':
            raise ValueError(f'{path} {n}번: {col}가 비어 있습니다')
    try:
        idx = int(row['sentence_index'])
        label = int(row['label'])
    except (ValueError, TypeError) as exc:
        raise ValueError(f'{path} {n}번: sentence_index 또는 label 오류') from exc
    if idx < 0 or label not in (0, 1):
        raise ValueError(f'{path} {n}번: sentence_index < 0 또는 label이 0/1이 아닙니다')
    return {
        'movie_id': str(row['movie_id']),
        'review_id': str(row['review_id']),
        'sentence_index': idx,
        'text': row['text'],
        'label': label,
    }


def main():
    p = argparse.ArgumentParser(description='JSON / JSONL / JSON.GZ 문장 데이터셋 안전 병합')
    p.add_argument('file_a', type=Path)
    p.add_argument('file_b', type=Path)
    p.add_argument('-o', '--output', type=Path, default=Path('merged_sentence_dataset.zip'))
    args = p.parse_args()
    for path in (args.file_a, args.file_b):
        if not path.is_file():
            p.error(f'입력 파일 없음: {path}')
        if path.resolve() == args.output.resolve():
            p.error('입력과 출력 경로가 같습니다')
    if args.output.exists():
        p.error(f'출력 파일이 이미 있습니다: {args.output}')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    working = args.output.with_suffix(args.output.suffix + '.part')
    report = {'files': [], 'total': 0, 'label_0': 0, 'label_1': 0, 'duplicates_skipped': 0}
    try:
        with tempfile.TemporaryDirectory(prefix='merge_sentences_') as td:
            conn = sqlite3.connect(str(Path(td) / 'dedup.sqlite3'))
            conn.execute('PRAGMA journal_mode=OFF')
            conn.execute('PRAGMA synchronous=OFF')
            conn.execute('PRAGMA cache_size=-64000')
            conn.execute('CREATE TABLE seen (movie TEXT, review TEXT, idx INTEGER, fingerprint BLOB, PRIMARY KEY(movie,review,idx)) WITHOUT ROWID')
            with zipfile.ZipFile(working, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=5, allowZip64=True) as zf:
                with zf.open('merged_sentence_dataset.jsonl', 'w', force_zip64=True) as fout:
                    for path in (args.file_a, args.file_b):
                        stats = Counter()
                        for n, raw in enumerate(iter_records(path), 1):
                            row = normalize(raw, path, n)
                            key = (row['movie_id'], row['review_id'], row['sentence_index'])
                            fp = hashlib.blake2b(json.dumps([row['text'], row['label']], ensure_ascii=False, separators=(',', ':')).encode('utf-8'), digest_size=16).digest()
                            cur = conn.execute('INSERT OR IGNORE INTO seen VALUES(?,?,?,?)', (*key, fp))
                            if cur.rowcount == 0:
                                old = conn.execute('SELECT fingerprint FROM seen WHERE movie=? AND review=? AND idx=?', key).fetchone()[0]
                                if old != fp:
                                    raise ValueError(f'동일한 ID인데 text 또는 label이 다릅니다: file={path.name}, record={n}, key={key}. 병합 중단.')
                                stats['duplicates_skipped'] += 1
                            else:
                                fout.write((json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8'))
                                stats['kept'] += 1
                                stats[f'label_{row["label"]}'] += 1
                            if n % 500_000 == 0:
                                conn.commit()
                                print(f'{path.name}: {n:,}건 검사 / {stats["kept"]:,}건 유지 / {stats["duplicates_skipped"]:,}건 중복', flush=True)
                        conn.commit()
                        report['files'].append({'name': path.name, **dict(stats)})
                        report['total'] += stats['kept']
                        report['label_0'] += stats['label_0']
                        report['label_1'] += stats['label_1']
                        report['duplicates_skipped'] += stats['duplicates_skipped']
                zf.writestr('merge_report.json', json.dumps(report, ensure_ascii=False, indent=2))
            conn.close()
        working.replace(args.output)
    except Exception:
        working.unlink(missing_ok=True)
        raise
    print('\n===== 병합 결과 =====')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print('저장:', args.output.resolve())


if __name__ == '__main__':
    main()
