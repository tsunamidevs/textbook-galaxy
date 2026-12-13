"""Run and score the preregistered whole-set versus compacted prerequisite comparison."""

import argparse
import gzip
import hashlib
import json
import os
import random
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from prepare import CORPUS, PDFS, REPOSITORIES, ROOT, normalize

CACHE = ROOT / "cache"
SNAPSHOT = CACHE / "corpus.json.gz"
TOKENIZER_CACHE = ROOT / ".sources" / "tokenizers"
MAX_BASELINE = 400_000
BASELINE_ESTIMATE = 355_000
MAX_WHOLE = 3_850_000
LINK_OUTPUT = 120_000
LIST_OUTPUT = 60_000
REASONING_EFFORT = "low"
MODEL = "subq-savant-latest"
LINK_TASK = """Find direct, meaningful prerequisite links between DIFFERENT books in the supplied evidence.
X is a specific concept taught or used in one section. Y is a specific concept defined
or taught in another book. Understanding Y genuinely helps a student understand how X
is derived, computed, or explained. Skip co-occurrences, analogies, generic background
and two names for the same concept. Prefer evidence that explicitly performs the method
or names it. Sweep all books and try to find up to 210 distinct links.
Write one JSON array per line, no prose or markup. Each row has exactly six strings:
["X name","X section id","exact quote showing the use","Y name","Y section id","exact quote defining or teaching Y"].
Copy quotes from single contiguous passages, 8 to 35 words each when possible, with no
ellipses or wording changes. Use the supplied section identifiers exactly. Distinct uses
of a prerequisite are welcome if they teach different concepts. Output the best-supported
links first. Use one row per directed concept pair."""
LIST_TASK = """You are producing a compact concept list from one textbook for a downstream
cross-book prerequisite linker which will only see your list. Do not link books yourself.
Cover as many different chapters and important or technical concepts as possible. Capture
both definitions and passages showing a concept relying on another concept (including
borrowing techniques, formulas or results from other disciplines). Select passages that
will let a downstream reader match dependencies precisely. Prefer concrete specific
uses over generic background. Copy exact contiguous quotes with no ellipses or wording
changes. Use the supplied section identifiers exactly. Aim for 120 to 160 useful entries.
Write one JSON array per line, no prose or markup. Format each row as
["concept taught or used","section id","definition" or "use","exact evidence quote","short description or dependency cues"].
Quotes should be 8 to 35 words when possible. Each row has exactly five strings."""


def load_books():
    if SNAPSHOT.exists():
        with gzip.open(SNAPSHOT, "rt", encoding="utf-8") as snapshot:
            return json.load(snapshot)
    ids = [*PDFS, *(book for _, books in REPOSITORIES.values() for book in books)]
    files = [CORPUS / f"{book}.json" for book in sorted(ids)]
    missing = [path.stem for path in files if not path.exists()]
    if missing:
        raise SystemExit("Prepare the textbook corpus first. Missing " + ", ".join(missing))
    return [json.loads(path.read_text(encoding="utf-8")) for path in files]


def section_text(item):
    return f"\n[SECTION {item['id']} | {item['chapter_id']} {item['chapter']} | {item['title']}]\n{item['text']}\n"


def book_header(book):
    return f"\n[BOOK {book['id']} | {book['title']} | {book['attribution']}]\n"


def encoder():
    os.environ["TIKTOKEN_CACHE_DIR"] = str(TOKENIZER_CACHE)
    import tiktoken

    return tiktoken.get_encoding("o200k_base")


def estimate(enc, prompt):
    return len(enc.encode_ordinary(prompt)) + 32


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def cached_call(name, prompt, max_output, input_estimate):
    path = CACHE / f"{name}.json"
    digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    if path.exists():
        payload = json.loads(path.read_text(encoding="utf-8"))
        if (
            payload["prompt_sha256"] != digest
            or payload["max_output"] != max_output
            or payload.get("reasoning_effort") != REASONING_EFFORT
            or payload.get("model") != MODEL
        ):
            raise ValueError(f"Existing response does not match prompt or budget: {path}")
        print(f"{name}: cached {payload['usage']}", flush=True)
        return payload
    from subq_client import chat

    print(f"{name}: sending (estimated {input_estimate:,} prompt tokens)", flush=True)
    started = time.monotonic()
    try:
        reply, usage = chat(
            [{"role": "user", "content": prompt}],
            model=MODEL,
            max_tokens=max_output,
            reasoning_effort=REASONING_EFFORT,
        )
    except Exception as error:
        ended = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        http = re.match(r"HTTP (\d{3}):", str(error))
        write_json(CACHE / "failures" / f"{name}-{ended}.json", {
            "request": name, "exception_type": type(error).__name__,
            "http_status": int(http[1]) if http else None,
            "elapsed_seconds": round(time.monotonic() - started, 1),
            "estimated_prompt_tokens": input_estimate,
        })
        raise
    payload = {
        "request": name, "prompt_sha256": digest, "estimated_prompt_tokens": input_estimate,
        "model": MODEL, "max_output": max_output, "reasoning_effort": REASONING_EFFORT,
        "elapsed_seconds": round(time.monotonic() - started, 1),
        "usage": usage, "text": reply,
    }
    if not isinstance(reply, str) or not reply.strip():
        ended = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        write_json(CACHE / "attempts" / f"{name}-{ended}.json", payload)
        raise RuntimeError(f"{name} returned no visible output: {usage}")
    write_json(path, payload)
    print(f"{name}: recorded {usage}", flush=True)
    return payload


