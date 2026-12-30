import asyncio
from datetime import date, timedelta
from html import escape

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

import db
import keyboards as k
from config import ADMIN_IDS
from utils import booking_row, day_name, money, when

router = Router()
router.message.filter(F.from_user.id.in_(ADMIN_IDS))
router.callback_query.filter(F.from_user.id.in_(ADMIN_IDS))


class Edit(StatesGroup):
    value = State()      # bitta maydonni tahrirlash
    service = State()    # yangi xizmat
    barber = State()     # yangi usta
    photo = State()
    broadcast = State()


SETTINGS = {"shop": "🏷 Nomi", "address": "📍 Manzil", "phone": "📞 Telefon",
            "open": "🕘 Ochilish", "close": "🕗 Yopilish", "lunch": "🍽 Tushlik"}


def panel():
    return k.kb(
        [k.btn("📅 Bugun", "a:list:0", k.GREEN), k.btn("📅 Ertaga", "a:list:1", k.GREEN)],
        [k.btn("🗓 Barcha bronlar", "a:list:all", k.GREEN)],
        [k.btn("💈 Xizmatlar", "a:svcs"), k.btn("💇 Ustalar", "a:brs")],
        [k.btn("⚙️ Sozlamalar", "a:set"), k.btn("🏖 Dam olish kunlari", "a:off")],
        [k.btn("📸 Galereya", "a:gal"), k.btn("📢 Xabar yuborish", "a:cast")],
        [k.btn("📊 Statistika", "a:stat"), k.btn("💬 Izohlar", "a:rev")],
        [k.btn("⭐ Natijalar", "a:results")],
    )


BACK = k.back("a:home")


