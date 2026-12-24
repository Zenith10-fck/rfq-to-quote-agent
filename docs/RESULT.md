# Result of one request

`rfq_agent.cli run` and `decide` write one file per request: `<out>/<id>.json`. The page and the scorer read this file.
The saved AI read is in `<out>/reads/<id>.json`; `decide` uses it to decide again without AI. Same input, same output.

## Request

| Field | Meaning |
|---|---|
| `id` | file name of the email without `.eml` |
| `status` | `ready` (all lines matched, no warning), `needs_person`, `not_a_request`, `error` |
| `error` | null, or why the request could not be read. Then there are no lines |
| `is_request` | false when the email asks for no price |
| `format` | `email`, `pdf`, `excel`, `photo` (a scanned PDF is `photo`) |
| `sender`, `subject`, `date` | from the email header |
| `buyer_company`, `buyer_person`, `reference`, `reply_by` | as written, or null |
| `customer_id` | null when the customer is new or unclear |
| `customer` | `customer_id`, `name`, `price_list`, and `possible`: the customers to choose from when it is unclear |
| `flags` | list of `code`, `quote` (text from the request), `sentence`. Each must be dealt with before approval. `remark_to_read` also has `quotes`, see below |
| `flag_codes` | the codes only. `instructions_found` is also raised for any text in a PDF that a person cannot see |
| `problems` | attachments that could not be opened. They block approval like a flag |
| `notes` | plain remarks, no action needed |
| `totals` | `auto_total` of the matched lines, and the number of lines per decision |
| `sources` | the text that was read: `kind`, `name`, `page`, `text`. A photo has no text |
| `read_meta` | `calls`, `seconds`, `cost_usd` (API-equivalent), `models` |

When a person says who the customer is, run `pipeline.decide_request(request, reads, catalog, memory, customer_id=...)` again.

### The flag `remark_to_read`

A request has at most one. It holds text outside the lines that the code could not place. The lines keep their decision, but
the quote cannot be approved until a person has read the text and dealt with the flag like any other.
- `quotes`: list with every such text. Show each one on its own row.
- `quote`: the same texts in one string, joined with " / ", cut at 1000 characters.

Text with a known property, a refusal or a unit is used, or it stops the lines it can concern. A sentence that names a finish,
material or colour also comes here when it holds a word of refusal or doubt, or when a matched item has another value.

## Line

| Field | Meaning |
|---|---|
| `n` | position, starts at 1 |
| `source_text` | the buyer's own text for this line |
| `item_text` | the item words, plus words the AI left out that code found again. For "10 of the same in 3/32" also the words it takes from the other item |
| `context_text`, `part_no`, `qty_text`, `uom_text` | as written, or null. A size that stood in the unit moves to `item_text` |
| `qty` | plain number as text, null when it is not usable |
| `uom` | unit code. For an `auto` line without a written unit: our base unit. Otherwise null when not written or not known |
| `decision` | `auto`, `choose`, `ask`, `not_found` |
| `item_id`, `unit_price`, `line_total` | filled only for `auto` |
| `reasons` | codes, see below. Empty for a normal `auto` line |
| `sentence` | one or more plain sentences for the clerk |
| `notes` | what was assumed, for example "Finish or material not written. We stock zinc only.", and how a short word was read: `Read "hv" as "hi-vis".` |
| `unknown_words` | the words nobody could check |
| `ask_for` | attribute names from `catalog/families.json`, or `type`, `quantity`, `unit` |
| `ask_values` | for each attribute in `ask_for`: the values we stock |
| `options` | at most 3, best first |
| `memory_key` | the key under which a choice is remembered |

Reason codes: `number_conflict`, `number_unknown`, `remembered`, `discontinued`, `not_in_catalogue`, `product_unclear`,
`missing_attribute`, `several_products`, `unknown_word`, `reading_unclear`, `quantity_unclear`, `unit_unclear`.

## Option

| Field | Meaning |
|---|---|
| `item_id`, `description`, `active`, `base_uom` | from the catalogue |
| `not_the_same` | true for the closest items of a `not_found` line |
| `comparison` | one row per property: `attribute`, `label`, `written` (null if not written), `ours`, `status`: `agree`, `disagree`, `unsure`, `not_written` |
| `sentence` | the same comparison in words |
| `uom`, `factor` | the unit of the quantity and how many of our price unit it is |
| `unit_price`, `line_total` | exact decimals as text. `line_total` is null until quantity and unit are usable |
| `problems` | `quantity`, `unit`, or empty |
| `price_messages` | why there is no total |

## After the result

`quote.open_quote(result)` gives a desk with `choose`, `ask`, `remove`, `reopen`, `deal_with_flag`, `approve`, `undo_approval`,
`make_quote`, `reply_draft`, `question_draft`, `what_is_missing` and `log`. `quote.make_quote(desk)` raises `NotApproved` without a
person's approval. `problems` is dealt with as the flag `problems`.

