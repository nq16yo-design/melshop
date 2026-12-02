
import os
import asyncio
import json
import hmac
import hashlib
import time
import uuid
from urllib.parse import parse_qsl
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from aiogram.exceptions import TelegramAPIError

TOKEN = os.getenv("BOT_TOKEN")
APP_URL = os.getenv("APP_URL", "https://melshop.onrender.com")
ADMIN_ID = os.getenv("ADMIN_ID")

bot = Bot(token=TOKEN) if TOKEN else None
dp = Dispatcher()

PRODUCTS = [
    {"id": 1, "name": "FULL 6 SET + секретный подарок", "price": 34, "emoji": "🎁",
     "image": "/static/products/01_full6_set.jpg",
     "description": "Полный комплект 6 уровня и секретный подарок."},
    {"id": 2, "name": "Сопровождение на 10 карту — 10 раз", "price": 250, "emoji": "🛡️",
     "image": "/static/products/02_escort_10map_10runs.jpg",
     "description": "10 успешных игр на 10 карте. Гарант 15 млн и подарок."},
    {"id": 3, "name": "Сопровождение на 5 или 7 карту", "price": 450, "emoji": "💎",
     "image": "/static/products/03_escort_5or7map.jpg",
     "description": "Сопровождение на 5 или 7 карту, гарант 10 млн + вещи. Выдаётся FULL 6."},
    {"id": 4, "name": "Сопровождение на 10 карту — 15 млн + билет", "price": 4200, "emoji": "🎫",
     "image": "/static/products/04_escort_10map_ticket.jpg",
     "description": "Сопровождение на 10 карту: 15 млн + билет."},
    {"id": 5, "name": "Золотой шлем", "price": 20, "emoji": "⛑️",
     "image": "/static/products/05_gold_helmet.jpg",
     "description": "Редкий золотой предмет."},
    {"id": 6, "name": "Золотой рюкзак", "price": 20, "emoji": "🎒",
     "image": "/static/products/06_gold_backpack.jpg",
     "description": "Редкий золотой предмет."},
    {"id": 7, "name": "Золотая МК", "price": 20, "emoji": "🔫",
     "image": "/static/products/07_gold_mk.jpg",
     "description": "Золотое оружие из каталога игры."},
    {"id": 8, "name": "Золотая броня", "price": 22, "emoji": "🦺",
     "image": "/static/products/08_gold_armor.jpg",
     "description": "Золотая экипировка."},
]


class OrderRequest(BaseModel):
    items: list[int] = Field(min_length=1, max_length=30)
    init_data: str = Field(min_length=1, max_length=10000)


