import os
import logging
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "8742876217:AAFVvDIENeEFQj6Px8WuIYsE8yzj0O_d67c")
DEFAULT_MANAGER = os.getenv("MANAGER_USERNAME", "@dkashop_manager")

raw_admins = os.getenv("ADMIN_IDS", "8257703750")
ADMIN_IDS = []
for item in raw_admins.split(","):
    item_str = item.strip()
    if item_str.isdigit():
        ADMIN_IDS.append(int(item_str))

DB_PATH = "data/bot_database.db"
RATE_LIMIT = 0.5
