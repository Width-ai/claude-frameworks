# Coding open-ended survey and NPS responses

Open ends are short answers, thousands of them, and a stakeholder who wants percentages. The counts are only as good as the codebook behind them, so the skill measures agreement before any number goes in a deck.

## Decisions for a survey

Write these in `analysis/decisions.md` (format in `references/study-files.md`):

- The research question and the exact survey question text. Code each open-ended question separately.
- Inductive, deductive, or both. Most survey codebooks start from the data, then fold in any categories the stakeholder already tracks.
- Unit of analysis: the whole answer. One respondent, one unit, any number of codes.
- Segment columns to report by (NPS group, plan, region) and the minimum base for comparing a segment (default 30).
- Sentiment, if wanted, is a separate layer. It's the easy part; the topical codes are where agreement is checked.

## The draft sample

`scripts/sample.py draft` takes a random 10% of answered responses, at least 100 and at most 300 (all of them when there are fewer than 100). Blank and non-answers ("n/a", "no comment") are left out of the sample and of every base. The seed is printed; record it.

## Codebook rules for surveys

- 8 to 20 codes, plus `other` for answers with content that fits no code. `codebook.py check --min 8 --max 20 --require-other` enforces this.
- A useful survey code is narrow enough to count and broad enough to recur. "Wants a cheaper plan" works; "negative about value" is too vague, and "mentions the $49 tier" is too narrow. The sample shows which level the answers actually sit at.
- Every code has a definition, include and exclude rules, and a verbatim example with its response ID as the location.
- Codes describe what the respondent said, not why you think they said it.

## Coding at scale

- `scripts/sample.py batches` splits answered responses into files of 200 rows: one transcript-coder per batch, in batch mode, with the approved codebook.
- Multi-label. Every response gets a row, even with no code.
- Each code's justification goes in `quote`: the respondent's exact words. A short `rationale` names the rule applied.
- `confidence` low means a person reads it. A person reads every low-confidence and every `other` row before counting.
- Too many `other` rows (more than about 10%) means the codebook is missing a code: propose one, approve it, re-code the `other` rows.

## The agreement check

- `scripts/sample.py holdout` draws 30 responses or 10%, whichever is larger, spread across batches. The file has response IDs and text only.
- The second-coder codes it from the codebook alone, blind to the first labels. A different model, or a person, makes the check stronger.
- `scripts/agreement.py` reports kappa per code. No counts are reported until mean kappa reaches 0.70, unless the researcher accepts a lower figure in writing; any code under 0.60 gets a tighter definition and a re-run.

The repo's synthetic sample shows the output format. From this skill's folder:

```
python3 scripts/agreement.py examples/survey/human.csv examples/survey/claude.csv
```

compares `examples/survey/claude.csv` against the human reference `examples/survey/human.csv` for the ten responses in `examples/survey/responses.csv`: mean kappa 0.895, alpha 0.897, one miss and one misfire, band strong.

## Reporting rules

- Percentages of respondents, not of mentions, always with the base: "23% of detractors mentioned setup time (n = 212)" is a finding; "setup was the top theme" is not.
- `scripts/code_counts.py counts --by <segment>` prints both, and marks a segment under the minimum base as too few to compare instead of ranking it.
- Columns don't sum to 100: a respondent can have several codes. Say so in the readout.
- State the agreement figure and the sample it was measured on next to any count.
- Quote respondents by response ID only, after `verify_quotes.py --responses` finds every quote.