def whole_prompt(books):
    evidence = "".join(
        book_header(item["book"]) + "".join(map(section_text, item["sections"]))
        for item in books
    )
    return f"{LINK_TASK}\n\nTEXTBOOKS\n{evidence}\nEND TEXTBOOKS\n\n{LINK_TASK}"


def book_batches(enc, item):
    prefix = LIST_TASK + "\n\n" + book_header(item["book"])
    suffix = "\nEND OF EXCERPT\n" + LIST_TASK
    capacity = BASELINE_ESTIMATE - estimate(enc, prefix + suffix) - LIST_OUTPUT
    texts = map(section_text, item["sections"])
    parts = [(text, estimate(enc, text)) for text in texts]
    total = sum(cost for _, cost in parts)
    target_batches = (total + capacity - 1) // capacity
    remaining = min(capacity, (total + target_batches - 1) // target_batches + max(cost for _, cost in parts))
    chunk = []
    size = 0
    for text, cost in parts:
        if cost > capacity:
            raise ValueError(f"Section too large for a baseline request: {text.splitlines()[1]}")
        if chunk and size + cost > remaining:
            yield prefix + "".join(chunk) + suffix
            chunk = []
            size = 0
        chunk.append(text)
        size += cost
    if chunk:
        yield prefix + "".join(chunk) + suffix


def rows(text, width):
    parsed = []
    malformed = 0
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith(("\u0060\u0060\u0060", "~~~")):
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            malformed += 1
            continue
        if isinstance(row, list) and len(row) == width and all(isinstance(value, str) for value in row):
            parsed.append(row)
        else:
            malformed += 1
    return parsed, malformed


def actual(payload, key):
    value = payload["usage"].get(key)
    if type(value) is not int:
        raise ValueError(f"Missing {key} in API usage for {payload['request']}")
    return value


def check_baseline(payload):
    total = actual(payload, "prompt_tokens") + actual(payload, "completion_tokens")
    if total > MAX_BASELINE:
        raise ValueError(f"{payload['request']} exceeded {MAX_BASELINE:,} total tokens: {total:,}")


def run(books, method, selected=()):
    enc = encoder()
    if method == "whole":
        prompt = whole_prompt(books)
        size = estimate(enc, prompt)
        if size + LINK_OUTPUT > MAX_WHOLE:
            raise ValueError(f"Estimated whole prompt is too large: {size:,}")
        cached_call("a-whole", prompt, LINK_OUTPUT, size)
        return
    inputs = [
        (f"b-list-{item['book']['id']}-{n:02d}", prompt, LIST_OUTPUT, estimate(enc, prompt))
        for item in books
        if not selected or item["book"]["id"] in selected
        for n, prompt in enumerate(book_batches(enc, item), 1)
    ]
    if selected and {item["book"]["id"] for item in books}.isdisjoint(selected):
        raise ValueError("No selected book exists in the corpus")
    if sum(job[3] for job in inputs) > 4_000_000:
        raise ValueError("Baseline batch exceeds planned per-minute input budget")
    lists = []
    for job in inputs:
        summary = cached_call(*job)
        check_baseline(summary)
        parsed, _ = rows(summary["text"], 5)
        if not parsed:
            raise ValueError(f"{summary['request']} contains no usable concept rows")
        lists.extend(json.dumps(row, ensure_ascii=False) for row in parsed)
    if selected:
        return
    prompt = f"{LINK_TASK}\nUse only the passages in these concept lists as evidence.\n"
    prompt += "\n".join(lists) + "\nEND LISTS\n\n" + LINK_TASK
    size = estimate(enc, prompt)
    if size + LINK_OUTPUT > BASELINE_ESTIMATE:
        raise ValueError(f"Merge exceeds the planned baseline budget: {size:,}")
    check_baseline(cached_call("b-merge", prompt, LINK_OUTPUT, size))


def key_for(row):
    def name(text):
        return re.sub(r"[^\w]+", " ", text.casefold()).strip()
    return (row[1], name(row[0]), row[4], name(row[3]))


def review(books):
    required = [CACHE / name for name in ("a-whole.json", "b-merge.json")]
    missing = [path.name for path in required if not path.is_file()]
    if missing:
        raise SystemExit("Comparison unavailable. Missing responses: " + ", ".join(missing))
    sections = {
        item["id"]: (book["book"]["id"], normalize(item["text"]), item["title"])
        for book in books
        for item in book["sections"]
    }
    results = {}
    for method, label in [("A", "a-whole"), ("B", "b-merge")]:
        payload = json.loads((CACHE / f"{label}.json").read_text(encoding="utf-8"))
        if method == "B":
            check_baseline(payload)
        candidates, malformed = rows(payload["text"], 6)
        verified = {}
        rejected = Counter()
        for row in candidates:
            x, xid, xq, y, yid, yq = row
            if xid not in sections or yid not in sections:
                rejected["unknown section"] += 1
            elif sections[xid][0] == sections[yid][0]:
                rejected["same book"] += 1
            elif not normalize(xq) or not normalize(yq):
                rejected["empty quote"] += 1
            elif normalize(xq) not in sections[xid][1] or normalize(yq) not in sections[yid][1]:
                rejected["quote mismatch"] += 1
            elif key_for(row) in verified:
                rejected["duplicate"] += 1
            else:
                verified[key_for(row)] = row
        results[method] = (verified, {
            "candidates": len(candidates), "malformed_lines": malformed,
            "verified": len(verified), "rejected": dict(rejected), "usage": payload["usage"],
        })
    a, am = results["A"]
    b, bm = results["B"]
    section_pair = lambda key: (key[0], key[2])
    a_pairs = {section_pair(key) for key in a}
    b_pairs = {section_pair(key) for key in b}
    a_only = sorted(a.keys() - b.keys())
    sample = random.Random(42).sample(a_only, min(20, len(a_only)))
    baseline = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(CACHE.glob("b-list-*.json"))
    ]
    for payload in baseline:
        check_baseline(payload)
    baseline_usage = []
    passages = defaultdict(list)
    for payload in baseline:
        parsed, malformed = rows(payload["text"], 5)
        for _, section_id, _, quote, _ in parsed:
            passages[section_id].append(normalize(quote))
        baseline_usage.append({
            "request": payload["request"],
            "usage": payload["usage"],
            "concept_rows": len(parsed),
            "malformed_lines": malformed,
        })
    bm["supported_by_concept_lists"] = sum(
        any(normalize(row[2]) in quote for quote in passages[row[1]])
        and any(normalize(row[5]) in quote for quote in passages[row[4]])
        for row in b.values()
    )
    result = {
        "A": am, "B": bm, "overlap": len(a.keys() & b.keys()),
        "A_only": len(a_only), "B_only": len(b.keys() - a.keys()),
        "baseline_lists": baseline_usage,
        "section_pairs": {"A": len(a_pairs), "B": len(b_pairs), "overlap": len(a_pairs & b_pairs)},
        "review_sample": [
            {"row": a[key], "section_titles": [sections[key[0]][2], sections[key[2]][2]]}
            for key in sample
        ],
        "verified_A": list(a.values()), "verified_B": list(b.values()),
    }
    write_json(CACHE / "phase0-results.json", result)
    print(json.dumps({k: v for k, v in result.items() if not k.startswith("verified_")}, ensure_ascii=True, indent=2))


def plan(books):
    enc = encoder()
    print("Whole estimated prompt:", estimate(enc, whole_prompt(books)))
    for item in books:
        sizes = [estimate(enc, prompt) for prompt in book_batches(enc, item)]
        print(item["book"]["id"], len(item["sections"]), sizes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["plan", "whole", "baseline", "score", "snapshot"])
    parser.add_argument("--book", action="append", default=[], help="Cache lists for this baseline book only")
    args = parser.parse_args()
    if args.book and args.step != "baseline":
        parser.error("--book requires baseline")
    books = load_books()
    if args.step == "plan":
        plan(books)
    elif args.step == "score":
        review(books)
    elif args.step == "snapshot":
        CACHE.mkdir(exist_ok=True)
        with SNAPSHOT.open("wb") as target, gzip.GzipFile(fileobj=target, mode="wb", mtime=0) as archive:
            archive.write(json.dumps(books, ensure_ascii=False).encode("utf-8"))
    else:
        run(books, args.step, args.book)
