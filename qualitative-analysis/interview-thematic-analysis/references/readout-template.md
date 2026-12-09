# Readout template

Write the readout to `outputs/findings_draft.md`. Every quote in it must be FOUND by `verify_quotes.py` and reviewed in context first.

```
# <Study name>: findings (DRAFT for researcher review)

Research question: <from decisions.md>
Data: <n> interviews, <dates>, <who was sampled and how>
Method: Reflexive thematic analysis (Braun and Clarke); <inductive/deductive>, <semantic/latent>; unit: <unit>
Codebook: v<N> (<n> codes), approved by <name> on <date>
How Claude was used: <model, date>; first-pass coding, codebook proposals, candidate themes, and this draft.
The researcher reviewed every code and decided every theme. Sentences marked [DRAFT] are Claude's interpretation for the researcher to rewrite.

## Summary
<three to five sentences: the themes, in the researcher's words once rewritten>

## Theme 1: <name the researcher approved>
Essence: <one sentence>
Support: <n> participants (<IDs>), <n> segments

<two to four paragraphs of interpretation, each interpretive sentence prefixed [DRAFT]>

> "<verbatim quote>" (P03:L0142-L0148)
> "<verbatim quote>" (P07:L0033-L0035)

Cases that cut against it: <participants and what they said, with locations>

## Single-case insights
<themes with one participant, labeled, with the quote and location; not part of the headline findings>

## What this data can't support
<prevalence, causation, unsampled segments, anything a stakeholder might stretch it into>

## Method notes
Codebook versions: v1 to v<N>; see analysis/codebook/changelog.md
Quote check: <n> quotes, all FOUND (analysis/quotes_checked.csv)
Agreement: <mean kappa and band, or "not measured, by design: reflexive TA">
```

Rules for the draft:

- Use the participant IDs from the prepared transcripts. Never a guessed name.
- Quote at most about 40 words per quote; use `...` for gaps. The verify step handles gaps.
- Keep the researcher's theme names exactly as approved.
- Don't polish a messy finding into a neat one. If participants disagree, say so.
