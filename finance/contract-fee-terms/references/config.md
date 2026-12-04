# Configuration

The business fills this in before go-live. The skill refuses to run while
`allowed_folders` is empty or still says `PENDING APPROVAL`.

## Dropbox (read-only)

```yaml
allowed_folders:            # Exact paths the business approved. Subfolders included.
  - PENDING APPROVAL
#  - /Contracts/Signed
#  - /Contracts/Amendments
excluded_subfolders: []     # e.g. /Contracts/Signed/_Drafts
file_types: [pdf, docx, doc]
folders_approved_by: ""     # Who approved the folder list
folders_approved_on: ""     # Date
```

## Ledger

```yaml
ledger_location: ""         # e.g. Google Sheet URL
tabs:
  drafts: Ledger
  change_log: Change Log
  run_log: Run Log
approver: ""                # Name that must appear in Approved By. Pass 1 ignores rows approved by anyone else.
```

## HubSpot

```yaml
portal_id: ""
deal_pipeline: ""           # Pipeline(s) that hold contract deals
property_map: see hubspot-mapping.md
```

## Fee types in normal use

Fill this in from the business's sample contracts. Any fee type that is not listed
here is flagged as `UNUSUAL_FEE_STRUCTURE`.

```yaml
standard_fee_types: [ ]       # e.g. "Referral fee, % of fees billed", "Commission, % of recurring revenue"
standard_bases: [ ]           # e.g. "Fees billed", "Fees collected", "Monthly recurring revenue"
standard_partner_splits: [ ]  # e.g. "50/50", "70/30"
business_lines: [ ]           # The business's official business line names
```

If `standard_fee_types` is empty, flag every fee type as `UNUSUAL_FEE_STRUCTURE`
until the list is filled in.
