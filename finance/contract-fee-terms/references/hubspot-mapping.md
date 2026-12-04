# HubSpot mapping

The internal property names below are placeholders. Confirm them in the business's
portal under Settings → Properties → Deal properties, and create any that don't
exist, before go-live.

| Ledger column | HubSpot deal property (internal name) | Type |
|---|---|---|
| Fee Type | `fee_type` | Dropdown (values = `standard_fee_types`, plus `Other`) |
| Rate | `fee_rate` | Single-line text (keeps the unit) |
| Basis | `fee_basis` | Single-line text |
| Payment Terms | `fee_payment_terms` | Single-line text |
| Channel Partner | `channel_partner` | Single-line text, or an association to the partner company |
| Partner Split | `partner_split` | Single-line text |
| Business Line | `business_line` | Dropdown |
| Contract File (Dropbox link) | `signed_contract_url` | URL |
| Effective Date of latest version | `contract_version_date` | Date |
| Ledger ID | `fee_terms_ledger_id` | Single-line text |

The skill writes only these properties. Deal stage, amount, owner, close date and
every other property are out of scope.

## Matching a contract to a deal

1. Search companies by the contract's Account legal name, then by any DBA.
2. Look at that company's open deals in `deal_pipeline`.
3. Exactly one candidate: use it.
4. More than one: flag `DEAL_MATCH_AMBIGUOUS` and list the candidates as
   `Deal name (ID)` in Flags. The approver fills in the Deal ID.
5. None: flag `DEAL_NOT_FOUND`. Do not create companies or deals.

For an amendment, use the Deal ID from the base contract's Ledger row and don't search again.
