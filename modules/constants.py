"""
Central place for paths, environment variables and the shared logger.
Every other module imports from here, so configuration lives in one spot.
"""

import logging
import os
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

# ------ Paths ------
ROOT_PATH = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_PATH / "data"
CONFIG_DIR = ROOT_PATH / "config"
PROMPTS_DIR = ROOT_PATH / "prompts"

DATA_DIR.mkdir(exist_ok=True)

DB_PATH = DATA_DIR / "cortex.db"
TRACKERS_CONFIG_PATH = CONFIG_DIR / "trackers.json"

# ------ Environment Variables ------
load_dotenv(ROOT_PATH / ".env")

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
OWNER_CHAT_ID = int(os.getenv("OWNER_CHAT_ID", "0"))  # the only user allowed to talk to the bot
TODOIST_API_TOKEN = os.getenv("TODOIST_API_TOKEN", "")
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "claude_cli")

TIMEZONE = ZoneInfo(os.getenv("TIMEZONE", "UTC"))

# daily digest time, format HH:MM
_digest_hour, _digest_minute = os.getenv("DIGEST_TIME", "21:30").split(":")
DIGEST_TIME = time(hour=int(_digest_hour), minute=int(_digest_minute), tzinfo=TIMEZONE)

# ------ Defaults ------
DEFAULT_INSIGHT_DAYS = 7
TELEGRAM_MESSAGE_LIMIT = 4000  # real limit is 4096, keep some margin for HTML tags

# ------ Logger ------
logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s:%(asctime)s:%(name)s:%(message)s",
    handlers=[
        logging.FileHandler(DATA_DIR / "log.txt", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
# python-telegram-bot and httpx are very chatty on INFO
logging.getLogger("httpx").setLevel(logging.WARNING)

logger = logging.getLogger("cortex")
