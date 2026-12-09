# Reflexive thematic analysis: the method in practice

Braun and Clarke's reflexive thematic analysis finds patterns of shared meaning across a dataset. It is interpretive: the researcher's judgment builds the themes, and Claude's job is the reading-heavy work around that judgment. These notes map the six phases to the skill's steps and say what stays with the researcher.

## The four decisions, before any coding

| Decision | Options | Why it matters |
| :--- | :--- | :--- |
| Inductive or deductive | codes from the data, from a theory or prior codebook, or both | Decides the transcript-coder's mode and whether candidate codes are allowed |
| Semantic or latent | what people said, or the assumptions underneath it | Claude is more reliable on semantic coding; latent coding needs closer review of every rationale |
| Unit of analysis | participant turn, paragraph, whole answer | Agreement can only be measured on the same units |
| What counts as a theme | a pattern of shared meaning that answers the research question | Stops topic headings ("pricing") passing as themes |

Write them in `analysis/decisions.md` before coding. If the user hasn't said, ask; offer the defaults (inductive, semantic, participant turn) but don't assume them silently.

## The six phases and who does what

| Phase | Claude | Researcher |
| :--- | :--- | :--- |
| 1. Familiarize | Reads every transcript; writes a one-paragraph summary of each and a list of first impressions, marked as impressions | Reads at least the three codebook transcripts in full |
| 2. Generate codes | Drafts the codebook from three varied transcripts; codes every transcript against the approved version | Edits the codebook before scale coding; decides every proposal |
| 3. Construct candidate themes | Groups codes into candidate themes with the quotes behind each; counts participants per theme | Decides what is a theme |
| 4. Review themes | Checks each candidate against the coded data and the whole dataset; lists disconfirming cases; flags single-case themes | Keeps, merges, or drops |
| 5. Define and name | Drafts a one-sentence essence for each theme | Names the themes and signs off |
| 6. Write up | Drafts the readout with verified quotes; marks interpretive sentences as drafts | Rewrites the interpretation; writes the reflexivity statement |

Themes are not found in the data like objects; they are built by the researcher. The readout says so by marking Claude's interpretive sentences as drafts.

## A topic is not a theme

"Onboarding" is a topic: it says what people talked about. "Users judge the product by the first report they can share with their boss" is a theme: it makes a claim about meaning, and quotes can support or contradict it. Test each candidate: can you imagine a quote that would contradict it? If not, it's a topic.

## Drafting the codebook from three transcripts

- Pick varied transcripts, not the first three: `scripts/sample.py transcripts --prepared prepared/ --k 3` spreads them by length, and by participant attributes when a participants table is given (`--participants raw/participants.csv --by role,plan`).
- Aim for codes narrow enough that a second coder applies them alike, and broad enough to recur. Ten to twenty codes is typical for a focused study.
- Every code gets a one-line definition, an include rule, an exclude rule that names the neighboring code, and a verbatim example with its location.
- The draft is v1. Stop and wait for the researcher's edits. Don't code the rest of the study with an unapproved codebook.

## Coding rounds

1. One transcript-coder per transcript, in parallel, with the approved version.
2. The codebook-merger reads every coded file and writes proposals. It never applies them.
3. The researcher decides every proposal; `codebook.py apply` makes the next version and lists the transcripts to re-code.
4. Re-code only what the change touched, with the new version.

Two rounds is usual. A third round that still produces splits means the research question or unit of analysis needs another look.

## Theme support and single-case insights

Every theme needs verbatim quotes from at least two participants, each with a line reference. `scripts/code_counts.py themes` counts participants and segments behind each candidate theme from the coded files. A theme with one participant is labeled a single-case insight: it can appear in the readout, clearly labeled, but not in the headline findings.

Counts are context, not evidence of importance. "Seven of twelve participants" is fine to report; "the top theme" is not a claim thematic analysis supports.

## Disconfirming cases

For every theme, list the participants or passages that cut against it, with locations, in the `disconfirming` column of `analysis/themes.csv`. A theme with no disconfirming cases recorded gets flagged by `code_counts.py themes`. "None found after checking all twelve transcripts" is an acceptable entry; an empty cell isn't.

## What the data can't support

Close every readout with what the study can't claim: prevalence in a wider population, causal claims, segments that weren't sampled. Twelve interviews support patterns of meaning, not market sizes.
