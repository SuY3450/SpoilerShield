import json
import gzip
import random
import statistics
from pathlib import Path
from collections import Counter, defaultdict

DATA_PATH = Path("data/raw/goodreads_reviews_spoiler.json")
random.seed(42)

# Adjust these if you want more/less manual review samples.
SAMPLES_PER_LABEL = 30
LONG_CHAR_THRESHOLD = 500
MAX_LONG_EXAMPLES = 20


def open_data(path):
    with open(path, "rb") as f:
        is_gzip = f.read(2) == b"\x1f\x8b"
    return gzip.open(path, "rt", encoding="utf-8") if is_gzip else open(
        path, "r", encoding="utf-8"
    )


def extract_sentences(review):
    """Expected Goodreads format: review_sentences = [[label, sentence], ...]."""
    output = []
    raw = review.get("review_sentences") or []

    for item in raw:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            label, sentence = item[0], item[1]
        elif isinstance(item, dict):
            label = item.get("label")
            sentence = item.get("sentence", item.get("text"))
        else:
            continue

        # Reject unexpected labels rather than silently converting them.
        if label not in (0, 1, False, True) or not isinstance(sentence, str):
            continue
        output.append((int(label), sentence.strip()))
    return output


def label_name(label):
    return "SPOILER (1)" if label == 1 else "NON-SPOILER (0)"


if not DATA_PATH.exists():
    raise FileNotFoundError(
        f"Cannot find dataset: {DATA_PATH.resolve()}\n"
        "Run this script from the SpoilerShield project root."
    )

print("Starting extended EDA...")
print(f"Dataset: {DATA_PATH.resolve()}")
print(f"File size: {DATA_PATH.stat().st_size / (1024**3):.2f} GB")

# Counters and bounded samples only; avoid retaining all 17M sentences in RAM.
review_count = 0
malformed_json_lines = 0
missing_fields = Counter()
review_label_counts = Counter()
sentence_label_counts = Counter()
sentence_label_chars = Counter()
sentence_label_word_counts = {0: Counter(), 1: Counter()}
sentence_label_char_counts = {0: Counter(), 1: Counter()}
sentence_label_word_totals = Counter()
sentence_label_char_totals = Counter()
sentence_samples = {0: [], 1: []}
review_label_sentence_label_cross = Counter()
review_spoiler_sentence_counts = Counter()
review_sentence_count_summary = []
long_sentences = []
seen_review_ids = set()
duplicate_review_ids = 0
# Bounded duplicate audit: collect texts from the random label samples only.
sampled_text_labels = defaultdict(set)
empty_sentences = 0
invalid_sentence_records = 0
reviews_with_no_valid_sentences = 0
review_ids_for_conflicts = set()
sentence_count_buckets = Counter()
review_spoiler_positions = Counter()
review_spoiler_position_totals = Counter()
labelled_sentence_reviews = 0

required_fields = [
    "review_id", "user_id", "book_id", "review_sentences", "has_spoiler", "rating"
]

with open_data(DATA_PATH) as f:
    for line in f:
        if not line.strip():
            continue
        try:
            review = json.loads(line)
        except json.JSONDecodeError:
            malformed_json_lines += 1
            continue

        review_count += 1

        for field in required_fields:
            if field not in review or review[field] is None:
                missing_fields[field] += 1

        rid = review.get("review_id")
        if rid is not None:
            if rid in seen_review_ids:
                duplicate_review_ids += 1
            seen_review_ids.add(rid)

        has_spoiler = review.get("has_spoiler")
        if has_spoiler is True or has_spoiler == 1:
            review_label = 1
            review_label_counts[1] += 1
        elif has_spoiler is False or has_spoiler == 0:
            review_label = 0
            review_label_counts[0] += 1
        else:
            review_label = None
            review_label_counts["missing_or_unexpected"] += 1

        raw_sentences = review.get("review_sentences") or []
        sentences = extract_sentences(review)
        if not sentences:
            reviews_with_no_valid_sentences += 1
        if len(sentences) != len(raw_sentences):
            invalid_sentence_records += abs(len(raw_sentences) - len(sentences))

        labels_in_review = set()
        spoiler_positions = []
        valid_nonempty = []

        for label, sentence in sentences:
            if not sentence:
                empty_sentences += 1
                continue

            valid_nonempty.append((label, sentence))
            labels_in_review.add(label)
            sentence_label_counts[label] += 1
            sentence_label_chars[label] += len(sentence)
            sentence_label_char_totals[label] += len(sentence)
            sentence_label_word_totals[label] += len(sentence.split())
            sentence_label_char_counts[label][len(sentence)] += 1
            sentence_label_word_counts[label][len(sentence.split())] += 1

            # Reservoir sampling gives random samples from the full dataset.
            bucket = sentence_samples[label]
            seen = sentence_label_counts[label]
            if len(bucket) < SAMPLES_PER_LABEL:
                bucket.append(sentence)
            else:
                j = random.randrange(seen)
                if j < SAMPLES_PER_LABEL:
                    bucket[j] = sentence

            if len(sentence) >= LONG_CHAR_THRESHOLD and len(long_sentences) < MAX_LONG_EXAMPLES:
                long_sentences.append((len(sentence), label, sentence[:500], rid))

            if label == 1:
                spoiler_positions.append(len(valid_nonempty))

        if labels_in_review:
            labelled_sentence_reviews += 1

        # Compare review-level has_spoiler to sentence-level labels.
        if review_label is not None:
            review_label_sentence_label_cross[(review_label, 1 in labels_in_review)] += 1

        n = len(valid_nonempty)
        review_sentence_count_summary.append(n)
        if n == 0:
            sentence_count_buckets["0"] += 1
        elif n <= 5:
            sentence_count_buckets["1-5"] += 1
        elif n <= 10:
            sentence_count_buckets["6-10"] += 1
        elif n <= 20:
            sentence_count_buckets["11-20"] += 1
        else:
            sentence_count_buckets["21+"] += 1

        spoiler_n = sum(label == 1 for label, _ in valid_nonempty)
        review_spoiler_sentence_counts[spoiler_n] += 1

        if spoiler_n > 0 and n > 0:
            first_spoiler_index = next(
                i for i, (label, _) in enumerate(valid_nonempty) if label == 1
            )
            # normalized position: 0 = first sentence, 1 = last sentence
            normalized = first_spoiler_index / max(n - 1, 1)
            if normalized < 1/3:
                review_spoiler_positions["first_third"] += 1
            elif normalized < 2/3:
                review_spoiler_positions["middle_third"] += 1
            else:
                review_spoiler_positions["last_third"] += 1
            review_spoiler_position_totals["reviews_with_spoiler"] += 1


