import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# Main admins — can view ALL sectors
admin_ids_str = os.getenv("ADMIN_IDS", "")
if admin_ids_str:
    ADMIN_IDS = [int(x.strip()) for x in admin_ids_str.split(",") if x.strip().isdigit()]
else:
    ADMIN_IDS = []

# Sector admins — format in .env: SECTOR_ADMINS=111:Amir,222:Bayt al-Maal
# Maps telegram_id (int) -> sector name (str)
SECTOR_ADMINS = {}
sector_admins_str = os.getenv("SECTOR_ADMINS", "")
if sector_admins_str:
    for entry in sector_admins_str.split(","):
        entry = entry.strip()
        if ":" in entry:
            parts = entry.split(":", 1)
            if parts[0].strip().isdigit():
                SECTOR_ADMINS[int(parts[0].strip())] = parts[1].strip()



FEEDBACK_CATEGORIES = [
    "Main Amir",
    "Vise Amir",
    "Dawah Wel Irshad",
    "Beytal Maal",
    "Ziyara and Social",
    "Ummu Mabead Charity",
    "Supportive",
    "Academic and Training",
    "Social Media and Communication",
]

SIDES = ["👨 Male", "👩 Female"]

FEEDBACK_TYPES = [
    ("📣 Complaint", "Complaint"),
    ("💡 Suggestion", "Suggestion"),
    ("🌱 Constructive Feedback", "Constructive Feedback"),
    ("🙏 Appreciation", "Appreciation"),
    ("❓ Question", "Question"),
]
