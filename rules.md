# Matching rules

The company's rules for reading and matching invoices, purchase orders and receiving records.
The invoice-processing, po-processing, receipt-processing and three-way-match skills all read
this one file, and their scripts apply exactly what it says. Nothing about units, charges or
vendor names is built into the skills: to change how something is read or matched, change it
here.

How to edit: change values and add or remove table rows. Keep the section headings and column
headings as they are, because the scripts find the tables by them. Lists inside a cell are
separated by commas.

## General

| Setting | Value |
|---|---|
| Numeric dates are written as | month/day/year |
| Vendor name words to ignore | inc, incorporated, llc, co, company, corp, corporation, ltd, limited, lp, llp, the, and |

## Unit names

Every unit written on a document is recorded as its standard unit. A unit that isn't listed is
kept as written and flagged so it can be added here.

| Standard unit | Also written as |
|---|---|
| CS | CASE, CASES, CA, CSE |
| EA | EACH, PC, PCS, PIECE, PIECES, UNIT, UNITS, CT, COUNT |
| LB | LBS, #, POUND, POUNDS |
| KG | KGS, KILO, KILOS, KILOGRAM, KILOGRAMS |
| OZ | OUNCE, OUNCES |
| G | GR, GRAM, GRAMS |
| DZ | DOZ, DOZEN |
| BX | BOX, BOXES |
| GAL | GALS, GALLON, GALLONS |
| QT | QTS, QUART, QUARTS |
| L | LTR, LITER, LITERS, LITRE, LITRES |
| BG | BAG, BAGS |
| PK | PACK, PACKS, PKG |
| BU | BUNCH, BUNCHES |
| PL | PLT, PALLET, PALLETS |
| DR | DRUM, DRUMS |
| TOTE | TOTES |
| RL | ROLL, ROLLS |

## Charge names

Invoice amounts that aren't goods are recorded as charges. The first row whose words appear in
the charge's name or description sets its type; anything else keeps its own name.

| Charge type | Words that mean it |
|---|---|
| fuel_surcharge | fuel |
| freight | freight, delivery, shipping |
| deposit | deposit, pallet, container |
| restocking_fee | restock |
| discount | discount |
| handling | handling |
| minimum_order_fee | minimum |

## Receiving marks

What marks on delivery tickets and packing slips mean. The receipt-processing skill reads
received quantities by these.

| Mark | Meaning |
|---|---|
| Printed quantity crossed out, another number written beside or over it | The written number was received; the printed one was shipped |
| Check mark, "OK" or initials beside a line | Received as printed |
| "Short 2", "-2", "2 short" beside a line | Printed quantity minus 2 received |
| "Refused", "REF", "returned", "damaged, sent back" with a number | That number refused at the door; the rest received |
| Nothing beside a line, ticket signed "received except as noted" | Received as printed |
| Ticket not signed | Record what's printed and send it to review |

## Tolerances

Keep the setting names as they are; change the values. These starting values are strict
placeholders, to be replaced with the company's own policy.

| Setting | Value | What it means |
|---|---|---|
| Price tolerance % | 2 | Billed unit price may be this % over the PO price |
| Price minimum $ | 5.00 | ...and a price difference under this many dollars on the line is ignored |
| Quantity tolerance % | 0 | Billed quantity may be this % over the received quantity |
| Catch weight tolerance % | 3 | Same, for items billed by actual weight |
| Quantity minimum $ | 5.00 | A quantity difference worth less than this is ignored |
| Receipt required | yes | yes: a billed line with no receiving record is held |
| Auto-approve limit $ | 25000 | Invoices above this go to review even when they match |
| Duplicate window days | 45 | Same vendor and same total within this many days is a possible duplicate |

## Charges allowed

| Charge type | Allowed without a PO line up to $ | Allowed when on the PO |
|---|---|---|
| freight | 0 | yes |
| fuel_surcharge | 15.00 | yes |
| deposit | 50.00 | yes |

## Unit conversions

How many of one unit make another. A row with a vendor and item code applies to that item only;
a row without applies to everything. Catch weight "yes" means the item is billed by actual weight
and uses the catch weight tolerance.

| Vendor | Item code | From | To | Factor | Catch weight |
|---|---|---|---|---|---|
|  |  | DZ | EA | 12 | no |
|  |  | LB | OZ | 16 | no |
|  |  | KG | LB | 2.20462 | no |
|  |  | GAL | QT | 4 | no |

## Vendor aliases

The vendor's own wording for an item, mapped to the PO item it means. The three-way-match skill
adds a row here each time a reviewer confirms a pairing, so lines pair automatically next time.

| Vendor | Vendor wording | PO item code | PO description | Confirmed by | Confirmed on |
|---|---|---|---|---|---|
