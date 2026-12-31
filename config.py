import os
from dotenv import load_dotenv

load_dotenv()

# Bot Configuration
BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
ADMIN_IDS = list(map(int, os.getenv("ADMIN_IDS", "").split(","))) if os.getenv("ADMIN_IDS") else []

# Database
DATABASE_PATH = os.getenv("DATABASE_PATH", "giveaway_bot.db")

# Bot Settings
BOT_USERNAME = os.getenv("BOT_USERNAME", "giveaway_bot")
DEFAULT_LANGUAGE = "ru"

# Pagination
ITEMS_PER_PAGE = 5

# Giveaway Settings
MAX_GIVEAWAY_DURATION_DAYS = 30
MIN_GIVEAWAY_DURATION_MINUTES = 5
MAX_WINNERS = 100
MAX_PRIZE_LENGTH = 200
MAX_DESCRIPTION_LENGTH = 1000

# Channel Settings
REQUIRE_CHANNEL_SUBSCRIPTION = True  # Require users to subscribe to channel to participate