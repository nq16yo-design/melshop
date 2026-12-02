
import os
import asyncio
import json
import hmac
import hashlib
import time
import uuid
import sqlite3
import secrets
from urllib.parse import parse_qsl
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
)
from aiogram.exceptions import TelegramAPIError


TOKEN = os.getenv("BOT_TOKEN")
APP_URL = os.getenv("APP_URL", "https://melshop.onrender.com")
ADMIN_ID = os.getenv("ADMIN_ID")
DB_PATH = Path(__file__).resolve().parent / "melshop.db"

bot = Bot(token=TOKEN) if TOKEN else None
dp = Dispatcher()

PRODUCTS = [
    {"id": 1, "name": "FULL 6 SET + секретный подарок", "price": 34,
     "emoji": "🎁", "image": "/static/products/01_full6_set.jpg",
     "description": "Полный комплект 6 уровня и секретный подарок."},
    {"id": 2, "name": "Сопровождение на 10 карту — 10 раз", "price": 250,
     "emoji": "🛡️", "image": "/static/products/02_escort_10map_10runs.jpg",
     "description": "10 успешных игр на 10 карте. Гарант 15 млн и подарок."},
    {"id": 3, "name": "Сопровождение на 5 или 7 карту", "price": 450,
     "emoji": "💎", "image": "/static/products/03_escort_5or7map.jpg",
     "description": "Сопровождение на 5 или 7 карту, гарант 10 млн + вещи. Выдаётся FULL 6."},
    {"id": 4, "name": "Сопровождение на 10 карту — 15 млн + билет", "price": 4200,
     "emoji": "🎫", "image": "/static/products/04_escort_10map_ticket.jpg",
     "description": "Сопровождение на 10 карту: 15 млн + билет."},
    {"id": 5, "name": "Золотой шлем", "price": 20,
     "emoji": "⛑️", "image": "/static/products/05_gold_helmet.jpg",
     "description": "Редкий золотой предмет."},
    {"id": 6, "name": "Золотой рюкзак", "price": 20,
     "emoji": "🎒", "image": "/static/products/06_gold_backpack.jpg",
     "description": "Редкий золотой предмет."},
    {"id": 7, "name": "Золотая МК", "price": 20,
     "emoji": "🔫", "image": "/static/products/07_gold_mk.jpg",
     "description": "Золотое оружие из каталога игры."},
    {"id": 8, "name": "Золотая броня", "price": 22,
     "emoji": "🦺", "image": "/static/products/08_gold_armor.jpg",
     "description": "Золотая экипировка."},
]

# Вероятности в десятых долях процента: сумма = 1000 (100%).
# Последний элемент — неудача.
ROULETTE_PRIZES = [
    (100, "FULL 6", "🎁"),
    (8, "Золотой билет", "🎫"),
    (6, "Грозовой Вершитель", "⚔️"),
    (6, "Ледяной Орбитр", "🦋"),
    (7, "Керамбит", "🔪"),
    (230, "Бесплатная дополнительная попытка", "🎡"),
    (50, "Сопровождение на 5 млн", "🛡️"),
    (593, "В этот раз без приза", "💜"),
]


class OrderRequest(BaseModel):
    items: list[int] = Field(min_length=1, max_length=30)
    init_data: str = Field(min_length=1, max_length=10000)


class InitDataRequest(BaseModel):
    init_data: str = Field(min_length=1, max_length=10000)