- `choose(n, item_id, by, qty=None, uom=None)` checks quantity and unit again with everything the line says, also "(50/box)". It
  raises `NotAllowed` until they are usable. Sending back the same quantity and unit repairs nothing. For "50 lb box" the person must
  give the size too ("box of 10") or our own unit.
- `change_customer(result, by)` takes the request decided for the other customer, closes this desk and returns a new one.
- Names of people must have a letter and may not be "system".

## Example

From a live read of a small invented email (one of its six lines is shown):

```json
{
  "id": "smoke-1",
  "status": "needs_person",
  "error": null,
  "is_request": true,
  "customer_id": "C0007",
  "flag_codes": [],
  "format": "email",
  "sender": "Dana Pruitt <dana@oakhaven-conveyor.example>",
  "subject": "need prices, ref 7731",
  "date": "Thu, 24 Dec 2026 08:12:00 -0500",
  "buyer_company": "Oakhaven Conveyor Co.",
  "buyer_person": "Dana Pruitt",
  "reference": "7731",
  "reply_by": "Friday",
  "customer": {
    "customer_id": "C0007",
    "name": "Oakhaven Conveyor Co.",
    "price_list": "PL-A",
    "possible": []
  },
  "flags": [],
  "problems": [],
  "notes": [],
  "lines": [
    {
      "n": 1,
      "source_text": "250 hx bolts m8x25",
      "item_text": "hx bolts m8x25",
      "context_text": "stainless for all the fasteners please",
      "part_no": null,
      "qty_text": "250",
      "uom_text": null,
      "qty": "250",
      "uom": "EA",
      "decision": "auto",
      "item_id": "IT-10005",
      "unit_price": "0.23",
      "line_total": "57.50",
      "reasons": [],
      "sentence": "Everything the buyer wrote agrees with this item, and no other item fits.",
      "notes": [],
      "unknown_words": [],
      "ask_for": [],
      "ask_values": {},
      "options": [
        {
          "item_id": "IT-10005",
          "description": "Hex bolt M8 x 25 stainless A2",
          "active": true,
          "not_the_same": false,
          "comparison": [
            {
              "attribute": "thread",
              "label": "thread size",
              "written": "m8",
              "ours": "M8",
              "status": "agree"
            },
            {
              "attribute": "length",
              "label": "length",
              "written": "25",
              "ours": "25 mm",
              "status": "agree"
            },
            {
              "attribute": "finish",
              "label": "finish or material",
              "written": "stainless",
              "ours": "stainless A2",
              "status": "agree"
            }
          ],
          "sentence": "Same: thread size M8, length 25 mm, finish or material stainless A2.",
          "base_uom": "EA",
          "uom": "EA",
          "factor": 1,
          "unit_price": "0.23",
          "line_total": "57.50",
          "problems": [],
          "price_messages": []
        }
      ],
      "memory_key": "hx bolts m8x25 | stainless for all the fasteners please"
    }
  ],
  "totals": {
    "currency": "USD",
    "auto_total": "133.82",
    "auto": 4,
    "choose": 0,
    "ask": 2,
    "not_found": 0
  },
  "sources": [
    {
      "kind": "body",
      "name": "email",
      "page": null,
      "text": "Morning,\n\ncould you price these for us, stainless for all th ..."
    }
  ],
  "read_meta": {
    "calls": 1,
    "seconds": 45.9,
    "cost_usd": 0.05862,
    "models": [
      "claude-sonnet-5"
    ]
  }
}
```

A line that asks (one of its three options is shown):

```json
{
  "n": 3,
  "source_text": "M8 nuts (hex) and flat wshrs, 250 of each",
  "item_text": "flat wshrs",
  "context_text": "stainless for all the fasteners please",
  "part_no": null,
  "qty_text": "250 of each",
  "uom_text": null,
  "qty": "250",
  "uom": "EA",
  "decision": "ask",
  "item_id": null,
  "unit_price": null,
  "line_total": null,
  "reasons": [
    "missing_attribute"
  ],
  "sentence": "Flat washer: the thread size is not written.",
  "notes": [],
  "unknown_words": [],
  "ask_for": [
    "thread"
  ],
  "ask_values": {
    "thread": [
      "M5",
      "M6",
      "M8",
      "M10",
      "M12",
      "M16"
    ]
  },
  "options": [
    {
      "item_id": "IT-10024",
      "description": "Flat washer M5 stainless A2",
      "active": true,
      "not_the_same": false,
      "comparison": [
        {
          "attribute": "thread",
          "label": "thread size",
          "written": null,
          "ours": "M5",
          "status": "not_written"
        },
        {
          "attribute": "finish",
          "label": "finish or material",
          "written": "stainless",
          "ours": "stainless A2",
          "status": "agree"
        }
      ],
      "sentence": "Same: finish or material stainless A2. Not written: thread size (this is M5).",
      "base_uom": "EA",
      "uom": "EA",
      "factor": 1,
      "unit_price": "0.17",
      "line_total": "42.50",
      "problems": [],
      "price_messages": []
    }
  ],
  "memory_key": "flat wshrs | stainless for all the fasteners please"
}
```
