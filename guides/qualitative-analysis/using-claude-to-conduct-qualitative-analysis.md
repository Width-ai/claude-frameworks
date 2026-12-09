# Using Claude to Conduct Qualitative Analysis | Six Skills and Seven Agents for Interviews, Surveys, Focus Groups, Feedback, and Documents

**Area:** [Qualitative analysis](../../qualitative-analysis/)

Using Claude to conduct qualitative analysis works when Claude does the reading and your method does the analysis. These six skills give Claude a named method for each kind of qualitative data (reflexive thematic analysis for interviews, codebook coding for surveys, the framework method for focus groups, a stable taxonomy for customer feedback, grounded theory for academic studies, and directed content analysis for documents) and seven worker agents that split the reading so coding runs in parallel.

What makes them different from asking Claude for "themes": a researcher approves the codebook before anything is coded at scale, a blind second coder measures agreement before any number is reported, a script checks every quote against the source text before it reaches a readout, and every decision is saved to a file, so the study folder is the audit trail.

---

## What does using Claude to conduct qualitative analysis involve?

Qualitative analysis turns unstructured text (interview transcripts, open-ended survey answers, focus group discussions, support tickets, policies) into findings: themes, coded counts, comparisons across groups, or theory. Done well, it follows a method, keeps a paper trail, and ties every claim to the words that support it.

Claude is strong at the reading-heavy parts: getting through volume, applying definitions the same way on page 400 as on page 1, and finding quotes. It is weak at the meaning-heavy parts, and it can attach a real quote to the wrong participant or polish a messy finding into a neat one. So using Claude to conduct qualitative analysis comes down to three rules:

1. **Give Claude a codebook before you ask it to count anything.** Counts are only as good as the definitions behind them.
2. **Treat its open-ended themes as a first draft, not a finding.** Asked for themes with no method, Claude produces topic summaries, the weakest form of thematic analysis.
3. **Never let a quote reach a readout until it has been matched to the source text.**

The method comes first. Each skill encodes one, and leaves a different decision to you:

| Framework | Use it when | What Claude does | What stays human |
|---|---|---|---|
| Reflexive thematic analysis | You want patterns of meaning across interviews | Familiarizes, codes, gathers quotes, drafts candidate themes | Theme decisions, interpretation, reflexivity |
| Codebook coding | You need counts across hundreds of answers | Applies the codebook to every response, multi-label | The codebook, agreement thresholds |
| Framework method | You have set topics and need to compare groups | Indexes turns and charts the case-by-theme matrix | The framework, reading dissent |
| Grounded theory | You are building theory from the data | Line-by-line codes, constant comparison, memo drafts | Categories, the core category, saturation |
| Directed content analysis | You are comparing documents against defined categories | Codes each section with page references | The coding frame, sample checks |
| Stable taxonomy | You track feedback period after period | Codes each period's items and writes the digest | Approving new themes and definitions |

A topic is not a theme. "Onboarding" is a topic: it says what people talked about. "Users judge the product by the first report they can share with their boss" is a theme: it makes a claim about meaning, and quotes can support or contradict it.

Whatever the framework, four decisions come before any coding: inductive or deductive, semantic or latent, the unit of analysis, and what counts as a theme. The skills ask for them and write them to a decisions file, because every later check depends on them.

## What you can do with it

| Who | What it helps with |
|---|---|
| UX and product researchers | Themes from user interviews with verified quotes; NPS and survey open ends coded and counted with a base |
| Market researchers and insights teams | Focus groups compared side by side without losing the dissent; open ends at scale with agreement measured |
| Customer experience and support leaders | A weekly digest of feedback themes, movers, and severity, each routed to an owner team |
| Academic researchers and PhD students | Grounded theory open and axial coding, draft memos, reliability reporting, and a methods section that discloses AI use |
| Policy analysts, compliance and legal teams | Documents compared on what they commit to, mention, or omit, with page citations |

