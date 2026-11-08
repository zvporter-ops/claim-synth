# claim-synth

Route methodology claims from speaker-labelled transcripts into markdown concept
pages, idempotently.

Built for the case where a corpus of call transcripts keeps growing and a wiki of
concept pages has to stay in step with it — without a model in the loop and without
duplicating bullets on every re-run.

## Pipeline

```
vault/raw/call-01.md            transcript:  0:45 - Ada: The key principle is ...
vault/raw/brief - call-01.md    brief:       ## Key themes / - onboarding
        │
        ├── extract claims   (speaker filter + teaching patterns + word bounds)
        ├── route to concepts (word-boundary keyword matching, most specific wins)
        └── append to pages   (normalise → dedup → insert, idempotent)
vault/wiki/concepts/*.md        concept pages
vault/wiki/.synthesized.txt     processed stems, in order
vault/wiki/synthesis-log.md     append-only run log
```

## Install and use

```bash
python -m pip install -e .

# what claims does a transcript yield?
claim-synth extract --transcript vault/raw/call-01.md --config config.json

# which concepts does a passage route to?
claim-synth match --text "our pricing discussion" --config config.json

# run the pipeline
claim-synth run --vault vault --config config.json [--target STEM] [--limit 5] [--force]
```

`run` processes only stems not already recorded in `.synthesized.txt`, so it is safe
to run on a schedule. `--force` reprocesses without duplicating bullets (the append
is idempotent). `--target` processes exactly one transcript.

## Configuration

Everything corpus-specific is in a JSON config; unknown keys are rejected rather
than silently ignored.

```json
{
  "speakers": ["Ada"],
  "concept_mapping": {"onboarding": "Onboarding", "pricing": "Pricing"},
  "teaching_patterns": ["\\b(the key|the principle)\\b", "\\b(when a customer)\\b"],
  "topic_keywords": ["pricing", "renewal"],
  "min_words": 40,
  "max_words": 400,
  "max_claims_per_concept": 8,
  "section_header": "Transcript support"
}
```

A passage is a claim only when **both** hold: a configured speaker said it, and it
matches a teaching pattern. A pattern in chatter is not teaching, and a configured
speaker talking about lunch is not teaching either.

## Three defects this port fixes

1. **Substring concept matching.** The original tested `key in text`, so `map` matched
   `mapping` and `art` matched `partial`. Keys are now matched as whole words and
   phrases, with `-` and `_` treated as separators.
2. **Dict-order routing.** With several keys matching, the first key encountered in the
   mapping dict won. Now the most specific match wins, and a match whose span sits
   inside a longer matched key is suppressed — `training methods` does not also route
   to the generic `Training` page.
3. **Scan after write.** The contradiction scan ran *after* the claim was appended, so
   the claim was already on the page and could never look new. It now runs before the
   write.

A fourth fix is smaller but was a live duplicate bug: bullets were deduplicated
*before* the leading `- ` was stripped, so `- x` and `x` in one batch both got
written. Normalise first, then compare.

## Layout

`vault/raw/` holds transcripts and `brief - <stem>.md` files. Stems carry `:` and
spaces from real call titles, so `_` variants are tried as well. Concept pages are
`vault/wiki/concepts/<title>.md`; a page opts into contradiction scanning by
containing a `Contradictions:` section.

## Tests

```bash
python -m unittest discover -s tests -v   # 69 tests, offline
```

Coverage: speaker-line parsing (including the documented first-colon limitation),
theme extraction, teaching filters, claim splitting at topic boundaries, word-boundary
and specificity routing, append idempotency and the dedup regression, contradiction
ordering, state dedup, and end-to-end runs against a fixture vault.
