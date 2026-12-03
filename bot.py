import os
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
# Reads the token from the cloud environment variable (Railway/Render)
# It falls back to the placeholder if run locally without the variable set.
TOKEN = os.environ.get("TELEGRAM_TOKEN", "YOUR_BOT_TOKEN_HERE")

SIGNUP_LINK = "https://t2m.co/xwintelegram"
WITHDRAW_IMG = "withdraw.jpg"  # Ensure this image is in your repo
GAME_IMG = "game.jpg"          # Ensure this image is in your repo

# --- LANGUAGE TEXTS ---
TEXTS = {
    "en": {
        "start": "You're 1 click away to earn up to $2K this weekend.",
        "interested_btn": "Yes, I'm interested",
        "deposit_text": "Just deposit ₺100 and get a ₺400 BONUS! 🎁\n\nWithdraw your ₺100 deposit and use the bonus to try out the games!",
        "signup_btn": "👉 SIGN UP HERE 👈",
        "game_text": "Have you registered? This is the game you need to play:",
        "instructions": "✅ Deposit ₺100 now.\n\nThen bet twice with just ₺1.\n\nWait for 5 seconds and bet with ₺1.5 which will unlock god mode on the machine.\n\nEnjoy and win now!",
        "reminder": "⏰ Friendly reminder! Did you get a chance to register and play 40 Burning Hot? \n\nDeposit ₺100, spin the reels, and unlock the God Mode for big wins! 🎰",
        "reminder_link": "Register Here"
    },
    "tr": {
        "start": "Bu hafta sonu 2.000₺'ye kadar kazanmak için 1 tık uzaktasınız.",
        "interested_btn": "Evet, ilgileniyorum",
        "deposit_text": "Sadece ₺100 yatırın ve ₺400 BONUS kazanın! 🎁\n\n₺100 yatırımınızı çekin ve bonusu oyunları denemek için kullanın!",
        "signup_btn": "👉 BURADAN KAYIT OLUN 👈",
        "game_text": "Kayıt oldunuz mu? İşte oynamanız gereken oyun:",
        "instructions": "✅ Şimdi ₺100 yatırın.\n\nArdından sadece ₺1 ile iki kez bahis yapın.\n\n5 saniye bekleyin ve makinede god mode'u açacak olan ₺1.5 ile bahis yapın.\n\nİyi eğlenceler ve şimdi kazanın!",
        "reminder": "⏰ Hatırlatma! Kayıt olup 40 Burning Hot oyununu oynama fırsatı buldunuz mu?\n\n₺100 yatırın, çarkları çevirin ve büyük kazançlar için God Mode'u açın! 🎰",
        "reminder_link": "Buradan Kayıt Olun"
    }
}

# --- HANDLERS ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Sends the language selection keyboard when /start is used."""
    keyboard = [
        [
            InlineKeyboardButton("🇬🇧 English", callback_data="lang_en"),
            InlineKeyboardButton("🇹🇷 Türkçe", callback_data="lang_tr")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "Please select your language / Lütfen dilinizi seçin:",
        reply_markup=reply_markup
    )

async def language_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles language selection and shows the main promo hook."""
    query = update.callback_query
    await query.answer()
    
    # Extract language from callback data (lang_en or lang_tr)
    lang = query.data.split("_")[1]
    context.user_data["lang"] = lang
    t = TEXTS[lang]

    keyboard = [[InlineKeyboardButton(t["interested_btn"], callback_data="interested")]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    # Edit the language message to the promo hook
    await query.edit_message_text(
        text=t["start"],
        reply_markup=reply_markup
    )

async def interested_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Deletes old message, sends withdrawal image, promo text, and separate signup link."""
    query = update.callback_query
    await query.answer()
    
    lang = context.user_data.get("lang", "en")
    t = TEXTS[lang]

    # 1. Delete the old message (the hook with the button)
    try:
        await query.message.delete()
    except Exception as e:
        logger.warning(f"Could not delete message: {e}")

    # 2. Send the Withdrawal Image and Promo Text
    try:
        with open(WITHDRAW_IMG, 'rb') as photo:
            await context.bot.send_photo(
                chat_id=query.message.chat_id,
                photo=photo,
                caption=t["deposit_text"]
            )
    except FileNotFoundError:
        logger.error(f"Image {WITHDRAW_IMG} not found. Sending text only.")
        await context.bot.send_message(chat_id=query.message.chat_id, text=t["deposit_text"])

    # 3. Send the Signup Link as a SEPARATE message (This will NOT disappear)
    signup_keyboard = [[InlineKeyboardButton(t["signup_btn"], url=SIGNUP_LINK)]]
    await context.bot.send_message(
        chat_id=query.message.chat_id,
        text="🔗 **Registration Link** / **Kayıt Linki**",
        reply_markup=InlineKeyboardMarkup(signup_keyboard),
        parse_mode="Markdown"
    )

    # 4. Send the Game Image and Instructions
    try:
        with open(GAME_IMG, 'rb') as photo:
            await context.bot.send_photo(
                chat_id=query.message.chat_id,
                photo=photo,
                caption=f"<b>{t['game_text']}</b>\n\n{t['instructions']}",
                parse_mode="HTML"
            )
    except FileNotFoundError:
        logger.error(f"Image {GAME_IMG} not found. Sending text only.")
        await context.bot.send_message(
            chat_id=query.message.chat_id, 
            text=f"<b>{t['game_text']}</b>\n\n{t['instructions']}", 
            parse_mode="HTML"
        )

    # 5. Schedule a Follow-up Reminder (e.g., 15 minutes = 900 seconds)
    context.job_queue.run_once(
        send_reminder,
        when=900, 
        chat_id=query.message.chat_id,
        data={"lang": lang}
    )

async def send_reminder(context: ContextTypes.DEFAULT_TYPE):
    """Sends the scheduled follow-up reminder."""
    job = context.job
    lang = job.data.get("lang", "en")
    t = TEXTS[lang]

    # Add the signup link button to the reminder so they don't have to scroll up
    keyboard = [[InlineKeyboardButton(t["reminder_link"], url=SIGNUP_LINK)]]
    
    await context.bot.send_message(
        chat_id=job.chat_id,
        text=t["reminder"],
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

def main():
    """Start the bot."""
    if TOKEN == "YOUR_BOT_TOKEN_HERE" or not TOKEN:
        logger.error("CRITICAL ERROR: No TELEGRAM_TOKEN found in environment variables.")
        return

    # Create the Application and pass it your bot's token.
    app = Application.builder().token(TOKEN).build()

    # Handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(language_callback, pattern="^lang_"))
    app.add_handler(CallbackQueryHandler(interested_callback, pattern="^interested$"))

    # Run the bot
    logger.info("Bot is starting up and polling...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