## The skills

| Skill | Data | What it does | Guide |
|---|---|---|---|
| [interview-thematic-analysis](../../qualitative-analysis/interview-thematic-analysis/) | Interview transcripts | Braun and Clarke's six phases; codebook from three varied transcripts; themes need quotes from at least two participants | [Guide](interview-thematic-analysis.md) |
| [survey-open-end-coder](../../qualitative-analysis/survey-open-end-coder/) | CSV of open ends | 8 to 20 codes from a 10% sample; multi-label coding; kappa on a blind holdout before any percentage | [Guide](survey-open-end-coder.md) |
| [focus-group-framework-matrix](../../qualitative-analysis/focus-group-framework-matrix/) | Group transcripts | Speaker-labeled indexing with stances; each cell labeled consensus, majority, split, or single voice | [Guide](focus-group-framework-matrix.md) |
| [voice-of-customer-synthesis](../../qualitative-analysis/voice-of-customer-synthesis/) | Tickets, reviews, NPS | Stable taxonomy; unique customers per theme; severity separate from frequency; movers and proposed themes | [Guide](voice-of-customer-synthesis.md) |
| [grounded-theory-coder](../../qualitative-analysis/grounded-theory-coder/) | Transcripts, field notes | Open coding in batches of three to five; draft memos; axial coding; QDA exports; methods draft | [Guide](grounded-theory-coder.md) |
| [document-content-analysis](../../qualitative-analysis/document-content-analysis/) | Policies, reports | Commits, mentions, or absent per category, with a page and excerpt; absences confirmed by full-text search | [Guide](document-content-analysis.md) |

Each skill works on its own. Installed as the qualitative-analysis plugin, they also get seven worker agents: transcript-coder, codebook-merger, quote-verifier, second-coder, framework-charter, memo-writer, and doc-chunker-coder. A single uploaded skill runs the same steps one file at a time in the conversation; the plugin runs them in parallel.

## How it works

```mermaid
flowchart LR
    A["Prepare<br/>line numbers, speaker labels,<br/>personal-data flags"] --> B["Code in parallel<br/>one coder agent per file or batch"]
    B --> C["Merge the codebook<br/>changes proposed, not applied"]
    C --> D["Check<br/>second-coder kappa,<br/>quote-verifier"]
    D --> E["Researcher sign-off"]
    A -.-> P1{"You approve<br/>the codebook"}
    C -.-> P2{"You accept<br/>each change"}
    D -.-> P3{"You sign off<br/>the themes"}
```

Every skill follows the same pattern:

| Stage | What happens | Scripts and agents |
|---|---|---|
| Prepare | Lines numbered, speakers labeled, emails, phones, and likely names flagged for a person to approve; the name key kept outside the folder | `prepare_transcripts.py` (or `doc_pages.py` for documents, `voc_digest.py` for feedback) |
| Codebook | Drafted from a varied sample; every code has a definition, include and exclude rules, and an example with its location; saved as a numbered version with a change log | `sample.py`, `codebook.py` |
| Code | One coder per file or batch, each with a clean context, all writing the same CSV columns | transcript-coder, framework-charter, doc-chunker-coder |
| Merge | Proposed new codes, merges, and splits for the researcher to decide; a script applies only what's accepted and lists what to re-code | codebook-merger, `codebook.py apply` |
| Check | A blind second coder on a held-out sample; kappa per code; every quote verified verbatim with its speaker | second-coder, `agreement.py`, quote-verifier, `verify_quotes.py` |
| Report | Findings with verified quotes, counts with a base, Claude's interpretation marked as drafts | `code_counts.py`, `framework_matrix.py`, `voc_digest.py`, `qda_export.py` |

### A worked example (sample data)

These are real outputs of the scripts on the repo's synthetic test data.

**Agreement before counts.** The survey skill's sample compares Claude's coding of ten responses with a human reference:

