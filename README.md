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

A transformer model for sentiment (from `backend`, with the virtual environment active, which `run.py` creates at `backend/.venv`):

```bash
pip install -r requirements-ml.txt
# then in backend/.env
SENTIMENT_BACKEND=transformer
```

The model is downloaded from huggingface.co the first time the app starts, and the app will not start if it cannot be loaded. New and edited reviews use it; existing ones keep their earlier scores. `python seed.py --reset` rescores the demo data but deletes everything you added.

Written summaries and answers from a language model: set `LLM_API_KEY`, `LLM_MODEL` and, if needed, `LLM_BASE_URL` in `backend/.env`. Any OpenAI-compatible API should work. An answer is thrown away if it cites no review, or one it wasn't given, and the computed text is shown instead. Review text is sent to whichever provider you configure.

PostgreSQL: run `docker compose up -d` and uncomment `DATABASE_URL` in `backend/.env`. Migrations run when the app starts.

## Product links

Amazon, Flipkart, Myntra and Nykaa don't allow automated collection, so the app never requests their pages. It reads a name from the link and asks you to fill in the rest.

For other sites it checks `robots.txt`, then reads the product data the page publishes (JSON-LD and Open Graph). Local and private addresses are refused. Published reviews are only collected from domains you list in `REVIEW_SOURCE_DOMAINS`, so only add sites that have given permission.

## Limitations

- The default scorer misses sarcasm ("great, another charger that died"), implied complaints ("I expected it to last longer") and Hindi or mixed-language reviews. Test it on real reviews before trusting the percentages.
- The transformer and language model options have not been tested with a real model or a real service. The transformer code was run with the `transformers` library on a tiny untrained model, and the language model code against faked replies.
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
  app/ai/         sentiment, aspects, topics, verdicts
  app/services/   link reading, import, analytics, reports
  app/routers/    API (auth, profile, products, reviews, admin)
  alembic/        database migrations
  seed.py         demo data
frontend/src/
  pages/          customer pages
  pages/admin/    admin pages
```
