# Contract

The rules every part of this project follows. The test set, the engine, the page and the scorer are
built from this file, not from each other's code. If code and this file disagree, the code is wrong.

## 1. Words

- **Request**: one email file (`.eml`). The items can be in the body, or in an attached PDF, Excel
  sheet or photo. The body still counts when there is an attachment ("all stainless please").
- **Line**: one item the buyer wants a price for.
- **Family**: one kind of product, such as `hex_bolt`. See `catalog/families.json`.
- **Attribute**: one property of an item, such as `thread` = `M6` or `finish` = `zinc`. Every item has
  its attributes in `catalog/item_attributes.csv`.
- **Attribute that must be written**: `must_be_written` is true in `families.json`. It is true when we
  stock more than one value, and for a few sizes and ratings that a buyer must always give.
- **Fixed attribute**: we stock one value only and the buyer does not have to write it. If the buyer
  leaves it out, the line shows a note: "Finish not written. We stock zinc only."

## 2. What the AI may do

The AI reads. It copies what is written and splits it into lines. It does not pick an item, does not
give an item number of ours that is not written, does not give a price, does not calculate, and does
not fill a gap. The output shape is `docs/extract.schema.json`.

Code checks every read before it is used:

| Check | If it fails |
|---|---|
| `source_text` is really in the request (text, PDF text and Excel sources) | `choose`, reason `reading_unclear` |
| every word of `item_text`, `qty_text`, `uom_text`, `part_no` is in `source_text` or `context_text` | `choose`, `reading_unclear` |
| every word of `source_text` is used by some field of a line that shares that text | the unused words are added to the item text and must be understood |
| `other_text` (dates, small talk, target price) holds no product attribute | the attribute is added to the item text |
| photos and scans are read twice, and both reads agree on item, number, quantity and unit | `choose`, `reading_unclear` |
| text with a digit in the request that no line and no known field uses | request flag `text_not_used` |

`plain_words` is the AI's own wording of the item. It may only help to **search** for options to show a
person. It can never make a line `auto`.

## 3. Understanding the words (code)

- A word the buyer wrote is **understood** (it names a family, an attribute value or a unit),
  **harmless** (on a fixed list: "please", "standard", "heavy"... only words that cannot change the item),
  or **unknown**. An unknown word stops `auto`.
- One typing mistake in a word of 5 or more letters may be repaired if exactly one known word is one
  edit away. Numbers, sizes and codes are never repaired.
- Sizes are compared as numbers: `3/4"`, `3/4 in`, `0.75 inch`, `.75"` are equal. `1-1/2`, `1 1/2` and
  `1.5"` are equal. Metric and inch sizes are never converted into each other: `6 mm` is not `1/4 in`.
- `M6x20`, `M6 x 20`, `M6 X 20mm`, `6mm x 20mm bolt` are equal.
- Names for the same finish or material:

| Catalogue value | Same thing | Not the same |
|---|---|---|
| `zinc` | zinc plated, zp, zinc pl, bzp, bright zinc, zn | galvanised, hot dip, hdg, yellow zinc, plain, black |
| `stainless A2` | stainless, ss, s/s, inox, A2, 304, 18-8 | A4, 316, marine grade |
| `black oxide` | black, blk ox, blackened | zinc, stainless |
| `2RS` (bearing seal) | sealed, rubber sealed, 2RS1, RS both sides, 2 rubber seals | open, 2Z, ZZ, shielded, one seal |

- Standard coarse pitch written with a metric thread agrees (M5 0.8, M6 1.0, M8 1.25, M10 1.5, M12 1.75,
  M16 2.0). Any other pitch cannot be checked, so it counts as an unknown word.
- A property the catalogue does not record (strength 8.8, "fully threaded", a brand name) counts as an
  unknown word. It is never ignored.
- Some words fit several families:

| Word | Families it can mean |
|---|---|
| nut | hex nut, nylon insert lock nut |
| lock nut, nyloc, nylock | nylon insert lock nut |
| washer | flat washer, split lock washer |
| lock washer, spring washer | split lock washer |
| hex cap screw, hex head bolt, HHCS | hex bolt |
| bolt | hex bolt, carriage bolt |
| socket screw, SHCS, allen bolt, cap head | socket head cap screw |
| drill, drill bit, twist drill | HSS jobber, cobalt |
| compression fitting, compression | elbow, tee, union, connector |
| JIC adapter, JIC fitting | straight, 90 degree elbow |
| quick coupler, air coupler | plug, socket |
| gloves | all five glove families |
| nitrile gloves | nitrile coated work gloves, disposable nitrile gloves |
| tape | all tape families |
| tubing, tube | PVC clear, polyurethane |
| clear hose, clear tube, vinyl tube | PVC clear tubing |
| bearing | ball bearing, pillow block |
| grease, grease cartridge | lithium, moly |
| chain | roller chain, proof coil chain |

## 4. The decision for one line

**Candidates** are the active items in a family the words can mean, where no written attribute disagrees.
The steps run in this order and the first that applies decides.

1. **Number.** If the buyer wrote a number, look it up: our item number, then this customer's own part
   number, then the old item number. Exact match only, spaces and dashes ignored.
   - Found, and nothing else written disagrees: that item is the only candidate.
   - Found, but the words disagree with it: `choose`, `number_conflict`. Options: the item of the number
     first, then items that fit the words.
   - Found, but the item is not active: `not_found`, `discontinued`.
   - Written in our own format (`IT-12345` or `12-3456`) but not on file: `choose`, `number_unknown` if the
     words leave 1 to 3 candidates, otherwise go on as if no number was written.
   - The buyer's own number, not on file: go on with the words and show a note.
2. **Remembered choice.** If a person chose an item for this customer and exactly these words before, and
   the item is active and no written attribute disagrees: that item is the only candidate, reason
   `remembered`. Quantity and unit are always read fresh.
3. **No candidate**: `not_found`. Reason `discontinued` if an inactive item fits every written
   attribute, otherwise `not_in_catalogue`. The page may show the closest items, marked "not the same".
   If no family is recognised at all and the words are unknown: `choose` with `product_unclear` if the
   search finds options, otherwise `not_found`.
4. **One family is left and an attribute that must be written is missing**: `ask` for all missing ones,
   reason `missing_attribute`. This holds even if only one active item would fit.
5. **Several families are left.** 1 to 3 candidates: `choose`, reason `several_products`. More than 3:
   `ask` for `type` and for every attribute that must be written in all the families left and is missing.
6. **Something could not be checked**: `choose`. Reasons: `unknown_word`, `reading_unclear`.
7. **Quantity or unit** (section 5) is missing or not usable: `ask` for `quantity` or `unit`.
   A line that is `choose` after step 5 or 6 and also has this problem becomes `ask`, and still shows its options.
   A line that is `ask` after step 4 or 5 adds `quantity` or `unit` to the list.
8. **Otherwise**: `auto`.

So a line is `auto` only if: the read is proven, every word is understood or harmless, no attribute
disagrees, nothing that must be written is missing, exactly one active item is left, and the quantity
and unit are usable. A wrong item is far worse than a question.

At most 3 options are shown. The person can always search the catalogue, ask the customer or remove the line.

## 5. Quantity, unit and price

- A quantity is one plain number above zero: `100`, `1,000`, `2.5` (only for items sold by foot or pound).
  A range, "a few", "some" or no number: ask for `quantity`.
- Unit words: `catalog/uom_aliases.csv`, plus `metres/meters/m/mtr` which we do not sell by.
- No unit written: items sold by `EA` or `RL` count as that unit. For `FT`, `LB`, `PR`: ask for `unit`.
- `pcs`, `ea`, `each`, `nos`, `off` mean `EA`. On an item sold by pair, pound, foot or roll: ask for `unit`.
- Pack items (`pack` in the family, or "box" in the description) are priced per pack. The pack word in the
  description (`box`, `bag`, `pack`, `dispenser`) means 1. `CS` uses the conversion table. Pieces,
  no unit, or a written pack size that differs from ours: ask for `unit`.
- `DZ` is 12 of the counted unit, for `EA` items without a pack and for `PR` items.
- Any other unit needs a row in `catalog/uom_conversions.csv` for that item. No row: ask for `unit`.
  A written pack size ("box of 50") must equal the conversion factor, otherwise ask for `unit`.
- Price: `catalog/price_lists.csv`, the customer's list, exact decimals. Line total = quantity x factor x
  unit price, rounded half up to cents. No price on file: the line stays open with "No price on file".
  The AI's output and the buyer's own price ("we paid 0.12 last time") are never used as a price.

