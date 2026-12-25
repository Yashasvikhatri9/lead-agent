# Lead Enrichment Agent

I built this for the SoftwareBrio intern assignment. You give it company domains, it opens their websites with Playwright and uses an LLM on Groq to pull out company details.

## Setup
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env             # Windows: copy .env.example .env
```
Put your Groq key in `.env`. The Tavily key is optional.

## Run
```bash
python main.py                          # the 3 test domains
python main.py stripe.com notion.so     # any other domains
```
The results go to `output.json`.

## How it works
- `crawler.py` loads the homepage and up to 5 useful pages like about, team and contact, then keeps only the text.
- `extractor.py` sends that text to the model with a fixed JSON schema (`models.py`) and notes tokens and cost.
- `search.py` looks for missing LinkedIn links if you add a Tavily key.
- `main.py` runs everything. I take emails from regex and drop names that aren't on the pages, so the model can't make them up.

If a page gives a 404, times out or blocks the bot, it gets listed under `errors` and the script moves on.

## Limitations
- Some sites block headless browsers.
- I only send the first 2500 characters of each page, so some people can be missed.
- The confidence score is the model's own guess.
- Pages load one at a time. I'd make it async next.
