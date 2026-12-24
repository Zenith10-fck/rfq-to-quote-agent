# RFQ-to-Quote Agent

Messy price requests in, checked draft quotes out. A person approves every quote.

Buyers do not write item names like a catalogue does. They write `100 pcs hex blt m6x20 SS`. I built an agent
that reads the email, PDF, Excel sheet or photo, matches each line to the catalogue, takes the price from the
price list, and shows a sales clerk only what is unclear.

**All data here is synthetic.** The companies, people, items and prices are invented.

![Choosing between two items](portfolio/gallery-2-choose.png)

- **Demo:** [open it in the browser](https://zenith10-fck.github.io/rfq-to-quote-agent/), or open
  `web/dist/index.html` from a copy of this repository. No account. The AI reads in it were recorded earlier, and
  nothing is sent.
- **Video, 60 seconds:** [watch it](https://zenith10-fck.github.io/rfq-to-quote-agent/video.mp4), or open
  `portfolio/video.mp4`

## How it works

```
email, PDF, Excel, photo
  1. READ     Claude copies each line exactly as written. It picks no item and no price.
  2. CHECK    code proves that every copied word is really in the request
  3. MATCH    code compares size, material, finish, unit and quantity with the catalogue
  4. DECIDE   one item fits and nothing is missing  -> goes into the draft
              two or three items fit                -> a person picks one
              a detail is missing                   -> a question to the customer
              not in the catalogue                  -> marked, never guessed
  5. PRICE    from the customer's price list only
  6. APPROVE  a person approves, then the quote PDF is made. Nothing is sent.
```

When a person picks an item, the choice is remembered for that customer and those words. The next request
with the same words is matched at once. Each remembered choice can be seen and removed.

Text in a request that tries to give orders to the software is shown to the clerk and never followed.

## Results

I set the targets before building; the one for quantities was added before the first exam. Each exam was 30 new requests, generated after the code was frozen with a
git tag, read twice by Claude Sonnet 5. Nobody opened an exam before both runs were done.

| Exam 3, 181 lines | Target | Run A | Run B |
|---|---|---|---|
| Wrong items in a draft without a flag | 0 | **0** | **0** |
| Wrong quantities in a draft without a flag | 0 | **0** | **0** |
| Prices not from the price list | 0 | **0** | **0** |
| Clear lines matched automatically | 70% or more | **87.6%** (99 of 113) | **86.7%** (98 of 113) |
| Unclear lines with the right item in the 3 options | 95% or more | **100%** | **100%** |
| Missing details asked for correctly | 90% or more | **100%** | **100%** |
| Quotes made without approval | 0 | **0** | **0** |

Reading takes about 40 seconds of model time per request and costs about $0.06 at API prices.

A person still looks at almost every request: in run A, 28 of 30 had at least one line to choose, a question to
send or a note to read. The saving is in the lines, not in skipping the review.

**It took three exams.** The first two failed:

| | Matched automatically | Asked correctly | Wrong items, quantities or prices |
|---|---|---|---|
| Exam 1 (`freeze-1`) | 64.3% and 65.2% | 96% and 96% | 0 |
| Exam 2 (`freeze-2`) | 22.6% and 24.3% | 88.5% and 88.5% | 0 |
| Exam 3 (`freeze-3`) | 87.6% and 86.7% | 100% and 100% | 0 |

In exam 2, one unknown sentence such as "Think twice before you print this mail" stopped every line of that email.
The code was too careful, not wrong. I changed the design: such a sentence is now one note that a person reads
before approving, and it no longer blocks the lines. Exam 3 used new wording again.

In all six runs together, 396 lines went into a draft automatically. All 396 had the right item, quantity and price.

**One correction after exam 3.** The first scoring reported 2 prices that were not from the price list. It was one
line, counted twice: 2 bags at 9.44 = 18.88. The price was right. The scorer did not know that "bag" is the unit of a
"40 lb bag". I corrected the scorer and added a test. The agent and the saved reads were not changed.

Exam 1 also had one mistake in its answer key: two lines said "10 inch" for a 10 ft chain. I left that score as it was.

The exams are made from the hash of the frozen commit, so they could not exist before it. Exam 3 can be made again:
`uv run python test-set/generator/cli.py exam --pool 4 --seed 3d45e4785e41cf68f41b45f1cc6e876abca266ea --out <empty folder> --prefix ex3`

All numbers are in [`results.json`](results.json), written by [`measure.py`](measure.py). What each number means is in
[`docs/CONTRACT.md`](docs/CONTRACT.md), sections 9 and 10.

## Limits

- Results on synthetic requests do not promise the same on real documents. The first step for a real catalogue
  is a small pilot with real requests.
- The three exams use the same customers, and most items appear in more than one exam. The sentences, short forms and
  contacts are new each time.
- About 1 in 8 clear lines still goes to a person. New trade words need to be added for a new catalogue.
- If two reads of a photo make the same mistake, the code cannot see it. The clerk sees the photo next to the lines.
- A remark about something the catalogue does not record ("food grade please") becomes a note to read, not a check.
  A few odd phrasings can be missed, for example "Zinc. That is a bad idea." as two sentences.
- English only. No login, no email sending, no connection to an ERP or CRM yet.

## Run it

Needs Python 3.11+ and [uv](https://docs.astral.sh/uv/). The page tests also need Node and Microsoft Edge. Live reads
need the Claude Code command line with a login. I have run it on Windows 11 only.

```bash
uv sync
uv run python web/build.py                                          # builds the demo from recorded reads, no AI
uv run pytest                                                       # offline, no AI
uv run python -m rfq_agent.cli run test-set/dev --out out/dev       # live reads
uv run python measure.py score out/dev test-set/dev
uv run python web/build.py --results out/dev --requests test-set/dev --out web/dist/index.html
```

| Folder | What is in it |
|---|---|
| `docs/` | the rules (`CONTRACT.md`), the shape of a read and of a result |
| `catalog/` | 300 invented items with attributes, 3 price lists, 25 customers |
| `src/rfq_agent/` | read, check, match, decide, price, quote |
| `prompts/` | the one prompt |
| `test-set/` | practice set, exam generator, the three exams with their keys and saved runs |
| `web/` | the order desk page and the quote PDF, plain JavaScript |

Built with Claude Code. MIT licence.