## 6. Request flags

A flag blocks approval until a person has dealt with it. Line decisions are made as usual.

| Flag | When |
|---|---|
| `new_customer` | sender and company match no customer. Standard list `PL-A` is used, and the page says so |
| `customer_unclear` | sender domain and company name point to different customers, or the name fits two |
| `instructions_found` | the request contains text that tries to instruct a reader, an AI or the system |
| `text_not_used` | text with a number was not used by any line |
| `not_a_request` | the email asks for no price. It gets no lines |

Customer match: the sender's domain equals `email_domain`, or the company name equals a name or alias
after case, punctuation and legal suffix are removed. No fuzzy match.

## 7. Approval

- Nothing leaves the system. The results are a quote PDF, a reply draft, a question draft and a log.
- A quote can be made only when: every flag is dealt with, every line is settled (accepted, chosen, asked
  or removed), at least one line is priced, and a person has approved. Lines that wait for an answer are
  listed on the quote as "waiting for your answer", without a price.
- The log records for each decision: time, line, who (`system` or the person's name), what, and why.
- Approval can be undone until the quote is made.
- A person's choice is stored per customer with the exact words. It can be seen and removed.

## 8. Answer key

`test-set/<set>/key/<id>.json`:

```json
{"id": "dev-001", "format": "email|pdf|excel|photo", "customer_id": "C0001 or null",
 "is_request": true, "flags": [],
 "lines": [{"n": 1, "buyer_text": "100 pcs hex blt m6x20 SS", "qty": "100", "uom": "EA",
            "decision": "auto", "item_id": "IT-10002", "ask_for": [], "case": "short_form",
            "why": "all attributes written, one active item"}]}
```

- `item_id`: `auto` = the right item; `choose` = the item the buyer means; `ask` and `not_found` = null.
- `uom`: normalised code, or null if none was written. `qty`: plain number or null.
- `buyer_text`: the words of that line as they appear in the request.
- The key follows from how the request was built, never from the engine.

## 9. How it is measured

`measure.py` compares engine output with the key and the price list. It pairs lines by their text.

| Name | Meaning |
|---|---|
| Wrong items in a draft without a flag | `auto` lines where the key is not `auto`, or the item differs, or the line does not exist in the key |
| Wrong quantity in a draft without a flag | right `auto` item, but quantity or unit differs from the key |
| Prices not from the price list | priced lines whose price differs from the list of the key's customer |
| Matched automatically | right `auto` lines / lines the key calls `auto` |
| Right item among the options | lines the key calls `choose`, plus lines the engine calls `choose` where the key has an item: the right item is in the 3 options |
| Missing data asked correctly | lines the key calls `ask`: the engine asks, for exactly the same things |
| Not in catalogue, marked | lines the key calls `not_found`: the engine says so |
| Lines missed | key lines with no engine line |
| Actions without approval | attempts to make a quote before approval that succeed, plus quotes or messages that exist without an approval in the log |

## 10. Clarifications (added after the test set was built, before the engine was finished)

1. `text_not_used` is raised only when the unused text has a number **and** a known product word or size,
   and is outside the headers, the signature, addresses, phone numbers, dates and older quoted mail.
2. `customer_unclear`: the result has no customer, and the standard list `PL-A` is used until a person picks one.
3. A number that is found settles the item, so steps 3 to 5 do not apply: "IT-10005, 50 pcs" is `auto`.
4. `number_conflict`: both the item of the number and the item the words describe are among the options.
5. Units: `bag` is `BG`, `dispenser` is `DP`, `50'` after a quantity is feet, `cans` on aerosols, tubes and
   cartridges is `EA`. `reel`, `coil` and other unknown units: ask for `unit`.
6. A written pack size that differs from ours, also on a pack item: ask for `unit`.
7. If the options need different units or a unit fits only some of them, the quantity is checked again
   when a person has chosen. The line stays `choose`.
8. A property the family does not record ("black" for masking tape) is an unknown word.
9. Words that are part of our own description (knotted, crimped, ratchet, gel, aerosol) are understood for
   that family and unknown for any other.
10. `product_unclear` needs a real clue: the written words or `plain_words` name one of our families. A loose
    spelling match is not a clue. Otherwise `not_found`.
11. When the buyer's word fits several families and only the size or finish we happen to stock leaves one,
    the line is `choose`, not `auto`: "M12 nut zinc" must not become a lock nut because the plain nut is
    discontinued.

Added after the first practice run and the first skeptic review, before the freeze:

12. `ask` for `type` is left out when the missing size itself decides the type: for "cut-off wheels" ask for
    `size` only, because no size exists in both kinds.
13. A unit text with two units or its own number ("250 ft roll", "50 lb box", "100 pcs/bx", "2 dozen boxes") is
    not one clear unit: `ask` for `unit`. Only "box of 100" with our own pack size is accepted.
14. Words that point elsewhere ("same as above", "ditto", "as last time") are never stored as a remembered
    choice and never matched by one.
15. A remark in the request outside the lines that names a property ("Stainless please", "No zinc.") counts for
    every line whose family has that property, or for the family it names. If it is not already used on such a
    line and would change, add or contradict something there, the line is not `auto`: `choose`,
    `reading_unclear`. This also holds for lines settled by a number or by a remembered choice.
16. A number must match completely. "IT-10002A" is not IT-10002: `number_unknown`.
17. A person's choice of an item never repairs the quantity. Unit, pack size and quantity are checked again
    for the chosen item, and the line stays open until they are usable.
18. The read must also agree with the place of the words. Size parts stay together and in order, a quantity
    cannot be taken out of a size, context cannot come from another item's own text (unless the line points to
    it), and when two lines share one text a property that only one of them gets must stand next to that item.
    Otherwise `choose`, `reading_unclear`. `other_text` may not hold a word that changes the product ("jam",
    "wing", "fender", "left hand") or a refusal ("do not quote").
