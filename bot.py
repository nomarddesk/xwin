import os
import asyncio
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

# --- CONFIGURATION ---
TOKEN = os.environ.get("TELEGRAM_TOKEN", "YOUR_BOT_TOKEN_HERE")
SIGNUP_LINK = "https://t2m.co/xwintelegram"
WITHDRAW_IMG = "withdraw.jpg"
GAME_IMG = "game.jpg"

# Basic in-memory stats (resets on bot restart)
BOT_STATS = {
    "total_starts": 0,
    "total_interested": 0
}

# --- LANGUAGE TEXTS ---
TEXTS = {
    "en": {
        "start": "You're 1 click away to earn up to $2K this weekend.",
        "interested_btn": "Yes, I'm interested",
        "deposit_text": "Just deposit ₺100 and get a ₺400 BONUS! 🎁\n\nWithdraw your ₺100 deposit and use the bonus to try out the games!",
        "signup_btn": "👉 SIGN UP HERE 👈",
        "game_text": "Have you registered? This is the game you need to play:",
        "instructions": "✅ Deposit ₺100 now.\n\nThen bet twice with just ₺1.\n\nWait for 5 seconds and bet with ₺1.5 which will unlock god mode on the machine.\n\nEnjoy and win now!",
        "reminder_1": "Hey,",
        "reminder_2": "hello, you're online?",
        "reminder_3": "you forget something again",
        "reminder_4": "message admin now and get access to the trading bot now.",
        "reminder_link": "Register Here"
    },
    "tr": {
        "start": "Bu hafta sonu 2.000₺'ye kadar kazanmak için 1 tık uzaktasınız.",
        "interested_btn": "Evet, ilgileniyorum",
        "deposit_text": "Sadece ₺100 yatırın ve ₺400 BONUS kazanın! 🎁\n\n₺100 yatırımınızı çekin ve bonusu oyunları denemek için kullanın!",
        "signup_btn": "👉 BURADAN KAYIT OLUN 👈",
        "game_text": "Kayıt oldunuz mu? İşte oynamanız gereken oyun:",
        "instructions": "✅ Şimdi ₺100 yatırın.\n\nArdından sadece ₺1 ile iki kez bahis yapın.\n\n5 saniye bekleyin ve makinede god mode'u açacak olan ₺1.5 ile bahis yapın.\n\nİyi eğlenceler ve şimdi kazanın!",
        "reminder_1": "Hey,",
        "reminder_2": "merhaba, çevrimiçi misin?",
        "reminder_3": "yine bir şeyi unuttun",
        "reminder_4": "şimdi yöneticiye mesaj at ve trading botuna erişim sağla.",
        "reminder_link": "Buradan Kayıt Olun"
    }
}

# --- HELPER FUNCTIONS ---

async def cleanup_messages(context: ContextTypes.DEFAULT_TYPE):
    """Deletes old messages stored in chat_data, EXCEPT the signup link."""
    chat_data = context.chat_data
    if "cleanup_msgs" in chat_data:
        for msg_id in chat_data["cleanup_msgs"]:
            try:
                await context.bot.delete_message(chat_id=chat_data["chat_id"], message_id=msg_id)
            except Exception as e:
                # Ignore if message was already deleted or too old
                pass
        # Clear the list after cleaning up
        chat_data["cleanup_msgs"] = []

def track_message(context: ContextTypes.DEFAULT_TYPE, message_id: int):
    """Adds a message ID to the cleanup list."""
    if "cleanup_msgs" not in context.chat_data:
        context.chat_data["cleanup_msgs"] = []
    context.chat_data["cleanup_msgs"].append(message_id)

