import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
# Parse admin IDs from comma-separated string to a list of integers
admin_ids_str = os.getenv("ADMIN_IDS", "")
if admin_ids_str:
    ADMIN_IDS = [int(x.strip()) for x in admin_ids_str.split(",") if x.strip().isdigit()]
else:
    ADMIN_IDS = []

FEEDBACK_CATEGORIES = [
    "Friday Prayers",
    "Halqas / Study Circles",
    "Social Events",
    "Facilities",
    "General"
]
