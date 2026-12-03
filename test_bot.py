"""Offline tests using production functions and a fake Telegram transport."""
import ast, asyncio, logging, sqlite3, tempfile, time, unittest
from pathlib import Path
from weakref import WeakValueDictionary
from types import SimpleNamespace
class TelegramBadRequest(Exception): pass
class TelegramForbiddenError(Exception): pass
class TelegramRetryAfter(Exception): retry_after=2
class InlineKeyboardButton:
    def __init__(self,**kw): self.__dict__.update(kw)
class InlineKeyboardMarkup(InlineKeyboardButton): pass
class FSInputFile:
    def __init__(self,path): self.path=path
ns=dict(globals())
ns.update(ROOT=Path(__file__).parent,log=logging.getLogger('test'),locks=WeakValueDictionary(),SIGNUP_ENABLED=True,SIGNUP_URL='https://t2m.co/xwintelegram',REMINDER_SECONDS=14400,REMINDER_STEP_SECONDS=3,FOLLOWUP_SECONDS=12,MAX_REMINDERS=3,POLL_SECONDS=.01)
tree=ast.parse(Path(__file__).with_name('bot.py').read_text())
names={'Store','lock_for','keyboard','cb','language','link_keyboard','cleanup','replace','start_flow','offer','signup','game','reminder_step','stop_flow','process_due','scheduler'}
nodes=[n for n in tree.body if (isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and n.name in names) or (isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='COPY' for t in n.targets))]
exec(compile(ast.Module(body=nodes,type_ignores=[]),'bot.py','exec'),ns)
class Bot:
    def __init__(self): self.sent=[]; self.deleted=[]; self.fail=False
    async def send_message(self,chat,text,reply_markup=None):
        if self.fail: self.fail=False; raise TelegramRetryAfter()
        self.sent.append((chat,text,reply_markup,None)); return SimpleNamespace(message_id=len(self.sent))
    async def send_photo(self,chat,photo,caption,reply_markup=None):
        self.sent.append((chat,caption,reply_markup,photo.path.name)); return SimpleNamespace(message_id=len(self.sent))
    async def delete_message(self,chat,mid): self.deleted.append(mid)
    async def edit_message_text(self,**kw): pass
class Tests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'db.sqlite3'; self.store=ns['store']=ns['Store'](self.path); self.bot=Bot()
    async def asyncTearDown(self): self.store.conn.close(); self.tmp.cleanup()
    async def flow(self,lang='tr'):
        await ns['start_flow'](self.bot,1)
        self.store.set(1,lang=lang,eligible=1)
        await ns['offer'](self.bot,1)
        await ns['process_due'](self.bot,1)
        self.assertEqual(self.bot.sent[1][3],'withdrawal.jpg')
        self.assertIn('₺100',self.bot.sent[1][1])
        self.assertEqual(self.bot.sent[2][2].inline_keyboard[0][0].url,ns['SIGNUP_URL'])
        self.store.set(1,next_due=time.time()-1)
        await ns['process_due'](self.bot,1)
        self.assertEqual(self.bot.sent[3][3],'game.jpg')
        self.assertNotIn(3,self.bot.deleted)
        self.assertAlmostEqual(self.store.get(1)['reminder_due']-time.time(),14400,delta=1)
    async def test_turkish_flow_and_persistent_signup(self):
        await self.flow()
        for i in range(4):
            self.store.set(1,reminder_due=time.time()-1)
            await ns['process_due'](self.bot,1)
            self.assertAlmostEqual(self.store.get(1)['reminder_due']-time.time(),3 if i<3 else 14400,delta=1)
        self.assertEqual([x[1] for x in self.bot.sent[-4:]],list(ns['COPY']['tr']['reminders']))
        self.assertNotIn(3,self.bot.deleted)
        self.assertEqual(self.store.get(1)['reminder_count'],1)
    async def test_restart_retry_and_optout(self):
        await self.flow('en')
        self.store.set(1,reminder_due=time.time()-1)
        self.bot.fail=True
        await ns['process_due'](self.bot,1)
        self.assertEqual(self.store.get(1)['reminder_step'],0)
        self.store.set(1,reminder_due=time.time()-1)
        await ns['process_due'](self.bot,1)
        self.store.conn.close(); self.store=ns['store']=ns['Store'](self.path)
        self.assertEqual(self.store.get(1)['reminder_step'],1)
        await ns['stop_flow'](self.bot,1)
        self.assertIsNone(self.store.get(1)['reminder_due'])
        self.assertNotIn(3,self.bot.deleted)
    async def test_ineligible_and_unverified_signup(self):
        await ns['start_flow'](self.bot,1)
        self.assertEqual(self.store.get(1)['reminders'],0)
        ns['SIGNUP_ENABLED']=False
        try: self.assertIsNone(ns['link_keyboard'](ns['COPY']['en']))
        finally: ns['SIGNUP_ENABLED']=True
if __name__=='__main__': unittest.main(verbosity=2)
