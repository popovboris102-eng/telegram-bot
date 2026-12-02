# bot.py - ВСЕ В ОДНОМ ФАЙЛЕ
# Запуск: pip install aiogram aiosqlite aiohttp
#        python bot.py
# Нужен Python 3.10+

import asyncio, sqlite3, logging, json, os
from datetime import datetime, time, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton, LabeledPrice, PreCheckoutQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiohttp import web

# ============ НАСТРОЙКИ ============
BOT_TOKEN = "9151678160:AAG8Jj_ZKIj1hOTBVQ4wh3CaFJT61_jdm8Q"
ADMIN_ID = 8355753325
WEBAPP_URL = "https://boris23ff.pythonanywhere.com/"

# Картинки для /start - поменяй на свои
START_PHOTO_1 = "https://images.unsplash.com/photo-1478737270239-2f02b77fc618?w=800"  # Микрофон / речь
START_PHOTO_2 = "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=800"  # Человек рассказывает

START_TEXT = (
    "🎙 <b>Говори Красиво — твой тренер по речи</b>\n\n"
    "Помогаю говорить уверенно, расширять словарный запас и не бояться камеры.\n\n"
    "✨ Что умеет бот:\n"
    "• Темы для рассказа: фильм, книга, день, мечта, история\n"
    "• 2 режима: 1 минута — быстрая тренировка / 10 минут — глубокая\n"
    "• Словарный запас: учим новые слова после каждого рассказа\n\n"
    "💰 Твоя валюта — <b>Слова</b>\n"
    "При регистрации дарим <b>5000 слов</b>!\n"
    "1 минута рассказа = 100 слов\n"
    "10 минут рассказа = 1000 слов\n\n"
    "Нажми кнопку ниже и начни 👇"
)

AGREEMENT_TEXT = (
    "📜 <b>Пользовательское соглашение</b>\n\n"
    "1. Бот является тренажёром для развития речи и словарного запаса.\n"
    "2. Мы НЕ несём ответственность за контент, который пользователь рассказывает на камеру, и за последствия его публикаций.\n"
    "3. Пользователь сам отвечает за то, что он говорит и публикует.\n"
    "4. Бот не записывает и не хранит видео без согласия пользователя.\n"
    "5. Нажимая «Принимаю», вы соглашаетесь с условиями и получаете 5000 слов."
)

TOPICS = [
    {"id": "film", "emoji": "🎬", "title": "Любимый отрывок из фильма", "desc": "Расскажи сцену, которая тебя зацепила. Почему именно она?"},
    {"id": "book", "emoji": "📚", "title": "Любимый отрывок из книги", "desc": "Перескажи главу или цитату. Что ты почувствовал?"},
    {"id": "day", "emoji": "☀️", "title": "Мой день", "desc": "Расскажи, как прошёл твой день, как будто другу."},
    {"id": "dream", "emoji": "💭", "title": "Моя мечта", "desc": "Кем хочешь стать? Что для этого делаешь?"},
    {"id": "story", "emoji": "📖", "title": "История из жизни", "desc": "Смешная или важная история, которую помнишь."},
    {"id": "free", "emoji": "🎤", "title": "Свободная тема", "desc": "Расскажи о чём угодно. Главное — говори."},
]

WORDS_NEW_USER = 5000
COST_1_MIN = 100
COST_10_MIN = 1000
STARS_PRICE = 100  # 100 Stars = 10000 слов
WORDS_FOR_STARS = 10000
DAILY_STREAK_REWARD = 5000  # за 30 дней подряд

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN, parse_mode="HTML")
dp = Dispatcher()
DB = "bot.db"

