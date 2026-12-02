
import os
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
)

TOKEN = os.getenv("BOT_TOKEN")
APP_URL = os.getenv("APP_URL", "https://example.com")

bot = Bot(token=TOKEN) if TOKEN else None
dp = Dispatcher()

PRODUCTS = [
    ("FULL 6 SET + подарок", 34),
    ("Сопровождение: 10 карта, 10 раз", 250),
    ("Сопровождение: 5 или 7 карта", 450),
    ("Сопровождение: 10 карта, 15 млн", 4200),
    ("Золотой шлем", 20),
    ("Золотой рюкзак", 20),
    ("Золотая МК", 20),
    ("Золотая броня", 22),
]

@dp.message(CommandStart())
async def start(message: Message):
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(
                text="Открыть melShop 💜",
                web_app=WebAppInfo(url=APP_URL)
            )
        ]]
    )
    await message.answer(
        "Добро пожаловать в melShop! 💜",
        reply_markup=keyboard
    )

@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None
    if bot:
        task = asyncio.create_task(dp.start_polling(bot))
    yield
    if task:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await bot.session.close()

app = FastAPI(lifespan=lifespan)

@app.get("/", response_class=HTMLResponse)
async def home():
    cards = ""
    for name, price in PRODUCTS:
        cards += f"""
        <article class="card">
          <h3>{name}</h3>
          <p>{price} ₽</p>
          <button onclick="order('{name}')">Выбрать</button>
        </article>
        """

    return f"""
    <!DOCTYPE html>
    <html lang="ru">
    <head>
      <meta charset="UTF-8">
      <meta name="viewport"
        content="width=device-width, initial-scale=1">
      <title>melShop</title>
      <script src="https://telegram.org/js/telegram-web-app.js"></script>
      <style>
        * {{ box-sizing: border-box; }}
        body {{
          margin: 0; padding: 22px;
          background: #10091e; color: white;
          font-family: Arial, sans-serif;
        }}
        header {{
          padding: 25px 18px; border-radius: 22px;
          background: linear-gradient(135deg,#7628c9,#251044);
          text-align: center;
          box-shadow: 0 0 25px #873cff55;
        }}
        h1 {{ margin: 0; font-size: 34px; }}
        .sub {{ color: #d9c4ff; }}
        .grid {{
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 12px; margin-top: 22px;
        }}
        .card {{
          padding: 15px; border-radius: 18px;
          background: #211533;
          border: 1px solid #7044a0;
        }}
        .card h3 {{ font-size: 15px; min-height: 38px; }}
        .card p {{ color: #d6aaff; font-weight: bold; }}
        button {{
          width: 100%; padding: 11px;
          border: 0; border-radius: 12px;
          color: white; font-weight: bold;
          background: linear-gradient(90deg,#913cff,#6525c5);
        }}
        #status {{
          margin-top: 20px; padding: 14px;
          background: #211533; border-radius: 14px;
          display: none;
        }}
      </style>
    </head>
    <body>
      <header>
        <h1>melShop 💜</h1>
        <p class="sub">Твой магазин Metro Royale</p>
      </header>
      <h2>Каталог товаров</h2>
      <section class="grid">{cards}</section>
      <div id="status"></div>
      <script>
        const tg = window.Telegram.WebApp;
        tg.ready();
        tg.expand();

        function order(name) {{
          const status = document.getElementById("status");
          status.style.display = "block";
          status.textContent =
            "Вы выбрали: " + name +
            ". Это пока демонстрация заказа.";
        }}
      </script>
    </body>
    </html>
    """

@app.get("/health")
async def health():
    return {{"status": "ok", "shop": "melShop"}}
