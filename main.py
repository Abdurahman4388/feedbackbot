import logging
from telegram.ext import ApplicationBuilder
import config
import database
import handlers

# Setup logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

def main():
    """Starts the bot."""
    if not config.BOT_TOKEN:
        logger.error("Please set the TELEGRAM_BOT_TOKEN environment variable in .env")
        return

    # Initialize the database
    database.init_db()
    logger.info("Database initialized.")

    # Build the Application
    app = ApplicationBuilder().token(config.BOT_TOKEN).build()

    # Add conversation handlers
    app.add_handler(handlers.get_feedback_conversation_handler())
    app.add_handler(handlers.get_admin_conversation_handler())

    logger.info("Bot is starting...")
    # Start polling, drop stale updates
    app.run_polling(drop_pending_updates=True)

if __name__ == '__main__':
    main()