def db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                buyer TEXT NOT NULL,
                items TEXT NOT NULL,
                total INTEGER NOT NULL,
                created_at INTEGER NOT NULL
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS roulette (
                user_id INTEGER PRIMARY KEY,
                next_spin INTEGER NOT NULL DEFAULT 0,
                bonus_spin INTEGER NOT NULL DEFAULT 0
            )
        """)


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
            b"WebAppData", TOKEN.encode(), hashlib.sha256
        ).digest()

        calculated_hash = hmac.new(
            secret_key, check_string.encode(), hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(calculated_hash, received_hash):
            raise ValueError("Неверная подпись")

        auth_date = int(data.get("auth_date", "0"))
        now = int(time.time())

        if auth_date > now + 60 or now - auth_date > 86400:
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
    keyboard = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(
            text="Открыть melShop 💜",
            web_app=WebAppInfo(url=APP_URL)
        )
    ]])
    await message.answer(
        "Добро пожаловать в melShop! 💜\n\nВыбирай товары в нашем каталоге.",
        reply_markup=keyboard
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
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


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/order")
async def create_order(order: OrderRequest):
    if not bot:
        raise HTTPException(status_code=503, detail="Бот не запущен")

    try:
        admin_id = int(ADMIN_ID)
    except (TypeError, ValueError):
        raise HTTPException(status_code=500, detail="Не настроен ADMIN_ID")

    user = verify_telegram_data(order.init_data)
    products_by_id = {p["id"]: p for p in PRODUCTS}

    if any(item_id not in products_by_id for item_id in order.items):
        raise HTTPException(status_code=400, detail="Неизвестный товар")

    counts = {}
    for item_id in order.items:
        counts[item_id] = counts.get(item_id, 0) + 1

    total = 0
    lines = []
    for item_id, quantity in counts.items():
        product = products_by_id[item_id]
        subtotal = product["price"] * quantity
        total += subtotal
        lines.append(
            f'{product["emoji"]} {product["name"]} × {quantity} — {subtotal} ₽'
        )

    order_id = uuid.uuid4().hex[:8].upper()
    buyer = (
        f'{user.get("first_name", "")} {user.get("last_name", "")}'
    ).strip() or "Покупатель"
    username = user.get("username")
    telegram_id = user["id"]

    buyer_text = buyer
    if username:
        buyer_text += f"\nUsername: @{username}"

    message_text = (
        f"💜 НОВЫЙ ЗАКАЗ melShop\n"
        f"Номер: #{order_id}\n\n"
        f"👤 Покупатель: {buyer_text}\n"
        f"Telegram ID: {telegram_id}\n\n"
        f"🛒 Заказ:\n" + "\n".join(lines) +
        f"\n\n💰 Итого: {total} ₽"
    )

    try:
        await bot.send_message(admin_id, message_text)
    except TelegramAPIError:
        raise HTTPException(
            status_code=502,
            detail="Не удалось отправить заказ. Попробуй позже."
        )

    with db() as con:
        con.execute(
            """INSERT INTO orders
               (id, user_id, buyer, items, total, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                order_id, telegram_id, buyer,
                json.dumps(lines, ensure_ascii=False),
                total, int(time.time())
            )
        )

    return {"ok": True, "order_id": order_id}


@app.post("/api/orders")
async def get_orders(request: InitDataRequest):
    user = verify_telegram_data(request.init_data)

    with db() as con:
        rows = con.execute(
            """SELECT id, items, total, created_at
               FROM orders WHERE user_id = ?
               ORDER BY created_at DESC LIMIT 50""",
            (user["id"],)
        ).fetchall()

    return {
        "orders": [
            {
                "id": row["id"],
                "items": json.loads(row["items"]),
                "total": row["total"],
                "created_at": row["created_at"]
            }
            for row in rows
        ]
    }


@app.post("/api/roulette/status")
async def roulette_status(request: InitDataRequest):
    user = verify_telegram_data(request.init_data)
    now = int(time.time())

    with db() as con:
        row = con.execute(
            "SELECT next_spin, bonus_spin FROM roulette WHERE user_id = ?",
            (user["id"],)
        ).fetchone()

        if row is None:
            con.execute(
                "INSERT INTO roulette (user_id) VALUES (?)", (user["id"],)
            )
            next_spin = 0
            bonus_spin = 0
        else:
            next_spin = row["next_spin"]
            bonus_spin = row["bonus_spin"]

    return {
        "bonus_spin": bool(bonus_spin),
        "available": bool(bonus_spin) or now >= next_spin,
        "seconds_left": max(0, next_spin - now)
    }


