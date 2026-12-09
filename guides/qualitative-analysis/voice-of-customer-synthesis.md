# Voice of Customer Synthesis | Weekly Feedback Digests from Tickets, Reviews, and NPS with Claude

**Skill folder:** [`qualitative-analysis/voice-of-customer-synthesis/`](../../qualitative-analysis/voice-of-customer-synthesis/)

Ask Claude to *"write this week's feedback digest from Intercom and the app store exports"* and it codes the period's feedback against a stable taxonomy your team approved, counts unique customers per theme, keeps severity separate from frequency, compares with last period, and writes a digest of top themes, movers, and proposed themes, each with an owner team and two scrubbed quotes.

Feedback analysis is ongoing, not a one-off study, so the categories have to stay put. New patterns go on a proposed list with examples and stay out of the counts until the taxonomy owner approves them, which keeps this week comparable with last week.

---

## What it's used for

- **A weekly or monthly digest.** What moved, how bad it is, who it hits, and which team owns it.
- **Routing feedback to owners.** Every theme has an owner team, so a rise in billing complaints lands with the people who can fix it.
- **Spotting real movers.** A mover is a theme that rose by half and by at least ten, so small numbers don't trigger alarms.
- **One view across sources.** Support conversations, CRM notes, NPS comments, app store reviews, and sales call notes in the same taxonomy.

## At a glance

| | |
|---|---|
| **Area** | [Qualitative analysis](../../qualitative-analysis/) |
| **Works in** | Claude (web, desktop, and Cowork), Claude Code, the Claude API, and other agents that support Agent Skills. Runs well as a scheduled task. |
| **Use it by** | Asking in plain English, such as *"what are customers complaining about this week?"*, or naming the skill |
| **You provide** | Feedback through a connector (Intercom, HubSpot, a Zendesk MCP server) or CSV, XLSX, or JSON exports in `inbox/` |
| **You get** | `outputs/<period>/digest.md`, `counts.csv`, and `proposed_themes.csv` |
| **Tools it uses** | Code execution; connectors when present |
| **Version** | 1.0.0 |

---

## How it works

```mermaid
flowchart TD
    A["Connectors or exports in inbox/"] --> B["voc_digest.py ingest<br/>one items table, personal data masked"]
    B --> C{"First run: you approve the taxonomy<br/>from 90 days, at most 500 items"}
    C --> D["transcript-coder, deductive<br/>codes and severity per item"]
    D --> E["verify_quotes.py"]
    E --> F["voc_digest.py digest<br/>unique customers, severity, segment, vs last period"]
    F --> G["Digest: movers, top themes, proposed themes"]
    G --> H{"Taxonomy owner decides proposed themes"}
```

### First run: the taxonomy

The skill drafts a taxonomy from a random sample of the last 90 days of feedback, up to 500 items, at the level a team can act on ("export failures", not "product issues"). Each theme gets a definition, include and exclude rules, an example, and an owner team. A person approves it before any digest goes out.

### Every period

`voc_digest.py ingest` reads exports and connector pulls, finds the ID, date, text, customer, segment, and channel columns, keeps the period, drops duplicates, masks emails and phone numbers, and hashes email customer IDs. A transcript-coder codes each item against the taxonomy in deductive mode, with a severity (blocking, major, minor, none) and the customer's words as the quote. `voc_digest.py digest` counts unique customers (or tickets, without customer IDs), adds the severity mix and the segment a theme concentrates in, compares with last period's counts, and writes the digest. A typical line:

> export failures, 41 customers (up from 18), mostly blocking, concentrated in the enterprise segment. Owner: Data Platform

If a source has no connector, export it as a CSV each period into `inbox/`. App store reviews and sales call notes usually arrive this way.

### What's in the skill folder