# --- HANDLERS ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Sends the language selection keyboard when /start is used."""
    BOT_STATS["total_starts"] += 1
    context.chat_data["chat_id"] = update.effective_chat.id
    
    # Clean up old messages from previous runs
    await cleanup_messages(context)

    keyboard = [
        [
            InlineKeyboardButton("🇬🇧 English", callback_data="lang_en"),
            InlineKeyboardButton("🇹🇷 Türkçe", callback_data="lang_tr")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    msg = await update.message.reply_text(
        "Please select your language / Lütfen dilinizi seçin:",
        reply_markup=reply_markup
    )
    track_message(context, msg.message_id)

async def language_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles language selection, deletes old message, shows promo hook."""
    query = update.callback_query
    await query.answer()
    
    lang = query.data.split("_")[1]
    context.user_data["lang"] = lang
    t = TEXTS[lang]

    # 1. Delete the language selection message
    try:
        await query.message.delete()
    except Exception:
        pass

    # 2. Send the new hook message
    keyboard = [[InlineKeyboardButton(t["interested_btn"], callback_data="interested")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    msg = await context.bot.send_message(
        chat_id=query.message.chat_id,
        text=t["start"],
        reply_markup=reply_markup
    )
    track_message(context, msg.message_id)

async def interested_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Deletes old message, sends images, keeps signup link, schedules reminders."""
    query = update.callback_query
    await query.answer()
    
    BOT_STATS["total_interested"] += 1
    lang = context.user_data.get("lang", "en")
    t = TEXTS[lang]
    chat_id = query.message.chat_id

    # 1. Delete the old hook message
    try:
        await query.message.delete()
    except Exception:
        pass

    # 2. Send Withdrawal Image
    try:
        with open(WITHDRAW_IMG, 'rb') as photo:
            msg1 = await context.bot.send_photo(chat_id=chat_id, photo=photo, caption=t["deposit_text"])
            track_message(context, msg1.message_id)
    except FileNotFoundError:
        msg1 = await context.bot.send_message(chat_id=chat_id, text=t["deposit_text"])
        track_message(context, msg1.message_id)

    # 3. Send Signup Link (DO NOT TRACK THIS, SO IT NEVER DISAPPEARS)
    signup_keyboard = [[InlineKeyboardButton(t["signup_btn"], url=SIGNUP_LINK)]]
    await context.bot.send_message(
        chat_id=chat_id,
        text="🔗 **Registration Link** / **Kayıt Linki**",
        reply_markup=InlineKeyboardMarkup(signup_keyboard),
        parse_mode="Markdown"
    )

    # 4. Send Game Image
    try:
        with open(GAME_IMG, 'rb') as photo:
            msg2 = await context.bot.send_photo(
                chat_id=chat_id,
                photo=photo,
                caption=f"<b>{t['game_text']}</b>\n\n{t['instructions']}",
                parse_mode="HTML"
            )
            track_message(context, msg2.message_id)
    except FileNotFoundError:
        msg2 = await context.bot.send_message(
            chat_id=chat_id, 
            text=f"<b>{t['game_text']}</b>\n\n{t['instructions']}", 
            parse_mode="HTML"
        )
        track_message(context, msg2.message_id)

    # 5. Schedule the 4-Hour Reminder Sequence (4 hours = 14400 seconds)
    context.job_queue.run_once(
        reminder_sequence,
        when=14400,
        chat_id=chat_id,
        data={"lang": lang}
    )

async def reminder_sequence(context: ContextTypes.DEFAULT_TYPE):
    """Sends a 4-message sequence with 3-second delays, then schedules the next 4h loop."""
    job = context.job
    chat_id = job.chat_id
    lang = job.data.get("lang", "en")
    t = TEXTS[lang]

    # Clean up the previous messages before sending the new reminder sequence
    # We manually set the chat_id in chat_data to ensure cleanup works outside of the interactive flow
    context.chat_data["chat_id"] = chat_id
    await cleanup_messages(context)

    # Send Message 1
    msg1 = await context.bot.send_message(chat_id=chat_id, text=t["reminder_1"])
    track_message(context, msg1.message_id)
    await asyncio.sleep(3)

    # Send Message 2
    msg2 = await context.bot.send_message(chat_id=chat_id, text=t["reminder_2"])
    track_message(context, msg2.message_id)
    await asyncio.sleep(3)

    # Send Message 3
    msg3 = await context.bot.send_message(chat_id=chat_id, text=t["reminder_3"])
    track_message(context, msg3.message_id)
    await asyncio.sleep(3)

    # Send Message 4 (With a fresh Signup Link attached so they don't have to scroll)
    keyboard = [[InlineKeyboardButton(t["reminder_link"], url=SIGNUP_LINK)]]
    msg4 = await context.bot.send_message(
        chat_id=chat_id, 
        text=t["reminder_4"],
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    track_message(context, msg4.message_id)

    # Schedule the NEXT reminder for 4 hours from now
    context.job_queue.run_once(
        reminder_sequence,
        when=14400, # 4 hours
        chat_id=chat_id,
        data={"lang": lang}
    )

async def send_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Anyone who sends /WHATSTHEREPORTS gets the bot stats."""
    stats_text = (
        "📊 **Bot Statistics**\n\n"
        f"👤 Total /start commands: {BOT_STATS['total_starts']}\n"
        f"🔥 Total users who clicked interested: {BOT_STATS['total_interested']}\n\n"
        "*(Note: Stats reset when the bot restarts)*"
    )
    await update.message.reply_text(stats_text, parse_mode="Markdown")

def main():
    """Start the bot."""
    if TOKEN == "YOUR_BOT_TOKEN_HERE" or not TOKEN:
        logger.error("CRITICAL ERROR: No TELEGRAM_TOKEN found in environment variables.")
        return

    app = Application.builder().token(TOKEN).build()

    # Handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("WHATSTHEREPORTS", send_stats))
    app.add_handler(CallbackQueryHandler(language_callback, pattern="^lang_"))
    app.add_handler(CallbackQueryHandler(interested_callback, pattern="^interested$"))

    logger.info("Bot is starting up and polling...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
