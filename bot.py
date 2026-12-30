import asyncio
import logging
from datetime import datetime, timedelta

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import BotCommand, BotCommandScopeChat, Message

import admin
import client
import db
import results
from config import ADMIN_IDS, BOT_TOKEN, REMIND_BEFORE
from slots import FMT
from utils import when


async def send_reminders(bot: Bot):
    limit = (db.now() + timedelta(minutes=REMIND_BEFORE)).strftime(FMT)
    now = db.now().strftime(FMT)
    for r in db.q("SELECT * FROM bookings WHERE status='active' AND reminded=0 "
                  "AND start>? AND start<=?", now, limit):
        try:
            await bot.send_message(r["user_id"], f"⏰ Eslatma: {when(r['start'])} da broningiz bor!")
        except Exception:
            logging.exception("Eslatma yuborilmadi")
        db.run("UPDATE bookings SET reminded=1 WHERE id=?", r["id"])


async def reminder_loop(bot: Bot):
    while True:
        try:
            await send_reminders(bot)
        except Exception:
            logging.exception("Eslatma xatosi")
        await asyncio.sleep(60)


# "Menu" tugmasidagi buyruqlar: (buyruq, tavsif, funksiya)
COMMANDS = [
    ("bron", "✂️ Bron qilish", client.menu_book),
    ("app", "📱 Onlayn bron (ilova)", client.menu_app),
    ("xizmatlar", "💈 Xizmatlar va narxlar", client.menu_services),
    ("bronlarim", "📋 Mening bronlarim", client.menu_mine),
    ("galereya", "📸 Soch turmaklari", client.menu_gallery),
    ("bonus", "🎁 Bonusim", client.menu_bonus),
    ("natija", "⭐ Natijamni yuborish", results.ask_photo),
    ("aloqa", "📞 Manzil va aloqa", client.menu_contact),
]


async def help_cmd(m: Message):
    lines = [f"/{name} — {title}" for name, title, _ in COMMANDS]
    await m.answer("ℹ️ <b>Buyruqlar</b>\n\n/start — Botni boshlash\n" + "\n".join(lines))


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()
    # client'dagi menyu tugmalari admin holatlaridan oldin turishi uchun:
    from aiogram import F, Router
    from aiogram.fsm.context import FSMContext
    import keyboards as k

    menu = Router()
    handlers = {k.BOOK: client.menu_book, k.SERVICES: client.menu_services, k.MINE: client.menu_mine,
                k.GALLERY: client.menu_gallery, k.BONUS: client.menu_bonus, k.CONTACT: client.menu_contact,
                k.APP: client.menu_app, k.RESULT: results.ask_photo, k.HOME: client.menu_home}
    for text, handler in handlers.items():
        menu.message.register(handler, F.text == text)
    for name, _, handler in COMMANDS:
        menu.message.register(handler, Command(name))
    menu.message.register(help_cmd, Command("help"))
    dp.include_routers(menu, admin.router, results.router, client.router)
    return dp


async def main():
    logging.basicConfig(level=logging.INFO)
    if not BOT_TOKEN:
        raise SystemExit(".env faylida BOT_TOKEN yozilmagan!")
    db.init()
    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    base = [BotCommand(command="start", description="🚀 Botni boshlash")]
    base += [BotCommand(command=name, description=title) for name, title, _ in COMMANDS]
    base.append(BotCommand(command="help", description="ℹ️ Yordam"))
    await bot.set_my_commands(base)
    for admin_id in ADMIN_IDS:
        try:
            await bot.set_my_commands(base + [BotCommand(command="admin", description="👨‍💼 Admin panel")],
                                      scope=BotCommandScopeChat(chat_id=admin_id))
        except Exception:
            logging.warning("Admin %s hali /start bosmagan", admin_id)
    task = asyncio.create_task(reminder_loop(bot))
    try:
        await build_dispatcher().start_polling(bot)
    finally:
        task.cancel()


if __name__ == "__main__":
    asyncio.run(main())
