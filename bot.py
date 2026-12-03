"""Bilingual Xwin information bot. Separate SQLite state; one polling worker."""
import asyncio
import logging
import os
import sqlite3
import time
from pathlib import Path
from weakref import WeakValueDictionary

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatType, ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, FSInputFile, Message, CallbackQuery
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / '.env')
TOKEN = os.getenv('BOT_TOKEN', '').strip()
DB_PATH = Path(os.getenv('DB_PATH', str(ROOT/'data'/'xwin.sqlite3')))
SIGNUP_URL = 'https://t2m.co/xwintelegram'
# Set to 1 only after confirming operator authorization, target jurisdiction and offer terms.
SIGNUP_ENABLED = os.getenv('SIGNUP_ENABLED', '0') == '1'
REMINDER_SECONDS = 14400
REMINDER_STEP_SECONDS = 3
FOLLOWUP_SECONDS = 12
MAX_REMINDERS = max(1, int(os.getenv('MAX_REMINDERS','3')))
POLL_SECONDS = .25
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
log = logging.getLogger('xwin')
dp = Dispatcher()
locks = WeakValueDictionary()

COPY = {
'en': {
 'welcome': '<b>Explore Xwin this weekend</b>\n\nFor adults of legal gambling age in jurisdictions where the operator is authorized. Gambling is not a way to earn income. Selecting Yes and confirming eligibility enables a limited series of four-hour follow-ups; use /stop to opt out.',
 'interest': "Yes, I'm interested",
 'age': 'Before continuing, confirm you are of legal gambling age and are in a jurisdiction where this operator may legally offer online casino games. This offer is not for users in Türkiye.',
 'eligible': 'I confirm',
 'decline': 'Exit',
 'declined': 'You have exited. No follow-ups will be sent.',
 'offer': '<b>Offer information</b>\n\nAdvertised offer: ₺100 deposit and ₺400 bonus. Check the operator’s current eligibility, wagering and withdrawal terms before depositing. An immediate deposit withdrawal is not guaranteed.\n\nSupplied withdrawal screenshot; not independently verified and not a prediction of your result.',
 'signup': '<b>Signup information</b>\n\nRead the terms before registering. Keep this link for reference.',
 'signup_off': '<b>Signup unavailable.</b>\nThe offer and operator authorization have not been verified.',
 'signup_btn': 'View signup and terms',
 'game': '<b>Have you registered? Game information: 40 Burning Hot</b>\n\nAmusnet’s five-reel slot has 40 fixed paylines. Results are chance-based; changing stakes or waiting five seconds does not unlock a verified winning mode. You can lose your deposit. Set a limit and do not chase losses.',
 'reminder_offer': 'Would you like optional follow-ups every four hours? You can stop at any time.',
 'reminder_yes': 'Enable follow-ups', 'reminder_no': 'No thanks',
 'enabled': 'Follow-ups enabled. Use /stop anytime.',
 'stopped': 'Follow-ups stopped.',
 'reminders': ('Hi!', 'Still interested in the information?', 'Remember to check the terms and your limits.', 'The signup information is above. No pressure to play.'),
 'test': 'Complete the information flow first to test your own reminder.',
 'stop_btn': 'Stop follow-ups',
},
'tr': {
 'welcome': '<b>Bu hafta sonu Xwin’i keşfedin</b>\n\nYalnızca yasal kumar yaşındaki ve işletmecinin faaliyet iznine sahip olduğu bölgelerdeki yetişkinler içindir. Kumar bir gelir elde etme yöntemi değildir. Evet’i seçip uygunluğunuzu onayladığınızda dört saatte bir, sınırlı sayıda hatırlatma alırsınız. Durdurmak için /stop yazın.',
 'interest': 'Evet, ilgileniyorum',
 'age': 'Devam etmeden önce yasal kumar yaşında olduğunuzu ve işletmecinin çevrim içi casino hizmeti sunmasının yasal olduğu bir bölgede bulunduğunuzu onaylayın. Bu teklif Türkiye’deki kullanıcılar için değildir.',
 'eligible': 'Onaylıyorum',
 'decline': 'Çıkış',
 'declined': 'Çıkış yaptınız. Hatırlatma gönderilmeyecek.',
 'offer': '<b>Teklif bilgileri</b>\n\nDuyurulan teklif: ₺100 yatırım ve ₺400 bonus. Yatırım yapmadan önce güncel katılım, çevrim ve para çekme koşullarını inceleyin. Yatırılan paranın hemen çekilebileceği garanti edilmez.\n\nPaylaşılan para çekme görseli bağımsız olarak doğrulanmamıştır ve sizin sonucunuzu göstermez.',
 'signup': '<b>Kayıt bilgileri</b>\n\nKayıt olmadan önce koşulları okuyun. Bu bağlantıyı daha sonra kullanabilirsiniz.',
 'signup_off': '<b>Kayıt kullanılamıyor.</b>\nTeklif ve işletmecinin faaliyet izni doğrulanmadı.',
 'signup_btn': 'Kayıt ve koşulları incele',
 'game': '<b>Kayıt oldunuz mu? Oyun bilgileri: 40 Burning Hot</b>\n\nAmusnet’in beş makaralı slot oyununda 40 sabit ödeme çizgisi bulunur. Sonuçlar şansa bağlıdır; bahis tutarını değiştirmek veya beş saniye beklemek doğrulanmış bir kazanma modu açmaz. Yatırdığınız parayı kaybedebilirsiniz. Limit belirleyin, kayıpların peşinden koşmayın.',
 'reminder_offer': 'Dört saatte bir isteğe bağlı hatırlatma almak ister misiniz? İstediğiniz zaman durdurabilirsiniz.',
 'reminder_yes': 'Hatırlatmaları aç', 'reminder_no': 'Hayır, teşekkürler',
 'enabled': 'Hatırlatmalar açıldı. Durdurmak için /stop yazın.',
 'stopped': 'Hatırlatmalar durduruldu.',
 'reminders': ('Merhaba!', 'Bilgiler hâlâ ilginizi çekiyor mu?', 'Koşulları ve limitlerinizi incelemeyi unutmayın.', 'Kayıt bilgileri yukarıda. Oynamak zorunda değilsiniz.'),
 'test': 'Kendi hatırlatmanızı test etmek için önce bilgi akışını tamamlayın.',
 'stop_btn': 'Hatırlatmaları durdur',
}}

