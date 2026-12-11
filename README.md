# Proli — AI Automation for Service Professionals

> **Status: archived (December 2026).** Proli was built to pilot stage and wound down before
> launch. The code is kept as a portfolio project; the hosted environments are being shut
> down. To see it working, run it locally in dry-run mode: [docs/DEMO.md](docs/DEMO.md).

**[English](#english) | [עברית](#hebrew)**

---

<a name="english"></a>

**Proli** is an AI-powered WhatsApp CRM and scheduling platform for Israeli service professionals (plumbers, electricians, technicians). It combines a multimodal WhatsApp bot for customer interactions with a full-featured admin panel for business management.

## Core Features

### WhatsApp Bot (Customer-facing)

- **Bulletproof Text-Based Menus** — All interactions use simple numeric (e.g., "1", "2") or keyword (e.g., "אשר", "דחה") replies. Quick-reply buttons (a pro's offer, the consent request, the completion check, the customer's cancel/loyalty/existing-job prompts) and the reschedule slot list only mirror the keywords the text already advertises, so a tap and the typed reply reach the same handler.
- **Customer Status Pull** — Customers send `סטטוס`, `status`, or `?` (exact) at any time to receive an instant, deterministic summary of their active lead. Zero AI cost, works in every state.
- **Dynamic Pro Dashboard** — Professionals receive a real-time status overview (rating, active jobs, availability) when they access the menu or send unknown commands.
- **Availability & Vacation Mode** — Pros can toggle their status ("זמין" / "הפסקה") to control lead flow directly from WhatsApp.
- **Multi-Job Finish** — Pros with multiple active bookings are guided through a selection menu to close the correct job.
- **Zero-Touch Intent Detection** — AI automatically detects if a registered professional needs a service for their own home and seamlessly toggles them into `CUSTOMER_MODE` without manual switching.
- **Emergency Express Lane** — Urgent issues (leaks, electrical fires) bypass strict address requirements if a city is identified, speeding up help when it matters most. A report of fire, smoke, gas, an explosion or electrocution sends the customer the emergency numbers (102/101/100) instead and goes straight to admin review, with no pro offered.
- **Loyalty Matchmaking** — Returning customers are automatically offered their previous successful professional before new matching begins.
- **Self-Service Rescheduling** — Customers with confirmed bookings can reschedule by picking from the professional's live available slots directly in WhatsApp.
- **Progressive Geo Routing** — Finds the best pro within 10 km, expanding to 20 km then 30 km if needed. Falls back to city-name matching for non-geo queries.
- **Rating + Load Balancing** — Prioritizes highest-rated pros; skips any pro carrying 3 or more active leads.
- **Pro Approval Flow** — Every deal requires explicit pro consent via text reply. Customers wait in a soft-hold state (`AWAITING_PRO_APPROVAL`) while the pro reviews and approves or rejects.
- **Transparent Approval** — Customers see the name of the professional being contacted, reducing uncertainty during the wait.
- **Live Handoff (SOS)** — Customer can request a human representative. The bot pauses for a **15-Minute Dynamic Idle Timeout** that resets on every message.
- **SLA Deflection** — If a Pro remains silent for 15 minutes during a handoff, the bot proactively "wakes up" to offer the customer a direct phone call escalation.
- **Multimodal AI** — Analyzes photos, transcribes voice notes, and watches video clips. Mandatory media collection step before estimates.
- **Dynamic Pro Personas** — The AI adopts the assigned pro's pricing, tone, and custom rules during the booking conversation.
- **SOS Auto-Recovery (Healer)** — Detects leads stuck > 60 min and reassigns to a new pro. If no replacement is found, escalates to `PENDING_ADMIN_REVIEW` and notifies the customer.
- **Stale Monitor** — Follows up with pros (4–6 h) and customers (6–24 h) on open leads.
- **Pro Onboarding** — Self-service WhatsApp signup flow for new professionals.
- **Proactive Stuck-Lead Search (`מצא`)** — Pros can pull the oldest `PENDING_ADMIN_REVIEW` lead on demand. Redis-backed per-pro cool-down (10 min) prevents spamming.
- **Admin Routing Wizard (`ניהול`)** — Admin phone number triggers a guided flow to list stuck leads, self-assign, or pick a replacement pro directly from WhatsApp.

### Admin Panel (Manager-facing)

- **Live Dashboard** — Real-time metrics on leads, professionals, and revenue.
- **RBAC** — Owner, Editor, and Viewer roles with full audit logging.
- **Analytics** — Lead funnels, daily volume, pro performance charts.
- **Lead Management** — Full CRUD with inline editing, plus a one-click assignment strip for stuck (`PENDING_ADMIN_REVIEW`) leads that notifies the pro through the same path as the WhatsApp Admin Routing Wizard.
- **Schedule Management** — Daily editor, bulk generator, and recurring weekly templates.
- **Privacy Tools** — GDPR data export and user deletion.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.12+ |
| API | FastAPI + Uvicorn |
| Worker | ARQ (Redis task queue) + APScheduler |
| AI | Google Gemini (Flash Lite 3.1 → Flash 3.8 → Flash 3.6 fallback) |
| Database | MongoDB Atlas (async Motor) |
| Cache / State | Redis |
| Admin UI | Streamlit |
| Media | Cloudinary |
| WhatsApp | Provider facade (`app/providers/whatsapp/`, PRO-86) — dry-run by default; Meta Cloud API (`CloudAPIProvider`, PRO-89) is code-complete but not yet onboarded (PRO-87) |
| Security | Bcrypt, Meta webhook HMAC signature verification, hashed session tokens in Secure cookies |
| Infrastructure | Docker Compose / Railway |

---

## Installation & Setup

### 1. Clone and create environment

```bash
git clone https://github.com/netanel152/proli.git
cd proli
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure `.env`

```env
# Required
GEMINI_API_KEY=...
CLOUDINARY_CLOUD_NAME=...
CLOUDINARY_API_KEY=...
CLOUDINARY_API_SECRET=...

# Optional
MONGO_URI=mongodb+srv://...          # default: mongodb://localhost:27017/proli_db
MONGO_TEST_URI=mongodb+srv://...     # required only for integration tests
ADMIN_PASSWORD=...                   # generate hash: python scripts/generate_admin_hash.py
ADMIN_PHONE=972501234567             # WhatsApp number for SOS alerts
ONCALL_PHONE=972501234567            # on-call number for infra alerts (defaults to ADMIN_PHONE)
WHATSAPP_PROVIDER=dryrun             # dryrun (default) | cloud — cloud selects the PRO-89 CloudAPIProvider (Meta Graph API)
META_ACCESS_TOKEN=...                # secret — required once WHATSAPP_PROVIDER=cloud and WHATSAPP_DRY_RUN is not true
META_APP_SECRET=...                  # secret — signs inbound /webhook/meta; the API refuses to boot in staging/production without it (non-empty), whatever the provider
META_VERIFY_TOKEN=...                # secret — Meta subscription handshake; same rule as META_APP_SECRET
META_PHONE_NUMBER_ID=...             # not secret — Graph API phone-number node id
PUBLIC_BASE_ORIGIN=https://...       # public https origin, no path, on a host that serves /privacy and /terms; unset = messages carry no link
TERMS_ENABLED=false                  # true publishes /terms and its links, only once app/static/terms.html is the approved text
ENVIRONMENT=development              # development | staging | production (anything else fails at startup)
```

`PUBLIC_BASE_ORIGIN` must be a host where `/privacy` and `/terms` reach the API. Behind the local nginx setup (`nginx/nginx.conf`) those paths currently fall through `location /` to Streamlit, so do not point it at an nginx host until they are routed to the API. A malformed value logs an ERROR at boot and the messages go out with no link.

### 3. Seed the database

```bash
python scripts/seed_db.py
python scripts/create_indexes.py
```

---

## Running the App

### Option A: Docker (recommended)

```bash
docker-compose up --build -d
```

| Service | URL |
|---------|-----|
| API | http://localhost:8000 |
| Admin Panel | http://localhost:8501 |
| Worker logs | `docker-compose logs -f worker` |

### Option B: Local development (three terminals)

```bash
# Terminal 1 — FastAPI backend
uvicorn app.main:app --reload --port 8000

# Terminal 2 — Background worker
python -m app.worker

# Terminal 3 — Admin panel
streamlit run admin_panel/main.py
```

---

## Testing

```bash
# All unit tests (no real DB required)
pytest

# Verbose output
pytest -v

# Single file
pytest tests/test_matching_service.py

# Integration tests (requires MONGO_TEST_URI)
pytest -m integration
```

Expected result: the full unit suite passes, with integration tests skipped without `MONGO_TEST_URI`. CI fails a PR that passes fewer tests than `dev` (see `docs/CI_WORKFLOWS.md`).

---

## Documentation

| Doc | Description |
|-----|-------------|
| [Architecture](docs/ARCHITECTURE.md) | System design, data flow, component overview |
| [Logic Flow](docs/DOCUMENTATION_FLOW.md) | Lead lifecycle, AI phases, scheduling |
| [API Docs](docs/API_DOCS.md) | Webhook and health endpoints |
| [Testing Guide](docs/TESTING.md) | Test structure, mocking strategy, writing tests |
| [Operations Guide](docs/OPERATIONS_GUIDE.md) | Running, monitoring, troubleshooting |
| [Scripts](docs/SCRIPTS.md) | Database and simulation scripts |
| [Railway Setup](docs/RAILWAY_SETUP.md) | Cloud deployment guide |
| [CI Workflows](docs/CI_WORKFLOWS.md) | What each workflow does, the test floor, why they look like this |
| [Production Readiness](docs/PRODUCTION_READINESS.md) | Pre-launch checklist |
| [Scaling Guide](docs/SCALING_GUIDE.md) | Horizontal scaling strategies |
| [Parallel Tracks](docs/PARALLEL_TRACKS.md) | One worktree per issue, the Windows shell traps, teardown |
| [Working with Claude](docs/WORKING_WITH_CLAUDE.md) | One topic per chat, no model switch mid-chat, which model for which job |

## Working with Claude Code

The repo carries its own Claude Code configuration, shared through git and validated in the
normal `pytest` run (`tests/test_claude_config.py`):

| what | where |
|------|-------|
| Always-loaded rulebook (size-budgeted) | `CLAUDE.md` |
| Path-scoped reference — loads when a matching file is read | `.claude/rules/*.md` |
| Skills Claude picks up by context (`whatsapp-copy`, `dispatch-guard`, `scheduler-job`) | `.claude/skills/<name>/SKILL.md` |
| Operator commands (`/take-issue`, `/triage`, `/test`, `/health`, …) | `.claude/commands/*.md` |
| Subagents (`code-reviewer`, `test-runner`, `test-writer`, `docs-syncer`, `flow-tracer`, `ux-reviewer`), least privilege per `docs/AGENT_PACK.md` | `.claude/agents/*.md` |
| Hooks — branch/tree context, dangerous-command guard, `.env` protection, `black`/`flake8`, docs-sync reminder, web-session setup | `.claude/settings.json` → `.claude/hooks/` |
| MCP servers (Linear, Sentry, Context7, Railway, Redis; MongoDB via plugin) | `.mcp.json` |

Per-developer overrides go in `CLAUDE.local.md` and `.claude/settings.local.json`, both gitignored.
On Claude Code on the web the `SessionStart` hook builds the venv and a placeholder `.env`, so
tests and linters run there without any manual setup.

---

<a name="hebrew"></a>

<div dir="rtl">

## סקירה בעברית

**Proli** היא פלטפורמת CRM ואוטומציה מבוססת AI לבעלי מקצוע ישראלים (אינסטלטורים, חשמלאים, טכנאים). המערכת משלבת בוט וואטסאפ חכם לשיחה עם לקוחות ופאנל ניהול מלא.

### פיצ'רים מרכזיים

#### בוט וואטסאפ

- **תפריטי טקסט חסינים** — כל האינטראקציות מבוססות על תשובות טקסט פשוטות (מספרים כמו "1", "2" או מילות מפתח כמו "אשר", "דחה"). ללא הסתמכות על כפתורי וואטסאפ שבירים.
- **דשבורד איש מקצוע דינמי** — אנשי מקצוע מקבלים תמונת מצב בזמן אמת (דירוג, עבודות פעילות, סטטוס) בכל כניסה לתפריט או שליחת הודעה לא מוכרת.
- **שליטה בזמינות (מצב חופשה)** — אפשרות למעבר בין מצב "זמין" ל"הפסקה" לשליטה בקבלת לידים חדשים ישירות מוואטסאפ.
- **סיום עבודות מרובות** — ממשק בחירה מובנה לסיום עבודה ספציפית כאשר יש לאיש המקצוע מספר עבודות פעילות במקביל.
- **זיהוי כוונות אוטומטי (Zero-Touch)** — ה-AI מזהה באופן אוטומטי אם איש מקצוע רשום זקוק לשירות עבור עצמו ומעביר אותו למצב לקוח (`CUSTOMER_MODE`) בצורה חלקה.
- **נתיב מהיר לחירום** — תקלות דחופות (פיצוץ צנרת, קצר חשמלי) עוקפות את דרישת הכתובת המלאה ומאפשרות חיבור מהיר לאיש מקצוע ברגע שהעיר זוהתה.
- **שימור לקוחות חכם** — לקוחות חוזרים מקבלים הצעה אוטומטית לחזור לאיש המקצוע שטיפל בהם בעבר בהצלחה.
- **שינוי מועד עצמאי** — לקוחות יכולים לשנות מועד לביקור קיים על ידי בחירה מתוך רשימת תורים פנויים של איש המקצוע ישירות בוואטסאפ.
- **שקיפות מלאה** — הלקוח רואה את שם איש המקצוע אליו הועברה הפנייה, מה שמפחית את חוסר הוודאות בזמן ההמתנה.
- **ניתוב גיאוגרפי פרוגרסיבי** — מחפש איש מקצוע ברדיוס 10 ק"מ, ומרחיב ל-20 ו-30 ק"מ בהתאם לצורך.
- **אישור איש מקצוע** — כל עסקה מחייבת אישור מפורש של איש המקצוע דרך תשובת טקסט (אשר/דחה).
- **מעבר אנושי (SOS)** — לקוח יכול לבקש מענה אנושי. הבוט מושהה לחלון זמן דינמי של 15 דקות שמתאפס עם כל הודעה.
- **SLA Deflection** — אם איש המקצוע לא עונה תוך 15 דקות בזמן שיחה ישירה, הבוט חוזר לטפל בפנייה ומאפשר ללקוח להמשיך לכתוב, בלי להבטיח שיחה טלפונית שהמערכת אינה קובעת בפועל.
- **AI מולטי-מודאלי** — ניתוח תמונות, תמלול הודעות קוליות, צפייה בסרטונים.
- **SOS Healer** — ניתוב מחדש אוטומטי של לידים תקועים, ואסקלציה למנהל אם לא נמצא מחליף.
- **חיפוש יזום של לידים תקועים (`מצא`)** — איש מקצוע יכול למשוך את הליד התקוע הוותיק ביותר. הגבלת קצב ברדיס (10 דק' לאיש מקצוע) מונעת ספאם.
- **אשף ניתוב למנהל (`ניהול`)** — מספר הטלפון של המנהל מפעיל תהליך מובנה להצגת לידים תקועים, הקצאה עצמית או בחירת איש מקצוע חלופי ישירות מוואטסאפ.

#### פאנל ניהול

- דשבורד בזמן אמת, ניהול לידים ואנשי מקצוע, ניהול יומן, אנליטיקה, הרשאות RBAC.

</div>