def verify_telegram_data(init_data: str):
    if not TOKEN:
        raise HTTPException(status_code=503, detail="Бот не настроен")

    try:
        data = dict(parse_qsl(init_data, keep_blank_values=True))
        received_hash = data.pop("hash", None)

        if not received_hash:
            raise ValueError("Нет подписи")

        check_string = "\n".join(
            f"{key}={value}" for key, value in sorted(data.items())
        )

        secret_key = hmac.new(
            b"WebAppData",
            TOKEN.encode(),
            hashlib.sha256
        ).digest()

        calculated_hash = hmac.new(
            secret_key,
            check_string.encode(),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(calculated_hash, received_hash):
            raise ValueError("Неверная подпись")

        auth_date = int(data.get("auth_date", "0"))

        if auth_date > time.time() + 60 or time.time() - auth_date > 86400:
            raise ValueError("Данные устарели")

        user = json.loads(data["user"])
        if not user.get("id"):
            raise ValueError("Нет пользователя")

        return user

    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise HTTPException(
            status_code=401,
            detail="Не удалось проверить данные Telegram. Открой магазин заново."
        )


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
    yield
    if task:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await bot.session.close()


app = FastAPI(lifespan=lifespan)

PROJECT_DIR = Path(__file__).resolve().parent
STATIC_DIR = PROJECT_DIR / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.post("/api/order")
async def create_order(order: OrderRequest):
    if not bot:
        raise HTTPException(status_code=503, detail="Бот не запущен")

    try:
        admin_id = int(ADMIN_ID)
    except (TypeError, ValueError):
        raise HTTPException(status_code=500, detail="Не настроен ADMIN_ID")

    user = verify_telegram_data(order.init_data)

    products_by_id = {product["id"]: product for product in PRODUCTS}

    if any(item_id not in products_by_id for item_id in order.items):
        raise HTTPException(status_code=400, detail="Неизвестный товар")

    total = 0
    counts = {}

    for item_id in order.items:
        counts[item_id] = counts.get(item_id, 0) + 1

    lines = []
    for item_id, quantity in counts.items():
        product = products_by_id[item_id]
        subtotal = product["price"] * quantity
        total += subtotal
        lines.append(
            f'{product["emoji"]} {product["name"]} × {quantity} — {subtotal} ₽'
        )

    order_id = uuid.uuid4().hex[:8].upper()
    first_name = user.get("first_name", "Не указано")
    last_name = user.get("last_name", "")
    username = user.get("username")
    telegram_id = user["id"]

    buyer = f"{first_name} {last_name}".strip()
    if username:
        buyer += f"\nUsername: @{username}"

    text = (
        f"💜 НОВЫЙ ЗАКАЗ melShop\n"
        f"Номер: #{order_id}\n\n"
        f"👤 Покупатель: {buyer}\n"
        f"Telegram ID: {telegram_id}\n\n"
        f"🛒 Заказ:\n" + "\n".join(lines) +
        f"\n\n💰 Итого: {total} ₽"
    )

    try:
        await bot.send_message(admin_id, text)
    except TelegramAPIError:
        raise HTTPException(
            status_code=502,
            detail="Не удалось отправить заказ. Попробуй позже."
        )

    return {"ok": True, "order_id": order_id}


@app.get("/", response_class=HTMLResponse)
async def home():
    products_json = json.dumps(PRODUCTS, ensure_ascii=False)

    html = r"""
<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#160923">
<title>melShop 💜</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
* { box-sizing: border-box; }
body {
    margin: 0; padding: 16px; color: #fff;
    background: radial-gradient(circle at top, #54217c 0, transparent 42%), #100817;
    font-family: Arial, sans-serif;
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
button:disabled { opacity: .6; cursor: wait; }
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
    white-space: pre-line;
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
    <button id="checkoutButton" onclick="checkout()">Оформить заказ 💜</button>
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

async function checkout() {
    if (cart.length === 0) {
        showMessage("Сначала добавь товар в корзину 💜");
        return;
    }

    if (!tg || !tg.initData) {
        showMessage("Открой магазин через кнопку в Telegram, чтобы оформить заказ.");
        return;
    }

    const button = document.getElementById("checkoutButton");
    button.disabled = true;
    button.textContent = "Отправляем заказ...";

    try {
        const response = await fetch("/api/order", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                items: cart.map(item => item.id),
                init_data: tg.initData
            })
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.detail || "Не удалось отправить заказ");
        }

        cart = [];
        updateCart();

        const successText = "Заказ #" + result.order_id +
            " отправлен! 💜 Скоро с тобой свяжутся.";

        showMessage(successText);

        if (tg.showPopup) {
            tg.showPopup({
                title: "Заказ отправлен!",
                message: successText,
                buttons: [{type: "ok", text: "Отлично"}]
            });
        }
    } catch (error) {
        showMessage("Ошибка: " + error.message);
    } finally {
        button.disabled = false;
        button.textContent = "Оформить заказ 💜";
    }
}

renderProducts();
updateCart();
</script>
</body>
</html>
"""
    return HTMLResponse(html.replace("__PRODUCTS_JSON__", products_json))


@app.get("/health")
async def health():
    return {"status": "ok", "shop": "melShop"}