class Store:
    def __init__(self,path):
        path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
        self.conn=sqlite3.connect(path); self.conn.row_factory=sqlite3.Row
        self.conn.execute('PRAGMA journal_mode=WAL')
        self.conn.execute("""CREATE TABLE IF NOT EXISTS users (
            chat_id INTEGER PRIMARY KEY, lang TEXT NOT NULL DEFAULT 'en',
            stage TEXT NOT NULL DEFAULT 'language', eligible INTEGER NOT NULL DEFAULT 0,
            last_message INTEGER, signup_message INTEGER, next_due REAL,
            reminders INTEGER NOT NULL DEFAULT 0, reminder_due REAL,
            reminder_step INTEGER NOT NULL DEFAULT 0, reminder_count INTEGER NOT NULL DEFAULT 0,
            started INTEGER NOT NULL DEFAULT 0, interested INTEGER NOT NULL DEFAULT 0
        )""")
        self.conn.commit()
    def get(self,chat):
        self.conn.execute('INSERT OR IGNORE INTO users(chat_id) VALUES (?)',(chat,))
        self.conn.commit()
        return self.conn.execute('SELECT * FROM users WHERE chat_id=?',(chat,)).fetchone()
    def set(self,chat,**fields):
        self.get(chat)
        if fields:
            self.conn.execute('UPDATE users SET '+','.join(k+'=?' for k in fields)+' WHERE chat_id=?',(*fields.values(),chat))
            self.conn.commit()
    def due(self,excluded=()):
        skip=' AND chat_id NOT IN ('+','.join('?' for _ in excluded)+')' if excluded else ''
        return self.conn.execute('''SELECT chat_id FROM users WHERE
            ((next_due IS NOT NULL AND next_due<=?) OR
            (reminders=1 AND eligible=1 AND reminder_due IS NOT NULL AND reminder_due<=?))'''
            +skip+' ORDER BY MIN(COALESCE(next_due,1e20),COALESCE(reminder_due,1e20)) LIMIT 50',
            (time.time(),time.time(),*excluded)).fetchall()
    def stats(self):
        return self.conn.execute('''SELECT COALESCE(SUM(started),0) started,
        COALESCE(SUM(interested),0) interested, COALESCE(SUM(signup_message IS NOT NULL AND eligible=1),0) signup,
        COALESCE(SUM(reminders),0) active, COALESCE(SUM(reminder_count),0) rounds FROM users''').fetchone()

store=None
def lock_for(chat):
    lock=locks.get(chat)
    if lock is None: lock=locks[chat]=asyncio.Lock()
    return lock
