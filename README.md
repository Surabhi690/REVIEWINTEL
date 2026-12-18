# REVIEWINTEL

A review platform with two sides. Shoppers look up a product, read what others experienced and add their own review. An admin sees sentiment, complaints and trends across all products and moderates what gets published.

Built with React, TypeScript and Tailwind on the front, FastAPI and SQLAlchemy on the back.

![Home page](docs/home-page.png)

## Running it

You need Python 3.10+ and Node 20.19+ (or 22.12+).

```bash
python run.py
```

The first run installs packages and fills the database with demo data, so it takes a few minutes. Then open http://localhost:5173. In VS Code, `Ctrl+Shift+B` does the same thing.

Demo logins (to change them, copy `backend/.env.example` to `backend/.env` and edit it):

| Role     | Email                           | Password              |
|----------|---------------------------------|-----------------------|
| Admin    | admin@reviewintel.example       | change-me-admin-123   |
| Customer | customer@reviewintel.example    | change-me-user-123    |

These are for running on your own machine. If anyone else can reach the app, change them before the first run. The accounts are created once, so editing the file later does not change an existing password.

To start the two servers by hand:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python seed.py
uvicorn app.main:app --reload
```

```bash
cd frontend
npm install
npm run dev
```

API docs are at http://127.0.0.1:8000/docs.

## About the data

All products, brands and reviews that come with the project are invented. Product cards and reviews are tagged "Synthetic sample" in the interface, CSV and PDF exports mark or count them, and they are never marked as verified purchases. A few patterns are planted on purpose (packaging complaints rising on the serum, for example) so the trend screens have something to show.

`python seed.py --reset` (from `backend`) wipes the database, including accounts and anything you added, and loads the demo data again.

## Updating an older copy

Copy the new files over the old ones and start the app as usual. The database is upgraded on startup and your accounts, products and reviews are kept. It is still worth copying `backend/reviewintel.db` somewhere safe first.

## What is in it

For shoppers: a home page with trending and recently reviewed products, search by name, brand or keyword, add a product from its link, a product page with a tick for every review, filters by sentiment, stars, aspect, source and date, a question box over the reviews, comparison of up to four products, and writing or editing your own review with photos.

Each account has a profile page with review counts, saved and recently viewed products, account activity, a profile picture and a password change. My Reviews shows where every review stands, including the moderator's reason if one was rejected. A new or edited review stays pending until an admin approves it.

![Product page](docs/product-page.png)

For the admin: counts and charts, a sentiment monitor that compares periods, a review timeline with complaint spikes, per-product tables, an aspect heatmap, generated insights with the reviews behind them, moderation with history, product editing, a list of what is waiting and what customers did recently, CSV/Excel import and CSV/PDF export.

![Admin overview](docs/admin-overview.png)

## How the analysis works

Each review is split into clauses, at sentence ends and at words like "but" and "although". Every clause is scored separately. If a review has both clear praise and a clear complaint it is labelled mixed, so "nice texture but the pump leaked" doesn't get averaged into neutral.

The default scorer is VADER with some extra product words (`backend/app/ai/sentiment.py`). It runs instantly and needs no download, but it gives no confidence score, so none is shown.

Aspects such as packaging, battery or fit are found by keyword, and the list depends on the product category. The same specs that describe a product (ingredients, battery and so on) are matched against review text.

Verdicts and insights are worked out from counts, and each point links to the reviews behind it. With fewer than five reviews the app says there isn't enough evidence. Admin insights are a saved snapshot: after moderating or importing reviews, press "Regenerate insights" to bring them up to date. Charts and verdicts update on their own. Near-duplicates are found with TF-IDF on character n-grams, complaint topics with NMF. Flagged reviews go to a person to check; nothing is called fake automatically.

### Optional extras

Both extras are off by default. With neither configured the app behaves exactly as before, using VADER for sentiment and computed text for summaries and answers.

#### Transformer sentiment

```bash
# from backend, with the virtual environment active (run.py creates backend/.venv)
pip install -r requirements-ml.txt
# then in backend/.env
SENTIMENT_BACKEND=transformer
# optional, this is the default
TRANSFORMER_MODEL=cardiffnlp/twitter-roberta-base-sentiment-latest
```

Restart the backend. Each review is split into clauses, scored by the model, and the result is stored with the same fields as before (label, score) plus a confidence. VADER stays the default and is also the fallback: if the packages are missing, the model cannot be downloaded or loaded, or scoring fails halfway, the app logs a warning, uses VADER and records `vader+product-lexicon (transformer unavailable)` as the model on that review. Nothing crashes and no review is lost. The model is loaded the first time it is needed, so the first review after a start is slower. A failed load is remembered until the next restart. The admin "Reports and settings" page shows which backend is active and why it fell back.

Things to know about it:

- The default model is English-only, was trained on tweets (the `tweet_eval` data, licence cc-by-4.0), and knows three classes. "Mixed" comes from this app, which scores clauses separately, not from the model. It has not been trained on product reviews, so it can misread product vocabulary.
- Reviews longer than the model's input limit are cut into windows of about 1,000 characters (at most 8) and the window scores are averaged by length. Anything past that is not read by the model.
- The confidence number is the model's own top-class probability averaged over clauses. It is not calibrated, so 0.9 does not mean 90% of such predictions are right.
- Sarcasm, negation across clauses and non-English text are still weak spots.
- I have not measured accuracy for either backend on a labelled review set, so this README makes no accuracy claim. To measure it on your own data: put reviews in a CSV with `text` and `label` columns (positive, negative, neutral, mixed), then run `python evaluate_sentiment.py labelled.csv` from `backend`. It prints accuracy, per-class precision, recall and F1, and a confusion matrix for each backend. Use at least a few hundred reviews, labelled by a person.
- Reviews already in the database keep the scores they had. To rescore them with the new backend without losing anything, run `python rescore.py` from `backend`. (`python seed.py --reset` also rescores, but it deletes everything you added.)

#### Language model summaries, answers and recurring complaints

Any OpenAI-compatible `/chat/completions` endpoint works. Put these in `backend/.env`, never in the frontend (the browser never receives the key, and the admin status page shows only the model name and host):

```bash
LLM_API_KEY=your-key
LLM_MODEL=model-name
LLM_BASE_URL=https://api.openai.com/v1
```

Examples for `LLM_BASE_URL` and `LLM_MODEL`: OpenAI (`https://api.openai.com/v1`, `gpt-4o-mini`); the Hugging Face router (`https://router.huggingface.co/v1`, `Qwen/Qwen2.5-72B-Instruct`, with a Hugging Face token as the key); a local Ollama (`http://localhost:11434/v1`, a model you have pulled, and any non-empty text as the key, because the app wants both a key and a model before it calls anything). Plain instruction-following models work best. Reasoning models often break the strict citation format, and then their answers are discarded.

