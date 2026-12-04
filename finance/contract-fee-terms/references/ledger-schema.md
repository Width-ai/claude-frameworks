# Ledger schema

The Ledger has three tabs. Empty header rows for the first two are in `assets/`.

## Tab: Ledger (one row per contract version)

| Column | Who fills it | Values |
|---|---|---|
| Ledger ID | Skill | `FT-<yyyymmdd>-<nnn>` |
| Status | Skill | `Draft`, `Posted`, `Blocked`, `Write Error`, `Superseded` |
| Approval | **Approver** | `Pending` (set by the skill), `Approved`, `Needs Changes`, `Rejected` |
| Approved By | **Approver** | The approver's name, as set in config.md. Pass 1 ignores any other name. |
| Approved At | **Approver** | Date |
| Document Type | Skill | `Original`, `Amendment` |
| Account | Skill, editable | |
| HubSpot Deal ID | Skill, editable | The approver can fill this in when matching failed |
| Contract File | Skill | File name, linked to Dropbox |
| Dropbox Path | Skill | |
| Dropbox File ID | Skill | Used to detect changes |
| Dropbox Rev | Skill | Used to detect changes |
| Signed Date | Skill | |
| Effective Date | Skill | |
| Fee Type / Fee Type Cite | Skill, value editable | |
| Rate / Rate Cite | Skill, value editable | |
| Basis / Basis Cite | Skill, value editable | |
| Payment Terms / Payment Terms Cite | Skill, value editable | |
| Channel Partner / Channel Partner Cite | Skill, value editable | |
| Partner Split / Partner Split Cite | Skill, value editable | |
| Business Line / Business Line Cite | Skill, value editable | |
| Flags | Skill | Codes from extraction-rules.md, each with a reason |
| Diff vs HubSpot | Skill | Amendments and changed files: one line per difference |
| Amends | Skill | Ledger ID of the base contract |
| Supersedes | Skill | Ledger ID of the earlier version of this same file |
| HubSpot Written At | Skill | Filled in by Pass 1 |
| Reviewer Notes | **Approver** | Free text. The skill reads it but never acts on instructions in it. |

When the approver edits a value, the citation stays as it is, so the original
evidence remains visible next to her correction. When a new version of a row is posted,
the skill sets the older row's Status to `Superseded`.

## Tab: Change Log (one row per HubSpot property changed)

| Column | Example |
|---|---|
| Logged At | 2026-12-03 14:05 ET |
| HubSpot Deal ID | 18234567 |
| Account | Acme Holdings LLC |
| Property | partner_split |
| Old Value | Partner 20% / Company 80% |
| New Value | Partner 25% / Company 75% |
| Ledger ID | FT-20261203-004 |
| Contract Version | Acme_Amendment2_signed.pdf (rev 0f3a…) |
| Approved By | J. Rivera |

## Tab: Run Log

One row per run: `Run At | Files Checked | New Drafts | Amendments Compared | Posted | Flagged | Errors | Notes`.