```
$ python3 scripts/agreement.py examples/survey/human.csv examples/survey/claude.csv
Segments compared: 10   Codes: 5
code                             n_ref n_oth  agree%   kappa
access_delay                         2     3    90.0   0.737
pricing                              2     2   100.0   1.000
setup_friction                       4     4   100.0   1.000
summary_preferred                    3     2    90.0   0.737
templates_valued                     2     2   100.0   1.000
Mean Cohen's kappa across codes: 0.895
Krippendorff's alpha (nominal, pooled): 0.897
Misses: 1   Misfires: 1   Decisions: 50
Band: strong
```

A miss is a code the reference applied and Claude didn't; a misfire is a code Claude applied that the reference didn't. Many misses usually means a definition that's too narrow; many misfires, an exclusion rule that's too weak.

**Quotes checked against the source.** Nine quotes headed for an interview readout, with problems planted on purpose:

```
$ python3 scripts/verify_quotes.py analysis/quotes.csv --transcripts prepared/
Quotes checked: 9   FOUND: 3   FOUND_ELSEWHERE: 1   WRONG_SPEAKER: 1   INTERVIEWER: 1   WRONG_SOURCE: 1   CLOSE: 1   NOT_FOUND: 1
  row 4: FOUND_ELSEWHERE cited P04:L0002 -> P04:L0003  "That's when I decided to bring in my two analysts"
  row 5: WRONG_SOURCE    cited P02:L0005 -> P04:L0005  "getting warehouse credentials took most of the first week"
  row 7: INTERVIEWER     cited P01:L0003 -> P01:L0003  "What happened while you waited?"
  row 8: CLOSE           cited P02:L0002 -> P02:L0002  "I could not tell which permissions the connecter needed"
  row 9: NOT_FOUND       cited P03:L0002  "Adding more seats triples the invoice"
```

The WRONG_SOURCE row is the failure that matters most: a real quote, attributed to the wrong participant.

**Single-case themes kept out of the headline.**

```
$ python3 scripts/code_counts.py themes --themes analysis/themes.csv --coded analysis/coded/
theme                                    participants segments  label
proof_before_team                                   3        4  supported
access_not_setup                                    2        2  supported  (no disconfirming cases recorded)
cost_gate                                           1        1  single-case
Keep out of the headline findings (fewer than two participants): cost_gate
```

## What makes it reliable

- **Codebook gates.** No coding at scale before the researcher approves a recorded codebook version, and `codebook.py latest` stops coders reading an older one.
- **Proposals, not edits.** The codebook-merger proposes; only accepted changes are applied, each dated with a reason.
- **Blind agreement checks.** The second coder sees the unit text and the codebook, never the first labels. No counts until mean kappa reaches 0.70 (or the researcher accepts a lower figure in writing); codes under 0.60 get tightened and re-run.
- **Verified quotes.** Every quote is matched to its cited lines and speaker by script, then read in context by the quote-verifier.
- **Dissent kept visible.** Focus group cells are labeled split when anyone disagreed, with both sides quoted.
- **Absences proven.** A document is called silent on a topic only after a full-text search of every page.
- **Counts with a base.** Percentages of respondents, not of mentions, with small segments called out instead of ranked.
- **Interpretation stays human.** Claude's interpretive sentences are marked as drafts; it never names a core category, claims saturation, or writes the reflexivity statement.
- **Privacy by default.** Personal data is flagged for a person to approve, and the name key never goes in the study folder.

## Getting started