What it does when configured:

- The product page summary is written from up to 24 reviews that sit behind the top praised and criticised aspects, the "Ask about this product" box from the 8 reviews that best match the question, and the "recurring complaints" list from up to 40 recent negative or mixed reviews (it needs at least 4). Only approved reviews are used, and each is sent with its id.
- Every sentence must end with a citation like `[#123]` that matches a review that was actually sent. Quoted phrases must appear word for word in the cited reviews, and numbers must be small counts or appear in them. The app checks all this in code. A reply that fails any check is thrown away, and the page shows computed text instead. Recurring complaint themes need at least two real reviews and the app counts them itself rather than trusting the model's number.
- The model may answer `INSUFFICIENT_EVIDENCE`, and the app then says the reviews do not contain enough to answer.
- Every model-written piece is labelled "written by a language model" with clickable citations. Fallback text is labelled "computed from review counts" or "retrieval only", plus the reason (not configured, could not be reached, or the reply did not cite correctly). The app never presents fallback text as written by a model.
- Results are cached for hours so reloading a page does not call the model again. After three failures in a row the model is left alone for a minute. The first view of a product after a restart can take a few seconds longer. The compare page never calls the model.
- Review text is sent to whichever provider you configure. Reviews are wrapped as data and the system prompt tells the model to ignore instructions inside them, but that is a mitigation, not a guarantee.

Checks prove the citations exist and the quotes are real. They do not prove a paraphrase is faithful to the review it cites, so keep the citation links visible and spot check them.

#### Checking that your setup really works

```bash
python check_ai.py
```

It prints the sentiment backend in use (and the reason if it fell back), scores a few made-up sentences including a 4,500 character one, and, if an LLM is configured, makes real calls for a summary, a cited answer and recurring complaints on made-up reviews. It never prints your key and exits with 1 if something you asked for did not work.

PostgreSQL: run `docker compose up -d` and uncomment `DATABASE_URL` in `backend/.env`. Migrations run when the app starts.

## Product links

Amazon, Flipkart, Myntra and Nykaa don't allow automated collection, so the app never requests their pages. It reads a name from the link and asks you to fill in the rest.

For other sites it checks `robots.txt`, then reads the product data the page publishes (JSON-LD and Open Graph). Local and private addresses are refused. Published reviews are only collected from domains you list in `REVIEW_SOURCE_DOMAINS`, so only add sites that have given permission.

## Limitations

- The default scorer misses sarcasm ("great, another charger that died"), implied complaints ("I expected it to last longer") and Hindi or mixed-language reviews. Test it on real reviews before trusting the percentages.
- Real transformer inference and real language model calls have not been tested by me. The automated tests use a fake pipeline and a fake local API server, and I ran the `transformers` code on a tiny untrained model. Run `python check_ai.py` to confirm both on your machine. No accuracy figure is claimed for either sentiment backend.
- Link reading checks that an address is public before requesting it, but does not defend against DNS rebinding. Do not expose this on a network with private services without adding that.
- Aspect detection is a keyword list, so unusual wording gets missed.
- The question box matches on words (TF-IDF), not meaning.
- Login throttling is kept in memory and resets when the server restarts.
- You can't change your email address. Doing that safely needs a verification email, and the app doesn't send mail.

## Tests

```bash
cd backend
python -m pytest
```

## Layout

```
backend/
  app/ai/         sentiment, language model, aspects, topics, verdicts
  app/services/   link reading, import, analytics, reports
  app/routers/    API (auth, profile, products, reviews, admin)
  alembic/        database migrations
  seed.py         demo data
  check_ai.py     checks the sentiment backend and LLM against your .env
  evaluate_sentiment.py   accuracy of each sentiment backend on a labelled CSV
  rescore.py      rescore existing reviews after switching backend
frontend/src/
  pages/          customer pages
  pages/admin/    admin pages
```
