# Pedidos por voz

**Bars send a WhatsApp voice note. The distributor gets a checked, priced order. Nobody types.**

The scenario: a beverage distributor in Málaga takes dozens of orders a day from bars, mostly as voice notes like
*"Illo, dos barriles de cruz campo, veinte bolsas de hielo y lo de siempre de tónica"*.
Someone listens to each one and types it into the order sheet. It eats the morning,
and typing mistakes ship in the truck.

This project replaces that step:

1. The bar sends a voice note or a text to the distributor's WhatsApp number.
2. Whisper transcribes it on the server. The audio never leaves it.
3. Claude turns the text into order lines. It can only pick products that exist in the catalog.
4. The bar gets the order back with prices and confirms it with "sí".
5. The confirmed order lands in the database and exports as CSV for the warehouse.

**[Live demo](https://juangpazx.github.io/pedidos-por-voz/)** · **[60-second video](https://juangpazx.github.io/pedidos-por-voz/demo.mp4)** · [Eval results](evals/results.md)

[![A bar's voice note becomes a priced order](media/demo.gif)](https://juangpazx.github.io/pedidos-por-voz/demo.mp4)

<sub>Recorded against the real backend: the badge says "IA conectada" because Claude is reading every order.</sub>

## Screenshots

| What the bar said, what the AI understood, stock and price | Truck loading sheet built from confirmed orders |
|---|---|
| ![Order pane](media/order.png) | ![Loading sheet](media/loading.png) |

![Eval results: rules 82% / 78%, Claude 100% / 100%](media/card_results.png)

## Architecture

```mermaid
flowchart LR
    A[Bar sends voice note] -->|WhatsApp Cloud API webhook| B[FastAPI server]
    B -->|OGG audio| C[faster-whisper<br/>local, Spanish, catalog hint]
    C -->|text| D[Claude<br/>JSON schema, product ids as enum]
    B -->|text message| D
    D -->|API down or no answer| E[Rule-based parser<br/>fallback]
    D --> F[Validate: merge lines,<br/>reject qty outside 1-999]
    E --> F
    F --> G[(SQLite: pending order)]
    G -->|summary + total| A
    A -->|"sí"| H[(Confirmed order)]
    H --> I[CSV export for the warehouse]
```

## How it works

**The model cannot invent a product.** The JSON schema sent with every request lists the catalog ids as an
`enum`, so structured output decoding only allows real products. Anything the bar asks for that is not in the
catalog goes to a separate `not_found` list and the bar is told: *"No tenemos Mahou."* It is never swapped for
something similar.

**It understands how bars actually talk.** The prompt carries the customer's usual order and any open order
that is not confirmed yet. That covers *"lo de siempre"*, *"lo de siempre pero sin la fanta"*,
*"otro barril más"* and *"quita el agua y pon cuatro de fanta"*. It also handles self-corrections
(*"dos, no, mejor tres"*) and transcription errors (*"alambra"*, *"coca cola cero"*).

**An order is never lost.** If the API fails, times out, refuses, or returns something unexpected, the
server falls back to a deterministic parser (alias matching plus Spanish number words). That fallback is
also the baseline in the eval below, so the value of the LLM is measured, not assumed.

**The audio stays local.** `faster-whisper` runs on the server's CPU. The catalog names go in as the
initial prompt, so it spells *Cruzcampo* and *Alhambra* correctly.

## Results

50 hand-labeled orders covering typical messages, usual orders, edits to open orders, slang,
transcription errors and products not in the catalog. An order counts as correct only if every
product **and** every quantity match. Full breakdown and every miss: [evals/results.md](evals/results.md).

| Engine | Exact order | Line precision | Line recall | p50 latency | Cost per 50 orders |
|---|---|---|---|---|---|
| Rule-based parser | 82% | 92% | 90% | 1 ms | $0 |
| Claude Opus 5.5 (`effort: low`) | **100%** | 100% | 100% | 1.7 s | $0.14 |

The rules already handle plain orders well (16 of 16). They fail exactly where bars stop talking
like a form: edits to an open order, corrections, "coca cola cero" vs "coca cola", word order.
That gap is what the LLM is paid for: 9 orders out of 50 that would have shipped wrong, fixed for
about a third of a cent per order. It also flagged all 4 products not in the catalog, which the rules
silently drop.

### From voice notes

The same 50 orders were spoken with a Spanish text-to-speech voice at five speeds, mixed with bar-like
background noise at 15 dB SNR, encoded as 16 kHz OGG/Opus like a WhatsApp note, and transcribed by
`faster-whisper` (small, CPU). Then both engines read the transcripts. Results: [evals/results_audio.md](evals/results_audio.md).

| Engine | Exact order, from audio | Cost per 50 orders |
|---|---|---|
| Rule-based parser | 78% | $0 |
| Claude Opus 5.5 | **100%** | $0.19 |

Whisper made real mistakes: *"coca-siru"* for "coca zero", *"aljambras"* for "alhambras",
*"2 caja hastaánica"* for "2 cajas tónica", *"Coca-Cola Siro huidos normales"* for "coca colas zero y dos
normales". The rules broke on each one. Claude recovered all of them from context and the catalog.

**Caveat.** 50 cases written by one person is a small, friendly set, and Claude saturates it. A synthetic
voice is also cleaner than a real bar owner on a terrace. The next step is a set of real voice notes.
Rebuild the audio with `evals/tts.ps1` (Windows) and `evals/make_audio.py`, then run
`python evals/run_eval.py --audio`.

Reproduce:

```bash
pip install -r requirements.txt
python evals/run_eval.py --rules    # free, deterministic baseline
python evals/run_eval.py            # adds Claude, about $1 for 50 orders
```

## Run it

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...        # or: ant auth login
cd app && uvicorn server:app --port 8000
```

Then open `docs/index.html?api=http://localhost:8000` to drive the full demo against the real backend.
Without `?api=` the demo runs in the browser with the rule-based parser only.

| Endpoint | What it does |
|---|---|
| `POST /api/parse` | Message in, priced order out. Stateless. |
| `POST /api/transcribe` | Audio file in, Spanish text out. |
| `GET/POST /webhook` | WhatsApp Cloud API: verification and incoming messages. |
| `GET /api/orders.csv` | Every order line, for the warehouse sheet. |

### Connect WhatsApp

The webhook follows the WhatsApp Cloud API format but has not been tested against a live Meta number yet.

1. Create an app at developers.facebook.com and add the WhatsApp product. Meta gives a free test number.
2. Set `WA_TOKEN`, `WA_PHONE_ID` and a `WA_VERIFY_TOKEN` of your choice.
3. Expose the server (for example `cloudflared tunnel --url http://localhost:8000`) and set
   `https://<tunnel>/webhook` as the callback URL with the same verify token. Subscribe to `messages`.

## Decisions

| Choice | Why |
|---|---|
| Structured output with an enum of ids | Removes a whole class of errors: no made-up products, no free-text ids to fuzzy-match afterwards. |
| Rules as fallback **and** baseline | Production needs a path that never fails, and the eval needs an honest comparison. One parser does both. |
| Customer history in the prompt | "Lo de siempre" is a large share of real orders. Without history it cannot be resolved. |
| Confirmation step before saving | A wrong order costs a truck trip. One "sí" from the bar is cheap insurance. |
| SQLite and CSV, not a CRM | The distributor already works from a spreadsheet. Meet them there first. |
| `effort: low` | Extraction is short and well specified. Low effort keeps WhatsApp replies fast. |

## Project layout

```
app/
  catalog.json     products, aliases, customers and their usual orders
  extract.py       Claude extraction, rule-based fallback, order summary
  transcribe.py    local speech to text with faster-whisper
  server.py        FastAPI: web API, WhatsApp webhook, SQLite, CSV export
evals/
  cases.jsonl      50 labeled orders
  run_eval.py      scores both engines, writes results.md
docs/
  index.html       the browser demo (GitHub Pages)
  demo.mp4         60-second walkthrough
media/
  record.py        records the guided tour with Playwright, takes the screenshots
  cards.html       title, results and end cards for the video
```

## Stack

Python · FastAPI · Claude API (structured outputs) · faster-whisper · WhatsApp Cloud API · SQLite · vanilla JS

---

Built by [@juangpazx](https://github.com/juangpazx). The company, bars and catalog are fictional.
