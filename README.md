# Xwin — bilingual Telegram information bot
Standalone Python 3.12 / aiogram worker with SQLite. This is a different bot from AlgoLabs. Both attached screenshots are included unchanged in visual content, converted to JPEG for Telegram photo delivery.

## Deployment
1. Create a new bot via BotFather and obtain a separate BOT_TOKEN.
2. Push the ZIP contents to a private repository and connect it to a Railway service. Deploy via the provided Dockerfile. Run one replica, not a web server.
3. Set BOT_TOKEN, DB_PATH=/app/data/xwin.sqlite3, and mount a persistent volume at /app/data.
4. Signup is disabled by default. SIGNUP_ENABLED=1 enables the supplied signup URL only after you have verified the operator's license, the jurisdictions where it may operate, and the actual offer terms. Do not use this bot to target Türkiye or other prohibited jurisdictions. The welcome asks for legal-age users in authorized markets only. This is self-attestation, not verified geolocation or identity; implement appropriate eligibility checks before public launch.
5. MAX_REMINDERS defaults to 3 complete rounds. Use a limited campaign duration; /stop ends reminders.

## Flow
/start -> Turkish / English -> Yes, interested (implied eligibility confirmation) -> withdrawal screenshot and new-user launch offer (₺100 deposit / ₺400 welcome bonus, as supplied by the operator; terms apply) -> permanent signup message -> 12 seconds later game photo and information. Older transient messages are deleted after replacement succeeds. The signup message is protected from ordinary cleanup. Telegram's message-deletion limits apply. Actual link clicks or registrations are not tracked.
Follow-up opt-out is noted before interest selection and enabled automatically after the eligible user finishes the game-information screen. Each round has four messages, approximately three seconds apart, then the next round is scheduled four hours after delivery. Users can unsubscribe at any time with /stop. State persists in SQLite, and a slow chat cannot block other users. No catch-up flood after downtime.

## Test
Run python -m py_compile bot.py and python test_bot.py. In your own Telegram chat, complete the onboarding, then send /testreminder to trigger only your own sequence immediately. Send /WHATSTHEREPORTS for aggregate stats. The bot does not infer actual signup from a URL click.
The original offer and withdrawal image are user-supplied and not independently verified. No guaranteed winnings, immediate withdrawal promise, or purported slot exploit is represented as fact. Game source: https://amusnet.com/games/online-casino/40-burning-hot
