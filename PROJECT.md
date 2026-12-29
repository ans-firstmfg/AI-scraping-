# WheelWise PK

**Unified car marketplace aggregator for Pakistan — built by someone who ran the business for 5 years.**

---

## What It Is

WheelWise PK is a full-stack web platform that scrapes, aggregates, and serves car listings from **OLX Pakistan** and **PakWheels** in real time. It also supports car rentals, user-posted ads, AI-powered search, and a news/fuel price feed.

---

## Run WheelWise on Windows

Use PowerShell from the project root. Replace the path below if your checkout is elsewhere.

```powershell
cd C:\Users\ans\Documents\scraping\car-fetching
```

Both startup options use `backend/.env`. On a fresh checkout, create it from the example and set a private random `JWT_SECRET`. Set `ADMIN_EMAIL` to the email you plan to register with for admin access.

```powershell
if (!(Test-Path backend\.env)) {
    Copy-Item backend\.env.example backend\.env
}
```

### Local startup

For a fresh setup, install uv and Node.js with npm, then run the following once from the project root. The existing Windows checkout already has the Python environment, Chromium, and frontend packages.

```powershell
uv python install 3.10
uv sync --locked --python 3.10
.\.venv\Scripts\python.exe -m playwright install --only-shell chromium
npm.cmd --prefix frontend ci
```

**Window 1 — FastAPI** (from the project root)

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --app-dir backend --reload --port 8000
```

Open the [HTML site](http://127.0.0.1:8000/) or check [API health](http://127.0.0.1:8000/health) for `{"status":"healthy","database":"sqlite"}`.

**Window 2 — React** (in a second PowerShell window)

```powershell
cd C:\Users\ans\Documents\scraping\car-fetching\frontend
node node_modules/vite/bin/vite.js --host 127.0.0.1 --strictPort
```

Open the [React site](http://127.0.0.1:5173/). Vite forwards API and WebSocket requests to port 8000. Press `Ctrl+C` in each window to stop the servers.

### Docker startup

Start Docker Desktop and check that `docker info` reports a Linux server. If Docker reports that virtualization is unavailable, check Windows Virtual Machine Platform and hardware virtualization before retrying. [Docker Desktop troubleshooting](https://docs.docker.com/desktop/troubleshoot-and-support/troubleshoot/topics/#docker-desktop-fails-due-to-virtualization-not-working)

From the project root, with port 8000 free, run

```powershell
docker compose up -d --build
docker compose ps
```

Compose serves the [HTML site](http://127.0.0.1:8000/) and [API](http://127.0.0.1:8000/docs) on port 8000. For React, run Window 2 above alongside Docker. Compose mounts `backend/data` for SQLite. Uploaded photos are stored inside the container, so back them up before removing it.

Stop and remove the container with `docker compose down` from the project root.

---

## The Problem It Solves

Pakistan's used car market is fragmented. Buyers jump between OLX, PakWheels, and WhatsApp groups to compare prices. Listings are duplicated, inconsistent, and hard to filter. There is no single trusted source.

This problem was experienced firsthand — running a car business for 5 years and watching clients struggle with it every week.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI (Python) |
| Scrapers | PakWheels via Requests, OLX via Playwright, both parsed with BeautifulSoup |
| Database | SQLite (`backend/data/car_listings.db`) |
| Scheduler | APScheduler (background scrape + RSS jobs) |
| AI / LLM | Cloudflare Workers AI, Llama 3.3 for text and Gemma 4 for photos |
| Frontend | FastAPI HTML pages and a React/Vite app |
| Infra | Docker + docker-compose |

---

## Key Features

- **Live scraping** — PakWheels and OLX listings streamed to the browser with marketplace-specific error messages
- **Listings API** — normalized, deduplicated car listings with search and filters
- **Rent module** — rent car listings with a dedicated dashboard (`rent.html`, `rent-dashboard.html`)
- **Sell / Post-Ad** — users can post their own car ads with image uploads
- **AI Search** — Cloudflare Workers AI translates searches into marketplace URLs
- **Vision Analysis** — car image analysis using AI
- **Spam Detection** — AI-based spam filtering on listings
- **Auth** — user registration, login, settings
- **Admin panel** — admin API and dashboard
- **News & Fuel Prices** — RSS polling for automotive news and fuel price updates

---

## Cloudflare Workers AI

AI search and photo autofill require `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` in `backend/.env`. Use a Workers AI token scoped to your account. After changing these values, restart FastAPI locally or run `docker compose up -d --force-recreate` to reload the container environment. The admin Settings page shows whether credentials are configured.

- `@cf/meta/llama-3.3-70b-instruct-fp8-fast` handles search links, listing chat, rental filters, descriptions and demand insights. Optional spam scoring and listing enrichment use the same model.
- `@cf/google/gemma-4-26b-a4b-it` analyzes vehicle photos for seller, showroom and rental forms.
- Manual ads, the vehicle walk-around worksheet, saved listing filters, rental bookings and price statistics work without AI credentials.

## Project Structure

```
car-fetching/
├── backend/
│   ├── main.py              # FastAPI app entrypoint
│   ├── routes/              # listings, rent, sell, search, admin, auth APIs
│   ├── services/            # AI, image, auth, spam services
│   ├── scraper/             # PakWheels, OLX and URL normalization
│   ├── docs/                # marketplace search patterns and extraction rules
│   ├── scripts/             # database maintenance
│   ├── jobs/                # scheduled scrape + RSS jobs
│   ├── static/              # frontend HTML pages
│   └── db.py                # database connection
├── frontend/                # React and Vite
├── scripts/                 # Docker deployment and VPS setup
├── Dockerfile
└── docker-compose.yml
```

---

## LinkedIn Post

> 5 years in the car business taught me one painful lesson — finding the right car at the right price in Pakistan is a nightmare.
>
> Buyers waste hours jumping between OLX, PakWheels, and a dozen WhatsApp groups. Prices are inconsistent. Listings are duplicated. And nobody has a single place to compare everything in real time.
>
> I lived this problem as a car business owner. My clients lived it too. Every single week, someone would ask me: *"Bhai, kahan se dhundun? Sab jagah alag alag rates hain."*
>
> So I built the solution myself.
>
> Meet **WheelWise PK** — an AI-augmented car listing platform that:
> - Scrapes live listings from OLX & PakWheels using headless browser automation
> - Aggregates, deduplicates, and normalizes data in real time
> - Gives buyers and sellers a clean, unified view of the market
>
> The technical challenge was real — both platforms are fully client-side React apps. Traditional scrapers return empty pages. I had to build Playwright-based renderers, write regex patterns that survive CSS hash changes on every deploy, and wrap it all in a FastAPI backend with scheduled jobs and AI-powered search.
>
> With AI assistance, what would've taken 6+ months to figure out solo — I shipped in weeks.
>
> This isn't a side project. This is a market problem I watched go unsolved for 5 years, and now I have the tools to fix it.
>
> If you're in the automotive space in Pakistan, or building something similar — let's connect.
>
> **#Pakistan #CarMarket #WebScraping #FastAPI #AI #IndieHacker #WheelWise #Startup**

---

## Status

- Branch: `rentcar-feature`
- Rent car module: complete
- Core scraping + listings: complete
- AI search + vision: integrated
- Deploy: Dockerized
