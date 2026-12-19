# Optional AI features

Both extras are off by default. With neither configured the app works normally, using VADER for sentiment and computed text for summaries and answers.

## Transformer sentiment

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

## Language model summaries, answers and recurring complaints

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

## Checking that your setup works

```bash
python check_ai.py
```

It prints the sentiment backend in use (and the reason if it fell back), scores a few made-up sentences including a 4,500 character one, and, if an LLM is configured, makes real calls for a summary, a cited answer and recurring complaints on made-up reviews. It never prints your key and exits with 1 if something you asked for did not work.