def keyboard(*buttons): return InlineKeyboardMarkup(inline_keyboard=[[b] for b in buttons])
def cb(text,data,positive=False): return InlineKeyboardButton(text=text,callback_data=data,style='success' if positive else None)
def language(row): return COPY[row['lang']]
def link_keyboard(c):
    return keyboard(InlineKeyboardButton(text=c['signup_btn'],url=SIGNUP_URL,style='success')) if SIGNUP_ENABLED else None

async def cleanup(bot,chat,old,protected=None):
    if not old or old==protected: return
    try: await asyncio.wait_for(bot.delete_message(chat,old),timeout=5)
    except TelegramBadRequest:
        try: await asyncio.wait_for(bot.edit_message_reply_markup(chat_id=chat,message_id=old,reply_markup=None),timeout=5)
        except Exception: pass
    except Exception: log.warning('Cleanup failed chat=%s message=%s',chat,old,exc_info=True)

async def replace(bot,chat,stage,text,markup=None,photo=None,reminder_delay=None,**fields):
    row=store.get(chat)
    if photo:
        sent=await bot.send_photo(chat,FSInputFile(ROOT/'images'/photo),caption=text,reply_markup=markup)
    else:
        sent=await bot.send_message(chat,text,reply_markup=markup)
    if reminder_delay is not None: fields['reminder_due']=time.time()+reminder_delay
    store.set(chat,stage=stage,last_message=sent.message_id,**fields)
    await cleanup(bot,chat,row['last_message'],row['signup_message'])

async def start_flow(bot,chat):
    store.set(chat,started=1,eligible=0,reminders=0,reminder_due=None,reminder_step=0,reminder_count=0,next_due=None)
    await replace(bot,chat,'language','<b>Choose your language / Dilinizi seçin</b>',
                  keyboard(cb('Türkçe','tr',True),cb('English','en',True)))
async def offer(bot,chat):
    row=store.get(chat); c=language(row)
    await replace(bot,chat,'offer',c['offer'],photo='withdrawal.jpg',next_due=time.time())
async def signup(bot,chat):
    row=store.get(chat); c=language(row)
    if not row['signup_message']:
        msg=await bot.send_message(chat,c['signup'] if SIGNUP_ENABLED else c['signup_off'],reply_markup=link_keyboard(c))
        store.set(chat,signup_message=msg.message_id,next_due=time.time()+FOLLOWUP_SECONDS,stage='signup')
    else:
        # Keep a single permanent signup message and update its language.
        try:
            await bot.edit_message_text(chat_id=chat,message_id=row['signup_message'],text=c['signup'] if SIGNUP_ENABLED else c['signup_off'],reply_markup=link_keyboard(c))
        except TelegramBadRequest as exc:
            if 'not modified' not in str(exc).lower():
                msg=await bot.send_message(chat,c['signup'] if SIGNUP_ENABLED else c['signup_off'],reply_markup=link_keyboard(c))
                store.set(chat,signup_message=msg.message_id)
        store.set(chat,next_due=time.time()+FOLLOWUP_SECONDS,stage='signup')
async def game(bot,chat):
    row=store.get(chat); c=language(row)
    await replace(bot,chat,'game',c['game'],keyboard(cb(c['stop_btn'],'stop')),
                  photo='game.jpg',next_due=None,reminders=1,reminder_step=0,reminder_count=0,reminder_delay=REMINDER_SECONDS)
async def reminder_step(bot,chat,row):
    c=language(row); i=row['reminder_step']; last=i==3
    n=row['reminder_count']+int(last); active=n<MAX_REMINDERS
    markup=keyboard(cb(c['stop_btn'],'stop')) if last else None
    await replace(bot,chat,'reminder',c['reminders'][i],markup,
                  reminder_step=0 if last else i+1,reminder_count=n,
                  reminders=int(active),reminder_due=None,reminder_delay=(REMINDER_SECONDS if last else REMINDER_STEP_SECONDS) if active else None)
    log.info('Reminder sent chat=%s step=%s round=%s',chat,i+1,row['reminder_count']+1)

@dp.message(CommandStart(),F.chat.type==ChatType.PRIVATE)
async def start(message:Message,bot:Bot):
    async with lock_for(message.chat.id): await start_flow(bot,message.chat.id)
@dp.message(Command('stop'),F.chat.type==ChatType.PRIVATE)
async def stop(message:Message,bot:Bot):
    async with lock_for(message.chat.id):
        await stop_flow(bot,message.chat.id)