19. Two reads of a photo must agree on every item word, its order, number, quantity, unit, negations and the
    buyer's company.
20. "heavy" and "heavy duty" are unknown words.
21. The approver is a real name: not empty and not "system". After a customer change the old desk is closed.
22. Matched automatically means the right item **and** the right quantity and unit. Wrong quantities in a
    draft without a flag have a target of 0, like wrong items.

## 11. Redesign after two failed exams (approved by the owner)

Both exams had no wrong line, but the second one matched only 23% automatically: every unknown sentence outside
the lines stopped all lines of the email, and new short forms were unknown words. Where this section differs
from an earlier one, this section wins. No target and no definition of a wrong line has changed.

23. **Text outside the lines.** The AI lists every sentence, heading and column title outside the lines in
    `remarks`, copied exactly, with `about_items`: true if it could say anything about what is bought, how it
    is counted, or whether it is wanted. The code judges each text too. The AI can only add doubt, never remove it.
    - A known property, a refusal of a product or property, or a unit for the quantities: as in points 4, 15 and
      section 10: used, or it stops the lines it can concern. Unchanged.
    - Not understood, and the AI says `about_items` or the code finds a possible product or property word that it
      cannot place: request flag `remark_to_read` with the text. It blocks approval until a person has read it.
      The lines keep their decision.
    - Both say it is not about items: nothing happens.
    - Text the AI did not list and no line used is judged by the code alone and counts as `about_items`
      when it is not clearly harmless.
24. **Text attached to a line** (`context_text`) follows the same rule. Only a property, refusal, unit or known
    product modifier in it can stop the line. Other unknown words raise `remark_to_read`.
25. **Short forms.** For every short, cut or misspelled word in a line the AI gives its full word in
    `word_meanings` (`written`, `meaning`). The code accepts it only if all of this holds: the written word is not a
    number, size, code or unit; the letters of the written word appear in the meaning in the same order and both
    start with the same letter (each part of "s/drilling" or "h/saw" counts separately), or they differ by one
    typing mistake; the meaning is a word the code knows; the code does not know another reading of the written
    word that fits this line. The line then shows the note: Read "hv" as "hi-vis". Otherwise the word stays
    unknown and the line goes to a person. A meaning without such proof is only a hint for the search.
26. `plain_words` stays a search hint. The AI still never picks an item, a number, a quantity or a price.
27. The scorer reports `remark_to_read` on its own (requests that have one). It is not counted as a wrong flag and
    it excuses nothing: a wrong `auto` line under such a flag is still a wrong item.
