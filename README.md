# Textbook Galaxy: a negative result

**Question.** If a model can read seven whole textbooks in one request, does it find more real cross-book
prerequisites ("this physics passage uses the dot product that Calculus Volume 3 teaches") than a plain
pipeline that reads one book at a time and then merges compact concept lists?

**Answer: no.** In our test, chunking won by about seven to one.

| | One request with all seven books | One book at a time, then merge |
| --- | ---: | ---: |
| Prompt tokens in the final link request | 3,418,381 | 154,605 |
| Candidate links returned | 32 | 193 |
| Links whose quotes verify in both books | **16** | **111** |

We expected the whole-context run to win. We set the bar before running it (at least 1.5 times the
baseline's verified links), and it missed by a wide margin. We stopped there rather than build the
interactive "galaxy" map we had planned.

## What we found

- **The model read everything but wrote little.** With a 120,000-token completion budget, the whole-set run
  used 26,546 tokens and returned 32 links. Holding three million tokens of context seems to make the model
  conservative about how much it outputs, not more thorough.
- **The links it did find were good.** We audited all 16 verified whole-set links by hand: 8 are genuinely
  meaningful prerequisites (forces and vector addition, Kepler's first law and the ellipse, magnetic force and
  the cross product, electric flux and the dot product, and others). The full audit is in [TEST.md](TEST.md).
- **The two methods found different things.** Exact overlap between the two sets of verified links was zero.
  Directed section-pair overlap was 2.

## Data

Seven OpenStax books (Calculus 1-3, Chemistry 2e, University Physics 1-3), all CC BY 4.0. Sources, editions
and attribution are listed in [TEST.md](TEST.md). The text was converted to plain text without images.

## Reproduce

Scoring runs offline from the saved responses in `cache/`:

```text
pip install -r requirements.txt
python phase0.py score
```

Re-running the requests needs `SUBQ_API_KEY` set in the environment (`phase0.py whole`, `phase0.py baseline`)
and the source books prepared with `prepare.py`.

## Limits

One whole-set run against one particular chunking pipeline. Quote matching proves where a passage came from,
not that the prerequisite is real; only the whole-set links were audited by hand. Details in [TEST.md](TEST.md).

Licence: code MIT (see [LICENSE](LICENSE)); book text CC BY 4.0, OpenStax.
