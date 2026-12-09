# Our Claude Frameworks | Get real value out of your Claude subscription

Open-source Claude skills for the everyday work businesses run on, grouped by industry and type of work. These are the frameworks we use ourselves, packaged so anyone can install them.

Each skill is a folder of instructions and reference files that Claude loads when a request calls for it, so you get the same process and the same quality checks every time instead of re-explaining the job in every chat.

Every skill comes with a guide that explains what it does, how it works, how to install it, how to use it, and how to fix common problems. Every area with more than one skill also has a main guide that ties its skills together.

Built by [Width.ai](https://width.ai). Also see our [Claude marketing skills](https://github.com/Width-ai/claude-marketing-skills) and [n8n workflow templates](https://github.com/Width-ai/n8n-workflows).

## Areas

| Area | What's in it |
|---|---|
| [Insurance](insurance/) | [Claims document automation](guides/insurance/claims-document-automation.md): reading claim files (PDFs, Xactimate estimates, spreadsheets, photos, emails), extracting claim facts with citations, reviewing and comparing estimates, and claim file reviews |
| [Finance](finance/) | Contract fee terms: drafting fee terms from signed contracts with page and clause citations, an approval step, and keeping HubSpot deals matched to the latest signed version |
| [Qualitative analysis](qualitative-analysis/) | [Using Claude to conduct qualitative analysis](guides/qualitative-analysis/using-claude-to-conduct-qualitative-analysis.md): interview thematic analysis, survey and NPS open-end coding, focus group framework matrices, voice-of-customer digests, grounded theory, and document content analysis, with worker agents, codebook checkpoints, agreement checks, and verified quotes. Installs as a plugin |

More areas will be added as their first skills are ready.

## Skills

### Insurance

Start with the main guide, **[Claims Document Automation with Claude](guides/insurance/claims-document-automation.md)**: what claims document automation is, how the four skills work together, a worked example on a sample claim, and how to get started.

- **[claims-document-pipeline](insurance/claims-document-pipeline/)**: Turns a folder of claim documents into a claim workspace. Scripts read PDFs (with OCR for scans and the answers in fillable forms), Xactimate estimates (PDF reports, ESX, XML, CSV, and Excel), spreadsheets such as contents inventories, photos (EXIF date, GPS, duplicates, photos dated before the loss), emails with their attachments, and Word and ZIP files. Every page gets a document class, so mixed packets split into their parts, and the index lists what's locked, unreadable, or worth a look. ([Guide](guides/insurance/claims-document-pipeline.md))
- **[claims-data-extraction](insurance/claims-data-extraction/)**: Extracts claim facts (claim and policy numbers, dates, policy period, limits and deductibles, estimate totals, amounts claimed and paid, parties, and deadlines) with the document, page, and exact quote behind each. A script checks every quote against its page and every fact against the other documents, and reports conflicts, a loss outside the policy period, and amounts that don't add up. ([Guide](guides/insurance/claims-data-extraction.md))
- **[xactimate-estimate-review](insurance/xactimate-estimate-review/)**: Recomputes every line, room total, and coverage summary of an Xactimate or other estimate in code, and flags lines to look at: duplicates, removals with no replacement, depreciation on labor, non-recoverable depreciation, and missing O&P. It also compares two estimates line by line and splits the difference into items only in one estimate, quantity differences, and price differences. ([Guide](guides/insurance/xactimate-estimate-review.md))
- **[claims-file-review](insurance/claims-file-review/)**: Checks a claim file against a checklist for the claim type (property water, fire, wind and hail, theft, auto, injury, liability), builds a dated timeline with a source for every date, and writes a claim file review with a snapshot, conflicts, open questions, and a draft list of information to request. ([Guide](guides/insurance/claims-file-review.md))

### Finance

- **[contract-fee-terms](finance/contract-fee-terms/)**: Reads signed contracts and amendments in approved Dropbox folders, drafts their fee terms (account, fee type, rate and basis, payment terms, channel partner and split, business line) into a Ledger with the page and clause behind each value, and writes them to the HubSpot deal only after a named approver approves. Amendments are compared with HubSpot and every difference is flagged, unusual terms are flagged instead of guessed, every HubSpot change is logged, and a script scores accuracy against hand-entered terms. ([Guide](guides/finance/contract-fee-terms.md))

### Qualitative analysis

Start with the main guide, **[Using Claude to Conduct Qualitative Analysis](guides/qualitative-analysis/using-claude-to-conduct-qualitative-analysis.md)**: which method each skill follows, how the skills and agents split the work, a worked example with real script output, and how to validate the results. The area installs as a plugin with seven worker agents ([how](#as-a-plugin-claude-code-and-cowork)).

- **[interview-thematic-analysis](qualitative-analysis/interview-thematic-analysis/)**: Reflexive thematic analysis of interview transcripts (Braun and Clarke). Asks the four analytic decisions, flags personal data for anonymization, drafts a versioned codebook from three varied transcripts for the researcher to edit, codes every transcript in parallel, proposes codebook changes without applying them, and requires every theme to have verbatim quotes from at least two participants, checked by script. ([Guide](guides/qualitative-analysis/interview-thematic-analysis.md))
- **[survey-open-end-coder](qualitative-analysis/survey-open-end-coder/)**: Codes open-ended survey and NPS responses at scale. Drafts 8 to 20 codes from a 10% sample, codes every response multi-label with a confidence flag, measures Cohen's kappa per code on a blind holdout, and reports percentages of respondents with the base only after agreement passes. ([Guide](guides/qualitative-analysis/survey-open-end-coder.md))
- **[focus-group-framework-matrix](qualitative-analysis/focus-group-framework-matrix/)**: The framework method for focus groups (Ritchie and Spencer). Confirms speaker labels, indexes every turn with a stance, and charts a group-by-theme matrix where each cell is labeled consensus, majority, split, or single voice, with dissent charted and dominant speakers flagged. ([Guide](guides/qualitative-analysis/focus-group-framework-matrix.md))
- **[voice-of-customer-synthesis](qualitative-analysis/voice-of-customer-synthesis/)**: Codes each period's tickets, reviews, and NPS comments against an owner-approved taxonomy and writes a digest of top themes, movers, and proposed themes, counting unique customers and keeping severity separate from frequency. Runs as a scheduled task. ([Guide](guides/qualitative-analysis/voice-of-customer-synthesis.md))
- **[grounded-theory-coder](qualitative-analysis/grounded-theory-coder/)**: Grounded theory for academic studies: line-by-line open coding in batches of three to five transcripts, draft memos, axial coding into categories with properties and dimensions, an optional reliability check, REFI-QDA exports for NVivo, ATLAS.ti, and MAXQDA, and a methods draft that discloses how Claude was used. ([Guide](guides/qualitative-analysis/grounded-theory-coder.md))
- **[document-content-analysis](qualitative-analysis/document-content-analysis/)**: Directed content analysis of policies, reports, and field notes (Hsieh and Shannon). Converts documents to pages with OCR for scans, codes each section as commits, mentions, or absent with a page and verbatim excerpt, confirms every absence with a full-text search, and builds a cross-document comparison table. ([Guide](guides/qualitative-analysis/document-content-analysis.md))

## How the repo is organized

```
claude-frameworks/
├── .claude-plugin/
│   └── marketplace.json        lists the areas that install as Claude Code and Cowork plugins
├── <area>/                     one folder per area, such as insurance
│   ├── README.md               what the area covers, and its skills
│   ├── <skill-name>/           one folder per skill, ready to install as-is
│   │   ├── SKILL.md            the instructions Claude follows
│   │   └── references/         detail Claude reads only when a step needs it
│   ├── agents/                 worker agents, in areas that are also plugins
│   └── .claude-plugin/         plugin.json, in areas that are also plugins
├── guides/
│   └── <area>/
│       ├── <main-keyword>.md   the main guide: how the area's skills work together
│       └── <skill-name>.md     the guide for that skill
├── templates/                  starting points for new skills and guides
├── scripts/validate.py         checks names, metadata, guides, shared code, and the indexes
└── scripts/sync_shared.py      copies shared code and references into every skill that bundles them
```

Skill folders hold only what Claude needs, so you can install one exactly as it is. Guides live in `guides/` for people to read.

## Installing a skill

### Claude (web and desktop apps)

1. Download this repo (**Code → Download ZIP**) and unzip it.
2. Zip the skill's folder on its own, for example `insurance/<skill-name>`. On a Mac, right-click the folder and choose **Compress**. The zip must contain the folder, and the folder name must match the skill name.
3. In Claude, go to **Customize → Skills**, click **+**, then **Create skill → Upload a skill**, and upload the zip.
4. Make sure code execution is on: **Settings → Capabilities** on Free, Pro, and Max plans, or **Organization settings → Skills** on Team and Enterprise plans.

Skills you upload are private to your account until you share them. Skills turned on in your Claude settings also load in Claude Code when you sign in with the same account.

### As a plugin (Claude Code and Cowork)

Areas with worker agents, such as [qualitative analysis](qualitative-analysis/), also install as plugins. The plugin brings every skill in the area plus its agents, so work like coding transcripts runs in parallel.

In Claude Code:

```
/plugin marketplace add Width-ai/claude-frameworks
/plugin install qualitative-analysis@width-frameworks
```

In Claude (Cowork), go to **Customize → Plugins**, add `Width-ai/claude-frameworks` as a marketplace, and install the plugin.

### Claude Code

Copy the skill folder into `~/.claude/skills/` to use it in every project, or into `.claude/skills/` inside a project to share it with everyone who works on that project:

```bash
git clone https://github.com/Width-ai/claude-frameworks.git
cp -R claude-frameworks/<area>/<skill-name> ~/.claude/skills/
```

### Skills CLI (Claude Code, Codex, Cursor, and other agents)

```bash
# See every skill in the repo
npx skills add Width-ai/claude-frameworks --list

# Install one skill for all your projects
npx skills add Width-ai/claude-frameworks --skill <skill-name> --global
```

Leave off `--global` to install into the current project only.

### Claude API

Upload the skill folder through the Skills API (`/v1/skills`), then pass its `skill_id` in the `container` parameter along with the code execution tool. See Anthropic's [Agent Skills docs](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview).

## About Width.ai

Width.ai builds custom AI agents and automation for businesses, and is a member of the Claude Partner Network. Need a skill built around your own process? [Talk to us](https://width.ai).

## FAQ

### How to add these skills to Claude

Each skill in this repo is a folder you install on its own:

- **Claude (web and desktop apps):** zip the skill's folder, then go to **Customize → Skills**, click **+**, choose **Create skill → Upload a skill**, and upload the zip. Code execution needs to be on in **Settings → Capabilities**.
- **Claude Code:** copy the folder into `~/.claude/skills/` to use it in every project, or into `.claude/skills/` in one project.
- **Any agent that supports skills:** run `npx skills add Width-ai/claude-frameworks --skill <skill-name> --global`.

Once a skill is installed, Claude uses it automatically when a request matches what it does. You can also ask for it by name. See [Installing a skill](#installing-a-skill) for every option, including the Claude API.

### How can Claude automate insurance claims documents?

The insurance skills in this repo cover claims document automation from intake to review:

- **Ingest and classify:** claims-document-pipeline reads every file in a claim (scanned PDFs, Xactimate estimates, spreadsheets, photos, emails) and classifies every page, so a packet of mixed documents splits into its parts.
- **Extract and validate:** claims-data-extraction pulls the claim facts with a page and quote for each, and checks them against the pages and each other. xactimate-estimate-review recomputes every estimate total.
- **Review:** claims-file-review lists missing documents, builds the timeline, and drafts the requests.

Every number comes from code, every fact cites its page, and decisions on coverage, liability, and value stay with the claim handler.

### How can Claude help with qualitative analysis?

The qualitative analysis skills give Claude a named method for each kind of data: reflexive thematic analysis for interviews, codebook coding for surveys, the framework method for focus groups, a stable taxonomy for customer feedback, grounded theory for academic studies, and directed content analysis for documents. Claude does the reading (coding every file against an approved codebook, finding quotes, charting cases), and the researcher approves the codebook, decides every change, and signs off on the themes. A blind second coder measures agreement before any count is reported, and a script checks every quote against the source. See [Using Claude to Conduct Qualitative Analysis](guides/qualitative-analysis/using-claude-to-conduct-qualitative-analysis.md).

### What is a Claude skill?

A skill is a folder that teaches Claude one job: a `SKILL.md` file with the steps to follow, plus optional reference files and scripts. Claude reads a short description of each installed skill and loads the full instructions only when a request matches, so installing many skills doesn't crowd out your chats. Compared with pasting a long prompt every time, a skill gives you:

- **The same process every time:** the rules and checks are written down once, so results don't depend on how you phrase each request.
- **Detail on demand:** long rules and examples sit in reference files that Claude reads only when a step needs them.
- **Exact numbers:** scripts handle the parts that need to be exact, such as totals, dates, and comparisons, instead of Claude estimating them.
