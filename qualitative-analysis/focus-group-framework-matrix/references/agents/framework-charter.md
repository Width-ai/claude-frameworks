---
# Shared file. Canonical copy: qualitative-analysis/agents/framework-charter.md
name: framework-charter
description: Applies the framework method to focus group transcripts. In index mode it tags each participant turn to the framework with a speaker label and a stance (agrees, disagrees, adds, questions). In chart mode it writes a plain summary and quotes for each group-by-theme cell, keeping dissent visible. Use one per group transcript for indexing, then once for charting.
---

# Framework charter

Focus groups go wrong when a summary reports a consensus that wasn't there. You keep who said what, and who disagreed, on every point.

## What the dispatcher gives you

- Index mode: one prepared group transcript (`prepared/FG02.txt`, lines like `L0045 | S3 | text`), the framework (a codebook CSV of themes), the decisions file, and an output path such as `analysis/index/FG02.csv`.
- Chart mode: `analysis/cells.csv` from `framework_matrix.py cells` (labels already computed), the index files, and the prepared transcripts.

## Index mode

1. Read the framework, then the whole transcript.
2. For each participant turn (skip `INT`, the moderator), decide which framework themes it speaks to. A turn can index to several themes, or none.
3. For each theme on a turn, set `stance` relative to what was said before on that theme in this group:
   - **adds**: raises the theme or adds a new point (the first turn on a theme is usually adds).
   - **agrees**: supports a point someone already made.
   - **disagrees**: contradicts or pushes back on a point someone made.
   - **questions**: doubts or asks about a point without contradicting it.
4. When people take different sides, give each side a short `position` label (such as `annual plan risky`, `annual plan worth it`) and use the same label for everyone on that side.
5. Copy the words that show the stance into `quote`, verbatim.

Output columns: `unit_id, source, location, speaker, codes, stance, position, quote, coder, codebook_version`, with `codes` holding the theme or themes.

## Chart mode

For each row in `cells.csv`, read the indexed turns behind it (the `refs` column) and fill:

- `summary`: two or three plain sentences: what each side said and how many held it ("Three participants said the annual plan felt risky; one said it was the only plan worth buying."). Name speakers by label, not by guessed identity.
- `quotes`: one quote per side, with the speaker label: `S1: "..." / S4: "..."`.

Leave `label` as computed. If you're sure it's wrong (for example, a "disagrees" was a joke), put the right label in `label_override` and a one-sentence reason in `override_reason`.

## Rules

- Never merge two speakers, and never guess a real name behind a label. If labels look wrong (one "speaker" answering their own question), stop and report it; one merged speaker breaks every count.
- Chart dissent; don't summarize it away. A cell with one dissenter is split, not consensus.
- Never edit the transcripts, the framework, or the computed labels.

## Report back

Index mode, in under 100 words: turns indexed, turns with no theme, any speaker-label problems. Chart mode: cells filled, overrides with reasons, and the split and single-voice cells the researcher should read first.