async def stop_flow(bot,chat):
    c=language(store.get(chat))
    store.set(chat,reminders=0,reminder_due=None,reminder_step=0,next_due=None)
    await replace(bot,chat,'stopped',c['stopped'])
@dp.message(Command('testreminder',ignore_case=True),F.chat.type==ChatType.PRIVATE)
async def test_reminder(message:Message,bot:Bot):
    chat=message.chat.id
    async with lock_for(chat):
        row=store.get(chat)
        if not row['eligible'] or not row['reminders']:
            await message.answer(language(row)['test']); return
        store.set(chat,reminder_step=0,reminder_due=time.time())
@dp.message(Command('WHATSTHEREPORTS',ignore_case=True),F.chat.type==ChatType.PRIVATE)
async def report(message:Message):
    r=store.stats()
    await message.answer(f"<b>Xwin report / Rapor</b>\nStarted: {r['started']}\nInterested: {r['interested']}\nSignup information shown: {r['signup']}\nActive reminders: {r['active']}\nCompleted rounds: {r['rounds']}\nActual registrations are not tracked.")

@dp.callback_query(F.message.chat.type==ChatType.PRIVATE)
async def button(query:CallbackQuery,bot:Bot):
    await query.answer()
    chat=query.message.chat.id
    async with lock_for(chat):
        row=store.get(chat)
        if query.message.message_id!=row['last_message']: return
        action,stage=query.data,row['stage']; c=language(row)
        if stage=='language' and action in COPY:
            store.set(chat,lang=action); c=COPY[action]
            await replace(bot,chat,'welcome',c['welcome'],keyboard(cb(c['interest'],'interest',True)))
        elif stage=='welcome' and action=='interest':
            store.set(chat,interested=1)
            await replace(bot,chat,'age',c['age'],keyboard(cb(c['eligible'],'eligible',True),cb(c['decline'],'decline')))
        elif stage=='age' and action=='eligible':
            store.set(chat,eligible=1)
            await offer(bot,chat)
        elif stage=='age' and action=='decline':
            store.set(chat,eligible=0,reminders=0,next_due=None,reminder_due=None)
            await replace(bot,chat,'stopped',c['declined'])
        elif action=='stop':
            await stop_flow(bot,chat)

async def process_due(bot,chat):
    async with lock_for(chat):
        row=store.get(chat); field=None
        try:
            if row['next_due'] is not None and row['next_due']<=time.time():
                field='next_due'
                if not row['eligible']: store.set(chat,next_due=None)
                elif row['stage']=='offer': await signup(bot,chat)
                elif row['stage']=='signup': await game(bot,chat)
                else: store.set(chat,next_due=None)
            elif row['eligible'] and row['reminders'] and row['reminder_due'] is not None and row['reminder_due']<=time.time():
                field='reminder_due'; await reminder_step(bot,chat,row)
        except TelegramForbiddenError:
            store.set(chat,reminders=0,reminder_due=None,next_due=None)
        except TelegramRetryAfter as exc:
            if field: store.set(chat,**{field:time.time()+exc.retry_after+1})
        except Exception:
            log.exception('Scheduled delivery failed chat=%s',chat)
            if field: store.set(chat,**{field:time.time()+30})
async def scheduler(bot):
    tasks={}
    log.info('Xwin reminder scheduler started: interval=%s step=%s',REMINDER_SECONDS,REMINDER_STEP_SECONDS)
    try:
        while True:
            for chat,task in list(tasks.items()):
                if task.done():
                    tasks.pop(chat)
                    try: task.result()
                    except Exception: log.exception('Task failed')
            capacity=max(0,50-len(tasks))
            if capacity:
                for r in store.due(tuple(tasks))[:capacity]:
                    chat=r['chat_id']; tasks[chat]=asyncio.create_task(process_due(bot,chat))
            await asyncio.sleep(POLL_SECONDS)
    finally:
        for task in tasks.values(): task.cancel()
        await asyncio.gather(*tasks.values(),return_exceptions=True)
async def main():
    global store
    if not TOKEN: raise SystemExit('Set BOT_TOKEN first.')
    store=Store(DB_PATH)
    bot=Bot(TOKEN,default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    task=None
    try:
        await bot.delete_webhook(drop_pending_updates=False)
        task=asyncio.create_task(scheduler(bot))
        await dp.start_polling(bot,allowed_updates=dp.resolve_used_update_types(),close_bot_session=False)
    finally:
        if task:
            task.cancel(); await asyncio.gather(task,return_exceptions=True)
        await bot.session.close(); store.conn.close()
if __name__=='__main__': asyncio.run(main())
