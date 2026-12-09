<!-- Shared file. Canonical copy: qualitative-analysis/interview-thematic-analysis/references/study-files.md -->
# Study folder and file formats

Every qualitative analysis skill works on one study folder and writes its decisions to files, so the folder is the audit trail. Nothing important lives only in the chat.

## Folder layout

```
study-folder/
  raw/          originals as received: transcripts, survey exports, documents. Never edited.
  inbox/        feedback exports dropped here each period (voice-of-customer-synthesis only)
  prepared/     anonymized copies with line numbers and speaker labels (P03.txt, FG02.txt)
  analysis/
    decisions.md            method choices, model and date for every round
    pii_flags.csv           personal details found by prepare_transcripts.py, with a person's approve column
    codebook/               codebook_v1.csv, codebook_v2.csv, ... and changelog.md
    coded/                  one coded CSV per transcript or batch
    proposals_roundN.csv    codebook changes the merger proposed, with a person's decisions
    holdout.csv             blind sample for the second coder (text only)
    coded_second.csv        the second coder's labels
    agreement/              per_code.csv, disagreements.csv, agreement.json
    quotes.csv              quotes headed for the readout; quotes_checked.csv after verify_quotes.py
    memos/                  dated analytic memos (grounded-theory-coder)
    pages/                  document text by page (document-content-analysis)
  outputs/      findings drafts, readouts, matrices, digests, exports
```

The name key (real names to IDs) never goes in this folder. `prepare_transcripts.py apply` refuses a `--key-out` path inside it. Keep the key on an encrypted drive or wherever your ethics approval says.

If the user's folder uses other names, ask once and write the mapping at the top of `decisions.md`; don't rename their folders.

## decisions.md

Written before coding starts, and added to at every round. Each round is a dated section:

```
## Round 1 (2026-12-09)
Research question: Why do trial users stop before inviting their team?
Method: reflexive thematic analysis (Braun and Clarke)
Approach: inductive | deductive | both (prior codebook: ...)
Coding level: semantic | latent
Unit of analysis: participant turn | paragraph | whole answer | document section
What counts as a theme: a pattern of shared meaning that answers the research question, not a topic heading
Data: 12 transcripts in prepared/, anonymized (flags applied 2026-12-08 by A. Researcher)
Model: <model name and version>, run on <date>, in <Claude Code | Claude Cowork | claude.ai>
Codebook: v1 drafted from P02, P05, P09 (sample.py transcripts, seed 7)
Checkpoints: codebook approved by <name> on <date>
Notes: <anything a reviewer would ask about>
```

Record the model and date every round. Models change, and a paper or a long program has to say which version did the coding.

## Codebook

`analysis/codebook/codebook_vN.csv`, one row per code:

| Column | What goes in it |
| :--- | :--- |
| code | snake_case name, unique (`setup_friction`) |
| definition | one line: what the code means |
| include | when to apply it: the features a unit must show |
| exclude | when not to, and which code to use instead |
| example_quote | a verbatim example |
| example_location | where the example is (`P03:L0142-L0148`) |
| parent | optional: the theme or category it sits under |
| status | optional: active (default), proposed, or retired |
| owner_team | optional: the team that owns the theme (feedback taxonomies) |
| properties, dimensions | optional: grounded theory categories |

The include and exclude rules do most of the work: they are what a second coder and a model both read when a unit is borderline. Check a codebook with `scripts/codebook.py check`.

Versions are never overwritten. A person edits a copy and saves it as the next number, then records it:

```
python3 scripts/codebook.py record analysis/codebook/ --by "A. Researcher" --reason "Tightened access_delay after the first three transcripts"
```

`scripts/codebook.py latest analysis/codebook/` prints the version every coder must use, and warns when the newest version has no change-log entry. Most first-run problems come from a coder reading an older codebook.

## Coded CSV

Every coder writes the same columns, so counts, agreement, and quote checks run as scripts:

`unit_id, source, location, speaker, codes, candidate_codes, confidence, rationale, quote, coder, codebook_version`

- `unit_id`: `P03-L0142` for a transcript turn; the response, ticket, or chunk ID otherwise.
- `location`: `P03:L0142-L0148` for transcript lines, `D04:p12` for a document page, or the response ID.
- `codes`: joined with `;`. Empty means the unit was coded and no code applied; keep the row, because it is still a decision.
- `confidence`: high, medium, or low. A person reads every low row before anything is counted.
- `quote`: the exact words that justify the codes. `verify_quotes.py` checks them.

Some skills add columns after these: `stance` and `position` (focus groups), `severity`, `segment`, `customer_id` (feedback), `strength` and `page_ref` (documents).

## Proposals file

`analysis/proposals_roundN.csv`, written by the codebook-merger, decided by a person:

`change, codes, proposed, definition, include, exclude, example_quote, example_location, rationale, evidence, decision, decided_by, note`

`change` is add, merge, split, rename, redefine, or retire. A person sets `decision` to accept or reject on every row. Then:

```
python3 scripts/codebook.py apply analysis/codebook/ --proposals analysis/proposals_round1.csv --coded analysis/coded/ --by "A. Researcher"
```

writes the next codebook version, records it, relabels merged and renamed codes in the coded files, and lists the sources to re-code because they used a split, redefined, or retired code.

## Quotes file

`analysis/quotes.csv`: `theme, quote, location, speaker`. `verify_quotes.py` adds `check_status, found_at, similarity, nearest_text`:

| Status | Meaning | Fix |
| :--- | :--- | :--- |
| FOUND | verbatim at the cited lines | none |
| FOUND_ELSEWHERE | verbatim in the same source, other lines | use `found_at` |
| WRONG_SPEAKER | verbatim, but another speaker said it | correct the speaker, or drop it |
| INTERVIEWER | the words are the interviewer's | drop it |
| WRONG_SOURCE | verbatim in another transcript or document | misattributed: correct the source |
| CLOSE | near-verbatim (0.85 or more) | copy the source wording exactly |
| NOT_FOUND | not in the corpus | drop it |
| NO_SOURCE | the location names a source that doesn't exist | fix the location |

No quote reaches a readout until it is FOUND.

## Personal data

- Check that consent forms and any ethics approval cover processing by an AI tool before the first upload. If they don't, stop: the study needs a new approval.
- Anonymize before analysis. `prepare_transcripts.py prepare` flags emails, phone numbers, and likely names (including speaker names); a person sets `approve` on every row; `apply` replaces the approved ones in the prepared copies.
- Name detection is a guess. A person reads the flags and the prepared transcripts; the script doesn't replace that read.
- Use the Claude plan the organization requires, and match its data handling (retention, training use) to what participants agreed to.
