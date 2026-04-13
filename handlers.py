import html
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters
)
import database
from config import FEEDBACK_CATEGORIES, ADMIN_IDS

# States for the feedback conversation
CHOOSING_CATEGORY, TYPING_FEEDBACK = range(2)

# States for the admin conversation (filtering)
ADMIN_MAIN, ADMIN_FILTER_CATEGORY = range(2, 4)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Starts the feedback conversation and asks for the category."""
    keyboard = []
    for cat in FEEDBACK_CATEGORIES:
        keyboard.append([InlineKeyboardButton(cat, callback_data=cat)])
    
    keyboard.append([InlineKeyboardButton("Cancel", callback_data="cancel")])
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        "Assalamu Alaikum! Welcome to the feedback bot.\n\n"
        "Your feedback is completely anonymous. Please select the category you want to provide feedback for:",
        reply_markup=reply_markup
    )
    return CHOOSING_CATEGORY

async def category_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Stores the selected category and asks for the feedback."""
    query = update.callback_query
    await query.answer()

    if query.data == "cancel":
        await query.edit_message_text(text="Feedback cancelled. You can use /start anytime to provide feedback.")
        return ConversationHandler.END

    # Store the category in user_data
    context.user_data['category'] = query.data
    
    await query.edit_message_text(
        text=f"You selected *{query.data}*.\n\nPlease type your feedback below. This will be stored anonymously.",
        parse_mode='Markdown'
    )
    return TYPING_FEEDBACK

async def receive_feedback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Receives the feedback text and saves it to the database."""
    category = context.user_data.get('category', 'Unknown')
    text = update.message.text

    # Save to SQLite database
    database.add_feedback(category, text)

    await update.message.reply_text(
        "Jazakallah Khair! Your anonymous feedback has been recorded safely."
    )
    
    # Cleanup user_data
    context.user_data.clear()
    
    return ConversationHandler.END


async def admin_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Entry point for admins."""
    user_id = update.effective_user.id
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("You are not authorized to use the admin panel.")
        return ConversationHandler.END

    keyboard = [
        [InlineKeyboardButton("View Recent Feedback", callback_data="admin_recent")],
        [InlineKeyboardButton("Filter by Category", callback_data="admin_filter")],
        [InlineKeyboardButton("View Analytics", callback_data="admin_analytics")],
        [InlineKeyboardButton("Exit Admin", callback_data="admin_exit")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    # Use reply_text if it's a message, edit_message_text if it's a callback query
    text="Welcome to the Admin Panel. What would you like to do?"
    if update.message:
        await update.message.reply_text(text, reply_markup=reply_markup)
    else:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup)
        
    return ADMIN_MAIN

async def admin_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handles choices from the main admin menu."""
    query = update.callback_query
    await query.answer()

    if query.data == "admin_exit":
        await query.edit_message_text("Exited Admin Panel.")
        return ConversationHandler.END
        
    elif query.data == "admin_recent":
        feedbacks = database.get_recent_feedback(limit=5)
        if not feedbacks:
            report_text = "No feedback received yet."
        else:
            report_text = "<b>Last 5 Feedbacks:</b>\n\n"
            for fb in feedbacks:
                safe_text = html.escape(fb['text'])
                report_text += f"[{fb['timestamp'][:16]}] <b>{fb['category']}</b>\n{safe_text}\n\n"
        
        # Add a back button
        keyboard = [[InlineKeyboardButton("Back", callback_data="admin_back")]]
        await query.edit_message_text(report_text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))
        return ADMIN_MAIN
        
    elif query.data == "admin_analytics":
        analytics = database.get_analytics()
        if not analytics:
            report_text = "No feedback data available for analytics."
        else:
            report_text = "<b>Feedback Analytics:</b>\n\n"
            for cat, count in analytics.items():
                report_text += f"• <b>{cat}</b>: {count} submissions\n"
                
        keyboard = [[InlineKeyboardButton("Back", callback_data="admin_back")]]
        await query.edit_message_text(report_text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))
        return ADMIN_MAIN
        
    elif query.data == "admin_filter":
        keyboard = []
        for cat in FEEDBACK_CATEGORIES:
            keyboard.append([InlineKeyboardButton(cat, callback_data=f"cat_{cat}")])
        keyboard.append([InlineKeyboardButton("Back", callback_data="admin_back")])
        
        await query.edit_message_text(
            "Select a category to view recent feedback:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return ADMIN_FILTER_CATEGORY
        
    elif query.data == "admin_back":
        # Simply re-render the main menu
        return await admin_start(update, context)

async def admin_filter_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handles choices in the filter menu."""
    query = update.callback_query
    await query.answer()
    
    if query.data == "admin_back":
        return await admin_start(update, context)
        
    if query.data.startswith("cat_"):
        category = query.data[4:] # Strip 'cat_' prefix
        feedbacks = database.get_feedback_by_category(category)
        
        if not feedbacks:
            report_text = f"No feedback found for category: <b>{category}</b>."
        else:
            # Get latest 5
            feedbacks = feedbacks[:5]
            report_text = f"<b>Recent Feedback - {category}:</b>\n\n"
            for fb in feedbacks:
                safe_text = html.escape(fb['text'])
                report_text += f"[{fb['timestamp'][:16]}]\n{safe_text}\n\n"
                
        keyboard = [[InlineKeyboardButton("Back to Filter", callback_data="admin_filter")]]
        await query.edit_message_text(report_text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))
        return ADMIN_MAIN # Return to main so they can tap back

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancels and ends the conversation."""
    await update.message.reply_text(
        "Operation cancelled.", reply_markup=ReplyKeyboardRemove()
    )
    return ConversationHandler.END

# Build handlers to be imported by main.py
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