@app.post("/api/roulette/spin")
async def roulette_spin(request: InitDataRequest):
    user = verify_telegram_data(request.init_data)
    now = int(time.time())
    user_id = user["id"]

    with db() as con:
        row = con.execute(
            "SELECT next_spin, bonus_spin FROM roulette WHERE user_id = ?",
            (user_id,)
        ).fetchone()

        if row is None:
            con.execute(
                "INSERT INTO roulette (user_id) VALUES (?)", (user_id,)
            )
            next_spin = 0
            bonus_spin = 0
        else:
            next_spin = row["next_spin"]
            bonus_spin = row["bonus_spin"]

        using_bonus = bool(bonus_spin)

        if not using_bonus and now < next_spin:
            raise HTTPException(
                status_code=429,
                detail=f"Следующая попытка через {next_spin - now} сек."
            )

        if using_bonus:
            con.execute(
                "UPDATE roulette SET bonus_spin = 0 WHERE user_id = ?",
                (user_id,)
            )
        else:
            con.execute(
                """INSERT INTO roulette (user_id, next_spin, bonus_spin)
                   VALUES (?, ?, 0)
                   ON CONFLICT(user_id) DO UPDATE SET next_spin = excluded.next_spin""",
                (user_id, now + 7200)
            )

        roll = secrets.randbelow(1000)
        cumulative = 0
        prize_name = "В этот раз без приза"
        prize_emoji = "💜"

        for weight, name, emoji in ROULETTE_PRIZES:
            cumulative += weight
            if roll < cumulative:
                prize_name = name
                prize_emoji = emoji
                break

        # Бонусная попытка не может создавать бесконечную цепочку бонусов.
        if using_bonus and prize_name == "Бесплатная дополнительная попытка":
            prize_name = "В этот раз без приза"
            prize_emoji = "💜"

        if prize_name == "Бесплатная дополнительная попытка":
            con.execute(
                "UPDATE roulette SET bonus_spin = 1 WHERE user_id = ?",
                (user_id,)
            )

    return {
        "ok": True,
        "prize": prize_name,
        "emoji": prize_emoji,
        "bonus_spin": prize_name == "Бесплатная дополнительная попытка",
        "used_bonus": using_bonus
    }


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
    margin: 0; padding: 14px 14px 100px; color: #fff;
    background: radial-gradient(circle at top, #54217c 0, transparent 42%), #100817;
    font-family: Arial, sans-serif;
}
header {
    padding: 26px 16px; text-align: center; border-radius: 25px;
    background: linear-gradient(135deg, #913cff, #32104f);
    border: 1px solid #c18cff; box-shadow: 0 0 30px #873cff66;
}
header h1 { margin: 0; font-size: 36px; letter-spacing: 2px; }
header p { color: #ead7ff; margin-bottom: 0; }
h2 { margin: 24px 0 14px; font-size: 21px; }
.page { display: none; }
.page.active { display: block; }
.grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.card {
    min-width: 0; overflow: hidden; border-radius: 19px;
    background: linear-gradient(145deg, #301a48, #170e24);
    border: 1px solid #985bd0; box-shadow: 0 0 17px #873cff33;
}
.product-image {
    width: 100%; aspect-ratio: 3 / 4; object-fit: cover;
    display: block; background: #21102f;
}
.card-content { padding: 11px; }
.card h3 { font-size: 14px; line-height: 1.35; min-height: 39px; margin: 0 0 7px; }
.price { color: #e0b5ff; font-size: 19px; font-weight: 800; margin: 8px 0 10px; }
button {
    width: 100%; padding: 12px 9px; border: 0; border-radius: 12px;
    color: white; font-weight: bold;
    background: linear-gradient(90deg, #963cff, #6224b5);
    cursor: pointer;
}
button:disabled { opacity: .5; cursor: not-allowed; }
button:active { transform: scale(.98); }
.details-button { margin-bottom: 8px; background: #43245e; border: 1px solid #a66be0; }
.panel {
    margin-top: 16px; padding: 17px; border-radius: 20px;
    background: linear-gradient(145deg, #29183e, #160d25);
    border: 1px solid #9854dc; box-shadow: 0 0 22px #853bce33;
}
.muted { color: #c9afd9; line-height: 1.5; }
.cart-item, .order-item {
    padding: 12px 0; border-bottom: 1px solid #68438a;
}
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
    display: none; position: fixed; inset: 0; z-index: 20; padding: 18px;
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
.nav {
    position: fixed; z-index: 15; bottom: 0; left: 0; right: 0;
    display: grid; grid-template-columns: repeat(6, 1fr); gap: 3px;
    padding: 9px 5px calc(9px + env(safe-area-inset-bottom));
    background: #170d22f2; border-top: 1px solid #8f51ba;
    backdrop-filter: blur(16px);
}
.nav button {
    min-width: 0; padding: 8px 1px; background: transparent;
    color: #c9afd9; font-size: 10px; line-height: 1.3;
    border-radius: 10px;
}
.nav button span { display: block; font-size: 19px; margin-bottom: 4px; }
.nav button.active { background: #542779; color: white; }
.wheel {
    text-align: center; padding: 20px; border-radius: 22px;
    border: 1px solid #a96be5;
    background: radial-gradient(circle, #52217a, #1b1028);
}
.wheel-icon { font-size: 76px; margin: 12px; }
.prize-list { padding-left: 20px; color: #e2c9f5; line-height: 1.8; }
footer { text-align: center; color: #a88dbd; padding: 25px 0 10px; font-size: 12px; }
@media (max-width: 350px) {
    body { padding-left: 9px; padding-right: 9px; }
    .grid { gap: 8px; }
    .card-content { padding: 8px; }
    .card h3 { font-size: 12px; }
    .nav button { font-size: 9px; }
}
</style>
</head>
<body>

<header>
    <h1>melShop 💜</h1>
    <p>Твой магазин Metro Royale</p>
</header>

<section class="page active" id="page-home">
    <h2>💎 Каталог товаров</h2>
    <div class="grid" id="products"></div>
</section>

<section class="page" id="page-reviews">
    <h2>⭐ Отзывы</h2>
    <div class="panel">
        <h3>Отзывы покупателей</h3>
        <p class="muted">Здесь будут опубликованы отзывы покупателей melShop.</p>
        <p class="muted">Пока отзывы не добавлены.</p>
    </div>
</section>

<section class="page" id="page-services">
    <h2>🛡️ Услуги</h2>
    <div class="panel">
        <h3>Сопровождение Metro Royale</h3>
        <p class="muted">Выбери подходящую услугу в каталоге на главной странице.</p>
        <button onclick="showPage('home')">Открыть каталог</button>
    </div>
</section>

<section class="page" id="page-profile">
    <h2>👤 Профиль</h2>
    <div class="panel">
        <h3 id="profileName">Пользователь Telegram</h3>
        <p class="muted" id="profileUsername"></p>
        <p class="muted" id="profileId"></p>
        <p class="muted">Заказы можно посмотреть в разделе «Заказы».</p>
    </div>
</section>

<section class="page" id="page-orders">
    <h2>📦 Мои заказы</h2>
    <div class="panel" id="ordersList">
        <p class="muted">Загружаем заказы...</p>
    </div>
</section>

<section class="page" id="page-cart">
    <h2>🛒 Моя корзина</h2>
    <div class="panel">
        <p>Количество товаров: <b id="count">0</b></p>
        <div id="cartItems"><p class="muted">Корзина пока пуста</p></div>
        <div class="total">Итого: <span id="total">0</span> ₽</div>
        <button id="checkoutButton" onclick="checkout()">Оформить заказ 💜</button>
        <button class="secondary" onclick="clearCart()">Очистить корзину</button>
    </div>
</section>

<section class="page" id="page-roulette">
    <h2>🎡 Бесплатная рулетка</h2>
    <div class="wheel">
        <div class="wheel-icon" id="wheelIcon">🎡</div>
        <h3 id="wheelResult">Попробуй удачу!</h3>
        <p class="muted" id="wheelTimer">Проверяем доступность...</p>
        <button id="spinButton" onclick="spinRoulette()" disabled>Крутить рулетку</button>
    </div>
    <div class="panel">
        <h3>🎁 Возможные призы</h3>
        <ul class="prize-list">
            <li>FULL 6 — 10%</li>
            <li>Золотой билет — 0,8%</li>
            <li>Грозовой Вершитель — 0,6%</li>
            <li>Ледяной Орбитр — 0,6%</li>
            <li>Керамбит — 0,7%</li>
            <li>Бесплатная дополнительная попытка — 23%</li>
            <li>Сопровождение на 5 млн — 5%</li>
            <li>Без приза — 59,3%</li>
        </ul>
        <p class="muted">
            Участие бесплатное. Покупка товаров не нужна.
            Обычная попытка доступна раз в 2 часа.
            Выигрыш необходимо согласовать с администрацией магазина.
        </p>
    </div>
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

<nav class="nav">
    <button class="active" data-page="home" onclick="showPage('home')">
        <span>🏠</span>Главная
    </button>
    <button data-page="reviews" onclick="showPage('reviews')">
        <span>⭐</span>Отзывы
    </button>
    <button data-page="services" onclick="showPage('services')">
        <span>🛡️</span>Услуги
    </button>
    <button data-page="profile" onclick="showPage('profile')">
        <span>👤</span>Профиль
    </button>
    <button data-page="orders" onclick="showPage('orders')">
        <span>📦</span>Заказы
    </button>
    <button data-page="cart" onclick="showPage('cart')">
        <span>🛒</span>Корзина
    </button>
    <button data-page="roulette" onclick="showPage('roulette')">
        <span>🎡</span>Рулетка
    </button>
</nav>

<script>
const PRODUCTS = __PRODUCTS_JSON__;
const tg = window.Telegram && window.Telegram.WebApp
    ? window.Telegram.WebApp : null;

if (tg) {
    tg.ready();
    tg.expand();
}

let cart = [];
let rouletteTimer = null;

function showPage(page) {
    document.querySelectorAll(".page").forEach(el => {
        el.classList.remove("active");
    });
    document.getElementById("page-" + page).classList.add("active");

    document.querySelectorAll(".nav button").forEach(button => {
        button.classList.toggle("active", button.dataset.page === page);
    });

    if (page === "orders") loadOrders();
    if (page === "roulette") loadRouletteStatus();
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
        container.innerHTML = "<p class='muted'>Корзина пока пуста</p>";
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

function getInitData() {
    return tg && tg.initData ? tg.initData : "";
}

async function checkout() {
    if (cart.length === 0) {
        showMessage("Сначала добавь товар в корзину 💜");
        return;
    }

    if (!getInitData()) {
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
                init_data: getInitData()
            })
        });

        const result = await response.json();
        if (!response.ok) throw new Error(result.detail || "Не удалось отправить заказ");

        cart = [];
        updateCart();

        const successText = "Заказ #" + result.order_id +
            " отправлен! 💜 Скоро с тобой свяжутся.";
        showMessage(successText);

        if (tg && tg.showPopup) {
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

function formatDate(timestamp) {
    return new Date(timestamp * 1000).toLocaleString("ru-RU");
}

async function loadOrders() {
    const container = document.getElementById("ordersList");

    if (!getInitData()) {
        container.innerHTML = "<p class='muted'>Открой магазин через Telegram.</p>";
        return;
    }

    container.innerHTML = "<p class='muted'>Загружаем...</p>";

    try {
        const response = await fetch("/api/orders", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({init_data: getInitData()})
        });

        const result = await response.json();
        if (!response.ok) throw new Error(result.detail || "Ошибка загрузки");

        if (!result.orders.length) {
            container.innerHTML = "<p class='muted'>У тебя пока нет заказов.</p>";
            return;
        }

        container.innerHTML = result.orders.map(order => `
            <div class="order-item">
                <b>Заказ #${order.id}</b>
                <p class="muted">${order.items.join("<br>")}</p>
                <p class="muted">Дата: ${formatDate(order.created_at)}</p>
                <b class="price">${order.total} ₽</b>
            </div>
        `).join("");
    } catch (error) {
        container.textContent = "Не удалось загрузить заказы: " + error.message;
    }
}

function loadProfile() {
    if (!tg || !tg.initDataUnsafe || !tg.initDataUnsafe.user) {
        document.getElementById("profileName").textContent = "Пользователь Telegram";
        document.getElementById("profileUsername").textContent = "";
        document.getElementById("profileId").textContent = "";
        return;
    }

    const user = tg.initDataUnsafe.user;
    document.getElementById("profileName").textContent =
        [user.first_name, user.last_name].filter(Boolean).join(" ") || "Пользователь";
    document.getElementById("profileUsername").textContent =
        user.username ? "@" + user.username : "Username не указан";
    document.getElementById("profileId").textContent =
        "Telegram ID: " + user.id;
}

function startRouletteCountdown(seconds) {
    if (rouletteTimer) clearInterval(rouletteTimer);

    const timer = document.getElementById("wheelTimer");
    const button = document.getElementById("spinButton");
    let remaining = seconds;

    function update() {
        if (remaining <= 0) {
            clearInterval(rouletteTimer);
            timer.textContent = "Попытка доступна!";
            button.disabled = false;
            button.textContent = "Крутить рулетку";
            return;
        }

        const hours = Math.floor(remaining / 3600);
        const minutes = Math.floor((remaining % 3600) / 60);
        const secs = remaining % 60;

        timer.textContent = "Следующая попытка через " +
            String(hours).padStart(2, "0") + ":" +
            String(minutes).padStart(2, "0") + ":" +
            String(secs).padStart(2, "0");

        remaining--;
    }

    update();
    rouletteTimer = setInterval(update, 1000);
}

async function loadRouletteStatus() {
    const button = document.getElementById("spinButton");
    const timer = document.getElementById("wheelTimer");

    if (!getInitData()) {
        timer.textContent = "Открой магазин через Telegram.";
        button.disabled = true;
        return;
    }

    button.disabled = true;
    timer.textContent = "Проверяем попытки...";

    try {
        const response = await fetch("/api/roulette/status", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({init_data: getInitData()})
        });

        const result = await response.json();
        if (!response.ok) throw new Error(result.detail || "Ошибка");

        if (result.bonus_spin) {
            timer.textContent = "У тебя есть дополнительная попытка!";
            button.disabled = false;
            button.textContent = "Использовать бонус";
        } else if (result.available) {
            timer.textContent = "Попытка доступна!";
            button.disabled = false;
            button.textContent = "Крутить рулетку";
        } else {
            startRouletteCountdown(result.seconds_left);
        }
    } catch (error) {
        timer.textContent = error.message;
    }
}

async function spinRoulette() {
    const button = document.getElementById("spinButton");
    const resultText = document.getElementById("wheelResult");
    const icon = document.getElementById("wheelIcon");

    if (!getInitData()) {
        showMessage("Открой магазин через Telegram.");
        return;
    }

    button.disabled = true;
    button.textContent = "Крутим...";
    resultText.textContent = "Удачи! 💜";
    icon.textContent = "✨";

    try {
        const response = await fetch("/api/roulette/spin", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({init_data: getInitData()})
        });

        const result = await response.json();
        if (!response.ok) throw new Error(result.detail || "Не удалось запустить рулетку");

        icon.textContent = result.emoji;
        resultText.textContent = result.prize;

        if (result.bonus_spin) {
            showMessage("🎉 Тебе выпала дополнительная бесплатная попытка!");
        } else if (result.prize !== "В этот раз без приза") {
            showMessage("🎉 Поздравляем! Выпало: " + result.prize +
                ". Напиши администратору для согласования получения приза.");
        } else {
            showMessage("В этот раз без приза. Попробуй в следующий раз 💜");
        }

        await loadRouletteStatus();
    } catch (error) {
        resultText.textContent = "Не получилось";
        showMessage("Ошибка: " + error.message);
        await loadRouletteStatus();
    }
}

renderProducts();
updateCart();
loadProfile();
</script>

<footer>melShop © 2026<br>Purple Liquid Glass</footer>
</body>
</html>
"""
    return HTMLResponse(html.replace("__PRODUCTS_JSON__", products_json))
