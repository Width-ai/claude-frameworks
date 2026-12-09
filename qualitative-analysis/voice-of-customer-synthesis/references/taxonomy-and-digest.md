# Feedback taxonomy and the period digest

Feedback analysis is ongoing, not a one-off study, so the categories have to stay put. A stable taxonomy makes this week comparable with last week; new patterns wait on a proposed list until the taxonomy owner approves them.

## Sources

| Source | How it arrives |
| :--- | :--- |
| Support conversations and tickets | Intercom or Zendesk connector, or a weekly export |
| CRM notes and deals | HubSpot connector |
| NPS and CSAT open ends | Survey tool export (CSV) |
| App store reviews, sales call notes | Weekly CSV export into `inbox/` |
| Interview files | Prepared transcripts from the interview skill |

When a source has a connector in the session, pull the period's items through it and save them as a CSV or JSON in `inbox/<period>/`, so the run is reproducible from files. When it doesn't, the user exports a CSV each period into `inbox/`. `voc_digest.py ingest` reads both.

`ingest` finds columns by name: an ID (`id`, `ticket_id`, `review_id` ...), a date (`created_at`, `date` ...), the text (`body`, `comment`, `review` ...), a customer (`account_id`, `email` ...), a segment (`plan`, `tier`, `segment` ...), and a channel (else the file name). Emails used as customer IDs are replaced with a stable hash, so customers can be counted without storing who they are, and emails and phone numbers in the text are masked.

## The taxonomy

A codebook (`references/study-files.md`) with two extra columns:

- `owner_team`: the team that can fix it. Every theme has one, so a rise in billing complaints lands with Billing. `codebook.py check --require-owner` enforces it.
- `status`: active, proposed, or retired. Only active themes are counted.

First run: draft it from `voc_digest.py draft-sample` (a random sample of the last 90 days, at most 500 items). Aim for 10 to 25 themes at the level a team can act on: "export failures", not "product issues", and not "CSV export fails on Safari 17".

Only the taxonomy owner approves a new theme or a definition change. Record each change with `codebook.py record` or `codebook.py apply`, so the digest always names the version it counted against.

## Severity, separate from frequency

Every coded item gets a `severity`, judged from the item itself:

| Severity | Meaning |
| :--- | :--- |
| blocking | the customer can't do the job: failed exports, can't log in, data wrong |
| major | the job gets done with real cost: workarounds, delays, double charges |
| minor | an annoyance: slowness, cosmetic issues, wishes |
| none | praise, questions, neutral feedback |

A theme can be frequent and minor, or rare and blocking. The digest reports both and never folds severity into the count.

## Counting

- Count unique customers when at least 80% of items have a customer ID; otherwise count tickets. The digest says which.
- Split by segment, and say "concentrated in the <segment> segment" only when one segment holds at least 60% of the theme's customers (and there are at least five).
- Compare with last period's `counts.csv`. A mover is a theme that rose by half and by at least ten, so small numbers don't trigger alarms. A new theme with ten or more is a mover too.

A digest line reads: export failures, 41 customers (up from 18), mostly blocking, concentrated in the enterprise segment. Owner: Data Platform. Then two quotes.

## Proposed themes

Codes outside the approved taxonomy, and the coder's `candidate_codes`, go to `proposed_themes.csv` with counts and examples. They're listed at the end of the digest and kept out of the counts. The taxonomy owner sets `decision` and `owner_team`; accepted ones are added with a proposals file and `codebook.py apply`, and counted from the next period.

## Personal data

The digest leaves the folder, so quotes are scrubbed (emails, phone numbers, likely names replaced) and the digest isn't written if an email or phone number survives. Customer IDs are never printed in the digest.

## Scheduling

Set the skill as a weekly scheduled task. Runs that pull through connectors and save to the user's Claude account work remotely. A task that reads local files (an `inbox/` folder on the user's computer) runs only while that computer is awake and the Claude desktop app is open. Each run uses the newest recorded taxonomy version and last period's `counts.csv`.
