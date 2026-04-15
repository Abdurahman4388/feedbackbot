import html
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)
import database
from config import FEEDBACK_CATEGORIES, FEEDBACK_TYPES, ADMIN_IDS, SECTOR_ADMINS

# ── States ────────────────────────────────────────────────────────────────────
CHOOSING_SIDE, CHOOSING_CATEGORY, CHOOSING_TYPE, TYPING_FEEDBACK, CONFIRM_FEEDBACK = range(5)
ADMIN_MAIN, ADMIN_FILTER_CATEGORY, ADMIN_VIEW_PAGE = range(5, 8)

PAGE_SIZE = 5


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_user_role(user_id: int):
    if user_id in ADMIN_IDS:
        return 'main', None
    if user_id in SECTOR_ADMINS:
        return 'sector', SECTOR_ADMINS[user_id]
    return None, None


def _paginate(feedbacks: list, page: int):
    start = page * PAGE_SIZE
    return feedbacks[start:start + PAGE_SIZE], len(feedbacks)


def _feedback_text(feedbacks: list, title: str, page: int, show_sender: bool = False):
    items, total = _paginate(feedbacks, page)
    pages = max(1, -(-total // PAGE_SIZE))
    text = f"<b>{title}</b>  <i>(Page {page+1}/{pages})</i>\n\n"
    if not items:
        text += "No feedback found."
    else:
        for i, fb in enumerate(items, start=page * PAGE_SIZE + 1):
            safe = html.escape(fb['text'])
            ftype = fb.get('feedback_type', 'General')
            side = fb.get('side', '')
            side_tag = f" | {'👨' if side == 'Male' else '👩'} {side}" if side else ""
            sender_tag = f"\n🔍 <i>Sender: {html.escape(str(fb.get('sender_id', 'N/A')))}</i>" if show_sender and fb.get('sender_id') else ""
            text += f"<b>{i}.</b> [{fb['timestamp'][:16]}]\n📌 {fb['category']}{side_tag} | 🏷 {ftype}\n{safe}{sender_tag}\n\n"
    return text, total, pages


def _nav_buttons(page: int, pages: int, prefix: str, back_cb: str):
    row = []
    if page > 0:
        row.append(InlineKeyboardButton("⬅️ Prev", callback_data=f"{prefix}_page_{page-1}"))
    if page < pages - 1:
        row.append(InlineKeyboardButton("Next ➡️", callback_data=f"{prefix}_page_{page+1}"))
    keyboard = []
    if row:
        keyboard.append(row)
    keyboard.append([InlineKeyboardButton("🔙 Back", callback_data=back_cb)])
    return InlineKeyboardMarkup(keyboard)


# ── User flow ─────────────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_id = update.effective_user.id
    role, _ = _get_user_role(user_id)

    if role is not None:
        # Admin sees role choice first
        keyboard = [
            [InlineKeyboardButton("📝 Give Feedback", callback_data="role_user")],
            [InlineKeyboardButton("🛡 Admin Panel", callback_data="role_admin")],
        ]
        await update.message.reply_text(
            "🕌 <b>Assalamu Alaikum wa Rahmatullah!</b>\n\n"
            "Welcome to the <b>Arba Minch University Muslim Jama'a</b> Feedback Bot.\n\n"
            "👇 How would you like to proceed?",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return CHOOSING_SIDE

    # Regular user — ask side first
    return await _ask_side(update.message)


async def _ask_side(message) -> int:
    keyboard = [
        [InlineKeyboardButton("👨 Male Side", callback_data="side_Male")],
        [InlineKeyboardButton("👩 Female Side", callback_data="side_Female")],
        [InlineKeyboardButton("❌ Cancel", callback_data="fb_cancel")],
    ]
    await message.reply_text(
        "🕌 <b>Assalamu Alaikum wa Rahmatullah!</b>\n\n"
        "Welcome to the <b>Arba Minch University Muslim Jama'a</b> Feedback Bot.\n\n"
        "👇 Which side are you from?",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return CHOOSING_SIDE


async def side_or_role_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    # Admin chose Admin Panel
    if query.data == "role_admin":
        user_id = update.effective_user.id
        role, sector = _get_user_role(user_id)
        context.user_data['role'] = role
        context.user_data['sector'] = sector

        if role == 'main':
            keyboard = [
                [InlineKeyboardButton("📬 Recent Feedback", callback_data="admin_recent")],
                [InlineKeyboardButton("🗂 Filter by Sector", callback_data="admin_filter")],
                [InlineKeyboardButton("📊 Analytics", callback_data="admin_analytics")],
                [InlineKeyboardButton("❌ Exit", callback_data="admin_exit")],
            ]
            text = "🛡 <b>Main Admin Panel</b>\n\nYou have access to all sectors."
        else:
            keyboard = [
                [InlineKeyboardButton(f"📬 View — {sector}", callback_data="admin_my_sector")],
                [InlineKeyboardButton("❌ Exit", callback_data="admin_exit")],
            ]
            text = f"🛡 <b>Admin Panel</b>\n\nYour sector: <b>{sector}</b>"

        await query.edit_message_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))
        return ADMIN_MAIN

    # Admin chose Give Feedback — ask side
    if query.data == "role_user":
        keyboard = [
            [InlineKeyboardButton("👨 Male Side", callback_data="side_Male")],
            [InlineKeyboardButton("👩 Female Side", callback_data="side_Female")],
            [InlineKeyboardButton("❌ Cancel", callback_data="fb_cancel")],
        ]
        await query.edit_message_text(
            "👇 Which side are you from?",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return CHOOSING_SIDE

    # Side selected
    if query.data.startswith("side_"):
        side = query.data[5:]
        context.user_data['side'] = side
        keyboard = [[InlineKeyboardButton(f"📌 {cat}", callback_data=f"fb_{cat}")] for cat in FEEDBACK_CATEGORIES]
        keyboard.append([InlineKeyboardButton("❌ Cancel", callback_data="fb_cancel")])
        await query.edit_message_text(
            f"{'👨' if side == 'Male' else '👩'} <b>{side} Side</b>\n\n"
            "👇 Select the sector you want to give feedback for:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return CHOOSING_CATEGORY

    if query.data == "fb_cancel":
        await query.edit_message_text("❌ Cancelled. Use /start anytime to give feedback.")
        return ConversationHandler.END

    return CHOOSING_SIDE


async def category_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    if query.data == "fb_cancel":
        await query.edit_message_text("❌ Cancelled. Use /start anytime to give feedback.")
        return ConversationHandler.END

    category = query.data[3:]  # strip 'fb_'
    context.user_data['category'] = category

    keyboard = [[InlineKeyboardButton(label, callback_data=f"type_{value}")] for label, value in FEEDBACK_TYPES]
    keyboard.append([InlineKeyboardButton("❌ Cancel", callback_data="fb_cancel")])

    side = context.user_data.get('side', '')
    await query.edit_message_text(
        f"{'👨' if side == 'Male' else '👩'} <b>{side} Side</b>\n"
        f"📌 <b>Sector:</b> {category}\n\n"
        "👇 What type of feedback would you like to give?",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return CHOOSING_TYPE


async def type_choice(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    if query.data == "fb_cancel":
        await query.edit_message_text("❌ Cancelled. Use /start anytime to give feedback.")
        return ConversationHandler.END

    feedback_type = query.data[5:]  # strip 'type_'
    context.user_data['feedback_type'] = feedback_type
    category = context.user_data.get('category')
    side = context.user_data.get('side', '')

    await query.edit_message_text(
        f"{'👨' if side == 'Male' else '👩'} <b>{side} Side</b>\n"
        f"📌 <b>Sector:</b> {category}\n"
        f"🏷 <b>Type:</b> {feedback_type}\n\n"
        "✏️ Please type your feedback below.\n"
        "<i>Your feedback is stored anonymously.</i>",
        parse_mode="HTML"
    )
    return TYPING_FEEDBACK


async def receive_feedback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data['feedback_text'] = update.message.text
    # Store sender info silently — never shown to user
    user = update.effective_user
    sender_info = f"@{user.username}" if user.username else f"{user.first_name} (ID: {user.id})"
    context.user_data['sender_id'] = sender_info
    category = context.user_data.get('category')
    feedback_type = context.user_data.get('feedback_type')
    side = context.user_data.get('side', '')

    keyboard = [
        [InlineKeyboardButton("✅ Confirm & Send", callback_data="confirm_yes")],
        [InlineKeyboardButton("✏️ Re-type", callback_data="confirm_no")],
        [InlineKeyboardButton("❌ Cancel", callback_data="confirm_cancel")],
    ]
    await update.message.reply_text(
        f"📋 <b>Review your feedback:</b>\n\n"
        f"{'👨' if side == 'Male' else '👩'} <b>Side:</b> {side}\n"
        f"📌 <b>Sector:</b> {category}\n"
        f"🏷 <b>Type:</b> {feedback_type}\n"
        f"💬 <b>Feedback:</b> {html.escape(update.message.text)}\n\n"
        "Confirm submission?",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return CONFIRM_FEEDBACK


async def confirm_feedback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    if query.data == "confirm_yes":
        database.add_feedback(
            context.user_data['category'],
            context.user_data['feedback_text'],
            context.user_data.get('feedback_type', 'General'),
            context.user_data.get('side', 'Unknown'),
            context.user_data.get('sender_id')
        )
        await query.edit_message_text(
            "✅ <b>Jazakallah Khair!</b>\n\nYour anonymous feedback has been recorded safely. 🙏",
            parse_mode="HTML"
        )
        context.user_data.clear()
        return ConversationHandler.END

    elif query.data == "confirm_no":
        await query.edit_message_text("✏️ Please type your feedback again:", parse_mode="HTML")
        return TYPING_FEEDBACK

    elif query.data == "confirm_cancel":
        await query.edit_message_text("❌ Feedback cancelled.")
        context.user_data.clear()
        return ConversationHandler.END


# ── Admin flow ────────────────────────────────────────────────────────────────

async def admin_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_id = update.effective_user.id
    role, sector = _get_user_role(user_id)

    if role is None:
        if update.message:
            await update.message.reply_text("⛔ You are not authorized to use the admin panel.")
        return ConversationHandler.END

    context.user_data['role'] = role
    context.user_data['sector'] = sector

    if role == 'main':
        keyboard = [
            [InlineKeyboardButton("📬 Recent Feedback", callback_data="admin_recent")],
            [InlineKeyboardButton("🗂 Filter by Sector", callback_data="admin_filter")],
            [InlineKeyboardButton("📊 Analytics", callback_data="admin_analytics")],
            [InlineKeyboardButton("❌ Exit", callback_data="admin_exit")],
        ]
        text = "🛡 <b>Main Admin Panel</b>\n\nYou have access to all sectors."
    else:
        keyboard = [
            [InlineKeyboardButton(f"📬 View — {sector}", callback_data="admin_my_sector")],
            [InlineKeyboardButton("❌ Exit", callback_data="admin_exit")],
        ]
        text = f"🛡 <b>Admin Panel</b>\n\nYour sector: <b>{sector}</b>"

    reply_markup = InlineKeyboardMarkup(keyboard)
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(text, parse_mode="HTML", reply_markup=reply_markup)
    else:
        await update.message.reply_text(text, parse_mode="HTML", reply_markup=reply_markup)

    return ADMIN_MAIN


async def admin_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    sector = context.user_data.get('sector')

    if query.data == "admin_exit":
        await query.edit_message_text("👋 Exited Admin Panel.")
        return ConversationHandler.END

    elif query.data == "admin_back":
        return await admin_start(update, context)

    elif query.data == "admin_my_sector":
        feedbacks = database.get_feedback_by_category(sector)
        context.user_data['view_feedbacks'] = feedbacks
        context.user_data['view_page'] = 0
        context.user_data['view_title'] = f"Feedback — {sector}"
        text, total, pages = _feedback_text(feedbacks, f"Feedback — {sector}", 0, show_sender=False)
        markup = _nav_buttons(0, pages, "page", "admin_back")
        await query.edit_message_text(text, parse_mode="HTML", reply_markup=markup)
        return ADMIN_VIEW_PAGE

    elif query.data == "admin_recent":
        feedbacks = database.get_recent_feedback(limit=50)
        context.user_data['view_feedbacks'] = feedbacks
        context.user_data['view_page'] = 0
        context.user_data['view_title'] = "Recent Feedback — All Sectors"
        text, total, pages = _feedback_text(feedbacks, "Recent Feedback — All Sectors", 0, show_sender=True)
        markup = _nav_buttons(0, pages, "page", "admin_back")
        await query.edit_message_text(text, parse_mode="HTML", reply_markup=markup)
        return ADMIN_VIEW_PAGE

    elif query.data == "admin_analytics":
        analytics = database.get_analytics()
        if not analytics:
            report = "📊 <b>Analytics</b>\n\nNo feedback data yet."
        else:
            total = sum(analytics.values())
            report = "📊 <b>Feedback Analytics</b>\n\n"
            for cat, count in sorted(analytics.items(), key=lambda x: -x[1]):
                bar = "█" * min(count, 10)
                report += f"<b>{cat}</b>\n{bar} {count}\n\n"
            report += f"<b>Total submissions: {total}</b>"
        keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="admin_back")]]
        await query.edit_message_text(report, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(keyboard))
        return ADMIN_MAIN

    elif query.data == "admin_filter":
        keyboard = [
            [InlineKeyboardButton("👨 Male Side", callback_data="filter_side_Male"),
             InlineKeyboardButton("👩 Female Side", callback_data="filter_side_Female")],
            [InlineKeyboardButton("📋 All (No Filter)", callback_data="filter_side_All")],
            [InlineKeyboardButton("🔙 Back", callback_data="admin_back")],
        ]
        await query.edit_message_text(
            "🗂 <b>Filter Feedback</b>\n\nFirst, select a side:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return ADMIN_FILTER_CATEGORY

    return ADMIN_MAIN


async def admin_filter_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    if query.data == "admin_back":
        return await admin_start(update, context)

    if query.data.startswith("filter_side_"):
        side = query.data[12:]  # strip 'filter_side_'
        context.user_data['filter_side'] = side
        keyboard = [[InlineKeyboardButton(f"📌 {cat}", callback_data=f"cat_{cat}")] for cat in FEEDBACK_CATEGORIES]
        keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="admin_back")])
        side_label = f"{'👨 Male' if side == 'Male' else ('👩 Female' if side == 'Female' else '📋 All')}"
        await query.edit_message_text(
            f"🗂 <b>Filter — {side_label}</b>\n\nNow select a sector:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return ADMIN_FILTER_CATEGORY

    if query.data.startswith("cat_"):
        category = query.data[4:]
        side = context.user_data.get('filter_side', 'All')
        feedbacks = database.get_feedback_by_category(category)
        if side != 'All':
            feedbacks = [f for f in feedbacks if f.get('side') == side]
        side_label = f"{'👨 Male' if side == 'Male' else ('👩 Female' if side == 'Female' else 'All')}"
        title = f"Feedback — {category} ({side_label})"
        context.user_data['view_feedbacks'] = feedbacks
        context.user_data['view_page'] = 0
        context.user_data['view_title'] = title
        show_sender = context.user_data.get('role') == 'main'
        text, total, pages = _feedback_text(feedbacks, title, 0, show_sender=show_sender)
        markup = _nav_buttons(0, pages, "page", "admin_filter")
        await query.edit_message_text(text, parse_mode="HTML", reply_markup=markup)
        return ADMIN_VIEW_PAGE

    return ADMIN_FILTER_CATEGORY


async def admin_view_page(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()

    if query.data == "admin_back":
        return await admin_start(update, context)

    if query.data == "admin_filter":
        keyboard = [
            [InlineKeyboardButton("👨 Male Side", callback_data="filter_side_Male"),
             InlineKeyboardButton("👩 Female Side", callback_data="filter_side_Female")],
            [InlineKeyboardButton("📋 All (No Filter)", callback_data="filter_side_All")],
            [InlineKeyboardButton("🔙 Back", callback_data="admin_back")],
        ]
        await query.edit_message_text(
            "🗂 <b>Filter Feedback</b>\n\nFirst, select a side:",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return ADMIN_FILTER_CATEGORY

    if query.data.startswith("page_page_"):
        page = int(query.data.split("_")[-1])
        feedbacks = context.user_data.get('view_feedbacks', [])
        title = context.user_data.get('view_title', 'Feedback')
        context.user_data['view_page'] = page
        back_cb = "admin_filter" if context.user_data.get('filter_side') else "admin_back"
        show_sender = context.user_data.get('role') == 'main'
        text, total, pages = _feedback_text(feedbacks, title, page, show_sender=show_sender)
        markup = _nav_buttons(page, pages, "page", back_cb)
        await query.edit_message_text(text, parse_mode="HTML", reply_markup=markup)
        return ADMIN_VIEW_PAGE

    return ADMIN_VIEW_PAGE


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("❌ Operation cancelled.", reply_markup=ReplyKeyboardRemove())
    context.user_data.clear()
    return ConversationHandler.END


# ── Handler builders ──────────────────────────────────────────────────────────

def get_feedback_conversation_handler():
    return ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            CHOOSING_SIDE: [CallbackQueryHandler(side_or_role_choice)],
            CHOOSING_CATEGORY: [CallbackQueryHandler(category_choice)],
            CHOOSING_TYPE: [CallbackQueryHandler(type_choice)],
            TYPING_FEEDBACK: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_feedback)],
            CONFIRM_FEEDBACK: [CallbackQueryHandler(confirm_feedback)],
            ADMIN_MAIN: [CallbackQueryHandler(admin_main_menu)],
            ADMIN_FILTER_CATEGORY: [CallbackQueryHandler(admin_filter_menu)],
            ADMIN_VIEW_PAGE: [CallbackQueryHandler(admin_view_page)],
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )


def get_admin_conversation_handler():
    return ConversationHandler(
        entry_points=[CommandHandler('admin', admin_start)],
        states={
            ADMIN_MAIN: [CallbackQueryHandler(admin_main_menu)],
            ADMIN_FILTER_CATEGORY: [CallbackQueryHandler(admin_filter_menu)],
            ADMIN_VIEW_PAGE: [CallbackQueryHandler(admin_view_page)],
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )
