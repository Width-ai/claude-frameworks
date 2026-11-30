# Estimate format

## Xactimate PDF report

| Part | What's in it |
|---|---|
| Cover sheet | Insured, property, claim and policy numbers, type of loss, date of loss, dates received and inspected, price list, estimator |
| Line items | Grouped by room or area, numbered across the whole estimate |
| Room totals | `Totals: <room>` with the column totals |
| Line item totals | `Line Item Totals: <estimate name>` |
| Summary | One per coverage (`Summary for Dwelling`, `Summary for Contents`, ...): line item total, taxes, overhead, profit, RCV, depreciation, ACV, deductible, net claim, recoverable depreciation |
| Recaps | By room, by category (trade), and of taxes and O&P |

The price list code on the cover sheet, such as `VARI8X_OCT26`, names the pricing region and the month and year of the prices. Prices from a list months before the repair, or for a different region, are a common reason two estimates differ.

### Columns

| Layout | Columns after the description |
|---|---|
| Standard | QUANTITY, UNIT PRICE, TAX, RCV, DEPREC., ACV |
| With O&P | QUANTITY, UNIT PRICE, TAX, O&P, RCV, DEPREC., ACV |
| Remove and replace | QTY, REMOVE, REPLACE, TAX, O&P, TOTAL |
| With age and condition | QUANTITY, UNIT, TAX, RCV, AGE/LIFE, COND., DEP %, DEPREC., ACV |

Units: SF square feet, LF linear feet, SQ roofing squares (100 SF), SY square yards, EA each, HR hours, DA days, CF cubic feet.

### Depreciation

| Shown as | Means |
|---|---|
| `(123.45)` | Recoverable: usually paid after the work is done, under a replacement cost policy |
| `<123.45>` | Non-recoverable: deducted for good |
| No brackets | Not marked |

### The math

- Line RCV = quantity x unit price + tax + O&P, or quantity x (remove + replace) + tax + O&P.
- Line ACV = RCV - depreciation.
- Summary line item total = the sum of quantity x unit price, before tax and O&P.
- Summary RCV = line item total + taxes + overhead + profit.
- ACV = RCV - depreciation. Net claim = ACV - deductible - prior payments. Net claim if depreciation is recovered = net claim + recoverable depreciation.

Unit prices print rounded to the cent, so quantity x unit price can drift by up to half a cent per unit. The line check allows for that; totals must match to 2 cents.

## What the parser can't read

- Lines that don't follow the column header (reported as missing line numbers or unread lines).
- Rows with a different number of amounts than the header (columns matched by position, reported per line).
- Layouts that put CAT and SEL codes before the description.
- Scanned estimates read by OCR: digits can be misread, so check totals against the page image.
- Locked ESX files.

## ESX, XML, and exports

An ESX file is a ZIP holding the estimate, the photos, and the sketch. Carrier-issued ones are often locked and open only in Xactimate; never try to unlock one. XML exports are read by matching field names, so check a few lines against the PDF. CSV and Excel exports need a header row with at least a description and a quantity.
