
import os
import asyncio
import json
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

TOKEN = os.getenv("BOT_TOKEN")
APP_URL = os.getenv("APP_URL", "https://melshop.onrender.com")

bot = Bot(token=TOKEN) if TOKEN else None
dp = Dispatcher()

PRODUCTS = [
    {"id": 1, "name": "FULL 6 SET + секретный подарок", "price": 34, "emoji": "🎁"},
    {"id": 2, "name": "Сопровождение на 10 карту — 10 раз", "price": 250, "emoji": "🛡️"},
    {"id": 3, "name": "Сопровождение на 5 или 7 карту", "price": 450, "emoji": "💎"},
    {"id": 4, "name": "Сопровождение на 10 карту — 15 млн + билет", "price": 4200, "emoji": "🎫"},
    {"id": 5, "name": "Золотой шлем", "price": 20, "emoji": "⛑️"},
    {"id": 6, "name": "Золотой рюкзак", "price": 20, "emoji": "🎒"},
    {"id": 7, "name": "Золотая МК", "price": 20, "emoji": "🔫"},
    {"id": 8, "name": "Золотая броня", "price": 22, "emoji": "🦺"},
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
        "Добро пожаловать в melShop! 💜\n\n"
        "Выбирай товары в нашем каталоге.",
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
    products_json = json.dumps(PRODUCTS, ensure_ascii=False)

    return f"""
<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>melShop 💜</title>

<script src="https://telegram.org/js/telegram-web-app.js"></script>

<style>
* {{
    box-sizing: border-box;
}}

body {{
    margin: 0;
    padding: 18px;
    color: white;
    background:
        radial-gradient(circle at top, #44206b, transparent 45%),
        #10091e;
    font-family: Arial, sans-serif;
}}

header {{
    padding: 30px 18px;
    text-align: center;
    border-radius: 25px;
    background: linear-gradient(135deg, #913cff, #32104f);
    border: 1px solid #b77cff;
    box-shadow: 0 0 30px #873cff55;
}}

header h1 {{
    margin: 0;
    font-size: 38px;
    letter-spacing: 2px;
}}

header p {{
    color: #e5ccff;
}}

h2 {{
    margin-top: 28px;
}}

.grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
}}

.card {{
    padding: 15px;
    border-radius: 20px;
    background: linear-gradient(145deg, #29183e, #191025);
    border: 1px solid #7044a0;
    box-shadow: 0 0 15px #873cff22;
}}

.emoji {{
    font-size: 30px;
}}

.card h3 {{
    font-size: 14px;
    min-height: 48px;
    line-height: 1.4;
}}

.price {{
    color: #d9aaff;
    font-size: 19px;
    font-weight: bold;
}}

button {{
    width: 100%;
    padding: 12px;
    border: 0;
    border-radius: 13px;
    color: white;
    font-weight: bold;
    background: linear-gradient(90deg, #963cff, #6224b5);
    cursor: pointer;
}}

button:active {{
    transform: scale(.97);
}}

.cart {{
    margin-top: 28px;
    padding: 20px;
    border-radius: 23px;
    background: linear-gradient(145deg, #29183e, #160d25);
    border: 1px solid #9854dc;
    box-shadow: 0 0 22px #853bce33;
}}

.cart-item {{
    padding: 13px 0;
    border-bottom: 1px solid #68438a;
}}

.cart-item p {{
    color: #d9aaff;
}}

.remove {{
    background: #54276e;
    margin-top: 5px;
}}

.total {{
    font-size: 22px;
    color: #e1baff;
    font-weight: bold;
    margin: 20px 0;
}}

.secondary {{
    margin-top: 10px;
    background: #38234c;
}}

#message {{
    display: none;
    margin-top: 18px;
    padding: 15px;
    border-radius: 14px;
    background: #38234c;
    border: 1px solid #a45bff;
    line-height: 1.5;
}}

footer {{
    text-align: center;
    color: #a88dbd;
    padding: 30px 0 15px;
    font-size: 12px;
}}
</style>
</head>

<body>

<header>
    <h1>melShop 💜</h1>
    <p>Твой магазин Metro Royale</p>
</header>

<h2>💎 Каталог товаров</h2>

<div class="grid" id="products"></div>

<section class="cart">
    <h2>🛒 Моя корзина</h2>

    <p>Количество товаров: <b id="count">0</b></p>

    <div id="cartItems">
        <p>Корзина пока пуста</p>
    </div>

    <div class="total">
        Итого: <span id="total">0</span> ₽
    </div>

    <button onclick="checkout()">
        Оформить заказ 💜
    </button>

    <button class="secondary" onclick="clearCart()">
        Очистить корзину
    </button>
</section>

<div id="message"></div>

<footer>
    melShop © 2026<br>
    Purple Liquid Glass
</footer>

<script>
const PRODUCTS = {products_json};

const tg = window.Telegram.WebApp;
tg.ready();
tg.expand();

let cart = [];

function renderProducts() {{
    document.getElementById("products").innerHTML =
        PRODUCTS.map(product => `
            <article class="card">
                <div class="emoji">${{product.emoji}}</div>
                <h3>${{product.name}}</h3>
                <div class="price">${{product.price}} ₽</div>
                <button onclick="addToCart(${{product.id}})">
                    В корзину +
                </button>
            </article>
        `).join("");
}}

function addToCart(id) {{
    const product = PRODUCTS.find(item => item.id === id);

    if (!product) return;

    cart.push(product);
    updateCart();

    showMessage("💜 Добавлено в корзину!");
}}

function updateCart() {{
    document.getElementById("count").textContent = cart.length;

    const total = cart.reduce(
        (sum, item) => sum + item.price, 0
    );

    document.getElementById("total").textContent = total;

    const container = document.getElementById("cartItems");

    if (cart.length === 0) {{
        container.innerHTML = "<p>Корзина пока пуста</p>";
        return;
    }}

    container.innerHTML = cart.map((item, index) => `
        <div class="cart-item">
            <b>${{item.emoji}} ${{item.name}}</b>
            <p>${{item.price}} ₽</p>
            <button class="remove"
                onclick="removeItem(${{index}})">
                Удалить
            </button>
        </div>
    `).join("");
}}

function removeItem(index) {{
    cart.splice(index, 1);
    updateCart();
}}

function clearCart() {{
    cart = [];
    updateCart();
    showMessage("Корзина очищена");
}}

function showMessage(text) {{
    const box = document.getElementById("message");
    box.style.display = "block";
    box.textContent = text;
}}

function checkout() {{
    if (cart.length === 0) {{
        showMessage("Сначала добавь товар в корзину 💜");
        return;
    }}

    const total = cart.reduce(
        (sum, item) => sum + item.price, 0
    );

    const details = cart.map(
        item => item.name + " — " + item.price + " ₽"
    ).join("\\n");

    const message =
        "Демонстрация заказа melShop 💜\\n\\n" +
        details +
        "\\n\\nИтого: " + total + " ₽";

    if (tg && tg.showPopup) {{
        tg.showPopup({{
            title: "Твой заказ",
            message: message,
            buttons: [{{type: "ok", text: "Понятно"}}]
        }});
    }} else {{
        showMessage(message);
    }}
}}

renderProducts();
updateCart();
</script>

</body>
</html>
"""


@app.get("/health")
async def health():
    return {{"status": "ok", "shop": "melShop"}}
