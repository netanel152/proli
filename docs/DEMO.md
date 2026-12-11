# Running Proli as a local demo

Proli is archived (December 2026). The hosted staging and production stacks are being shut
down, so this page is the way to see it working: the whole system runs on one laptop, with
no WhatsApp number and nothing sent to anyone.

## What you need

- Docker Desktop (or Docker Engine) with Compose v2, running. Check with `docker compose version`.
- A Gemini API key. The free tier from Google AI Studio is enough for a demo.
- Cloudinary credentials (a free account). The settings require them at boot.

## Steps

1. Clone and enter the repo:

   ```bash
   git clone https://github.com/netanel152/proli.git
   cd proli
   ```

2. Create `.env` in the repo root:

   ```env
   GEMINI_API_KEY=...
   CLOUDINARY_CLOUD_NAME=...
   CLOUDINARY_API_KEY=...
   CLOUDINARY_API_SECRET=...
   WHATSAPP_PROVIDER=dryrun
   WHATSAPP_DRY_RUN=true       # belt and braces: nothing can leave the machine
   LOG_LEVEL=DEBUG             # shows each bot reply in the worker log
   ```

   Leave every `META_*` variable unset. `docker-compose.yml` sets `ENVIRONMENT=development`,
   which accepts unsigned webhook calls from the simulator.

3. Start the stack (API, worker, admin panel, MongoDB, Redis, and an nginx in front of the panel):

   ```bash
   docker compose up --build -d
   docker compose exec api python scripts/seed_db.py
   ```

   The first build takes about ten minutes; later starts take seconds.

   If your `.env` already holds `MONGO_URI` or `META_*` values from development, that is fine:
   the compose file points `MONGO_URI` at the local `mongo` container, and the dry-run flag
   above keeps WhatsApp off. Compose reads a `$` inside a `.env` value as a variable and warns
   "variable is not set"; a bcrypt `ADMIN_PASSWORD_HASH` does that. The demo does not need it
   (see step 6), so remove it or write each `$` as `$$`.

   The seed creates two pros (a plumber in Tel Aviv, an electrician in Holon/Bat Yam), a pro
   waiting for approval, a week of slots and a dozen sample leads. All its phone numbers are
   in the reserved `9725000000xx` range.

4. Watch the bot's side of the conversation:

   ```bash
   docker compose logs -f worker
   ```

   Every outgoing message appears as a `[DRY-RUN] text to …: '…' — not transmitted` line
   (the first 100 characters; the recipient is masked).

5. In a second terminal, play the customer:

   ```bash
   python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
   python -m pip install httpx
   python tests/simulate_webhook.py
   ```

   The script sends **one** message and exits, so run it again for every reply. It asks for
   the message text first, then for a chat ID: press Enter there to keep the default test
   number (`972000000001`, a reserved range that cannot reach a real subscriber). A good
   script: describe a problem ("יש לי נזילה מתחת לכיור"), answer "כן" to the privacy
   question that comes first, then give an address in Tel Aviv (the seeded plumber's area),
   then answer each of the bot's questions with a new run.

   If every reply after the privacy question is "סליחה, יש לנו עומס כרגע", Gemini refused the
   key: the worker log shows `401 UNAUTHENTICATED`. Create a new key in Google AI Studio.

6. Open the admin panel at http://localhost:8080 (nginx in front of Streamlit; port 8501 is
   not published) and log in as `admin` / `admin123`, the local account the seed creates, to
   see the lead, its status, and the pro it was offered to. Once that account exists the panel
   ignores `ADMIN_PASSWORD`.

   `docker compose ps` should show `api` and `admin` healthy; the worker has no health check.
   `http://localhost:8000/health` returns `{"status": "healthy", ...}`.

## What this shows, and what it does not

It runs the real code paths: the webhook, the ARQ queue, the dispatch guard chain, Gemini,
geo matching, the FSM in Redis and the admin panel. It does not show WhatsApp's own UI or
its reply buttons: the bot's side appears as text in the worker log.

To stop: `docker compose down` (add `-v` to drop the local data).
