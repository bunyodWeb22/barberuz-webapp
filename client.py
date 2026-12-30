import json
from datetime import date, datetime
from html import escape

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove

import db
import keyboards as k
import results
import webapp
from config import ADMIN_IDS, BONUS_EVERY, BONUS_PERCENT, WEBAPP_URL
from slots import FMT, days, free_slots
from utils import booking_row, day_name, money, when

router = Router()


class Reg(StatesGroup):
    name = State()
    phone = State()


class Review(StatesGroup):
    text = State()


async def notify(bot: Bot, text: str):
    for admin in ADMIN_IDS:
        try:
            await bot.send_message(admin, text)
        except Exception:
            pass  # admin botga hali /start bosmagan


@router.message(CommandStart())
async def start(m: Message, state: FSMContext):
    await state.clear()
    if db.one("SELECT 1 FROM users WHERE id=?", m.from_user.id):
        await m.answer(f"Salom! <b>{escape(db.get('shop'))}</b> botiga xush kelibsiz 💈",
                       reply_markup=k.footer())
        return
    await state.set_state(Reg.name)
    await m.answer("Salom! 👋 Ismingizni yozing:", reply_markup=ReplyKeyboardRemove())


@router.message(Reg.name, F.text, ~F.text.startswith("/"))
async def reg_name(m: Message, state: FSMContext):
    await state.update_data(name=m.text.strip()[:40])
    await state.set_state(Reg.phone)
    await m.answer("Telefon raqamingizni yuboring:", reply_markup=k.phone_kb())


@router.message(Reg.phone, F.contact | (F.text & ~F.text.startswith("/")))
async def reg_phone(m: Message, state: FSMContext):
    phone = m.contact.phone_number if m.contact else m.text.strip()
    if not 7 <= sum(c.isdigit() for c in phone) <= 15:
        await m.answer("Raqam noto'g'ri. Qaytadan yuboring:")
        return
    data = await state.get_data()
    db.run("INSERT OR REPLACE INTO users VALUES(?,?,?)", m.from_user.id, data["name"], phone[:20])
    await state.clear()
    await m.answer("Ro'yxatdan o'tdingiz ✅", reply_markup=k.footer())


def registered(user_id: int) -> bool:
    return bool(db.one("SELECT 1 FROM users WHERE id=?", user_id))


# ---------- footer menyu ----------
def services_kb():
    rows = [[k.btn(f"{s['name']} — {money(s['price'])}", f"svc:{s['id']}", k.GREEN)]
            for s in db.q("SELECT * FROM services WHERE active=1")]
    return k.kb(*rows)


@router.message(F.text == k.BOOK)
async def menu_book(m: Message, state: FSMContext):
    await state.clear()
    if not registered(m.from_user.id):
        await start(m, state)
        return
    await m.answer("💈 Xizmatni tanlang:", reply_markup=services_kb())


@router.message(F.text == k.SERVICES)
async def menu_services(m: Message, state: FSMContext):
    await state.clear()
    lines = [f"• {escape(s['name'])} — <b>{money(s['price'])}</b> ({s['minutes']} daqiqa)"
             for s in db.q("SELECT * FROM services WHERE active=1")]
    await m.answer("💈 <b>Xizmatlar va narxlar</b>\n\n" + "\n".join(lines),
                   reply_markup=k.kb([k.btn("✂️ Bron qilish", "services", k.GREEN)]))


@router.message(F.text == k.CONTACT)
async def menu_contact(m: Message, state: FSMContext):
    await state.clear()
    r = db.one("SELECT AVG(rating) a, COUNT(rating) c FROM bookings")
    rating = f"\n⭐ Reyting: {r['a']:.1f} ({r['c']} ta baho)" if r["c"] else ""
    await m.answer(f"📍 {escape(db.get('address'))}\n📞 {escape(db.get('phone'))}\n"
                   f"🕘 {db.get('open')} – {db.get('close')} (tushlik: {db.get('lunch')}){rating}")


@router.message(F.text == k.GALLERY)
async def menu_gallery(m: Message, state: FSMContext):
    await state.clear()
    photos = db.q("SELECT * FROM gallery ORDER BY id DESC LIMIT 10")
    if not photos:
        await m.answer("Galereya hozircha bo'sh 📷")
    for p in photos:
        await m.answer_photo(p["file_id"], caption=escape(p["caption"] or ""))


