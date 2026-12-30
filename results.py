"""Natijalar: mijoz rasm yuboradi -> admin tasdiqlaydi -> Web App'da chiqadi."""
import logging
from html import escape

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

import db
import keyboards as k
import publish
from config import ADMIN_IDS

router = Router()


class Result(StatesGroup):
    photo = State()
    caption = State()


async def ask_photo(m: Message, state: FSMContext):
    await state.clear()
    if not db.one("SELECT 1 FROM users WHERE id=?", m.from_user.id):
        await m.answer("Avval /start bosib ro'yxatdan o'ting.")
        return
    await state.set_state(Result.photo)
    await m.answer("📷 Soch turmagingiz rasmini yuboring.\n\n❗️Tasdiqlangach rasm, ismingiz va izohingiz "
                   "internetda hammaga ko'rinadi.", reply_markup=k.footer())


async def save(m: Message, state: FSMContext, bot: Bot, caption: str):
    data = await state.get_data()
    await state.clear()
    name = db.one("SELECT name FROM users WHERE id=?", m.from_user.id)["name"]
    rid = db.run("INSERT INTO results(user_id,name,file_id,caption,day) VALUES(?,?,?,?,?)",
                 m.from_user.id, name, data["file_id"], caption[:300], f"{db.now():%d.%m.%Y}")
    await m.answer("Rahmat! Tasdiqlangach Natijalar bo'limida chiqadi ✅", reply_markup=k.footer())
    buttons = k.kb([k.btn("✅ Tasdiqlash", f"res:ok:{rid}", k.GREEN), k.btn("❌ Rad etish", f"res:no:{rid}", k.RED)])
    for admin in ADMIN_IDS:
        try:
            await bot.send_photo(admin, data["file_id"], reply_markup=buttons,
                                 caption=f"⭐ Yangi natija\n👤 {escape(name)}\n💬 {escape(caption[:300])}")
        except Exception:
            logging.warning("Adminga natija yuborilmadi")


@router.message(Result.photo, F.photo)
async def got_photo(m: Message, state: FSMContext, bot: Bot):
    # eng katta o'lcham emas, ~800px: sahifa tez ochiladi
    sizes = [p for p in m.photo if max(p.width, p.height) <= 900] or m.photo[:1]
    await state.update_data(file_id=sizes[-1].file_id)
    if m.caption:
        await save(m, state, bot, m.caption)
        return
    await state.set_state(Result.caption)
    await m.answer("💬 Endi izoh yozing:")


@router.message(Result.caption, F.text, ~F.text.startswith("/"))
async def got_caption(m: Message, state: FSMContext, bot: Bot):
    await save(m, state, bot, m.text)


@router.callback_query(F.data.startswith("res:"), F.from_user.id.in_(ADMIN_IDS))
async def moderate(c: CallbackQuery, bot: Bot):
    _, action, rid = c.data.split(":")
    status = {"ok": "approved", "no": "deleted", "del": "deleted"}[action]
    db.run("UPDATE results SET status=? WHERE id=?", status, int(rid))
    await c.answer("Saqlandi")
    note = "✅ Tasdiqlandi" if action == "ok" else "🗑 Olib tashlandi"
    if publish.enabled():
        try:
            await publish.sync(bot)
            note += ". Saytda 1–2 daqiqada yangilanadi."
        except Exception as e:
            logging.exception("Saytga chiqarilmadi")
            note += f"\n⚠️ Saytga chiqmadi: {escape(str(e)[:150])}"
    else:
        note += "\n⚠️ Saytda ko'rinishi uchun .env ga GITHUB_TOKEN va GITHUB_REPO yozing."
    await c.message.edit_caption(caption=note)
