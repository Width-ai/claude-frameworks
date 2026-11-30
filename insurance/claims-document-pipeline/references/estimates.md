# Estimates: formats and how they're read

Most property estimates in the US are written in Xactimate (Verisk). Others come from Symbility and CoreLogic, contractors' own software, or spreadsheets, and auto estimates come from CCC, Mitchell, and Audatex. The parser in `estimate_parser.py` reads Xactimate's PDF report layout closely and other layouts on a best-effort basis.

## The Xactimate PDF report

| Part | What's in it |
|---|---|
| Cover sheet | Insured, property, claim number, policy number, type of loss, date of loss, dates received and inspected, price list (such as `VARI8X_OCT26`: region, version, month, year), estimator |
| Line items | Grouped by room or area under a heading (often with "Height:" and room dimensions), numbered across the whole estimate |
| Room totals | `Totals: Kitchen` followed by the column totals |
| Line item totals | `Line Item Totals: <estimate name>` for the whole estimate |
| Summary | One per coverage, such as `Summary for Dwelling`: line item total, material sales tax, overhead, profit, replacement cost value, less depreciation, actual cash value, less deductible, net claim, total recoverable depreciation, net claim if depreciation is recovered |
| Recaps | Recap by room, recap by category (trade), recap of taxes and O&P |

### Line item columns

The column header row tells the parser which numbers are which. Common layouts:

| Layout | Columns after the description |
|---|---|
| Standard | QUANTITY, UNIT PRICE, TAX, RCV, DEPREC., ACV |
| With O&P | QUANTITY, UNIT PRICE, TAX, O&P, RCV, DEPREC., ACV |
| Remove and replace | QTY, REMOVE, REPLACE, TAX, O&P, TOTAL |
| With age and condition | QUANTITY, UNIT, TAX, RCV, AGE/LIFE, COND., DEP %, DEPREC., ACV |

A row reads: the line number and description, then the quantity with its unit (SF square feet, LF linear feet, SQ roofing squares of 100 SF, SY square yards, EA each, HR hours, DA days, and others), then the amounts. Long descriptions wrap onto the next line.

### Depreciation marks

| Shown as | Means |
|---|---|
| `(123.45)` | Recoverable depreciation: usually paid once the work is done, under a replacement cost policy |
| `<123.45>` | Non-recoverable depreciation: deducted for good |
| No brackets | Not marked; the parser records it as `unmarked` |

### The math in an Xactimate estimate

- Line RCV = quantity x unit price + tax + O&P (or quantity x (remove + replace) + tax + O&P). Unit prices print rounded to the cent, so the product can be off by up to half a cent per unit.
- Line ACV = RCV - depreciation.
- Line item total (summary) = the sum of quantity x unit price over all lines, before tax and O&P.
- RCV (summary) = line item total + taxes + overhead + profit.
- ACV = RCV - depreciation. Net claim = ACV - deductible - prior payments. Net claim if depreciation is recovered = net claim + recoverable depreciation.

## What the parser reads, and its limits

- **Rooms** come from the heading before each column header row, `CONTINUED - <room>` lines, and `Totals: <room>` lines.
- **Notes** under a line item go to its `notes`. A wrapped description is joined when the next line starts in lowercase or the description ends mid-phrase.
- **Repeated page headers and footers** (on half the pages or more) are skipped.
- **Missing line numbers** in the sequence mean lines it couldn't read; they're listed in `missing_line_numbers`, and lines that look like items but didn't parse are in `unparsed_lines` with their page.
- **Columns matched by position** (`column_fit: guessed`) happen when a row has a different count of amounts than the header. Check those against the page.
- **OCR text** from scanned estimates parses less reliably: digits can be misread and columns can merge. Check totals against the page image.
- **Layouts with CAT and SEL codes before the description** (some XactAnalysis reports) aren't parsed. Ask for the standard estimate report.

To fix a line by hand, read it on the page and either correct `estimates/<doc>.json` (keep the page number) or report the line in your summary as read by eye.

## ESX files

An ESX file is Xactimate's project file: a ZIP archive holding the estimate (in a member named like `XACTDOC.ZIPXML`), photos (`1.JPG`, `2.JPG`, ...), and the sketch. Carrier-issued ESX files are often locked so they open only in Xactimate. The pipeline copies the photos out and reads the estimate only when it's plain or compressed XML. A locked file is reported as locked. Never try to unlock it; ask for the PDF estimate report or an XML export instead.

## XML, CSV, and Excel exports

XML is read by matching element and attribute names (description, quantity, unit, price, tax, O&P, RCV, depreciation, ACV, category, selector), so check a few lines against the PDF. CSV and Excel exports need a header row naming at least a description and a quantity; rooms come from a room, area, or group column when there is one.
