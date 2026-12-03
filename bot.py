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

# Ensure these match your filenames exactly in the GitHub repo
WITHDRAW_IMG = "withdrawal.jpg" 
GAME_IMG = "game.jpg"

# Basic in-memory stats
BOT_STATS = {
    "total_starts": 0,
    "total_interested": 0
}

# --- LANGUAGE TEXTS ---
TEXTS = {
    "en": {
        "game_text": "Have you registered? This is the game you need to play:\n\n✅ Deposit ₺100 now.\n\nThen bet twice with just ₺1.\n\nWait for 5 seconds and bet with ₺1.5 which will unlock god mode on the machine.\n\nEnjoy and win now!",
        "signup_btn": "👉 SIGN UP HERE 👈",
        "reminder_1": "Hey,",
        "reminder_2": "hello, you're online?",
        "reminder_3": "you forget something again",
        "reminder_4": "message admin now and get access to the trading bot now.",
        "reminder_link": "Register Here"
    },
    "tr": {
        "game_text": "Kayıt oldunuz mu? İşte oynamanız gereken oyun:\n\n✅ Şimdi ₺100 yatırın.\n\nArdından sadece ₺1 ile iki kez bahis yapın.\n\n5 saniye bekleyin ve makinede god mode'u açacak olan ₺1.5 ile bahis yapın.\n\nİyi eğlenceler ve şimdi kazanın!",
        "signup_btn": "👉 BURADAN KAYIT OLUN 👈",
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
            except Exception:
                pass # Ignore if message was already deleted
        chat_data["cleanup_msgs"] = []

def track_message(context: ContextTypes.DEFAULT_TYPE, message_id: int):
    """Adds a message ID to the cleanup list."""
    if "cleanup_msgs" not in context.chat_data:
        context.chat_data["cleanup_msgs"] = []
    context.chat_data["cleanup_msgs"].append(message_id)

# --- HANDLERS ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Sends withdrawal image with bilingual text, waits 3s, then sends language menu."""
    BOT_STATS["total_starts"] += 1
    context.chat_data["chat_id"] = update.effective_chat.id
    
    # Clean up old messages from previous runs
    await cleanup_messages(context)

    # 1. Send Withdrawal Image with Bilingual Text
    bilingual_text = (
        "🚀 Win up to $2K this weekend! / Bu hafta sonu 2.000$'a kadar kazanın!\n\n"
        "💰 Withdraw your deposit and use the bonus to play! / Yatırımınızı çekin ve bonusu oynamak için kullanın!"
    )
    
    try:
        with open(WITHDRAW_IMG, 'rb') as photo:
            msg1 = await context.bot.send_photo(
                chat_id=update.effective_chat.id, 
                photo=photo, 
                caption=bilingual_text
            )
            track_message(context, msg1.message_id)
    except FileNotFoundError:
        # Fallback if image is missing
        msg1 = await context.bot.send_message(chat_id=update.effective_chat.id, text=bilingual_text)
        track_message(context, msg1.message_id)

    # 2. Wait 3 seconds
    await asyncio.sleep(3)

    # 3. Send Language Selection Menu
    keyboard = [
        [
            InlineKeyboardButton("🇬🇧 English", callback_data="lang_en"),
            InlineKeyboardButton("🇹🇷 Türkçe", callback_data="lang_tr")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    msg2 = await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text="Please select your language / Lütfen dilinizi seçin:",
        reply_markup=reply_markup
    )
    track_message(context, msg2.message_id)

async def language_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Deletes language menu, sends game image + text, and keeps signup link."""
    query = update.callback_query
    await query.answer()
    
    BOT_STATS["total_interested"] += 1
    lang = query.data.split("_")[1]
    context.user_data["lang"] = lang
    t = TEXTS[lang]
    chat_id = query.message.chat_id

    # 1. Cleanup previous messages (withdrawal image and language menu)
    await cleanup_messages(context)

    # 2. Send Game Image with Instructions
    try:
        with open(GAME_IMG, 'rb') as photo:
            msg = await context.bot.send_photo(
                chat_id=chat_id,
                photo=photo,
                caption=t["game_text"]
            )
            track_message(context, msg.message_id)
    except FileNotFoundError:
        msg = await context.bot.send_message(chat_id=chat_id, text=t["game_text"])
        track_message(context, msg.message_id)

    # 3. Send Signup Link (DO NOT TRACK THIS, SO IT NEVER DISAPPEARS)
    signup_keyboard = [[InlineKeyboardButton(t["signup_btn"], url=SIGNUP_LINK)]]
    await context.bot.send_message(
        chat_id=chat_id,
        text="🔗 **Registration Link** / **Kayıt Linki**",
        reply_markup=InlineKeyboardMarkup(signup_keyboard),
        parse_mode="Markdown"
    )

    # 4. Schedule the 4-Hour Reminder Sequence (4 hours = 14400 seconds)
    context.job_queue.run_once(
        reminder_sequence,
        when=14400,
        chat_id=chat_id,
        data={"lang": lang}
    )

async def reminder_sequence(context: ContextTypes.DEFAULT_TYPE):
    """Sends 4 messages with 3s delays, then loops for another 4 hours."""
    job = context.job
    chat_id = job.chat_id
    lang = job.data.get("lang", "en")
    t = TEXTS[lang]

    # Clean up previous interactive messages (leaves the signup link untouched)
    context.chat_data["chat_id"] = chat_id
    await cleanup_messages(context)

    # Message 1
    msg1 = await context.bot.send_message(chat_id=chat_id, text=t["reminder_1"])
    track_message(context, msg1.message_id)
    await asyncio.sleep(3)

    # Message 2
    msg2 = await context.bot.send_message(chat_id=chat_id, text=t["reminder_2"])
    track_message(context, msg2.message_id)
    await asyncio.sleep(3)

    # Message 3
    msg3 = await context.bot.send_message(chat_id=chat_id, text=t["reminder_3"])
    track_message(context, msg3.message_id)
    await asyncio.sleep(3)

    # Message 4
    msg4 = await context.bot.send_message(chat_id=chat_id, text=t["reminder_4"])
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
        f"🔥 Total users who selected a language: {BOT_STATS['total_interested']}\n\n"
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

    logger.info("Bot is starting up and polling...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
