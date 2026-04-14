import html
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters
)
import database
from config import FEEDBACK_CATEGORIES, ADMIN_IDS, SECTOR_ADMINS

# States for the feedback conversation
CHOOSING_CATEGORY, TYPING_FEEDBACK = range(2)

# States for the admin conversation
ADMIN_MAIN, ADMIN_FILTER_CATEGORY = range(2, 4)


# ── Feedback flow ─────────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    keyboard = [[InlineKeyboardButton(cat, callback_data=cat)] for cat in FEEDBACK_CATEGORIES]
    keyboard.append([InlineKeyboardButton("Cancel", callback_data="cancel")])

    await update.message.reply_text(
        "Assalamu Alaikum wa Rahmatullah!\n\n"
        "Welcome to the Arba Minch University Muslim Jama'a Feedback Bot.\n\n"
        "Please select the *sector* you want to give feedback for:",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return CHOOSING_CATEGORY


async def category_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    if query.data == "cancel":
        await query.edit_message_text("Feedback cancelled. Use /start anytime to provide feedback.")
        return ConversationHandler.END

    context.user_data['category'] = query.data
    await query.edit_message_text(
        text=f"You selected *{query.data}*.\n\nPlease type your feedback below. This will be stored anonymously.",
        parse_mode='Markdown'
    )
    return TYPING_FEEDBACK


async def receive_feedback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    category = context.user_data.get('category', 'Unknown')
    database.add_feedback(category, update.message.text)
    await update.message.reply_text("Jazakallah Khair! Your anonymous feedback has been recorded safely.")
    context.user_data.clear()
    return ConversationHandler.END


# ── Admin flow ────────────────────────────────────────────────────────────────

def _get_user_role(user_id: int):
    """Returns ('main', None) or ('sector', sector_name) or (None, None)."""
    if user_id in ADMIN_IDS:
        return 'main', None
    if user_id in SECTOR_ADMINS:
        return 'sector', SECTOR_ADMINS[user_id]
    return None, None


async def admin_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_id = update.effective_user.id
    role, sector = _get_user_role(user_id)

    if role is None:
        if update.message:
            await update.message.reply_text("You are not authorized to use the admin panel.")
        return ConversationHandler.END

    context.user_data['role'] = role
    context.user_data['sector'] = sector

    if role == 'main':
        keyboard = [
            [InlineKeyboardButton("View Recent Feedback", callback_data="admin_recent")],
            [InlineKeyboardButton("Filter by Category", callback_data="admin_filter")],
            [InlineKeyboardButton("View Analytics", callback_data="admin_analytics")],
            [InlineKeyboardButton("Exit", callback_data="admin_exit")]
        ]
        text = "Welcome, Main Admin. You can view all sectors."
    else:
        keyboard = [
            [InlineKeyboardButton(f"View Feedback — {sector}", callback_data="admin_my_sector")],
            [InlineKeyboardButton("Exit", callback_data="admin_exit")]
        ]
        text = f"Welcome, {sector} Admin. You can view feedback for your sector only."

    reply_markup = InlineKeyboardMarkup(keyboard)
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup)
    else:
        await update.message.reply_text(text, reply_markup=reply_markup)

    return ADMIN_MAIN


async def admin_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    role = context.user_data.get('role')
    sector = context.user_data.get('sector')

    if query.data == "admin_exit":
        await query.edit_message_text("Exited Admin Panel.")
        return ConversationHandler.END

    elif query.data == "admin_back":
        return await admin_start(update, context)

    # Sector admin: view their sector only
    elif query.data == "admin_my_sector":
        feedbacks = database.get_feedback_by_category(sector)
        if not feedbacks:
            report_text = f"No feedback yet for <b>{sector}</b>."
        else:
            report_text = f"<b>Recent Feedback — {sector}:</b>\n\n"
            for fb in feedbacks[:5]:
                safe_text = html.escape(fb['text'])
                report_text += f"[{fb['timestamp'][:16]}]\n{safe_text}\n\n"
        keyboard = [[InlineKeyboardButton("Back", callback_data="admin_back")]]
        await query.edit_message_text(report_text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))
        return ADMIN_MAIN

    # Main admin only below
    elif query.data == "admin_recent":
        feedbacks = database.get_recent_feedback(limit=5)
        if not feedbacks:
            report_text = "No feedback received yet."
        else:
            report_text = "<b>Last 5 Feedbacks:</b>\n\n"
            for fb in feedbacks:
                safe_text = html.escape(fb['text'])
                report_text += f"[{fb['timestamp'][:16]}] <b>{fb['category']}</b>\n{safe_text}\n\n"
        keyboard = [[InlineKeyboardButton("Back", callback_data="admin_back")]]
        await query.edit_message_text(report_text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))
        return ADMIN_MAIN

    elif query.data == "admin_analytics":
        analytics = database.get_analytics()
        if not analytics:
            report_text = "No feedback data available."
        else:
            report_text = "<b>Feedback Analytics:</b>\n\n"
            for cat, count in analytics.items():
                report_text += f"• <b>{cat}</b>: {count} submissions\n"
        keyboard = [[InlineKeyboardButton("Back", callback_data="admin_back")]]
        await query.edit_message_text(report_text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))
        return ADMIN_MAIN

    elif query.data == "admin_filter":
        keyboard = [[InlineKeyboardButton(cat, callback_data=f"cat_{cat}")] for cat in FEEDBACK_CATEGORIES]
        keyboard.append([InlineKeyboardButton("Back", callback_data="admin_back")])
        await query.edit_message_text("Select a category to view feedback:", reply_markup=InlineKeyboardMarkup(keyboard))
        return ADMIN_FILTER_CATEGORY

    return ADMIN_MAIN


async def admin_filter_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    if query.data == "admin_back":
        return await admin_start(update, context)

    if query.data.startswith("cat_"):
        category = query.data[4:]
        feedbacks = database.get_feedback_by_category(category)
        if not feedbacks:
            report_text = f"No feedback found for <b>{category}</b>."
        else:
            report_text = f"<b>Recent Feedback — {category}:</b>\n\n"
            for fb in feedbacks[:5]:
                safe_text = html.escape(fb['text'])
                report_text += f"[{fb['timestamp'][:16]}]\n{safe_text}\n\n"
        keyboard = [[InlineKeyboardButton("Back to Filter", callback_data="admin_filter")]]
        await query.edit_message_text(report_text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))
        return ADMIN_MAIN

    return ADMIN_FILTER_CATEGORY


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Operation cancelled.", reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END


# ── Handler builders ──────────────────────────────────────────────────────────

def get_feedback_conversation_handler():
    return ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            CHOOSING_CATEGORY: [CallbackQueryHandler(category_choice)],
            TYPING_FEEDBACK: [MessageHandler(filters.TEXT & (~filters.COMMAND), receive_feedback)],
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )

def get_admin_conversation_handler():
    return ConversationHandler(
        entry_points=[CommandHandler('admin', admin_start)],
        states={
            ADMIN_MAIN: [CallbackQueryHandler(admin_main_menu)],
            ADMIN_FILTER_CATEGORY: [CallbackQueryHandler(admin_filter_menu)],
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )
