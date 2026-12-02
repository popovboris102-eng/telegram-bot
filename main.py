import asyncio
import logging
import os
import aiosqlite
from datetime import datetime
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart, Command
from aiogram.types import WebAppInfo, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.client.session.aiohttp import AiohttpSession
from dotenv import load_dotenv

# Загрузка переменных окружения
load_dotenv()
BOT_TOKEN = os.getenv("9151678160:AAG8Jj_ZKIj1hOTBVQ4wh3CaFJT61_jdm8Q")
ADMIN_ID = int(os.getenv("8355753325", "0")) # Если ADMIN_ID не указан, будет 0

# НАСТРОЙКА ПРОКСИ ДЛЯ PYTHONANYWHERE (Бесплатный тариф)
# Если ты запускаешь бота на своем ПК, можешь закомментировать эти 2 строки ниже
session = AiohttpSession(proxy="http://proxy.server:3128")

# Инициализация бота (используем сессию с прокси)
bot = Bot(token=BOT_TOKEN, session=session)
dp = Dispatcher()

# --- БАЗА ДАННЫХ ---
async def init_db():
    async with aiosqlite.connect("database.db") as db:
        # Таблица пользователей
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                words INTEGER DEFAULT 5000,
                reminder_time TEXT,
                total_minutes INTEGER DEFAULT 0,
                streak INTEGER DEFAULT 0,
                last_activity DATE
            )
        """)
        # Таблица платежей
        await db.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                amount INTEGER,
                date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()

# --- КЛАВИАТУРЫ ---
def get_start_keyboard():
    builder = InlineKeyboardBuilder()
    # ТВОЯ ССЫЛКА НА GITHUB PAGES
    builder.button(
        text="🚀 Открыть тренажер", 
        web_app=WebAppInfo(url="https://popovboris102-eng.github.io/telegram-bot/")
    )
    return builder.as_markup()

def get_time_keyboard():
    builder = InlineKeyboardBuilder()
    for h in range(6, 24):
        # Форматируем время, чтобы было 06:00, 07:00 и т.д.
        time_str = f"{h:02d}:00"
        builder.button(text=time_str, callback_data=f"time_{time_str}")
    builder.adjust(4) # 4 кнопки в ряд
    return builder.as_markup()

# --- ХЕНДЛЕРЫ ---

@dp.message(CommandStart())
async def cmd_start(message: Message):
    async with aiosqlite.connect("database.db") as db:
        async with db.execute("SELECT * FROM users WHERE user_id = ?", (message.from_user.id,)) as cursor:
            user = await cursor.fetchone()
            
        if not user:
            # Регистрация нового пользователя
            await db.execute(
                "INSERT INTO users (user_id, username, words) VALUES (?, ?, ?)",
                (message.from_user.id, message.from_user.username, 5000)
            )
            await db.commit()
            text = (
                f"Привет, {message.from_user.first_name}!\n\n"
                "Это бот для тренировки речи «С ходу».\n"
                "Тебе начислено **5000 слов** для старта!\n"
                "1 минута речи = 100 слов.\n"
                "10 минут = 1000 слов.\n\n"
                "Нажми кнопку ниже, чтобы начать тренировку."
            )
        else:
            text = f"С возвращением! Твой баланс: {user[2]} слов."

    # Отправка приветствия с картинкой (замени ссылку на свою, если нужно)
    await message.answer_photo(
        photo="https://i.ibb.co/6P0Z7v5/start-image.jpg", 
        caption=text,
        reply_markup=get_start_keyboard(),
        parse_mode="Markdown"
    )
    
    # Предложение выбрать время для напоминания
    await message.answer("Во сколько тебе удобно получать напоминание о тренировке?", reply_markup=get_time_keyboard())

@dp.callback_query(F.data.startswith("time_"))
async def set_reminder_time(callback: types.CallbackQuery):
    # Получаем время из callback_data (например, "time_14:00" -> "14:00")
    time_str = callback.data.split("_")[1]
    
    async with aiosqlite.connect("database.db") as db:
        await db.execute("UPDATE users SET reminder_time = ? WHERE user_id = ?", (time_str, callback.from_user.id))
        await db.commit()
        
    await callback.message.edit_text(f"Отлично! Я буду напоминать тебе каждый день в {time_str}.")
    await callback.answer()

# --- WEBAPP DATA ---
# Этот хендлер ловит данные из Mini App, когда пользователь нажимает "Остановить" (таймер)
@dp.message(F.web_app_data)
async def web_app_data_handler(message: Message):
    data = message.web_app_data.data
    # Данные приходят в формате: "action=complete;minutes=1;words=100"
    try:
        params = dict(x.split("=") for x in data.split(";"))
        action = params.get("action")
        
        if action == "complete":
            minutes = int(params.get("minutes", 0))
            words_spent = int(params.get("words", 0))
            
            async with aiosqlite.connect("database.db") as db:
                # Проверка баланса
                async with db.execute("SELECT words, total_minutes FROM users WHERE user_id = ?", (message.from_user.id,)) as cursor:
                    user = await cursor.fetchone()
                    if not user:
                        await message.answer("Ошибка: Пользователь не найден. Напиши /start")
                        return
                    
                    current_words = user[0]
                    total_mins = user[1]
                
                if current_words >= words_spent:
                    new_balance = current_words - words_spent
                    await db.execute(
                        "UPDATE users SET words = ?, total_minutes = ? WHERE user_id = ?",
                        (new_balance, total_mins + minutes, message.from_user.id)
                    )
                    await db.commit()
                    await message.answer(f"✅ Тренировка засчитана!\nПотрачено: {words_spent} слов.\nОстаток: {new_balance} слов.")
                else:
                    await message.answer("❌ Недостаточно слов! Купите подписку (в разработке) или ждите восстановления.")
    except Exception as e:
        logging.error(f"Error parsing webapp data: {e}")
        await message.answer("Произошла ошибка при обработке данных тренировки.")

# --- АДМИН ПАНЕЛЬ ---
@dp.message(Command("admin"))
async def admin_panel(message: Message):
    if message.from_user.id != ADMIN_ID:
        return # Молча игнорируем, если это не админ
    
    async with aiosqlite.connect("database.db") as db:
        async with db.execute("SELECT COUNT(*), SUM(total_minutes) FROM users") as cursor:
            stats = await cursor.fetchone()
    
    text = (
        f"👑 **Админ Панель**\n\n"
        f"👥 Всего пользователей: {stats[0]}\n"
        f"⏱ Всего минут речи: {stats[1] or 0}\n"
        f"💰 Платежей: (в разработке)"
    )
    await message.answer(text, parse_mode="Markdown")

# --- ФОНОВЫЕ ЗАДАЧИ (НАПОМИНАНИЯ) ---
async def reminder_loop():
    while True:
        now = datetime.now()
        current_time = now.strftime("%H:%M")
        
        # Проверяем каждую минуту, совпадает ли время
        async with aiosqlite.connect("database.db") as db:
            async with db.execute("SELECT user_id FROM users WHERE reminder_time = ?", (current_time,)) as cursor:
                users = await cursor.fetchall()
                
                for user in users:
                    try:
                        await bot.send_message(
                            user[0], 
                            "🔔 Время тренировки! Не забудь улучшить свою речь.",
                            reply_markup=get_start_keyboard()
                        )
                    except Exception:
                        pass # Пользователь заблокировал бота или другая ошибка
        
        await asyncio.sleep(60) # Ждем минуту и проверяем снова

# --- ЗАПУСК ---
async def main():
    logging.basicConfig(level=logging.INFO)
    await init_db()
    print("Бот запущен и готов к работе!")
    
    # Запускаем фоновую задачу напоминаний
    asyncio.create_task(reminder_loop())
    
    # Запускаем бота
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("Бот остановлен")
