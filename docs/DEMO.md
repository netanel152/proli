# Running Proli as a local demo

Proli is archived (December 2026). The hosted staging and production stacks are being shut
down, so this page is the way to see it working: the whole system runs on one laptop, with
no WhatsApp number and nothing sent to anyone.

## What you need

- Docker with Compose.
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
   ADMIN_PASSWORD=...          # 8+ characters; log in to the admin panel with it
   WHATSAPP_PROVIDER=dryrun
   WHATSAPP_DRY_RUN=true       # belt and braces: nothing can leave the machine
   LOG_LEVEL=DEBUG             # shows each bot reply in the worker log
   ```

   Leave every `META_*` variable unset. `docker-compose.yml` sets `ENVIRONMENT=development`,
   which accepts unsigned webhook calls from the simulator.

3. Start the stack (API, worker, admin panel, MongoDB, Redis):

   ```bash
   docker-compose up --build -d
   docker-compose exec api python scripts/seed_db.py
   ```

4. Watch the bot's side of the conversation:

   ```bash
   docker-compose logs -f worker
   ```

   Every outgoing message appears as a `[DRY-RUN] text to ...0001: '…' — not transmitted`
   line (the first 100 characters).

5. In a second terminal, play the customer:

   ```bash
   pip install httpx
   python tests/simulate_webhook.py
   ```

   Press Enter at the chat-ID prompt to keep the default test number (`972000000001`, a
   reserved range that cannot reach a real subscriber). A good script: describe a problem
   ("יש לי נזילה מתחת לכיור"), give an address in a seeded pro's city, then answer the bot's
   questions one message at a time.

6. Open the admin panel at http://localhost:8501 to see the lead appear, its status, and
   the pro it was offered to.

## What this shows, and what it does not

It runs the real code paths: the webhook, the ARQ queue, the dispatch guard chain, Gemini,
geo matching, the FSM in Redis and the admin panel. It does not show WhatsApp's own UI or
buttons; for that, see the recorded walkthrough linked from the README.

To stop: `docker-compose down` (add `-v` to drop the local data).
