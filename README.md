# Chowkidaar | Discord Monitoring & Engagement Bot

Chowkidaar is a Discord bot for managing student participation and engagement during community events such as **30 Days of Productivity**. Built with **Python 3.12**, **discord.py**, and **PostgreSQL**, it handles registrations, daily progress submissions, event-day tracking, badges, contest reminders, and participant profile cards.

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-Enabled-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![discord.py](https://img.shields.io/badge/discord.py-2.3-5865F2?style=for-the-badge&logo=discord)](https://discordpy.readthedocs.io/)

<div align="center">

[Website](https://dev-psoc.netlify.app/) ·
[Community Discord](https://discord.gg/SdHhfNYDbx) ·
[Contribute](https://github.com/p-society/chowkidaar/projects?type=classic)

</div>

---

## Features

- **Slash commands:** Register participants, submit daily progress, view profiles and submission status, and check upcoming contests.
- **Registration and profiles:** Associate Discord accounts with participant records and display individual progress.
- **Daily submissions and event tracking:** Record submissions against the event's configured 24-hour windows.
- **Streaks and milestones:** Track participation and award milestone badges for achievements such as Day 5, Day 10, Day 20, and Day 30.
- **Badge and role synchronization:** Keep the badge catalogue synchronized with the database and allocate corresponding Discord roles.
- **Profile cards:** Generate PNG profile cards displaying participant details, streaks, problem-solving progress, and earned badges.
- **Contest reminders:** Track upcoming Codeforces, LeetCode, and CodeChef contests and send scheduled reminders.
- **Persistent storage:** Store registrations, submissions, participation history, badges, and reminder state in PostgreSQL.

## Project Structure

The repository is organized into modular components:

- `cogs/` - Discord commands and event interactions.
- `db/` - Database connections, queries, and data management.
- `utils/` - Shared utilities and application logic.
- `configs/` - Event settings, challenge data, and resource links.
- `scripts/` - Database setup, testing, and maintenance utilities.
- `main.py` - Application entry point.
- `config.py` - Environment and application configuration.

The repository also contains supporting files for dependency management, local development, and deployment.

## Configuration

Chowkidaar keeps event-specific settings and content in JSON files under `configs/`. This allows event details and daily content to be updated without changing the bot's Python code.

### Event configuration

`configs/event_config.json` controls the event start date, duration, administrators, branding, and announcement text.

Example:

```json
{
  "start_date": "2026-12-07",
  "bot_admins": [123456789012345678],
  "branding": {
    "title": "30 Days of Productivity",
    "subtitle": "by The Tech Society · IIIT-BH x IIT-Madras"
  },
  "cp": {
    "duration_days": 30,
    "announcement_intro": "**Day {day} Coding Challenge** 🚀\\n\\n",
    "announcement_outro": "\\n⏰ **Log your progress using `/submit` between 10:00 AM and 10:00 AM the next day (IST)!**"
  }
}
```

**Submission windows:** Each event day is a rolling 24-hour period beginning at **10:00 AM IST** and ending at **10:00 AM IST the following day**. The start is inclusive and the end is exclusive. For the event beginning on 7 December 2026, Day 1 starts at 10:00 AM IST on that date.

Other configuration files:

- `configs/questions.json` maps event days to coding challenges.
- `configs/dev.json` contains daily development and learning resources.

## Requirements

- Python 3.12
- PostgreSQL 16
- Docker and Docker Compose (for the local Docker-based database setup)
- A Discord application/bot and its bot token

## Getting Started: Local Development

The project supports a local PostgreSQL database through Docker. The configuration loader uses `ENVIRONMENT=local` for this setup.

### 1. Clone the repository

```bash
git clone https://github.com/OjasRaj/chowkidaar_IIIT-BHxIITM.git
cd chowkidaar_IIIT-BHxIITM
```

### 2. Create the virtual environment

Install Python 3.12, then create and activate a virtual environment.

**Linux / macOS**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

Create a file named `.env.local` in the project root. Use `.env.example` as a template and configure the values for your environment.

Example:

```ini
ENVIRONMENT=local
DISCORD_TOKEN=your_bot_token_here

# Discord configuration
WATCHED_CHANNEL_ID=123456789012345678
DEV_GUILD_ID=123456789012345678

# Local PostgreSQL
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_secure_password_here
POSTGRES_DB=chowkidaar_db
POSTGRES_HOST=localhost
```

Replace the example Discord IDs and credentials with the values for your own development server. Keep `.env.local` out of version control. Do not commit bot tokens, database passwords, or connection strings.

### 5. Start the local PostgreSQL database

From the project root, run:

```bash
docker compose up -d
```

Allow the database container a few seconds to become ready before proceeding.

### 6. Initialize the database

For a **new local development database**, run:

```bash
python scripts/init_db.py
```

This initializes the database schema and the required seed data. Do not run initialization or reset scripts against a database containing data you need to preserve unless you have checked exactly what those scripts do.

### 7. Start the bot

```bash
python main.py
```

The bot should connect to Discord and log its startup status in the terminal.

## Deployment

For hosted operation, run Chowkidaar as a **persistent process** on a cloud VM or background worker. The bot needs to remain online to receive Discord events and run scheduled tasks. A serverless function that starts only for individual requests is not an appropriate deployment model for this bot.

### Deployment environment

Set the following environment variables in the hosting provider's environment or secret-management settings:

```ini
ENVIRONMENT=neon
DISCORD_TOKEN=your_bot_token_here
NEON_DB_URL=your_neon_postgresql_connection_string
WATCHED_CHANNEL_ID=123456789012345678
DEV_GUILD_ID=123456789012345678
```

- `ENVIRONMENT=neon` selects the hosted Neon PostgreSQL configuration.
- `DISCORD_TOKEN` is the Discord bot token.
- `NEON_DB_URL` is the connection string for the existing Neon database. Use the provider-issued connection string, including its required SSL settings.
- `WATCHED_CHANNEL_ID` is the Discord channel used by the bot for configured event announcements and resources.
- `DEV_GUILD_ID` is the development Discord server ID used for guild-specific command synchronization, where configured.

Do not commit production credentials or put them in the README. Configure them through the hosting provider's secret or environment-variable interface.

### Running the bot on the host

After Python 3.12 is installed and the repository has been checked out, install the dependencies and start the bot:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Configure the hosting platform or process manager to:

- Keep the bot process running continuously.
- Restart it automatically after a crash or host reboot.
- Avoid running multiple bot instances unless the application has explicitly been configured for that.
- Retain application logs so startup errors and runtime issues can be diagnosed.

**Database caution:** The hosted environment should connect to the existing Neon database. Do not run `scripts/init_db.py`, database reset scripts, or test-cleanup scripts against the production database as part of routine deployment. Confirm the schema and migration requirements before making any database changes.

## Offline Profile Card Testing

The profile-card generator can be tested locally without connecting to Discord:

```bash
python scripts/test_card.py
```

The script generates sample profile cards in the `outputs/` directory.

## Contributing

Contributions are welcome. Before submitting changes, test the affected functionality and avoid committing local environment files, credentials, generated output, or temporary test data.

See the [project contribution board](https://github.com/p-society/chowkidaar/projects?type=classic) for project tasks.

## Contributors

<a href="https://github.com/p-society/chowkidaar/graphs/contributors">
  <img src="https://contributors-img.web.app/image?repo=p-society/chowkidaar" alt="Project contributors" />
</a>
