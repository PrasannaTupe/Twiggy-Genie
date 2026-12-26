## Evaluation Results

Executed `evaluation/run_eval.py` against `dataset/intents.json` using `POST /api/eval/token` + `POST /api/chat` (OpenRouter free tier).

- **Completed end-to-end:** 29 / 40 intents (minimum required: 25)
- **Passed (completed intents):** 27 / 29 (93.1%)
- **Constraint violations:** 2 (`did_not_refuse_or_offer_alternative` on intents #10 and #19)
- **Incomplete due to OpenRouter free-tier daily rate limits (50 req/day/key):** #21 and #31–#40
- **Estimated cost:** $0.00 USD (free-tier routing)