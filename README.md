# ReviewIntel

AI-powered review intelligence and product analytics platform.

Shoppers look up a product, see what other buyers experienced and add their own review. Admins see sentiment, complaints and trends across all products and moderate what gets published.

![Home page](docs/home-page.png)

## Features

**For shoppers**
- Search products by name, brand or keyword, or add one from its link
- Product page with a summary, loved and disliked aspects, and a link to the reviews behind every point
- A question box that answers from the reviews
- Compare up to four products side by side
- Write, edit and delete your own reviews, with photos
- Profile with saved products and review history

**For admins**
- Dashboards for sentiment, a review timeline, per-product tables and an aspect heatmap
- Insights such as rising complaints, each with the reviews behind it
- Moderation queue with history, product editing, CSV and Excel import, CSV and PDF export

![Product page](docs/product-page.png)

![Admin overview](docs/admin-overview.png)

## Tech stack

| Part | Technology |
|------|------------|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, Recharts |
| Backend | Python, FastAPI, SQLAlchemy, Alembic |
| Database | SQLite by default, PostgreSQL optional |
| Sentiment | VADER with a product word list, optional RoBERTa model (Hugging Face Transformers, PyTorch) |
| Text analysis | scikit-learn: TF-IDF for search and duplicates, NMF for complaint topics |
| Language model (optional) | Any OpenAI-compatible API, for example Qwen through the Hugging Face router |

## Getting started

You need Python 3.10 or newer and Node 20.19 or newer.

```bash
python run.py
```

The first run installs packages and loads demo data, which takes a few minutes. Then open http://localhost:5173. The API docs are at http://127.0.0.1:8000/docs.

To start the two servers yourself:

```bash
# backend
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS and Linux: source .venv/bin/activate
pip install -r requirements.txt
python seed.py
uvicorn app.main:app --reload
```

```bash
# frontend, in a second terminal
cd frontend
npm install
npm run dev
```

For PostgreSQL, run `docker compose up -d` and uncomment `DATABASE_URL` in `backend/.env`. Migrations run when the app starts.

### Demo accounts

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@reviewintel.example | change-me-admin-123 |
| Customer | customer@reviewintel.example | change-me-user-123 |

These are for your own machine. To change them, copy `backend/.env.example` to `backend/.env` and edit it before the first run. The accounts are created once, so editing the file later does not change an existing password.

## About the data

Every product, brand and review that ships with the project is invented. They are tagged "Synthetic sample" in the interface, exports mark them, and they are never shown as verified purchases. The sample data contains a few planted patterns, such as rising packaging complaints on one serum, so the trend screens have something to show.

`python seed.py --reset` (run from `backend`) wipes the database and loads the demo data again.

## How the analysis works

Each review is split into clauses, at sentence ends and at words like "but" and "although", and every clause is scored on its own. A review with both clear praise and a clear complaint is labelled mixed, so "nice texture but the pump leaked" is not averaged into neutral.

The default scorer is VADER with extra product words (`backend/app/ai/sentiment.py`). It is instant and needs no download. An optional transformer model can replace it, and VADER stays as the fallback if the model cannot load.

Aspects such as packaging or battery are found with keyword lists. Verdicts and insights are computed from counts, and with fewer than five reviews the app says there is not enough evidence. Near-duplicate reviews are flagged for a person to check, and nothing is called fake automatically.

The optional transformer and language model setup is in [docs/ai-setup.md](docs/ai-setup.md).

## Project status

| Area | Status |
|------|--------|
| Web app, API, admin tools | Built and tested |
| VADER sentiment (default) | Built and tested |
| Transformer sentiment | Implemented. Tested with a fake pipeline, not run on the real model |
| LLM summaries, answers and complaints | Implemented. Tested against a fake API server, not run live |
| Accuracy of either sentiment backend | Not measured |

`backend/evaluate_sentiment.py` measures accuracy on a labelled CSV, and `backend/check_ai.py` checks your own setup against real models. See [docs/ai-setup.md](docs/ai-setup.md).

## Limitations

- VADER misses sarcasm, implied complaints and Hindi or mixed-language reviews.
- Aspects come from a keyword list, so unusual wording is missed.
- The question box matches on words (TF-IDF), not meaning.
- Login throttling is kept in memory and resets when the server restarts.
- Amazon, Flipkart, Myntra and Nykaa links are never fetched. Other sites are read only if `robots.txt` allows it, and published reviews are collected only from domains listed in `REVIEW_SOURCE_DOMAINS`.
- Link reading checks that an address is public but does not defend against DNS rebinding. Do not expose the app on a network with private services without adding that.

## Tests

```bash
cd backend
python -m pytest
```

89 backend tests. The frontend is checked with the TypeScript compiler and the Vite build.

## Project layout

```
backend/
  app/ai/         sentiment, language model, aspects, topics, verdicts
  app/services/   link reading, import, analytics, reports
  app/routers/    API: auth, profile, products, reviews, admin
  alembic/        database migrations
  seed.py         demo data
  check_ai.py     checks the sentiment backend and LLM against your .env
  evaluate_sentiment.py   accuracy on a labelled CSV
  rescore.py      rescore existing reviews after switching backend
frontend/src/
  pages/          customer pages
  pages/admin/    admin pages
```

## License

MIT. See [LICENSE](LICENSE).

Author: Surabhi Krishna
