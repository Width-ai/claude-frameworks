# The framework method for focus groups

Ritchie and Spencer's framework method charts every case against a set of themes in a matrix, so cases and groups can be compared side by side. It suits focus groups, where the question is usually comparative (how did group 2 differ from group 3?) and where people respond to each other.

## Why focus groups need their own skill

A model summarizing a room tends to report consensus that wasn't there. One confident speaker, three quiet nods, and a summary says "the group felt the annual plan was risky." The framework method, with speaker labels on every charted point, keeps who said what and who disagreed.

## Stages and who does what

| Stage | Claude | Researcher |
| :--- | :--- | :--- |
| Transcription and labels | Numbers lines, labels speakers S1, S2 ... per group, flags personal data | Confirms every speaker label before indexing |
| Familiarization | Reads every group; notes first impressions per group, marked as impressions | Reads at least one group in full |
| Identifying the framework | Drafts themes from the discussion guide plus anything new that recurs | Approves the framework |
| Indexing | Tags every participant turn to the framework, with a stance | Spot-checks the index |
| Charting | Fills each group-by-theme cell with a summary, quotes, and an agreement label | Reads every split and single-voice cell |
| Mapping and interpretation | Drafts cross-group patterns, marked as drafts | Interprets |

## Speaker labels come first

One merged speaker breaks every count: a "consensus" of three might be one person talking three times. Before indexing:

- `prepare_transcripts.py prepare raw/ --group --prefix FG` labels participants S1, S2 ... within each group and the moderator `INT`.
- `prepare_transcripts.py stats` lists each group's speakers and line counts. Compare with the session sheet: the number of participants, and who spoke most.
- Lines labeled `UNKNOWN` (no speaker prefix in the transcript) get fixed with the researcher before indexing.

If participant attributes matter (role, plan, region), keep them in a separate table keyed by group and speaker label, never in the transcript.

## The framework

The framework is a codebook of themes (`references/study-files.md`): code, definition, include, exclude, example quote and location. Start from the discussion guide's topics, then add themes that recur across groups. Keep it to the themes the research question needs; eight to twelve is typical.

## Index mode

Every participant turn is tagged to zero or more themes, with a stance relative to what was said before on that theme in that group:

| Stance | Meaning |
| :--- | :--- |
| adds | raises the theme or adds a new point |
| agrees | supports a point someone already made |
| disagrees | contradicts or pushes back on a point |
| questions | doubts or asks about a point without contradicting it |

When people take sides, each side gets a short `position` label, used the same way for everyone on that side.

## Cell labels

`framework_matrix.py cells` computes a label for every group-by-theme cell from the index:

| Label | Rule |
| :--- | :--- |
| single voice | one participant spoke to the theme |
| split | someone disagreed, or participants hold more than one position |
| majority | no one disagreed, and those still questioning the view are outnumbered |
| consensus | two or more participants, and every turn agrees or adds |

It also flags a speaker who made more than half the turns on a theme (three turns or more), and notes when fewer than half the group spoke to it. A charter can override a label only with a written reason.

Dissent is charted, not summarized away. A cell where three found the annual plan risky and one called it the only plan worth buying is split, with both sides' quotes and speaker labels in the cell. Without the labels, the summary would have said the group found annual pricing risky.

## Reporting

- Report by theme across groups, then by group where groups differ. Say how many participants spoke to a point, not "the group felt."
- Quote with group and speaker label (`FG02 S3`), never a guessed identity.
- Separate what individuals said from what the group agreed on. "Two of six raised X; no one disagreed" is different from "the group agreed X."
- The split and single-voice cells are where the useful disagreement usually lives. Read them before writing the summary.
- Don't count focus group mentions as if they were survey percentages. The unit is the group discussion, and talk is shaped by who spoke first.