1. **Check consent.** Make sure your consent forms and any ethics approval cover processing by an AI tool, and use the Claude plan your organization requires.
2. **Install the plugin.** In Claude Code: `/plugin marketplace add Width-ai/claude-frameworks`, then `/plugin install qualitative-analysis@width-frameworks`. In Claude (Cowork): add the repo as a marketplace under **Customize → Plugins** and install **qualitative-analysis**. Or install one skill from its guide's Setup section.
3. **Set up a study folder** with `raw/`, `prepared/`, `analysis/`, and `outputs/`. Keep the name key somewhere else.
4. **Run one skill on the folder**, with your research question, and let it stop at the first checkpoint:
   *"Run interview-thematic-analysis on this folder. Research question: why do trial users stop before inviting their team? Inductive, semantic, unit = participant turn. Transcripts are anonymized. Stop after the codebook draft and wait for my edits."*
5. **Pilot it on a study you already coded by hand.** Give the skill the same data and codebook, run `agreement.py` with your coding as the reference, and compare the themes. One study you know well tells you more about a skill than any benchmark.

Past a few dozen transcripts or a few thousand responses, Claude Code is the better surface: it dispatches many coder agents in parallel and works with files in a repository, and git commits after each round make the audit trail reviewable.

## FAQ

### Can Claude do qualitative analysis?

Yes, for the reading-heavy parts: coding transcripts and responses against a codebook, finding and checking quotes, charting cases, and drafting themes and memos. The interpretive parts (deciding what counts as a theme, building theory, reflexivity) stay with the researcher. The skills enforce that split with checkpoints, agreement checks, and quote verification.

### How do you validate AI thematic analysis?

Run a pilot on a study already coded by hand; have a blind second coder code 20 to 30% of segments (or 30 responses or 10% for surveys) and compute kappa; read the disagreements code by code; verify every quote against the source and in context; list disconfirming cases for every theme; keep codebook versions and decisions dated; and disclose the model, what it did, and how it was checked.

### Does Claude replace NVivo, ATLAS.ti, or MAXQDA?

No. It does the first pass faster and exports a REFI-QDA codebook (`.qdc`) and coded segments those tools can import, while the researcher keeps reviewing and recoding in the software they trust.

### Is it safe to upload interview transcripts to Claude?

Check first that consent forms and ethics approval cover processing by an AI tool; if not, the study needs new approval. Anonymize before analysis (the prepare script flags emails, phone numbers, and likely names, and a person confirms each replacement), keep the name key outside the project folder, and match your Claude plan's data handling to what participants agreed to.

### Do I need Claude Code?

No. In Claude (Cowork), the skills work on a folder on your computer and write every file back to it. Claude Code is the better surface for large studies, where many coder agents run in parallel.

### What is the difference between a topic and a theme?

A topic names what people talked about ("pricing"). A theme makes a claim about meaning that quotes can support or contradict ("users delay inviting their team until a report proves the product's value to their boss"). The interview skill tests every candidate theme for this.

## Further reading

- [GPT-4 for Meeting Summarization](https://www.width.ai/post/gpt-4-for-meeting-summarization) and [GPT-4 Dialogue Summarization](https://www.width.ai/post/gpt-4-dialogue-summarization): reading conversations for what was said, and why who said what is the hard part.
- [Topic Extraction with GPT-3](https://www.width.ai/post/gpt3-topic-extraction) and [Opinion Summarization with GPT](https://www.width.ai/post/opinion-summarization-with-gpt): Width.ai's earlier work on feedback and reviews.
- [How to Connect Claude to HubSpot](https://www.width.ai/post/how-to-connect-claude-to-hubspot): bringing CRM notes into the feedback digest.
- Public skills these build on: Anthropic's [knowledge-work-plugins](https://github.com/anthropics/knowledge-work-plugins), [Marazii's qualitative-coding skill](https://github.com/Marazii/research-co-pilot/blob/main/skills/qualitative-coding/SKILL.md), [brycewang-stanford's list of empirical research skills](https://github.com/brycewang-stanford/awesome-agent-skills-for-empirical-research), and [drarunmitra's research skills](https://github.com/drarunmitra/research-skills).

Want these skills and agents built around your codebook, your frameworks, and your data sources, with the pilot and agreement checks built in? [Talk to Width.ai](https://www.width.ai/contact).
