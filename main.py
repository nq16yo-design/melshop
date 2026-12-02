
import os
import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

TOKEN = os.getenv("BOT_TOKEN")
APP_URL = os.getenv("APP_URL", "https://melshop.onrender.com")

bot = Bot(token=TOKEN) if TOKEN else None
dp = Dispatcher()

PRODUCTS = [
    {
        "id": 1,
        "name": "FULL 6 SET + секретный подарок",
        "price": 34,
        "emoji": "🎁",
        "image": "/static/products/01_full6_set.jpg",
        "description": "Полный комплект 6 уровня и секретный подарок."
    },
    {
        "id": 2,
        "name": "Сопровождение на 10 карту — 10 раз",
        "price": 250,
        "emoji": "🛡️",
        "image": "/static/products/02_escort_10map_10runs.jpg",
        "description": "10 успешных игр на 10 карте. Гарант 15 млн и подарок."
    },
    {
        "id": 3,
        "name": "Сопровождение на 5 или 7 карту",
        "price": 450,
        "emoji": "💎",
        "image": "/static/products/03_escort_5or7map.jpg",
        "description": "Сопровождение на 5 или 7 карту, гарант 10 млн + вещи. Выдаётся FULL 6."
    },
    {
        "id": 4,
        "name": "Сопровождение на 10 карту — 15 млн + билет",
        "price": 4200,
        "emoji": "🎫",
        "image": "/static/products/04_escort_10map_ticket.jpg",
        "description": "Сопровождение на 10 карту: 15 млн + билет."
    },
    {
        "id": 5,
        "name": "Золотой шлем",
        "price": 20,
        "emoji": "⛑️",
        "image": "/static/products/05_gold_helmet.jpg",
        "description": "Редкий золотой предмет."
    },
    {
        "id": 6,
        "name": "Золотой рюкзак",
        "price": 20,
        "emoji": "🎒",
        "image": "/static/products/06_gold_backpack.jpg",
        "description": "Редкий золотой предмет."
    },
    {
        "id": 7,
        "name": "Золотая МК",
        "price": 20,
        "emoji": "🔫",
        "image": "/static/products/07_gold_mk.jpg",
        "description": "Золотое оружие из каталога игры."
    },
    {
        "id": 8,
        "name": "Золотая броня",
        "price": 22,
        "emoji": "🦺",
        "image": "/static/products/08_gold_armor.jpg",
        "description": "Редкая золотая экипировка."
    },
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
        "Добро пожаловать в melShop! 💜\n\nВыбирай товары в нашем каталоге.",
        reply_markup=keyboard
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None
    if bot:
        task = asyncio.create_task(dp.start_polling(bot))
    try:
        yield
    finally:
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            await bot.session.close()


app = FastAPI(lifespan=lifespan)
PROJECT_DIR = Path(__file__).resolve().parent
STATIC_DIR = PROJECT_DIR / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", response_class=HTMLResponse)
async def home():
    products_json = json.dumps(PRODUCTS, ensure_ascii=False)
    html = r"""
<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#160923">
<title>melShop 💜</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
* { box-sizing: border-box; }
html, body { min-height: 100%; }
body {
    margin: 0; padding: 16px; color: #fff;
    background: radial-gradient(circle at top, #54217c 0, transparent 42%), #100817;
    font-family: Arial, sans-serif;
}

/* Purple Liquid Glass launch screen */
#splash {
    position: fixed; inset: 0; z-index: 99999;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    overflow: hidden; background:
      radial-gradient(ellipse at 50% 42%, #542080 0%, #241035 42%, #0c0613 100%);
    opacity: 1; visibility: visible;
    transition: opacity .75s ease, visibility .75s ease;
}
#splash.splash-hidden {
    opacity: 0; visibility: hidden; pointer-events: none;
}
.splash-glow {
    position: absolute; width: 270px; height: 270px; border-radius: 50%;
    background: #9b3cff; filter: blur(90px); opacity: .36;
    animation: glowPulse 2.2s ease-in-out infinite alternate;
}
.splash-orb {
    position: relative; width: 142px; height: 142px; border-radius: 50%;
    background:
      radial-gradient(circle at 31% 25%, #fff 0%, #edcaff 5%, #bd70ff 18%,
      #8736e8 42%, #4b168f 68%, #210b3b 100%);
    box-shadow: 0 0 25px #c77aff, 0 0 65px #8c35e9,
      inset -13px -17px 28px #160626aa, inset 10px 10px 22px #ffffff55;
    animation: orbFloat 2.4s ease-in-out infinite, orbTurn 8s linear infinite;
}
.splash-orb::before {
    content: ""; position: absolute; inset: 12px 18px auto auto;
    width: 39px; height: 21px; border-radius: 50%;
    background: #fff9; filter: blur(7px); transform: rotate(-35deg);
}
.splash-orbit {
    position: absolute; width: 205px; height: 205px; border-radius: 50%;
    border: 1px solid #d7a0ff66; transform: rotateX(68deg);
    box-shadow: 0 0 16px #a64cff44;
    animation: orbitSpin 5s linear infinite;
}
.splash-orbit::after {
    content: ""; position: absolute; top: 17px; left: 26px;
    width: 8px; height: 8px; border-radius: 50%;
    background: #f1d4ff; box-shadow: 0 0 13px 4px #c16bff;
}
.splash-title {
    position: relative; margin-top: 45px; font-size: 36px; font-weight: 900;
    letter-spacing: 3px; color: #fff;
    text-shadow: 0 0 10px #d7a2ff, 0 0 28px #9d42ff;
}
.splash-subtitle {
    position: relative; margin-top: 8px; color: #e2c5ff;
    font-size: 12px; letter-spacing: 3px; text-transform: uppercase;
}
.splash-loading {
    position: relative; width: 150px; height: 3px; margin-top: 31px;
    border-radius: 9px; overflow: hidden; background: #ffffff25;
}
.splash-loading::after {
    content: ""; display: block; height: 100%; width: 45%;
    border-radius: inherit; background: #e7c4ff;
    box-shadow: 0 0 12px #c477ff;
    animation: loadingRun 1.25s ease-in-out infinite;
}
.splash-particle {
    position: absolute; width: 4px; height: 4px; border-radius: 50%;
    background: #eedaff; box-shadow: 0 0 12px 3px #a94cff;
    animation: particleDrift 3.5s ease-in-out infinite;
}
.splash-particle:nth-child(1) { left: 16%; top: 27%; animation-delay: -.4s; }
.splash-particle:nth-child(2) { left: 78%; top: 22%; animation-delay: -1.5s; }
.splash-particle:nth-child(3) { left: 24%; top: 70%; animation-delay: -2.2s; }
.splash-particle:nth-child(4) { left: 83%; top: 68%; animation-delay: -.9s; }
.splash-particle:nth-child(5) { left: 50%; top: 15%; animation-delay: -2.8s; }
.splash-particle:nth-child(6) { left: 10%; top: 52%; animation-delay: -1.8s; }

@keyframes orbFloat {
    0%,100% { transform: translateY(0) scale(1); }
    50% { transform: translateY(-10px) scale(1.035); }
}
@keyframes orbTurn {
    from { filter: hue-rotate(0deg); }
    to { filter: hue-rotate(12deg); }
}
@keyframes orbitSpin {
    from { transform: rotateX(68deg) rotateZ(0); }
    to { transform: rotateX(68deg) rotateZ(360deg); }
}
@keyframes glowPulse {
    from { transform: scale(.85); opacity: .25; }
    to { transform: scale(1.15); opacity: .48; }
}
@keyframes loadingRun {
    from { transform: translateX(-110%); }
    to { transform: translateX(340%); }
}
@keyframes particleDrift {
    0%,100% { transform: translateY(0) scale(.7); opacity: .35; }
    50% { transform: translateY(-22px) scale(1.35); opacity: 1; }
}

header {
    padding: 28px 16px; text-align: center; border-radius: 25px;
    background: linear-gradient(135deg, #913cff, #32104f);
    border: 1px solid #c18cff; box-shadow: 0 0 30px #873cff66;
}
header h1 { margin: 0; font-size: 38px; letter-spacing: 2px; }
header p { color: #ead7ff; margin-bottom: 0; }
h2 { margin: 26px 0 15px; }
.grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.card {
    min-width: 0; overflow: hidden; border-radius: 19px;
    background: linear-gradient(145deg, #301a48, #170e24);
    border: 1px solid #985bd0; box-shadow: 0 0 17px #873cff33;
}
.product-image {
    width: 100%; aspect-ratio: 3 / 4; object-fit: cover; display: block;
    background: #21102f;
}
.card-content { padding: 11px; }
.card h3 { font-size: 14px; line-height: 1.35; min-height: 39px; margin: 0 0 7px; }
.price { color: #e0b5ff; font-size: 19px; font-weight: 800; margin: 8px 0 10px; }
button {
    width: 100%; padding: 11px 9px; border: 0; border-radius: 12px;
    color: white; font-weight: bold; background: linear-gradient(90deg, #963cff, #6224b5);
    cursor: pointer;
}
button:active { transform: scale(.97); }
.details-button { margin-bottom: 8px; background: #43245e; border: 1px solid #a66be0; }
.cart {
    margin-top: 27px; padding: 18px; border-radius: 22px;
    background: linear-gradient(145deg, #29183e, #160d25);
    border: 1px solid #9854dc; box-shadow: 0 0 22px #853bce33;
}
.cart-item { padding: 12px 0; border-bottom: 1px solid #68438a; }
.cart-item p { color: #d9aaff; margin: 6px 0; }
.remove { background: #54276e; margin-top: 5px; }
.total { font-size: 22px; color: #e1baff; font-weight: bold; margin: 20px 0; }
.secondary { margin-top: 10px; background: #38234c; }
#message {
    display: none; margin-top: 16px; padding: 14px; border-radius: 14px;
    background: #38234c; border: 1px solid #a45bff; line-height: 1.5;
}
.modal {
    display: none; position: fixed; inset: 0; z-index: 10; padding: 18px;
    background: #08040dcc; align-items: center; justify-content: center;
}
.modal-box {
    width: 100%; max-width: 420px; max-height: 90vh; overflow-y: auto;
    border-radius: 22px; padding: 14px; background: #21112f;
    border: 1px solid #b16cff; box-shadow: 0 0 30px #9b4dff66;
}
.modal-box img { width: 100%; max-height: 52vh; object-fit: contain; border-radius: 14px; }
.modal-box h3 { margin: 12px 0 7px; }
.modal-box p { color: #e0c9f5; line-height: 1.5; }
.close-button { margin-top: 8px; background: #49305d; }
footer { text-align: center; color: #a88dbd; padding: 28px 0 12px; font-size: 12px; }

@media (max-width: 350px) {
    body { padding: 10px; }
    .grid { gap: 8px; }
    .card-content { padding: 8px; }
    .card h3 { font-size: 12px; }
}
</style>
</head>
<body>

<div id="splash" aria-label="Загрузка melShop">
    <div class="splash-glow"></div>
    <span class="splash-particle"></span>
    <span class="splash-particle"></span>
    <span class="splash-particle"></span>
    <span class="splash-particle"></span>
    <span class="splash-particle"></span>
    <span class="splash-particle"></span>
    <div class="splash-orbit"></div>
    <div class="splash-orb"></div>
    <div class="splash-title">melShop</div>
    <div class="splash-subtitle">Metro Royale Store</div>
    <div class="splash-loading"></div>
</div>

<header>
    <h1>melShop 💜</h1>
    <p>Твой магазин Metro Royale</p>
</header>

<h2>💎 Каталог товаров</h2>
<div class="grid" id="products"></div>

<section class="cart">
    <h2>🛒 Моя корзина</h2>
    <p>Количество товаров: <b id="count">0</b></p>
    <div id="cartItems"><p>Корзина пока пуста</p></div>
    <div class="total">Итого: <span id="total">0</span> ₽</div>
    <button onclick="checkout()">Оформить заказ 💜</button>
    <button class="secondary" onclick="clearCart()">Очистить корзину</button>
</section>

<div id="message"></div>

<div class="modal" id="productModal" onclick="closeDetailsOnBackdrop(event)">
    <div class="modal-box">
        <img id="modalImage" src="" alt="">
        <h3 id="modalName"></h3>
        <p id="modalDescription"></p>
        <div class="price" id="modalPrice"></div>
        <button id="modalAddButton">В корзину +</button>
        <button class="close-button" onclick="closeDetails()">Закрыть</button>
    </div>
</div>

<footer>melShop © 2026<br>Purple Liquid Glass</footer>

<script>
const PRODUCTS = __PRODUCTS_JSON__;
const tg = window.Telegram && window.Telegram.WebApp ? window.Telegram.WebApp : null;
if (tg) { tg.ready(); tg.expand(); }

let cart = [];

function hideSplash() {
    const splash = document.getElementById("splash");
    if (splash) {
        splash.classList.add("splash-hidden");
        window.setTimeout(() => splash.remove(), 850);
    }
}

function renderProducts() {
    document.getElementById("products").innerHTML = PRODUCTS.map(product => `
        <article class="card">
            <img class="product-image"
                 src="${product.image}"
                 alt="${product.name}"
                 loading="lazy"
                 onerror="this.style.display='none'">
            <div class="card-content">
                <h3>${product.emoji} ${product.name}</h3>
                <div class="price">${product.price} ₽</div>
                <button class="details-button" onclick="showDetails(${product.id})">
                    Подробнее
                </button>
                <button onclick="addToCart(${product.id})">В корзину +</button>
            </div>
        </article>
    `).join("");
}

function showDetails(id) {
    const product = PRODUCTS.find(item => item.id === id);
    if (!product) return;
    document.getElementById("modalImage").src = product.image;
    document.getElementById("modalImage").alt = product.name;
    document.getElementById("modalName").textContent = product.name;
    document.getElementById("modalDescription").textContent = product.description;
    document.getElementById("modalPrice").textContent = product.price + " ₽";
    document.getElementById("modalAddButton").onclick = () => {
        addToCart(product.id);
        closeDetails();
    };
    document.getElementById("productModal").style.display = "flex";
}

function closeDetails() {
    document.getElementById("productModal").style.display = "none";
}

function closeDetailsOnBackdrop(event) {
    if (event.target.id === "productModal") closeDetails();
}

function addToCart(id) {
    const product = PRODUCTS.find(item => item.id === id);
    if (!product) return;
    cart.push(product);
    updateCart();
    showMessage("💜 Добавлено в корзину!");
}

function updateCart() {
    document.getElementById("count").textContent = cart.length;
    const total = cart.reduce((sum, item) => sum + item.price, 0);
    document.getElementById("total").textContent = total;
    const container = document.getElementById("cartItems");

    if (cart.length === 0) {
        container.innerHTML = "<p>Корзина пока пуста</p>";
        return;
    }

    container.innerHTML = cart.map((item, index) => `
        <div class="cart-item">
            <b>${item.emoji} ${item.name}</b>
            <p>${item.price} ₽</p>
            <button class="remove" onclick="removeItem(${index})">Удалить</button>
        </div>
    `).join("");
}

function removeItem(index) {
    cart.splice(index, 1);
    updateCart();
}

function clearCart() {
    cart = [];
    updateCart();
    showMessage("Корзина очищена");
}

function showMessage(text) {
    const box = document.getElementById("message");
    box.style.display = "block";
    box.textContent = text;
}

function checkout() {
    if (cart.length === 0) {
        showMessage("Сначала добавь товар в корзину 💜");
        return;
    }

    const total = cart.reduce((sum, item) => sum + item.price, 0);
    const details = cart.map(item => item.name + " — " + item.price + " ₽").join("\\n");
    const message = "Демонстрация заказа melShop 💜\\n\\n" + details + "\\n\\nИтого: " + total + " ₽";

    if (tg && tg.showPopup) {
        tg.showPopup({
            title: "Твой заказ",
            message: message,
            buttons: [{type: "ok", text: "Понятно"}]
        });
    } else {
        showMessage(message);
    }
}

renderProducts();
updateCart();

/* Заставка остаётся на экране 2,6 секунды */
window.setTimeout(hideSplash, 2600);
</script>
</body>
</html>
"""
    return HTMLResponse(html.replace("__PRODUCTS_JSON__", products_json))


@app.get("/health")
async def health():
    return {"status": "ok"}
