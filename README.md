# 📹 Telegram Video Bot

A production-ready Telegram bot that receives videos from authorized users, lets them assign a title via reply, then downloads and saves the video to date-partitioned storage on your VPS.

Built with **Python 3.12**, **python-telegram-bot v22.8** (async), **SQLite**, and **Docker** — optimized for **ARM64** deployment on **CasaOS / Portainer**.

---

## 📁 Project Structure

```
BotUploader/
├── bot/
│   ├── __init__.py          # Package init
│   ├── main.py              # Entry point — wires handlers, runs polling
│   ├── config.py            # Environment variable loader & validation
│   ├── database.py          # Async SQLite (pending_videos + uploads)
│   ├── handlers.py          # Telegram update handlers
│   ├── storage.py           # File download, sanitisation, persistence
│   └── utils.py             # Pure utility functions
├── healthcheck.py           # Docker HEALTHCHECK probe
├── Dockerfile               # Multi-arch (ARM64 + AMD64)
├── docker-compose.yml       # Compose stack for Portainer
├── requirements.txt         # Python dependencies
├── .env.example             # Environment variable template
├── .dockerignore            # Build context exclusions
└── README.md                # This file
```

---

## ⚙️ Configuration

Copy `.env.example` to `.env` and fill in the values:

```bash
cp .env.example .env
```

