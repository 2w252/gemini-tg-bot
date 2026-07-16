import os
import asyncio
import logging
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from google import genai
from google.genai import types

# Загружаем переменные окружения
load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not TELEGRAM_BOT_TOKEN or not GEMINI_API_KEY:
    logging.error("Пожалуйста, заполните TELEGRAM_BOT_TOKEN и GEMINI_API_KEY в файле .env")
    exit(1)

# Инициализируем клиентов
bot = Bot(token=TELEGRAM_BOT_TOKEN)
dp = Dispatcher()
ai_client = genai.Client(api_key=GEMINI_API_KEY)

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# Определяем состояния для опроса (FSM)
class SurveyStates(StatesGroup):
    choosing_language = State()
    choosing_style = State()
    asking_tariff = State()
    asking_budget = State()

# Кнопки выбора языка
lang_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="Русский 🇷🇺"), KeyboardButton(text="English 🇬🇧")]
    ],
    resize_keyboard=True,
    one_time_keyboard=True
)

# Кнопки выбора стиля игры
style_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="Legit"), KeyboardButton(text="SemiRage"), KeyboardButton(text="Rage")]
    ],
    resize_keyboard=True,
    one_time_keyboard=True
)

# Тексты на разных языках
LOCALIZATION = {
    "ru": {
        "welcome": "Привет! Я бот-помощник на базе искусственного интеллекта. Выберите ваш язык:",
        "style_question": "Как вы будете играть? Выберите стиль:",
        "tariff_question": "На какой тариф вы рассчитываете (например: на месяц, навсегда, подписка)?",
        "budget_question": "Какой у вас бюджет в рублях/долларах?",
        "processing": "Обрабатываю ваши критерии с помощью Gemini ИИ. Пожалуйста, подождите...",
        "error": "Произошла ошибка при обращении к ИИ. Попробуйте позже."
    },
    "en": {
        "welcome": "Hello! I am an AI-powered assistant bot. Choose your language:",
        "style_question": "How will you play? Choose style:",
        "tariff_question": "What subscription plan are you interested in (e.g., monthly, lifetime)?",
        "budget_question": "What is your budget in USD/EUR?",
        "processing": "Processing your criteria using Gemini AI. Please wait...",
        "error": "An error occurred while contacting AI. Please try again later."
    }
}

@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(LOCALIZATION["ru"]["welcome"], reply_markup=lang_kb)
    await state.set_state(SurveyStates.choosing_language)

@dp.message(SurveyStates.choosing_language)
async def process_language(message: Message, state: FSMContext):
    lang = "ru" if "Русский" in message.text else "en"
    await state.update_data(lang=lang)
    
    text = LOCALIZATION[lang]["style_question"]
    await message.answer(text, reply_markup=style_kb)
    await state.set_state(SurveyStates.choosing_style)

@dp.message(SurveyStates.choosing_style)
async def process_style(message: Message, state: FSMContext):
    style = message.text
    if style not in ["Legit", "SemiRage", "Rage"]:
        # Если ввели некорректный текст
        await message.answer("Пожалуйста, используйте кнопки на клавиатуре.")
        return
        
    await state.update_data(style=style)
    
    data = await state.get_data()
    lang = data["lang"]
    
    text = LOCALIZATION[lang]["tariff_question"]
    await message.answer(text, reply_markup=ReplyKeyboardRemove())
    await state.set_state(SurveyStates.asking_tariff)

@dp.message(SurveyStates.asking_tariff)
async def process_tariff(message: Message, state: FSMContext):
    await state.update_data(tariff=message.text)
    
    data = await state.get_data()
    lang = data["lang"]
    
    text = LOCALIZATION[lang]["budget_question"]
    await message.answer(text)
    await state.set_state(SurveyStates.asking_budget)

@dp.message(SurveyStates.asking_budget)
async def process_budget(message: Message, state: FSMContext):
    await state.update_data(budget=message.text)
    
    data = await state.get_data()
    lang = data["lang"]
    
    await message.answer(LOCALIZATION[lang]["processing"])
    
    # Формируем красивый и структурированный HTML-промпт для Gemini
    prompt = (
        f"Пользователь ищет варианты игрового ПО (читов) для Counter-Strike 2 по критериям:\n"
        f"- Язык: {lang}\n"
        f"- Стиль: {data['style']}\n"
        f"- Тариф: {data['tariff']}\n"
        f"- Бюджет: {data['budget']}\n\n"
        f"Сформируй ОЧЕНЬ КРАТКИЙ, визуально красивый и структурированный ответ с эмодзи (максимум 1000 символов, строго от 1 до 3 лучших вариантов).\n"
        f"ВАЖНО: Используй HTML-теги для форматирования текста (НЕ используй Markdown, символы * и ** запрещены!).\n"
        f"Используй:\n"
        f"- <b>[Текст]</b> — для жирного выделения названий читов и разделов.\n"
        f"- <code>[Текст]</code> — для выделения цен, статусов и типов софта.\n"
        f"- <i>[Текст]</i> — для курсива.\n"
        f"- Эмодзи вроде 🎯, 🚀, 🟢, 🟡, 🔴, 💎 для красивого оформления списков.\n\n"
        f"Примерный формат ответа:\n"
        f"🎯 <b>Подходящие варианты:</b>\n\n"
        f"1. 🚀 <b>[Название]</b> — <code>[Цена]</code> (<i>[Стиль/Тип]</i>)\n"
        f"• Описание преимуществ одной строчкой.\n"
        f"• Риск детекта: 🟢 Низкий / 🟡 Средний / 🔴 Высокий\n\n"
        f"Ответь строго на выбранном языке ({lang}). Без лишних вступлений и выводов."
    )
    
    try:
        # Отправляем запрос в Gemini
        response = ai_client.models.generate_content(
            model='gemini-3.1-flash-lite',
            contents=prompt
        )
        
        # Разбиваем сообщение на части, если оно превышает лимит Telegram в 4096 символов, отправляем с поддержкой HTML
        text = response.text
        for i in range(0, len(text), 4000):
            await message.answer(text[i:i+4000], parse_mode="HTML")
            
    except Exception as e:
        logging.error(f"Ошибка Gemini API: {e}")
        await message.answer(LOCALIZATION[lang]["error"])
        
    await state.clear()

async def run_dummy_server():
    # Render передает порт в переменную окружения PORT
    port = int(os.getenv("PORT", 8080))
    from aiohttp import web
    
    async def handle(request):
        return web.Response(text="Bot is alive!")
        
    app = web.Application()
    app.router.add_get("/", handle)
    
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logging.info(f"Запущен веб-сервер на порту {port} для проверки работоспособности Render")

async def main():
    # Запускаем фоновый веб-сервер для Render, чтобы он не перезапускал контейнер
    await run_dummy_server()
    # Запускаем опрос Telegram
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