# ============ БАЗА ДАННЫХ ============
def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    con = db(); cur = con.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS users(
        user_id INTEGER PRIMARY KEY, username TEXT, full_name TEXT,
        balance INTEGER DEFAULT 0, agreed INTEGER DEFAULT 0,
        remind_time TEXT DEFAULT '', streak INTEGER DEFAULT 0,
        last_active TEXT DEFAULT '', total_sessions INTEGER DEFAULT 0,
        total_minutes INTEGER DEFAULT 0, created_at TEXT DEFAULT '',
        last_30_reward TEXT DEFAULT '')""")
    cur.execute("""CREATE TABLE IF NOT EXISTS sessions(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
        topic TEXT, mode INTEGER, words_spent INTEGER, created_at TEXT)""")
    con.commit(); con.close()

def get_user(uid):
    con = db(); cur = con.cursor()
    cur.execute("SELECT * FROM users WHERE user_id=?", (uid,))
    row = cur.fetchone(); con.close()
    return row

def create_user(u: types.User):
    con = db(); cur = con.cursor()
    cur.execute("INSERT OR IGNORE INTO users(user_id, username, full_name, balance, created_at) VALUES(?,?,?,?,?)",
                (u.id, u.username or "", u.full_name, 0, datetime.now().isoformat()))
    con.commit(); con.close()

# ============ КЛАВИАТУРЫ ============
def main_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 Открыть приложение", web_app=WebAppInfo(url=WEBAPP_URL))],
        [InlineKeyboardButton(text="💰 Мой баланс", callback_data="balance"),
         InlineKeyboardButton(text="⭐ Купить слова — 100 Stars", callback_data="buy")],
        [InlineKeyboardButton(text="📊 Моя статистика", callback_data="mystats")],
    ])

def time_kb():
    # Выбор времени 06:00 - 23:00
    kb = InlineKeyboardBuilder()
    for h in range(6, 24):
        kb.button(text=f"{h:02d}:00", callback_data=f"time_{h:02d}:00")
    kb.adjust(4)
    return kb.as_markup()

# ============ КОМАНДЫ БОТА ============
@dp.message(Command("start"))
async def start(m: types.Message):
    create_user(m.from_user)
    user = get_user(m.from_user.id)
    # 1 и 2 начальное изображение
    try:
        await m.answer_photo(START_PHOTO_1, caption="🎙 Говори уверенно. Расширяй словарь. Не бойся камеры.")
        await m.answer_photo(START_PHOTO_2, caption="Выбери тему, включи таймер и расскажи. Бот поможет со словами.")
    except: pass
    await m.answer(START_TEXT, reply_markup=main_kb())
    if not user["agreed"]:
        await m.answer(AGREEMENT_TEXT, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Принимаю — получить 5000 слов", callback_data="agree")],
            [InlineKeyboardButton(text="❌ Не принимаю", callback_data="decline")]
        ]))

@dp.callback_query(F.data == "agree")
async def agree(c: types.CallbackQuery):
    user = get_user(c.from_user.id)
    if user["agreed"]:
        await c.answer("Ты уже принял соглашение"); return
    con = db(); cur = con.cursor()
    cur.execute("UPDATE users SET agreed=1, balance=balance+? WHERE user_id=?", (WORDS_NEW_USER, c.from_user.id))
    con.commit(); con.close()
    await c.message.edit_text(f"🎉 <b>Готово!</b>\nТебе начислено <b>{WORDS_NEW_USER} слов</b>!\n\nТеперь выбери удобное время для тренировок:")
    await c.message.answer("🕐 <b>Когда тебе удобно рассказывать истории?</b>\nБот будет присылать напоминание в это время каждый день (от 06:00 до 23:00):", reply_markup=time_kb())

@dp.callback_query(F.data == "decline")
async def decline(c: types.CallbackQuery):
    await c.answer("Без соглашения бот не сможет работать 😔", show_alert=True)

@dp.callback_query(F.data.startswith("time_"))
async def set_time(c: types.CallbackQuery):
    t = c.data.split("_")[1]
    con = db(); cur = con.cursor()
    cur.execute("UPDATE users SET remind_time=? WHERE user_id=?", (t, c.from_user.id))
    con.commit(); con.close()
    await c.message.edit_text(f"✅ Отлично! Буду напоминать тебе каждый день в <b>{t}</b>.\n\nТеперь открывай приложение и выбирай тему 👇", reply_markup=main_kb())

@dp.callback_query(F.data == "balance")
async def balance(c: types.CallbackQuery):
    u = get_user(c.from_user.id)
    await c.message.answer(f"💰 <b>Твой баланс: {u['balance']} слов</b>\n\n1 мин = {COST_1_MIN} слов\n10 мин = {COST_10_MIN} слов\n\nКончились слова? Купи за 100 Stars или заходи 30 дней подряд и получи бонус!", reply_markup=main_kb())
    await c.answer()

@dp.callback_query(F.data == "mystats")
async def mystats(c: types.CallbackQuery):
    u = get_user(c.from_user.id)
    await c.message.answer(f"📊 <b>Твоя статистика</b>\n\nТренировок: {u['total_sessions']}\nМинут наговорил: {u['total_minutes']}\nСерия дней подряд: {u['streak']}\nБаланс: {u['balance']} слов\nНапоминание: {u['remind_time'] or 'не выбрано'}")
    await c.answer()

@dp.callback_query(F.data == "buy")
async def buy(c: types.CallbackQuery):
    await bot.send_invoice(c.from_user.id, title="10000 Слов", description=f"Пополнение баланса: {WORDS_FOR_STARS} слов для тренировок речи",
        payload="buy_words", provider_token="", currency="XTR",
        prices=[LabeledPrice(label="10000 слов", amount=STARS_PRICE)])
    await c.answer()

@dp.pre_checkout_query()
async def pre_checkout(q: PreCheckoutQuery):
    await bot.answer_pre_checkout_query(q.id, ok=True)

@dp.message(F.successful_payment)
async def success_pay(m: types.Message):
    con = db(); cur = con.cursor()
    cur.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (WORDS_FOR_STARS, m.from_user.id))
    con.commit(); con.close()
    await m.answer(f"⭐ <b>Оплата прошла!</b>\nТебе начислено <b>{WORDS_FOR_STARS} слов</b>. Приятных тренировок!")

# ============ WEB APP API (приложение) ============
async def handle_webapp(request):
    # Сюда Web App присылает: user_id, topic, mode, finished
    data = await request.json()
    uid = data.get("user_id"); topic = data.get("topic"); mode = int(data.get("mode", 1))
    action = data.get("action")

    if action == "get_user":
        u = get_user(uid)
        if not u: return web.json_response({"error": "no user"})
        return web.json_response({"balance": u["balance"], "topics": TOPICS, "agreed": bool(u["agreed"]), "remind_time": u["remind_time"]})

    if action == "start_session":
        u = get_user(uid)
        cost = COST_1_MIN if mode == 1 else COST_10_MIN
        if u["balance"] < cost:
            return web.json_response({"error": "not_enough", "balance": u["balance"]})
        con = db(); cur = con.cursor()
        cur.execute("UPDATE users SET balance=balance-?, total_sessions=total_sessions+1, total_minutes=total_minutes+? WHERE user_id=?", (cost, mode, uid))
        cur.execute("INSERT INTO sessions(user_id, topic, mode, words_spent, created_at) VALUES(?,?,?,?,?)", (uid, topic, mode, cost, datetime.now().isoformat()))
        # Стрик 30 дней
        today = datetime.now().date().isoformat()
        last = u["last_active"]
        streak = u["streak"]
        if last != today:
            if last == (datetime.now().date() - timedelta(days=1)).isoformat(): streak += 1
            else: streak = 1
            cur.execute("UPDATE users SET streak=?, last_active=? WHERE user_id=?", (streak, today, uid))
            if streak >= 30 and u["last_30_reward"] != today:
                cur.execute("UPDATE users SET balance=balance+?, last_30_reward=? WHERE user_id=?", (DAILY_STREAK_REWARD, today, uid))
                con.commit(); con.close()
                return web.json_response({"ok": True, "balance": u["balance"]-cost, "reward": DAILY_STREAK_REWARD})
        con.commit(); con.close()
        return web.json_response({"ok": True, "balance": u["balance"]-cost})

    return web.json_response({"ok": True})

# ============ АДМИН ПАНЕЛЬ ============
@dp.message(Command("admin"))
async def admin(m: types.Message):
    if m.from_user.id != ADMIN_ID:
        await m.answer("⛔ Нет доступа"); return
    con = db(); cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM users"); total = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM users WHERE agreed=1"); agreed = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM sessions"); sess = cur.fetchone()[0]
    cur.execute("SELECT SUM(total_minutes) FROM users"); mins = cur.fetchone()[0] or 0
    cur.execute("SELECT SUM(balance) FROM users"); words = cur.fetchone()[0] or 0
    cur.execute("SELECT * FROM users ORDER BY total_sessions DESC LIMIT 5")
    top = cur.fetchall(); con.close()
    txt = f"👑 <b>АДМИН ПАНЕЛЬ</b>\n\n👥 Всего пользователей: {total}\n✅ Приняли соглашение: {agreed}\n🎙 Всего тренировок: {sess}\n⏱ Всего минут: {mins}\n💰 Слов в системе: {words}\n\n<b>Топ-5 по тренировкам:</b>\n"
    for r in top:
        txt += f"• {r['full_name']} (@{r['username']}) — {r['total_sessions']} трен., {r['balance']} слов\n"
    await m.answer(txt, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📣 Рассылка всем", callback_data="admin_broadcast")]
    ]))

# ============ НАПОМИНАНИЯ ============
async def reminder_loop():
    while True:
        now = datetime.now().strftime("%H:%M")
        con = db(); cur = con.cursor()
        cur.execute("SELECT user_id FROM users WHERE remind_time=? AND agreed=1", (now,))
        for row in cur.fetchall():
            try:
                await bot.send_message(row["user_id"], "🎙 <b>Пора проверить и улучшить речь!</b>\n\nТвоё время тренировки настало. Выбери тему и расскажи историю — хотя бы 1 минуту. Твой словарный запас ждёт!", reply_markup=main_kb())
            except: pass
        con.close()
        await asyncio.sleep(60)

# ============ WEB APP HTML (всё в одном файле) ============
HTML = r"""<!DOCTYPE html><html lang="ru"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<title>Говори Красиво</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:system-ui;background:var(--tg-theme-bg-color,#fff);color:var(--tg-theme-text-color,#000);padding:16px}
.card{background:var(--tg-theme-secondary-bg-color,#f2f2f2);border-radius:16px;padding:16px;margin-bottom:12px}
.balance{font-size:28px;font-weight:800;text-align:center}
.balance small{font-size:14px;font-weight:400;opacity:.7}
.carousel{display:flex;gap:12px;overflow-x:auto;scroll-snap-type:x mandatory;padding-bottom:8px}
.topic{min-width:240px;scroll-snap-align:start;background:#fff;border:2px solid #e5e5e5;border-radius:16px;padding:16px;cursor:pointer}
.topic.active{border-color:#2AABEE;background:#eaf6ff}
.topic b{font-size:18px}.topic p{opacity:.7;font-size:14px}
.modes{display:flex;gap:10px}.mode{flex:1;padding:16px;border-radius:14px;border:2px solid #e5e5e5;text-align:center;cursor:pointer;background:#fff}
.mode.active{border-color:#2AABEE;background:#eaf6ff}
button{width:100%;padding:16px;border:0;border-radius:14px;background:#2AABEE;color:#fff;font-size:17px;font-weight:700;margin-top:10px}
.timer{font-size:64px;font-weight:800;text-align:center;margin:16px 0}
.words{display:flex;flex-wrap:wrap;gap:8px}.word{background:#fff;border:1px solid #ddd;padding:8px 12px;border-radius:20px;font-size:14px}
.agree{font-size:13px;opacity:.7;line-height:1.5}
input{width:100%;padding:12px;border-radius:12px;border:1px solid #ddd;margin-top:8px}
</style></head><body>
<div id="app"></div>
<script>
const tg = window.Telegram.WebApp; tg.expand(); tg.ready();
const uid = tg.initDataUnsafe?.user?.id;
let selectedTopic = 'film', selectedMode = 1, balance = 0, timerInt=null, seconds=0;

const TOPICS = %TOPICS_JSON%;

async function api(action, extra={}) {
  const r = await fetch('/api', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({action, user_id: uid, ...extra})});
  return r.json();
}

async function load(){
  const d = await api('get_user');
  if(d.error){ document.getElementById('app').innerHTML = '<div class="card">Сначала прими соглашение в боте — нажми /start</div>'; return; }
  balance = d.balance;
  renderHome(d);
}

function renderHome(d){
  document.getElementById('app').innerHTML = `
  <div class="card"><div class="balance">${balance} <small>слов 💰</small></div><div style="text-align:center;opacity:.7">1 мин = 100 слов • 10 мин = 1000 слов</div></div>
  <div class="card"><b>📜 Соглашение</b><p class="agree">Бот — тренажёр для речи. Мы не несём ответственность за то, что пользователь рассказывает на камеру и публикует. Пользователь сам отвечает за свой контент.</p></div>
  <h3>🎬 Выбери, что будешь рассказывать</h3>
  <div class="carousel">${TOPICS.map(t=>`<div class="topic ${t.id===selectedTopic?'active':''}" onclick="selectTopic('${t.id}')"><b>${t.emoji} ${t.title}</b><p>${t.desc}</p></div>`).join('')}</div>
  <h3>⏱ Режим рассказа</h3>
  <div class="modes">
    <div class="mode ${selectedMode===1?'active':''}" onclick="selectMode(1)"><b>1 минута</b><br><small>100 слов • быстро</small></div>
    <div class="mode ${selectedMode===10?'active':''}" onclick="selectMode(10)"><b>10 минут</b><br><small>1000 слов • глубоко</small></div>
  </div>
  <button onclick="startSession()">▶ Начать тренировку</button>
  <div class="card" style="margin-top:12px"><b>🕐 Напоминание</b><p style="opacity:.7">Выбери время в боте — от 06:00 до 23:00, бот сам напомнит.</p></div>
  <div class="card"><b>📚 Слова после тренировки</b><p style="opacity:.7">После рассказа бот пришлёт 5 новых слов для твоего словарного запаса.</p><div class="words"><span class="word">красноречие</span><span class="word">харизма</span><span class="word">импровизация</span><span class="word">эмпатия</span><span class="word">метафора</span></div></div>`;
}

function selectTopic(id){ selectedTopic=id; load(); }
function selectMode(m){ selectedMode=m; load(); }

async function startSession(){
  const r = await api('start_session', {topic: selectedTopic, mode: selectedMode});
  if(r.error==='not_enough'){ tg.showAlert('Не хватает слов! Купи за 100 Stars или заходи 30 дней подряд и получи бонус.'); return; }
  balance = r.balance;
  if(r.reward) tg.showAlert(`🎉 30 дней подряд! Бонус +${r.reward} слов!`);
  seconds = selectedMode*60;
  renderTimer();
  timerInt = setInterval(()=>{ seconds--; renderTimer(); if(seconds<=0){ clearInterval(timerInt); tg.showAlert('Отлично! Тренировка закончена. Ты молодец!'); load(); } }, 1000);
}
function renderTimer(){
  const m = String(Math.floor(seconds/60)).padStart(2,'0'), s = String(seconds%60).padStart(2,'0');
  const topic = TOPICS.find(t=>t.id===selectedTopic);
  document.getElementById('app').innerHTML = `<div class="card"><b>${topic.emoji} ${topic.title}</b><p style="opacity:.7">${topic.desc}</p></div><div class="timer">${m}:${s}</div><p style="text-align:center;opacity:.7">Говори на камеру, не останавливайся.<br>Если забыл слово — опиши его другими словами.</p><button onclick="stopTimer()">⏹ Закончить раньше</button>`;
}
function stopTimer(){ clearInterval(timerInt); load(); }
load();
</script></body></html>
""".replace("%TOPICS_JSON%", json.dumps(TOPICS, ensure_ascii=False))

async def webapp_page(request):
    return web.Response(text=HTML, content_type="text/html")

# ============ ЗАПУСК ============
async def main():
    init_db()
    app = web.Application()
    app.router.add_get("/webapp", webapp_page)
    app.router.add_post("/api", handle_webapp)
    runner = web.AppRunner(app); await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", 8080)))
    await site.start()
    asyncio.create_task(reminder_loop())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
