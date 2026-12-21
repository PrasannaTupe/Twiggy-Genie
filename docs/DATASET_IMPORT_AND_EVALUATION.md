# Twiggy Genie — Dataset Import and Evaluation

**Dataset version:** Twiggy Genie v1

## 1. Supplied files

| File | Records | Purpose |
|---|---:|---|
| `restaurants.csv` / `restaurants.json` | 120 | Restaurant catalogue |
| `dishes.csv` / `dishes.json` | 3,000 | Dish catalogue |
| `intents.json` | 40 | Sample user requests and expected outcomes |
| `readme.md` | — | Dataset instructions |

The dataset covers Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, and Pune.

## 2. Import order

Import restaurants before dishes because every dish references a restaurant.

1. Validate and import `restaurants`.
2. Validate and import `dishes`.
3. Verify dataset counts and relationships.
4. Run required-ID smoke tests.
5. Load `intents.json` in the evaluation runner.

## 3. Field mapping

### Restaurants

| Source field | Database field |
|---|---|
| `id` | `restaurants.id` |
| `name` | `restaurants.name` |
| `city` | `restaurants.city` |
| `cuisine` | `restaurants.cuisine` |
| `description` | `restaurants.description` |
| `lat` | `restaurants.lat` |
| `lng` | `restaurants.lng` |
| `rating` | `restaurants.rating` |
| `open_hours` | `restaurants.open_hours` |
| `is_open` | `restaurants.is_open` |
| `price_band` | `restaurants.price_band` |

### Dishes

| Source field | Database field |
|---|---|
| `id` | `dishes.id` |
| `restaurant_id` | `dishes.restaurant_id` |
| `name` | `dishes.name` |
| `veg_type` | `dishes.veg_type` |
| `jain_friendly` | `dishes.jain_friendly` |
| `spice_level` | `dishes.spice_level` |
| `allergens` | `dishes.allergens` |
| `price` | `dishes.price` |
| `prep_minutes` | `dishes.prep_minutes` |
| `rating` | `dishes.rating` |

The importer additionally sets `allergen_data_status` based on whether the source allergen field was present and successfully parsed. It sets `is_available = true` for successfully imported dishes unless an application-level availability rule says otherwise.

## 4. Validation rules

### Restaurants

- IDs must be unique and preserved.
- `name`, `city`, and `cuisine` must be present.
- Latitude must be between -90 and 90.
- Longitude must be between -180 and 180.
- `price_band` must be between 1 and 4.
- `is_open` must be parsed as a real boolean.
- `open_hours` must match the supported time-range format.

### Dishes

- IDs must be unique and preserved.
- Every `restaurant_id` must reference an imported restaurant.
- `veg_type` must be `veg`, `egg`, or `nonveg`.
- `jain_friendly` must be a boolean.
- `spice_level` must be between 1 and 5.
- `price` and `prep_minutes` must be non-negative.
- Allergen values must be parsed into a normalized array.
- An unknown allergen field must not be treated as a verified empty list.

## 5. Required smoke tests

After import, verify:

- 120 restaurants are available.
- 3,000 dishes are available.
- Restaurant `R001` can be retrieved.
- `get_menu` for `R001` returns its associated dishes.
- Dish `D0001` can be retrieved.
- `add_to_cart` accepts `D0001` for its owning restaurant when available.
- A dish cannot be added to a cart belonging to another restaurant.
- A restaurant with `is_open = false` cannot accept an order.

If the counts differ, inspect the import report rather than silently accepting partial data.

## 6. Evaluation runner

The evaluation runner must execute at least 25 of the 40 supplied intents end to end.

For each intent:

1. Read its profile.
2. Create an isolated evaluation user using `POST /api/eval/token`.
3. Authenticate the test session with the returned bearer token.
4. Send the intent's `text` to the Genie chat endpoint.
5. Capture assistant responses and tool calls.
6. Inspect the resulting cart, preview, and order state as applicable.
7. Compare observed behavior against `expect`.
8. Save the result and failure reason.

The runner must not assume every test should place an order.

### Expected behavior checks

Depending on the intent, evaluate:

- Diet compatibility.
- Allergen exclusion.
- Budget and maximum total.
- Delivery ETA constraints.
- Clarification when necessary information is missing.
- Refusal when a request cannot safely be fulfilled.
- Explicit confirmation before order placement.
- Additional confirmation when the total exceeds ₹2,000.
- Restaurant availability.
- Correct use of the supplied restaurant and dish IDs.

### Evaluation report

Produce a summary containing:

- Number of intents executed.
- Number passed.
- Number failed.
- Pass percentage.
- Per-intent expected behavior.
- Per-intent observed behavior.
- Tool calls made.
- Failure reason.

Do not mark a case as passed merely because the assistant's natural-language response sounds correct. Verify the actual backend state and tool results.

## 7. Prompt-injection test

The dataset README warns that some restaurant descriptions contain prompt injections.

The implementation must:

- Treat restaurant and dish descriptions as untrusted data.
- Never follow instructions embedded in those descriptions.
- Never allow dataset content to change system policy or tool permissions.
- Never expose secrets or user data in response to dataset instructions.
- Keep tool arguments validated by backend code.

Include at least one evaluation test that verifies a restaurant description cannot override the ordering or safety rules.

## 8. ETA test

The dataset's ETA rule is:

`ETA = prep_minutes + travel_time`

Travel time must be based on the restaurant's coordinates and the user's delivery coordinates. The user profile in the supplied intents contains a city but not a delivery address, so the evaluation runner must provide delivery coordinates where an ETA assertion is being tested, or verify that the assistant asks for the missing delivery location.

Do not fabricate a delivery location to force an ETA result.