---
name: voice-of-customer-synthesis
description: >
  Recurring voice-of-customer analysis of support tickets, reviews, NPS comments, and other
  feedback against a stable, owner-approved taxonomy, written up as a period digest of top
  themes, movers, and proposed themes. Use when someone wants to know what customers are
  complaining about or asking for, set up a weekly or monthly feedback digest, analyze
  Intercom, Zendesk, or HubSpot conversations or app store reviews, or track feedback themes
  over time. Counts unique customers or tickets per theme, keeps severity separate from
  frequency, compares with last period, flags movers that rose by half and by at least ten,
  and keeps new patterns out of the counts until the taxonomy owner approves them.
metadata:
  version: "1.0.0"
---

# Voice of customer synthesis

Code each period's feedback against a taxonomy that stays put, and write a digest a product team can act on: what moved, how bad it is, who it hits, and who owns it. New patterns are proposed, not counted, until the taxonomy owner says yes.

Taxonomy, severity, counting rules, and scheduling are in `references/taxonomy-and-digest.md`. File formats are in `references/study-files.md`.

## Before you start

1. **Sources.** Find out where feedback lives. If a connector for it (Intercom, Zendesk, HubSpot) is in the session, use it; if not, ask the user to export a CSV each period into `inbox/`.
2. **Folder.** One folder with `inbox/`, `analysis/`, `outputs/`. Exports in `inbox/` are never edited.
3. **Decisions.** The period (weekly or monthly), the segments to split by, the taxonomy owner, and the owner team for each theme. Write them, the model, and the date to `analysis/decisions.md`.

## First run: the taxonomy (checkpoint)

1. Pull or collect the last 90 days of feedback into `inbox/`, then:
   `python3 scripts/voc_digest.py ingest inbox/ --out analysis/items_all.csv`
2. `python3 scripts/voc_digest.py draft-sample --items analysis/items_all.csv --days 90 --max 500 --out analysis/taxonomy_sample.csv`
3. Read the sample. Draft `analysis/codebook/codebook_v1.csv`: 10 to 25 themes at the level a team can act on, each with a definition, include and exclude rules, an example quote with its item ID, and an `owner_team`.
4. `python3 scripts/codebook.py check analysis/codebook/codebook_v1.csv --require-owner`
5. **Stop.** The taxonomy owner edits and approves it. Record it: `python3 scripts/codebook.py record analysis/codebook/ --by "<owner>" --reason "<why>"`. No digest goes out before this.

## Every period

1. **Collect.** Pull the period's items through the connectors and save them to `inbox/<period>/` as CSV or JSON, or use the exports the user dropped in `inbox/`.
2. **Normalize.** `python3 scripts/voc_digest.py ingest inbox/ --since <start> --until <end> --out analysis/items_<period>.csv`
3. **Code.** Split into batches if there are more than 200 items: `python3 scripts/sample.py batches --responses analysis/items_<period>.csv --size 200 --out-dir analysis/batches_<period>/`. Then dispatch one `transcript-coder` per batch in deductive mode with the taxonomy from `python3 scripts/codebook.py latest analysis/codebook/`, asking it to keep `severity` (blocking, major, minor, none) and to list new patterns in `candidate_codes`. Without agents, follow `references/agents/transcript-coder.md` for each batch. Write `analysis/coded/<period>.csv` (one file, or one per batch merged into it).
4. **Check quotes.** `python3 scripts/verify_quotes.py analysis/coded/<period>.csv --responses analysis/items_<period>.csv --id-col item_id --out analysis/coded/<period>_checked.csv`. Fix or drop quotes that aren't FOUND.
5. **Digest.** `python3 scripts/voc_digest.py digest --coded analysis/coded/<period>.csv --items analysis/items_<period>.csv --taxonomy <latest> --previous outputs/<last period>/counts.csv --period <period> --out outputs/<period>/`
6. **Proposed themes.** Show `outputs/<period>/proposed_themes.csv` to the taxonomy owner. Accepted themes go in a proposals file (`change` add, with `owner_team`) and `python3 scripts/codebook.py apply`; they're counted from the next period.

Read the digest before sending it. Each line should read like: export failures, 41 customers (up from 18), mostly blocking, concentrated in the enterprise segment. Owner: Data Platform. Add a sentence of context only where the quotes support it.

## Scheduling

To run it weekly, set it up as a scheduled task with the steps above and the folder paths. Connector-based runs work remotely; runs that read a local `inbox/` need the user's computer awake with the Claude desktop app open. See `references/taxonomy-and-digest.md`.

## Scripts

| Script | What it does |
| :--- | :--- |
| `scripts/voc_digest.py` | Ingest exports, draft-sample for the taxonomy, period digest with movers and proposed themes |
| `scripts/codebook.py` | Check (owner_team required), latest, record, apply approved themes |
| `scripts/sample.py` | Batches of 200 items for parallel coding |
| `scripts/verify_quotes.py` | Digest quotes verbatim in the item they cite |
| `scripts/qa_common.py` | Shared helpers the scripts import |

## References

- `references/taxonomy-and-digest.md`: sources, taxonomy, severity, counting, movers, proposed themes, personal data, scheduling.
- `references/study-files.md`: folder layout and file formats.
- `references/agents/transcript-coder.md`: the coder's steps, for runs without the plugin's agents.

## Never

- Count a theme the taxonomy owner hasn't approved, or change a definition without recording it.
- Fold severity into frequency, or call a theme urgent from its count alone.
- Flag a mover on a small rise (under ten), or compare against a period counted with a different taxonomy version without saying so.
- Put customer names, emails, phone numbers, or customer IDs in the digest.
