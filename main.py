import os
import requests
from dotenv import load_dotenv

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "8107068045:AAFGLmwqpMcupuGknXQ0ZxnuMoQXWNZb77g")
TMDB_KEY = os.getenv("TMDB_API_KEY", "9a83a6dfcad09f784c54321430a38e5e")

TMDB_BASE = "https://api.themoviedb.org/3"
IMG_BASE = "https://image.tmdb.org/t/p/w500"  # постеры


def tmdb_get(path: str, params: dict | None = None) -> dict:
    params = params or {}
    params["api_key"] = TMDB_KEY
    params.setdefault("language", "ru-RU")
    r = requests.get(f"{TMDB_BASE}{path}", params=params, timeout=15)
    r.raise_for_status()
    return r.json()


def clip(text: str, n: int = 800) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else text[: n - 1] + "…"


def poster_url(movie: dict) -> str | None:
    p = movie.get("poster_path")
    return f"{IMG_BASE}{p}" if p else None


def movie_caption(movie: dict) -> str:
    title = movie.get("title") or "—"
    date = movie.get("release_date") or ""
    year = date[:4] if date else "—"
    rating = movie.get("vote_average")
    rating_str = f"{rating:.1f}" if isinstance(rating, (int, float)) else "—"
    overview = clip(movie.get("overview") or "Сипаттамасы жоқ.", 700)
    return (
        f"🎬 <b>{title}</b> ({year})\n"
        f"⭐ <b>{rating_str}</b>\n\n"
        f"{overview}"
    )


def movie_keyboard(movie_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("🎭 Актёры", callback_data=f"CAST:{movie_id}")],
        ]
    )


async def send_movie(update: Update, context: ContextTypes.DEFAULT_TYPE, movie: dict):
    cap = movie_caption(movie)
    url = poster_url(movie)
    kb = movie_keyboard(movie.get("id"))

    if url:
        await update.effective_message.reply_photo(
            photo=url,
            caption=cap,
            parse_mode="HTML",
            reply_markup=kb,
        )
    else:
        await update.effective_message.reply_text(
            cap,
            parse_mode="HTML",
            reply_markup=kb,
        )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "Сәлем! Мен кино ботпын 🎥\n\n"
        "Командалар:\n"
        "• /trend — тренд фильмдер (постер + сипаттама)\n"
        "• /search <атауы> — фильм іздеу\n"
        "• /actor <аты-жөні> — актер іздеу\n\n"
        "Кнопка 🎭 Актёры — фильмнің негізгі актерлерін көрсетеді."
    )
    await update.message.reply_text(text)


async def trend(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        data = tmdb_get("/trending/movie/day", {"page": 1})
        movies = (data.get("results") or [])[:5]
        if not movies:
            await update.message.reply_text("Тренд фильмдер табылмады.")
            return

        for m in movies:
            await send_movie(update, context, m)

    except Exception:
        await update.message.reply_text("Қате: трендті жүктей алмадым 😕")


async def search(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = " ".join(context.args).strip()
    if not q:
        await update.message.reply_text("Мысалы: /search Interstellar")
        return
    try:
        data = tmdb_get("/search/movie", {"query": q, "page": 1, "include_adult": "false"})
        movies = (data.get("results") or [])[:5]
        if not movies:
            await update.message.reply_text("Ештеңе табылмады 😔")
            return

        for m in movies:
            await send_movie(update, context, m)

    except Exception:
        await update.message.reply_text("Қате: іздеу жұмыс істемей тұр 😕")


async def actor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = " ".join(context.args).strip()
    if not q:
        await update.message.reply_text("Мысалы: /actor Leonardo DiCaprio")
        return
    try:
        data = tmdb_get("/search/person", {"query": q, "page": 1})
        people = (data.get("results") or [])
        if not people:
            await update.message.reply_text("Актёр табылмады 😔")
            return

        p = people[0]
        name = p.get("name", "—")
        known_for = p.get("known_for") or []
        known_titles = []
        for k in known_for[:5]:
            known_titles.append(k.get("title") or k.get("name") or "—")

        profile = p.get("profile_path")
        img = f"{IMG_BASE}{profile}" if profile else None

        caption = (
            f"🎭 <b>{name}</b>\n"
            f"Белгілі жұмыстары: {', '.join(known_titles) if known_titles else '—'}"
        )

        if img:
            await update.message.reply_photo(photo=img, caption=caption, parse_mode="HTML")
        else:
            await update.message.reply_text(caption, parse_mode="HTML")

    except Exception:
        await update.message.reply_text("Қате: актерді жүктей алмадым 😕")


async def cast_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()

    data = q.data  # CAST:<movie_id>
    movie_id = int(data.split(":")[1])

    try:
        credits = tmdb_get(f"/movie/{movie_id}/credits", {})
        cast = credits.get("cast") or []
        cast = cast[:8]

        if not cast:
            await q.message.reply_text("Актёрлер табылмады.")
            return

        # Текстовый список (быстро и аккуратно)
        lines = []
        for c in cast:
            nm = c.get("name", "—")
            ch = c.get("character")
            if ch:
                lines.append(f"• {nm} — <i>{ch}</i>")
            else:
                lines.append(f"• {nm}")

        await q.message.reply_text("🎭 <b>Негізгі актерлер:</b>\n" + "\n".join(lines), parse_mode="HTML")

    except Exception:
        await q.message.reply_text("Қате: актерлерді жүктей алмадым 😕")


def run():
    if not BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is missing")
    if not TMDB_KEY:
        raise RuntimeError("TMDB_API_KEY is missing")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("trend", trend))
    app.add_handler(CommandHandler("search", search))
    app.add_handler(CommandHandler("actor", actor))

    app.add_handler(CallbackQueryHandler(cast_callback, pattern=r"^CAST:\d+$"))

    app.run_polling(close_loop=False)


import threading
from web import app  # это наш Flask app

def start_bot():
    run()  # твоя функция, где app.run_polling()

if __name__ == "__main__":
    threading.Thread(target=start_bot, daemon=True).start()
    # запускаем web-сервер (Render будет держать его как Web Service)
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "10000")))

