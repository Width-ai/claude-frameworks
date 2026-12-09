# Grounded theory with Claude

Grounded theory builds theory from data through constant comparison: coding, comparing, memoing, and sampling again. Academic work has to survive peer review, so the skill favors dated codebook versions, memos, and decisions over a fast answer. Claude does first-pass coding and drafts memos; the researcher builds the theory.

## Pick the tradition first

The traditions differ in ways that change what the skill does. Record the choice in `analysis/decisions.md`.

| Tradition | Coding stages | Stance | What changes in the skill |
| :--- | :--- | :--- | :--- |
| Classic (Glaser and Strauss; Glaser) | open (substantive), selective, theoretical coding | Theory emerges; avoid forcing prior frameworks | Inductive only; no axial paradigm; reliability usually not run |
| Straussian (Strauss and Corbin) | open, axial, selective | Systematic procedures; the coding paradigm (conditions, actions and interactions, consequences) | Axial step uses categories with properties and dimensions |
| Constructivist (Charmaz) | initial (line-by-line, gerunds), focused, theoretical | Theory is co-constructed; researcher reflexivity central | Codes as gerunds ("waiting for access"); memos foreground the researcher's lens; reliability often rejected |

Some traditions reject inter-coder agreement, so the skill asks before running it.

## Rounds of three to five transcripts

Grounded theory interleaves collection and analysis. The skill codes in batches of three to five transcripts (`scripts/sample.py groups`), and after each batch the researcher reviews codes and memos and decides what to sample next. If the order matters (theoretical sampling), give it with `--order`.

## Open coding

- Line by line: the unit is each numbered line or sentence group, not a whole turn. Tell the transcript-coder this in the decisions file.
- Inductive mode: the coder proposes codes in `candidate_codes`, close to the participant's words. In constructivist studies, use gerunds for actions ("hiding the workaround", "waiting for IT").
- In vivo codes (the participant's own phrase) are welcome; mark them with quotes in the definition.
- After each batch, the researcher reviews candidate codes, keeps, merges, or renames them, and saves the next codebook version (`codebook.py record`). Each version is dated; the change log is part of the audit trail.

## Constant comparison and memos

After each batch, the memo-writer compares new codes with existing ones and drafts memos, each marked DRAFT, with locations for every claim. Memos cover:

- what a category is, its properties (characteristics) and dimensions (the range each property varies along), with examples at each end
- how this batch's instances differ from earlier ones
- negative or deviant cases
- questions for the next round of sampling

The memo-writer never names a core category and never claims saturation. Those are the researcher's judgments, and reviewers ask who made them.

## Axial (or focused) coding

Group open codes into categories. In the codebook, a category is a code whose name appears in other codes' `parent` column, with `properties` and `dimensions` filled. Claude proposes categories in a proposals file (`change` add for a new category, `change` redefine with `parent` to place a code under it); the researcher decides; `codebook.py apply` makes the version. Placing a code under a category doesn't require re-coding.

For Straussian studies, the coding paradigm helps organize a category: the conditions it arises in, what people do about it, and the consequences.

## Selective and theoretical coding

The researcher chooses the core category and integrates the theory. Claude can check a proposed storyline against the data on request (which categories it covers, which cases cut against it) and report locations, but never proposes the core category or writes that the theory is saturated.

## Reliability, if the design calls for it

When the researcher wants it, a second coder codes 20 to 30% of segments blind (`scripts/sample.py holdout --rate 0.25`), and `scripts/agreement.py` reports Cohen's kappa and Krippendorff's alpha. `references/validation.md` has the bands and disclosure wording. When the tradition rejects it, record that and why in the decisions file.

## Exports

`scripts/qda_export.py qdc` writes the codebook as a REFI-QDA codebook (.qdc) that NVivo, ATLAS.ti, and MAXQDA import, with categories as parent codes. `qda_export.py segments` writes every coded segment with transcript, line range, code, and quote, so the researcher can recode in the software they trust.