| Variable | Description | Default |
|---|---|---|
| `BOT_TOKEN` | Telegram Bot API token from [@BotFather](https://t.me/BotFather) | *(required)* |
| `ALLOWED_USERS` | Comma-separated Telegram user IDs | *(required)* |
| `STORAGE_PATH` | Video storage path inside the container | `/storage/videos` |
| `DATABASE_PATH` | SQLite database path inside the container | `/data/bot.db` |
| `DOWNLOAD_MAX_RETRIES` | Max download retry attempts | `3` |
| `DOWNLOAD_RETRY_DELAY` | Base delay (seconds) between retries | `2.0` |

### Finding Your Telegram User ID

Send `/start` to [@userinfobot](https://t.me/userinfobot) — it will reply with your numeric ID.

---

## 🚀 Deployment

### Option A: Docker Compose (SSH)

```bash
# 1. Clone or copy project to your VPS
scp -r BotUploader/ user@your-vps:/opt/telegram-video-bot/

# 2. SSH into your VPS
ssh user@your-vps

# 3. Navigate to project
cd /opt/telegram-video-bot

# 4. Create .env
cp .env.example .env
nano .env   # fill in BOT_TOKEN and ALLOWED_USERS

# 5. Create host directories for persistent data
sudo mkdir -p /DATA/AppData/telegram-video-bot/data
sudo mkdir -p /DATA/AppData/telegram-video-bot/storage

# 6. Build and start
docker compose up -d --build

# 7. Check logs
docker compose logs -f
```

### Option B: Portainer Stack (CasaOS)

1. **Open Portainer** from CasaOS dashboard.
2. Go to **Stacks → Add Stack**.
3. Name it: `telegram-video-bot`
4. **Build method:** Choose "Repository" or "Upload" depending on how you transfer files.

#### If using "Web editor" (paste Compose):

1. Paste the contents of `docker-compose.yml` into the web editor.
2. Under **Environment variables**, add:
   - `BOT_TOKEN` = your bot token
   - `ALLOWED_USERS` = comma-separated user IDs
3. Replace the `env_file` section with `environment` in the compose:

```yaml
    environment:
      - BOT_TOKEN=${BOT_TOKEN}
      - ALLOWED_USERS=${ALLOWED_USERS}
      - STORAGE_PATH=/storage/videos
      - DATABASE_PATH=/data/bot.db
```

4. Click **Deploy the stack**.

#### If using "Upload":

1. Upload the entire project directory (with `.env` configured).
2. Portainer will auto-detect the `docker-compose.yml`.
3. Click **Deploy the stack**.

### Post-Deployment Verification

```bash
# Check container status
docker ps | grep telegram-video-bot

# Check health
docker inspect --format='{{.State.Health.Status}}' telegram-video-bot

# View logs
docker logs -f telegram-video-bot

# Test the bot — send /status in Telegram
```

---

## 📖 How It Works

### Workflow

```
User sends video
       │
       ▼
Bot saves to DB (pending_videos)
       │
       ▼
Bot replies: "📹 Video received. Reply with the desired title."
       │
       ▼
User replies to the video message with title text
       │
       ▼
Bot downloads video → sanitizes filename → saves to /storage/videos/YYYY/MM/DD/
       │
       ▼
Bot logs upload (uploads table) → marks pending as completed
       │
       ▼
Bot confirms: "✅ Video saved successfully!"
```

### Storage Structure

```
/storage/videos/
└── 2026/
    └── 06/
        └── 17/
            ├── tutorial-docker-vps.mp4
            ├── tutorial-docker-vps_1.mp4    ← auto-deduplicated
            └── my-awesome-video.mp4
```

### Filename Sanitisation

| Input | Output |
|---|---|
| `Tutorial Docker VPS` | `tutorial-docker-vps.mp4` |
| `My Awesome Video!!!` | `my-awesome-video.mp4` |
| `  Héllo   Wörld  ` | `hello-world.mp4` |
| `///bad///chars///` | `badchars.mp4` |
| *(empty)* | `video.mp4` |

### Database Schema

**`pending_videos`** — tracks videos awaiting a title:

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER PK | Auto-increment |
| `user_id` | INTEGER | Telegram user ID |
| `chat_id` | INTEGER | Chat where video was sent |
| `message_id` | INTEGER | Message ID of the video |
| `file_id` | TEXT | Telegram file reference |
| `created_at` | TEXT | ISO timestamp |
| `status` | TEXT | `pending` / `completed` / `failed` |

**`uploads`** — audit log of successful saves:

| Column | Type | Description |
|---|---|---|
| `id` | INTEGER PK | Auto-increment |
| `user_id` | INTEGER | Telegram user ID |
| `original_title` | TEXT | Title as typed by user |
| `saved_filename` | TEXT | Sanitised filename on disk |
| `file_size` | INTEGER | Bytes |
| `storage_path` | TEXT | Full path on disk |
| `uploaded_at` | TEXT | ISO timestamp |

---

## 🔧 Maintenance

### View Database

```bash
# Enter the container
docker exec -it telegram-video-bot bash

# Use sqlite3
python -c "
import sqlite3
conn = sqlite3.connect('/data/bot.db')
for row in conn.execute('SELECT * FROM uploads ORDER BY uploaded_at DESC LIMIT 10'):
    print(row)
"
```

### Backup

```bash
# Backup database
cp /DATA/AppData/telegram-video-bot/data/bot.db ~/backups/bot_$(date +%Y%m%d).db

# Backup videos
tar -czf ~/backups/videos_$(date +%Y%m%d).tar.gz /DATA/AppData/telegram-video-bot/storage/
```

### Update Bot

```bash
cd /opt/telegram-video-bot
git pull  # or re-upload files
docker compose up -d --build
```

---

## 🛡️ Features

- ✅ **Whitelist-only access** — only permitted user IDs can interact
- ✅ **Persistent state** — SQLite survives container restarts
- ✅ **Retry downloads** — configurable retries with exponential backoff
- ✅ **File deduplication** — auto-suffixed filenames prevent overwrites
- ✅ **Video document support** — handles `video/*` MIME documents
- ✅ **Forwarded video support** — works with forwarded content
- ✅ **Date-partitioned storage** — `YYYY/MM/DD/` directory structure
- ✅ **Docker healthcheck** — probes DB existence + storage writability
- ✅ **Graceful shutdown** — clean DB close on SIGTERM
- ✅ **Structured logging** — timestamped stdout for Portainer console
- ✅ **ARM64 compatible** — tested on Armbian ARM64
- ✅ **Memory-limited** — 512MB cap to protect SBC hosts

---

## 📜 License

MIT — use freely.