def visits(user_id: int) -> int:
    return db.one("SELECT COUNT(*) c FROM bookings WHERE user_id=? AND status='done'", user_id)["c"]


@router.message(F.text == k.BONUS)
async def menu_bonus(m: Message, state: FSMContext):
    await state.clear()
    n = visits(m.from_user.id)
    left = BONUS_EVERY - n % BONUS_EVERY
    await m.answer(f"🎁 Tashriflaringiz: <b>{n}</b>\n"
                   f"{BONUS_PERCENT}% chegirmali tashrifgacha: <b>{left}</b> ta")


@router.message(F.text == k.MINE)
async def menu_mine(m: Message, state: FSMContext):
    await state.clear()
    rows = db.q("SELECT id FROM bookings WHERE user_id=? AND status='active' ORDER BY start",
                m.from_user.id)
    if not rows:
        await m.answer("Sizda faol bron yo'q.",
                       reply_markup=k.kb([k.btn("✂️ Bron qilish", "services", k.GREEN)]))
    for r in rows:
        b = booking_row(r["id"])
        await m.answer(f"📋 <b>{escape(b['service'])}</b>\n💈 {escape(b['barber'])}\n"
                       f"🗓 {when(b['start'])}\n💰 {money(b['price'])}",
                       reply_markup=k.kb([k.btn("🔁 Vaqtni o'zgartirish", f"move:{b['id']}"),
                                          k.btn("❌ Bekor qilish", f"cancel:{b['id']}", k.RED)]))


@router.message(F.text == k.APP)
async def menu_app(m: Message, state: FSMContext):
    await state.clear()
    if not registered(m.from_user.id):
        await start(m, state)
    elif not WEBAPP_URL:
        await m.answer("Onlayn ilova hali ulanmagan. ✂️ Bron qilish tugmasidan foydalaning.",
                       reply_markup=k.footer())
    else:
        await m.answer("Pastdagi tugma orqali ilovani oching 👇", reply_markup=k.app_kb(webapp.url(m.from_user.id)))