| File | What it holds | When Claude reads it |
|---|---|---|
| `SKILL.md` | First run, every period, scheduling | Every time the skill runs |
| `references/taxonomy-and-digest.md` | Sources, taxonomy, severity, counting, movers, proposed themes, scheduling | First run and every digest |
| `references/study-files.md` | Folder layout and file formats | When writing any file |
| `references/agents/transcript-coder.md` | The coder's steps | Without the plugin's agents |
| `scripts/voc_digest.py` | Ingest, taxonomy sample, digest | Every period |
| `scripts/codebook.py` | Taxonomy versions with owner teams | First run and approvals |
| `scripts/sample.py` | Batches of 200 items | Large periods |
| `scripts/verify_quotes.py` | Quotes verbatim in their item | Before the digest |
| `scripts/qa_common.py` | Shared helpers | Imported by the scripts |

**Built on:** Anthropic's frequency-by-impact framing in its [feedback analysis use case](https://academy.claude.com/use-cases/analyze-patterns-in-user-feedback), and Width.ai's work on topic extraction and opinion summarization for reviews.

---

## Setup

Plan on about 15 minutes, most of it the first taxonomy review.

### 1. Install the skill

**As the plugin (recommended):** in Claude Code, `/plugin marketplace add Width-ai/claude-frameworks` then `/plugin install qualitative-analysis@width-frameworks`. In Claude (Cowork), add the repo as a marketplace under **Customize → Plugins** and install **qualitative-analysis**.

**Skill only:** zip the `qualitative-analysis/voice-of-customer-synthesis` folder and upload it under **Customize → Skills**, copy it into `~/.claude/skills/`, or run `npx skills add Width-ai/claude-frameworks --skill voice-of-customer-synthesis --global`.

### 2. Connect your sources

Connect Intercom or HubSpot in Claude's connectors if you use them. For HubSpot, see [How to Connect Claude to HubSpot](https://www.width.ai/post/how-to-connect-claude-to-hubspot). For sources without a connector, plan a weekly export into `inbox/`.

### 3. Build the taxonomy

Send: *"Set up voice-of-customer-synthesis on this folder. Draft a taxonomy from the last 90 days. The owner is the head of support."* Review the draft, add owner teams, and approve it.

### 4. Schedule it

Ask Claude to run the digest as a weekly scheduled task. Runs with connectors and files saved to your Claude account work remotely; a task that reads local files runs only while your computer is awake and the Claude desktop app is open.

---

## Using it

| Ask for | What you get |
|---|---|
| *"Write this week's feedback digest"* | Movers, top themes with severity and segment, proposed themes, quotes |
| *"What's new that we don't track yet?"* | The proposed themes with counts and examples |
| *"Add 'SSO requests' to the taxonomy, owned by Platform"* | A new taxonomy version, counted from the next period |
| *"How did billing complaints trend this month?"* | Counts per period from the saved counts files |

Tips for better results:

- Keep the taxonomy at the level a team can act on. Ten to twenty-five themes is typical.
- Give every theme an owner team; a digest line without an owner gets ignored.
- Change definitions rarely, and record why. A definition change breaks comparisons with earlier periods.

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Counts say tickets instead of customers | Fewer than 80% of items have a customer ID. Add the account or email column to the export |
| An export was skipped | No text column found. Rename the column to `text` or `body` in the export |
| A theme jumped but isn't a mover | The rise is under ten or under half. That's by design |
| A new pattern isn't in the counts | It's on the proposed list until the taxonomy owner approves it |
| The digest didn't write | An email or phone number survived scrubbing in a quote. Check the quote and the item text |

---

## Further reading from Width.ai

- [Topic Extraction with GPT-3](https://www.width.ai/post/gpt3-topic-extraction): extracting topics from feedback at scale.
- [Opinion Summarization with GPT](https://www.width.ai/post/opinion-summarization-with-gpt): summarizing reviews without losing the minority view.
- [How to Connect Claude to HubSpot](https://www.width.ai/post/how-to-connect-claude-to-hubspot): getting CRM notes and deals into Claude.

Need a feedback pipeline built around your sources and teams? [Talk to Width.ai](https://www.width.ai/contact).
