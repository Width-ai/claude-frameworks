# Review checks

## Math checks

| Check | A mismatch usually means |
|---|---|
| Line RCV = qty x price + tax + O&P | A line was edited by hand, a price was overridden, or the line was misread. Read it on the page |
| Line ACV = RCV - depreciation | The depreciation or ACV column was misread, or edited |
| Room totals | A line belongs to another room, a line was missed by the parser, or the totals were edited |
| Line item totals | The same, for the whole estimate |
| Summary: line item total + taxes + O&P = RCV | An extra charge (such as a labor minimum or a tax type the parser didn't label) sits in the summary. Read the summary page |
| Summary: RCV - depreciation = ACV | Depreciation shown in two parts, or misread |
| Summary: ACV - deductible - prior payments = net claim | A limit, an over-limit amount, or a payment line not read |
| Summary against the lines | The summary covers lines the parser missed, or more than one coverage |
| Line item total = sum of qty x price | If this fails while "printed RCV - tax - O&P" matches, a line's RCV doesn't match its own quantity and price |
| Recap by category = sum of qty x price | Lines missing from the recap or the parse |

Report each mismatch with both amounts and the difference. Don't say which side is right; say what to check.

## Flags

| Flag | What to look at |
|---|---|
| Possible duplicate | Two lines in one room with the same description and quantity. Sometimes intended (two layers, two openings); otherwise a double charge. Check the photos and the scope notes |
| Removal without replacement | A "Remove ..." line with no matching replacement line in that room. Intended when the item isn't being replaced (tear-out only, undamaged item detached, replaced elsewhere); otherwise the replacement may be missing |
| Depreciation on labor or services | Depreciation on lines such as tear-out, haul-off, dumpsters, cleaning, drying equipment, or detach and reset. Whether labor can be depreciated depends on the state and the policy wording; note it for the claim handler |
| Non-recoverable depreciation | Lines in angle brackets. The policy's valuation terms decide whether that's right; list them with the total |
| Depreciation not marked | Depreciation with no brackets, so it's not clear if it's recoverable |
| Zero quantity or RCV | Placeholders, or lines that didn't parse |
| Columns matched by position | Read the line on the page before using its numbers |
| No O&P | No overhead and profit on any line or in the summary. Whether a general contractor is reasonably needed (often discussed when three or more trades are involved) is a judgment for the claim handler and the policy |
| O&P rates | Overhead and profit as a share of the line item total, for information. 10% and 10% is common; other rates aren't wrong by themselves |

## Checks that need a person

The scripts can't do these. Mention the ones that matter for this estimate as "not checked":

- **Quantities against measurements:** wall, ceiling, and floor areas in the room headings and the sketch against paint, drywall, and flooring quantities.
- **Scope against the photos:** each damaged area in the photos has lines; each line has damage in the photos.
- **Price list:** the region and month on the cover sheet against the loss location and the repair date.
- **Matching, code upgrades, and permits:** whether undamaged areas need work for a reasonable match, or code requires upgrades. These depend on the policy and the state.
- **Waste factors:** roofing and flooring quantities usually include waste; compare with the measured area.
- **Labor minimums and small items:** easy to miss in the summary.

## Comparisons

- Put the baseline as A (usually the carrier's estimate) and the other as B.
- "Only in B" items are what B includes that A doesn't: the start of a supplement discussion, or items to question.
- Quantity differences on matched lines usually come from measurements: compare with the sketch.
- Unit price differences on matched lines usually mean different price lists or months, or a price changed by hand.
- Pairs matched with a note (a close description or a different room) need a quick look: the match may be wrong.