# --- 1. Label reliability checks ---
print("\n" + "=" * 60)
print("1. LABEL RELIABILITY / CONSISTENCY")
print("=" * 60)
print(f"Reviews scanned: {review_count:,}")
print(f"Malformed JSON lines: {malformed_json_lines:,}")
print(f"Missing required fields (field: count):")
for field in required_fields:
    print(f"  {field}: {missing_fields[field]:,}")
print(f"Duplicate review IDs after first occurrence: {duplicate_review_ids:,}")
print(f"Reviews with no valid nonempty sentences: {reviews_with_no_valid_sentences:,}")
print(f"Empty sentence strings: {empty_sentences:,}")
print(f"Invalid/unparsed sentence records (approx.): {invalid_sentence_records:,}")

print("\nCross-check: review-level has_spoiler vs sentence labels")
print("Rows = review label; columns = whether any sentence has label 1")
print("review_label | sentence_has_spoiler=False | sentence_has_spoiler=True")
for rlabel in (0, 1):
    no = review_label_sentence_label_cross[(rlabel, False)]
    yes = review_label_sentence_label_cross[(rlabel, True)]
    print(f"{rlabel:12} | {no:25,} | {yes:24,}")

for label in (0, 1):
    for sentence in sentence_samples[label]:
        sampled_text_labels[sentence].add(label)
conflicting_texts = [
    (text, sorted(labels))
    for text, labels in sampled_text_labels.items()
    if len(labels) > 1
]
print(f"\nContradictory exact texts found among random samples: {len(conflicting_texts):,}")
print("(This checks sampled sentences only, not every sentence in the dataset.)")
for text, labels in conflicting_texts[:15]:
    print(f"  labels={labels}: {text[:180]}")

print("\nManual random sample for review (check whether label matches the text):")
for label in (0, 1):
    print(f"\n--- {label_name(label)} ---")
    for i, sentence in enumerate(sentence_samples[label], 1):
        print(f"{i:02d}. {sentence[:500]}")


# --- 2. More text distribution checks ---
print("\n" + "=" * 60)
print("2. TEXT DISTRIBUTION / QUALITY")
print("=" * 60)
total_sents = sum(sentence_label_counts.values())
print(f"Total nonempty labelled sentences: {total_sents:,}")
for label in (0, 1):
    count = sentence_label_counts[label]
    ratio = 100 * count / total_sents if total_sents else 0
    char_freq = sentence_label_char_counts[label]
    word_freq = sentence_label_word_counts[label]

    def weighted_median(freq):
        target = (sum(freq.values()) + 1) // 2
        running = 0
        for value, freq_count in sorted(freq.items()):
            running += freq_count
            if running >= target:
                return value
        return 0

    print(f"\n{label_name(label)}")
    print(f"  count: {count:,} ({ratio:.2f}%)")
    if char_freq:
        print(f"  chars: mean={sentence_label_char_totals[label] / count:.1f}, "
              f"median={weighted_median(char_freq)}, min={min(char_freq)}, max={max(char_freq)}")
        print(f"  whitespace words: mean={sentence_label_word_totals[label] / count:.1f}, "
              f"median={weighted_median(word_freq)}, max={max(word_freq)}")

print("\nReview sentence-count buckets:")
for bucket in ("0", "1-5", "6-10", "11-20", "21+"):
    print(f"  {bucket}: {sentence_count_buckets[bucket]:,}")

print("\nReviews with at least one spoiler sentence: first spoiler location")
denom = review_spoiler_position_totals["reviews_with_spoiler"]
for key in ("first_third", "middle_third", "last_third"):
    count = review_spoiler_positions[key]
    ratio = 100 * count / denom if denom else 0
    print(f"  {key}: {count:,} ({ratio:.1f}%)")

print(f"\nLong sentences (>= {LONG_CHAR_THRESHOLD} characters), up to {MAX_LONG_EXAMPLES} examples:")
for length, label, sentence, rid in sorted(long_sentences, reverse=True):
    print(f"\n  chars={length}, label={label}, review_id={rid}")
    print(f"  {sentence}")

print("\n" + "=" * 60)
print("EDA complete. This script did not modify the source dataset.")
print("=" * 60)