@router.message(Command("admin"))
async def admin_cmd(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("👨‍💼 <b>Admin panel</b>", reply_markup=panel())


@router.message(Command("cancel"))
async def cancel(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("Bekor qilindi.", reply_markup=panel())


@router.callback_query(F.data == "a:home")
async def home(c: CallbackQuery, state: FSMContext):
    await state.clear()
    await c.message.edit_text("👨‍💼 <b>Admin panel</b>", reply_markup=panel())
    await c.answer()


# ---------- bronlar ----------
@router.callback_query(F.data.startswith("a:list:"))
async def bookings(c: CallbackQuery):
    key = c.data.split(":")[2]
    prefix = "" if key == "all" else (db.now().date() + timedelta(int(key))).isoformat()
    rows = db.q("SELECT id FROM bookings WHERE status='active' AND start LIKE ? ORDER BY start LIMIT 30",
                prefix + "%")
    if not rows:
        await c.answer("Bron yo'q", show_alert=True)
        return
    buttons = []
    for r in rows:
        b = booking_row(r["id"])
        buttons.append([k.btn(f"{when(b['start'])} · {b['client']}", f"a:bk:{b['id']}")])
    await c.message.edit_text("📅 Bronlar:", reply_markup=k.kb(*buttons, BACK))
    await c.answer()


@router.callback_query(F.data.startswith("a:bk:"))
async def booking(c: CallbackQuery):
    b = booking_row(int(c.data.split(":")[2]))
    await c.message.edit_text(
        f"👤 {escape(b['client'])}\n📞 {escape(b['phone'])}\n💈 {escape(b['service'])}\n"
        f"💇 {escape(b['barber'])}\n🗓 {when(b['start'])}\n💰 {money(b['price'])}",
        reply_markup=k.kb([k.btn("✅ Bajarildi", f"a:done:{b['id']}", k.GREEN),
                           k.btn("❌ Bekor qilish", f"a:cnl:{b['id']}", k.RED)], BACK))
    await c.answer()


@router.callback_query(F.data.startswith("a:done:") | F.data.startswith("a:cnl:"))
async def finish(c: CallbackQuery, bot: Bot):
    _, action, booking_id = c.data.split(":")
    b = booking_row(int(booking_id))
    if b["status"] != "active":
        await c.answer("Bu bron allaqachon yopilgan", show_alert=True)
        return
    db.run("UPDATE bookings SET status=? WHERE id=?",
           "done" if action == "done" else "cancelled", b["id"])
    try:
        if action == "done":
            stars = [k.btn(f"{n}⭐", f"rate:{b['id']}:{n}", k.GREEN) for n in range(1, 6)]
            await bot.send_message(b["user_id"], "Xizmatimizni baholang:", reply_markup=k.kb(stars))
        else:
            await bot.send_message(b["user_id"], f"❌ {when(b['start'])} dagi broningiz bekor qilindi.")
    except Exception:
        pass
    await c.message.edit_text("Saqlandi ✅", reply_markup=panel())
    await c.answer()


# ---------- xizmatlar va ustalar: qo'shish / rename / tahrirlash / o'chirish ----------
async def show_services(msg: Message, edit=True):
    rows = [[k.btn(f"{s['name']} — {money(s['price'])}", f"a:svc:{s['id']}")]
            for s in db.q("SELECT * FROM services WHERE active=1")]
    markup = k.kb(*rows, [k.btn("➕ Xizmat qo'shish", "a:addsvc", k.GREEN)], BACK)
    await (msg.edit_text if edit else msg.answer)("💈 Xizmatlar:", reply_markup=markup)


async def show_barbers(msg: Message, edit=True):
    rows = [[k.btn(f"💇 {b['name']}", f"a:br:{b['id']}")]
            for b in db.q("SELECT * FROM barbers WHERE active=1")]
    markup = k.kb(*rows, [k.btn("➕ Usta qo'shish", "a:addbr", k.GREEN)], BACK)
    await (msg.edit_text if edit else msg.answer)("💇 Ustalar:", reply_markup=markup)


@router.callback_query(F.data == "a:svcs")
async def svcs(c: CallbackQuery):
    await show_services(c.message)
    await c.answer()


@router.callback_query(F.data == "a:brs")
async def brs(c: CallbackQuery):
    await show_barbers(c.message)
    await c.answer()


@router.callback_query(F.data.startswith("a:svc:"))
async def svc(c: CallbackQuery):
    s = db.one("SELECT * FROM services WHERE id=?", int(c.data.split(":")[2]))
    i = s["id"]
    await c.message.edit_text(
        f"💈 <b>{escape(s['name'])}</b>\n💰 {money(s['price'])}\n⏱ {s['minutes']} daqiqa",
        reply_markup=k.kb([k.btn("✏️ Rename", f"a:ed:services:name:{i}")],
                          [k.btn("💰 Narx", f"a:ed:services:price:{i}"),
                           k.btn("⏱ Vaqt", f"a:ed:services:minutes:{i}")],
                          [k.btn("🗑 O'chirish", f"a:del:services:{i}", k.RED)],
                          k.back("a:svcs")))
    await c.answer()


@router.callback_query(F.data.startswith("a:br:"))
async def barber(c: CallbackQuery):
    b = db.one("SELECT * FROM barbers WHERE id=?", int(c.data.split(":")[2]))
    await c.message.edit_text(
        f"💇 <b>{escape(b['name'])}</b>\n{escape(b['about'] or '')}",
        reply_markup=k.kb([k.btn("✏️ Rename", f"a:ed:barbers:name:{b['id']}")],
                          [k.btn("📝 Ma'lumot", f"a:ed:barbers:about:{b['id']}")],
                          [k.btn("🗑 O'chirish", f"a:del:barbers:{b['id']}", k.RED)],
                          k.back("a:brs")))
    await c.answer()


@router.callback_query(F.data.startswith("a:del:"))
async def ask_delete(c: CallbackQuery):
    _, _, table, i = c.data.split(":")
    await c.message.edit_text("Rostdan o'chirilsinmi?", reply_markup=k.kb(
        [k.btn("🗑 Ha, o'chirish", f"a:yes:{table}:{i}", k.RED), k.btn("Yo'q", "a:home")]))
    await c.answer()


@router.callback_query(F.data.startswith("a:yes:"))
async def delete(c: CallbackQuery):
    _, _, table, i = c.data.split(":")
    if table in ("services", "barbers"):
        db.run(f"UPDATE {table} SET active=0 WHERE id=?", int(i))  # eski bronlar saqlanadi
    await c.message.edit_text("✅ O'chirildi.", reply_markup=panel())
    await c.answer()


@router.callback_query(F.data.startswith("a:ed:"))
async def ask_edit(c: CallbackQuery, state: FSMContext):
    _, _, table, field, i = c.data.split(":")
    await state.set_state(Edit.value)
    await state.update_data(table=table, field=field, id=i)
    hint = ""
    if table == "settings":
        hint = f"\nHozirgi: {escape(db.get(i))}"
        if i == "lunch":
            hint += "\nFormat: 13:00-14:00 (tushlik yo'q bo'lsa -)"
    await c.message.answer(f"Yangi qiymatni yozing:{hint}\n/cancel — bekor qilish")
    await c.answer()


def valid_time(v: str) -> bool:
    h, _, m = v.partition(":")
    return len(v) == 5 and h.isdigit() and m.isdigit() and int(h) < 24 and int(m) < 60


def check_setting(key: str, v: str) -> bool:
    if key == "open":
        return valid_time(v) and v < db.get("close")
    if key == "close":
        return valid_time(v) and v > db.get("open")
    if key == "lunch" and v != "-":
        a, _, b = v.partition("-")
        return valid_time(a) and valid_time(b) and a < b
    return True


def number(v: str) -> int | None:
    v = v.replace(" ", "")
    return int(v) if v.isdecimal() and 0 < int(v) <= 100_000_000 else None


@router.message(Edit.value, F.text, ~F.text.startswith("/"))
async def save_value(m: Message, state: FSMContext):
    d = await state.get_data()
    table, field, value = d["table"], d["field"], m.text.strip()[:100]
    if field in ("price", "minutes"):
        value = number(value)
        if value is None or (field == "minutes" and value > 480):
            await m.answer("Musbat raqam yozing (vaqt ko'pi bilan 480):")
            return
    if table == "settings":
        if not check_setting(d["id"], value):
            await m.answer("Format noto'g'ri. Masalan 09:00 yoki 13:00-14:00")
            return
        db.put(d["id"], value)
    elif table in ("services", "barbers") and field in ("name", "price", "minutes", "about"):
        db.run(f"UPDATE {table} SET {field}=? WHERE id=?", value, int(d["id"]))
    await state.clear()
    await m.answer("✅ Saqlandi.", reply_markup=panel())


@router.callback_query(F.data == "a:addsvc")
async def add_service(c: CallbackQuery, state: FSMContext):
    await state.set_state(Edit.service)
    await c.message.answer("Shunday yozing:\n<code>Nomi, narxi, daqiqasi</code>\n"
                           "Masalan: <code>Ukladka, 25000, 30</code>")
    await c.answer()


@router.message(Edit.service, F.text, ~F.text.startswith("/"))
async def save_service(m: Message, state: FSMContext):
    parts = [p.strip() for p in m.text.rsplit(",", 2)]
    price = number(parts[1]) if len(parts) == 3 else None
    minutes = number(parts[2]) if len(parts) == 3 else None
    if not (price and minutes and minutes <= 480 and parts[0]):
        await m.answer("Format: Nomi, narxi, daqiqasi")
        return
    db.run("INSERT INTO services(name,price,minutes) VALUES(?,?,?)", parts[0][:60], price, minutes)
    await state.clear()
    await show_services(m, edit=False)


@router.callback_query(F.data == "a:addbr")
async def add_barber(c: CallbackQuery, state: FSMContext):
    await state.set_state(Edit.barber)
    await c.message.answer("Yangi usta ismini yozing:")
    await c.answer()


@router.message(Edit.barber, F.text, ~F.text.startswith("/"))
async def save_barber(m: Message, state: FSMContext):
    db.run("INSERT INTO barbers(name) VALUES(?)", m.text.strip()[:40])
    await state.clear()
    await show_barbers(m, edit=False)


# ---------- sozlamalar va dam olish kunlari ----------
@router.callback_query(F.data == "a:set")
async def settings(c: CallbackQuery):
    buttons = [k.btn(v, f"a:ed:settings:value:{key}") for key, v in SETTINGS.items()]
    await c.message.edit_text("⚙️ Nimani o'zgartiramiz?", reply_markup=k.kb(*k.grid(buttons), BACK))
    await c.answer()


def off_kb():
    off = {r["day"] for r in db.q("SELECT day FROM days_off")}
    buttons = []
    for n in range(14):
        d = db.now().date() + timedelta(n)
        closed = d.isoformat() in off
        buttons.append(k.btn(f"{'🔴' if closed else '🟢'} {day_name(d)}", f"a:tg:{d.isoformat()}",
                             k.RED if closed else k.GREEN))
    return k.kb(*k.grid(buttons), BACK)


@router.callback_query(F.data == "a:off")
async def days_off(c: CallbackQuery):
    await c.message.edit_text("Kunni bosib yoping yoki oching.\nMavjud bronlar o'chmaydi.",
                              reply_markup=off_kb())
    await c.answer()


@router.callback_query(F.data.startswith("a:tg:"))
async def toggle(c: CallbackQuery):
    day = date.fromisoformat(c.data[5:]).isoformat()
    if db.one("SELECT 1 FROM days_off WHERE day=?", day):
        db.run("DELETE FROM days_off WHERE day=?", day)
    else:
        db.run("INSERT INTO days_off VALUES(?)", day)
    await c.message.edit_reply_markup(reply_markup=off_kb())
    await c.answer()


# ---------- galereya, xabar yuborish, statistika ----------
@router.callback_query(F.data == "a:gal")
async def gallery(c: CallbackQuery):
    rows = [[k.btn(f"🗑 {p['caption'] or 'Rasm ' + str(p['id'])}", f"a:pdel:{p['id']}", k.RED)]
            for p in db.q("SELECT * FROM gallery ORDER BY id DESC LIMIT 10")]
    await c.message.edit_text("📸 Galereya (o'chirish uchun bosing):", reply_markup=k.kb(
        *rows, [k.btn("➕ Rasm qo'shish", "a:padd", k.GREEN)], BACK))
    await c.answer()


@router.callback_query(F.data == "a:padd")
async def add_photo(c: CallbackQuery, state: FSMContext):
    await state.set_state(Edit.photo)
    await c.message.answer("Rasm yuboring (izohi bilan):")
    await c.answer()


@router.message(Edit.photo, F.photo)
async def save_photo(m: Message, state: FSMContext):
    db.run("INSERT INTO gallery(file_id,caption) VALUES(?,?)",
           m.photo[-1].file_id, (m.caption or "")[:200])
    await state.clear()
    await m.answer("✅ Rasm qo'shildi.", reply_markup=panel())


@router.callback_query(F.data.startswith("a:pdel:"))
async def del_photo(c: CallbackQuery):
    db.run("DELETE FROM gallery WHERE id=?", int(c.data.split(":")[2]))
    await c.message.edit_text("✅ O'chirildi.", reply_markup=panel())
    await c.answer()


@router.callback_query(F.data == "a:cast")
async def cast(c: CallbackQuery, state: FSMContext):
    await state.set_state(Edit.broadcast)
    await c.message.answer("Barcha mijozlarga yuboriladigan xabarni yozing (/cancel):")
    await c.answer()


@router.message(Edit.broadcast, ~F.text.startswith("/"))
async def send_cast(m: Message, state: FSMContext):
    await state.clear()
    sent = 0
    for u in db.q("SELECT id FROM users"):
        try:
            await m.copy_to(u["id"])
            sent += 1
        except Exception:
            pass
        await asyncio.sleep(0.05)
    await m.answer(f"📢 {sent} ta mijozga yuborildi.", reply_markup=panel())


@router.callback_query(F.data == "a:stat")
async def stats(c: CallbackQuery):
    def total(prefix):
        r = db.one("SELECT COUNT(*) c, COALESCE(SUM(price),0) s FROM bookings "
                   "WHERE status='done' AND start LIKE ?", prefix + "%")
        return f"{r['c']} ta, {money(r['s'])}"
    today = db.now().date().isoformat()
    users = db.one("SELECT COUNT(*) c FROM users")["c"]
    await c.message.edit_text(
        f"📊 <b>Statistika</b>\n\n👥 Mijozlar: {users}\nBugun: {total(today)}\n"
        f"Shu oy: {total(today[:7])}\nJami: {total('')}", reply_markup=k.kb(BACK))
    await c.answer()


@router.callback_query(F.data == "a:rev")
async def reviews(c: CallbackQuery):
    rows = db.q("SELECT rating, review FROM bookings WHERE rating IS NOT NULL ORDER BY id DESC LIMIT 10")
    text = "\n\n".join(f"{'⭐' * r['rating']} {escape((r['review'] or '')[:300])}" for r in rows)
    await c.message.edit_text(text or "Hali izoh yo'q.", reply_markup=k.kb(BACK))
    await c.answer()


@router.callback_query(F.data == "a:results")
async def show_results(c: CallbackQuery):
    rows = db.q("SELECT * FROM results WHERE status<>'deleted' ORDER BY id DESC LIMIT 10")
    if not rows:
        await c.answer("Hali natija yo'q", show_alert=True)
        return
    for r in rows:
        buttons = [k.btn("🗑 O'chirish", f"res:del:{r['id']}", k.RED)]
        if r["status"] == "pending" or not r["published"]:
            buttons.insert(0, k.btn("✅ Tasdiqlash", f"res:ok:{r['id']}", k.GREEN))
        await c.message.answer_photo(r["file_id"], caption=f"{escape(r['name'])}: {escape(r['caption'])}",
                                     reply_markup=k.kb(buttons))
    await c.answer()
