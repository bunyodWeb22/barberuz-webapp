import os
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x}
DB_PATH = os.getenv("DB_PATH", "sartarosh.db")
TZ = ZoneInfo("Asia/Tashkent")
SLOT_STEP = 30          # daqiqa
DAYS_AHEAD = 7          # necha kun oldinga bron qilinadi
REMIND_BEFORE = 60      # eslatma, daqiqa
WEBAPP_URL = os.getenv("WEBAPP_URL", "").strip()
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
GITHUB_REPO = os.getenv("GITHUB_REPO", "").strip()
BONUS_EVERY = 6         # har 6-tashrif chegirmada
BONUS_PERCENT = 50
