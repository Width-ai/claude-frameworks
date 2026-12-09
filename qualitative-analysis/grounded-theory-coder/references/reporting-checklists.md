# Reporting: COREQ, SRQR, and the methods draft

Journals often ask for COREQ (Consolidated criteria for reporting qualitative research; Tong, Sainsbury and Craig, 2007) for interview and focus group studies, or SRQR (Standards for reporting qualitative research; O'Brien and colleagues, 2014) for qualitative research more broadly. The skill drafts a checklist table that maps each item to where the manuscript addresses it, and flags the items only the researcher can answer. These summaries paraphrase the checklists' domains; use the published checklist for the exact wording.

## COREQ: 32 items in three domains

| Domain | What it covers | Who answers |
| :--- | :--- | :--- |
| Research team and reflexivity | Who conducted the interviews, their credentials, occupation, gender, experience and training; any relationship with participants before the study, what participants knew about the researcher, and the interviewer's assumptions and interests | Researcher only |
| Study design | Methodological orientation (such as grounded theory); how participants were sampled and approached, how many, how many declined and why; the setting and who else was present; the interview guide, repeat interviews, recording, field notes, duration, data saturation, and whether transcripts were returned to participants | Researcher, with Claude filling counts and dates from the decisions file |
| Analysis and findings | Number of coders, the coding tree, whether themes were derived from the data or decided in advance, software used, participant checking; quotes identified by participant, consistency between data and findings, clarity of major and minor themes | Claude drafts from the audit trail; researcher confirms |

## SRQR: 21 items

| Section | Items (paraphrased) |
| :--- | :--- |
| Title and abstract | Title names the study as qualitative and its approach; the abstract summarizes key elements |
| Introduction | The problem and its significance; the purpose or research question |
| Methods | Qualitative approach and research paradigm; researcher characteristics and reflexivity; context; sampling strategy; ethical approval and consent; data collection methods; instruments and technologies; units of study; data processing (transcription, anonymization, management); data analysis; techniques to enhance trustworthiness |
| Results and findings | Synthesis and interpretation; links to empirical data (quotes, field notes) |
| Discussion | Integration with prior work and contribution; limitations |
| Other | Conflicts of interest; funding |

## The checklist table

Write `outputs/reporting_checklist.md` with columns: item, where addressed (section and page of the manuscript draft, or "not yet"), source in the audit trail (decisions file, codebook change log, agreement results, memo), and owner (researcher or draft). Mark reflexivity, relationships with participants, saturation, and the core category as researcher-only.

## The methods draft

Write `outputs/methods_draft.md`. Every sentence about Claude's role is factual and checkable against the audit trail:

- The model, version, and dates of use (from `analysis/decisions.md`).
- What it did: line-by-line first-pass open coding, codebook change proposals, draft memos, quote checks, exports.
- What people did: reviewed every code, decided every codebook change, built the categories, chose the core category, wrote the memos used in the analysis.
- How its work was checked: the second coding pass (sample size and kappa) if run, the quote verification, the researcher's review.
- Data handling: anonymization before upload, where the name key was kept, the Claude plan used and its data retention, and the ethics approval that covered AI processing.

A typical sentence reads: "Claude (Anthropic) produced first-pass open codes and draft memos; the first author reviewed every code, and a second coding pass on 25% of segments gave a mean kappa of 0.78." Replace the numbers with the study's own. The researcher adds the reflexivity statement; Claude doesn't draft it.