@router.message(F.text == k.HOME)
async def menu_home(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("Asosiy menyu", reply_markup=k.footer())


# ---------- bron qilish: xizmat -> usta -> kun -> vaqt -> tasdiq ----------
@router.callback_query(F.data == "services")
async def cb_services(c: CallbackQuery, state: FSMContext):
    if not registered(c.from_user.id):
        await c.answer("Avval /start bosing", show_alert=True)
        return
    await state.update_data(move=0)
    await c.message.edit_text("💈 Xizmatni tanlang:", reply_markup=services_kb())
    await c.answer()


def barbers_kb(sid: int):
    buttons = [k.btn(f"💇 {b['name']}", f"br:{sid}:{b['id']}")
               for b in db.q("SELECT * FROM barbers WHERE active=1")]
    return k.kb(*k.grid(buttons), k.back("services"))


@router.callback_query(F.data.startswith("svc:"))
async def cb_service(c: CallbackQuery, state: FSMContext):
    await state.update_data(move=0)  # yangi bron
    await c.message.edit_text("Ustani tanlang:", reply_markup=barbers_kb(int(c.data[4:])))
    await c.answer()


def days_kb(sid: int, bid: int):
    buttons = [k.btn(day_name(d), f"day:{sid}:{bid}:{d.isoformat()}") for d in days()]
    return k.kb(*k.grid(buttons), k.back(f"svc:{sid}"))


@router.callback_query(F.data.startswith("br:"))
async def cb_barber(c: CallbackQuery):
    _, sid, bid = c.data.split(":")
    await c.message.edit_text("🗓 Kunni tanlang:", reply_markup=days_kb(int(sid), int(bid)))
    await c.answer()


async def move_id(state: FSMContext, user_id: int, sid: int) -> int:
    mid = (await state.get_data()).get("move", 0)
    ok = db.one("SELECT 1 FROM bookings WHERE id=? AND user_id=? AND service_id=? "
                "AND status='active'", mid, user_id, sid)
    return mid if ok else 0


def booking_parts(sid: int, bid: int, skip: int):
    """Xizmat va usta; ko'chirishda eski narx saqlanadi."""
    s = (db.one("SELECT service name, price, minutes FROM bookings WHERE id=?", skip) if skip
         else db.one("SELECT * FROM services WHERE id=? AND active=1", sid))
    b = db.one("SELECT * FROM barbers WHERE id=? AND active=1", bid)
    return s, b


@router.callback_query(F.data.startswith("day:"))
async def cb_day(c: CallbackQuery, state: FSMContext):
    _, sid, bid, day = c.data.split(":")
    skip = await move_id(state, c.from_user.id, int(sid))
    s, b = booking_parts(int(sid), int(bid), skip)
    if not s or not b:
        await c.answer("Bu xizmat yoki usta mavjud emas", show_alert=True)
        return
    free = free_slots(b["id"], date.fromisoformat(day), s["minutes"], skip)
    if not free:
        await c.answer("Bu kunda bo'sh vaqt yo'q 😔", show_alert=True)
        return
    buttons = [k.btn(f"{t:%H:%M}", f"tm:{sid}:{bid}:{t:%Y%m%d%H%M}", k.GREEN) for t in free]
    await c.message.edit_text("⏰ Bo'sh vaqtni tanlang:",
                              reply_markup=k.kb(*k.grid(buttons, 3), k.back(f"br:{sid}:{bid}")))
    await c.answer()


@router.callback_query(F.data.startswith("tm:"))
async def cb_time(c: CallbackQuery, state: FSMContext):
    _, sid, bid, raw = c.data.split(":")
    t = datetime.strptime(raw, "%Y%m%d%H%M")
    skip = await move_id(state, c.from_user.id, int(sid))
    s, b = booking_parts(int(sid), int(bid), skip)
    if not s or not b:
        await c.answer("Bu xizmat yoki usta mavjud emas", show_alert=True)
        return
    text = (f"<b>Tasdiqlaysizmi?</b>\n\n💈 {escape(s['name'])}\n💇 {escape(b['name'])}\n"
            f"🗓 {when(t.strftime(FMT))}\n💰 {money(s['price'])}")
    await c.message.edit_text(text, reply_markup=k.kb(
        [k.btn("✅ Tasdiqlash", f"ok:{sid}:{bid}:{raw}", k.GREEN)],
        k.back(f"day:{sid}:{bid}:{t.date().isoformat()}")))
    await c.answer()


def create_booking(user_id: int, sid: int, bid: int, t: datetime, skip: int = 0):
    """(bron, bonus_matni, xato) qaytaradi. Vaqt bo'shligi qayta tekshiriladi."""
    s, b = booking_parts(sid, bid, skip)
    if (not registered(user_id) or not s or not b or t.date() not in days()
            or t not in free_slots(b["id"], t.date(), s["minutes"], skip)):
        return None, "", "Bu vaqt band bo'lib qoldi, boshqasini tanlang"
    start_at = t.strftime(FMT)
    price, bonus = s["price"], ""
    if skip:
        db.run("UPDATE bookings SET barber_id=?, start=?, reminded=0 WHERE id=?",
               b["id"], start_at, skip)
        return booking_row(skip), bonus, ""
    active = db.one("SELECT COUNT(*) c FROM bookings WHERE user_id=? AND status='active'",
                    user_id)["c"]
    if active >= 3:
        return None, "", "Sizda 3 ta faol bron bor"
    if not active and (visits(user_id) + 1) % BONUS_EVERY == 0:
        price = price * (100 - BONUS_PERCENT) // 100
        bonus = f"\n🎁 Bonus: {BONUS_PERCENT}% chegirma!"
    new_id = db.run("INSERT INTO bookings(user_id,barber_id,service_id,service,price,"
                    "minutes,start) VALUES(?,?,?,?,?,?,?)", user_id, b["id"],
                    sid, s["name"], price, s["minutes"], start_at)
    return booking_row(new_id), bonus, ""


def done_text(r, bonus: str) -> str:
    return (f"✅ Bron qilindi!\n\n💈 {escape(r['service'])}\n💇 {escape(r['barber'])}\n"
            f"🗓 {when(r['start'])}\n💰 {money(r['price'])}{bonus}")


async def tell_admins(bot: Bot, r, moved: bool = False):
    await notify(bot, f"{'🔁 Bron ko‘chirildi' if moved else '🆕 Yangi bron'}\n"
                      f"👤 {escape(r['client'])} ({escape(r['phone'])})\n💈 {escape(r['service'])}\n"
                      f"💇 {escape(r['barber'])}\n🗓 {when(r['start'])}")


@router.callback_query(F.data.startswith("ok:"))
async def cb_confirm(c: CallbackQuery, state: FSMContext, bot: Bot):
    _, sid, bid, raw = c.data.split(":")
    skip = await move_id(state, c.from_user.id, int(sid))
    r, bonus, error = create_booking(c.from_user.id, int(sid), int(bid),
                                     datetime.strptime(raw, "%Y%m%d%H%M"), skip)
    if error:
        await c.answer(error, show_alert=True)
        return
    await state.update_data(move=0)
    await c.message.edit_text(done_text(r, bonus))
    await c.answer()
    await tell_admins(bot, r, bool(skip))


# ---------- Web App ----------
@router.message(F.web_app_data)
async def web_booking(m: Message, state: FSMContext, bot: Bot):
    await state.clear()
    try:
        d = json.loads(m.web_app_data.data)
        if d.get("a") == "result":
            await results.ask_photo(m, state)
            return
        if d.get("a") == "cancel":
            ok = await cancel_booking(bot, int(d["id"]), m.from_user.id)
            await m.answer("❌ Bron bekor qilindi." if ok else "Bron topilmadi.", reply_markup=k.footer())
            return
        r, bonus, error = create_booking(m.from_user.id, int(d["s"]), int(d["b"]),
                                         datetime.strptime(d["t"], "%Y%m%d%H%M"))
    except (ValueError, KeyError, TypeError, AttributeError):
        r, bonus, error = None, "", "Ma'lumot noto'g'ri, qaytadan urinib ko'ring"
    await m.answer(error or done_text(r, bonus), reply_markup=k.footer())
    if r:
        await tell_admins(bot, r)


def own_active(booking_id: str, user_id: int):
    return db.one("SELECT * FROM bookings WHERE id=? AND user_id=? AND status='active'",
                  int(booking_id), user_id)


@router.callback_query(F.data.startswith("move:"))
async def cb_move(c: CallbackQuery, state: FSMContext):
    r = own_active(c.data[5:], c.from_user.id)
    if not r:
        await c.answer("Bron topilmadi", show_alert=True)
        return
    await state.update_data(move=r["id"])
    await c.message.edit_text("Yangi ustani tanlang:", reply_markup=k.kb(
        *k.grid([k.btn(f"💇 {b['name']}", f"br:{r['service_id']}:{b['id']}")
                 for b in db.q("SELECT * FROM barbers WHERE active=1")])))
    await c.answer()


async def cancel_booking(bot: Bot, booking_id, user_id: int) -> bool:
    """Faqat o'zining faol bronini bekor qiladi."""
    r = own_active(str(booking_id), user_id)
    if not r:
        return False
    db.run("UPDATE bookings SET status='cancelled' WHERE id=?", r["id"])
    full = booking_row(r["id"])
    await notify(bot, f"❌ Bekor qilindi: {escape(full['client'])}, {when(full['start'])}")
    return True


@router.callback_query(F.data.startswith("cancel:"))
async def cb_cancel(c: CallbackQuery, bot: Bot):
    if not await cancel_booking(bot, c.data[7:], c.from_user.id):
        await c.answer("Bron topilmadi", show_alert=True)
        return
    await c.message.edit_text("❌ Bron bekor qilindi.")
    await c.answer()


# ---------- baho va izoh ----------
@router.callback_query(F.data.startswith("rate:"))
async def cb_rate(c: CallbackQuery, state: FSMContext):
    _, booking_id, stars = c.data.split(":")
    db.run("UPDATE bookings SET rating=? WHERE id=? AND user_id=?",
           int(stars), int(booking_id), c.from_user.id)
    await state.set_state(Review.text)
    await state.update_data(review_id=int(booking_id))
    await c.message.edit_text(f"Rahmat! {'⭐' * int(stars)}\nIzoh yozing (yoki /skip):")
    await c.answer()


@router.message(Command("skip"), Review.text)
async def skip_review(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("Rahmat! 🙌", reply_markup=k.footer())


@router.message(Review.text, F.text, ~F.text.startswith("/"))
async def save_review(m: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    db.run("UPDATE bookings SET review=? WHERE id=? AND user_id=?",
           m.text[:500], data["review_id"], m.from_user.id)
    await state.clear()
    await m.answer("Izohingiz uchun rahmat! 🙌", reply_markup=k.footer())
    await notify(bot, f"💬 Yangi izoh: {escape(m.text[:500])}")
