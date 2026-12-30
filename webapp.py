"""Web App uchun ma'lumot: sahifaga URL orqali yuboriladi, server kerak emas."""
import base64
import json
from datetime import datetime

import db
from config import SLOT_STEP, WEBAPP_URL
from slots import FMT, days
from utils import day_name, when


def minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def payload(user_id: int) -> dict:
    now, lunch, result = db.now(), db.get("lunch"), []
    barbers = []
    for b in db.q("SELECT * FROM barbers WHERE active=1"):
        r = db.one("SELECT AVG(rating) a, COUNT(rating) c FROM bookings WHERE barber_id=?", b["id"])
        barbers.append([b["id"], b["name"], b["about"] or "", round(r["a"] or 0, 1), r["c"]])
    for d in days():
        busy = {}
        for bid, *_ in barbers:
            items = [] if lunch == "-" else [[minutes(x) for x in lunch.split("-")]]
            for r in db.q("SELECT start, minutes FROM bookings WHERE barber_id=? AND status='active' "
                          "AND start LIKE ?", bid, f"{d.isoformat()}%"):
                s = datetime.strptime(r["start"], FMT)
                a = s.hour * 60 + s.minute
                items.append([a, a + r["minutes"]])
            busy[bid] = items
        result.append({"date": d.strftime("%Y%m%d"), "label": day_name(d), "busy": busy,
                       "after": now.hour * 60 + now.minute if d == now.date() else -1})
    mine = [[r["id"], r["service"], r["barber"], when(r["start"]), r["price"]] for r in db.q(
        "SELECT b.*, br.name barber FROM bookings b JOIN barbers br ON br.id=b.barber_id "
        "WHERE b.user_id=? AND b.status='active' AND b.start>? ORDER BY b.start", user_id, now.strftime(FMT))]
    return {"mine": mine, "shop": db.get("shop"), "address": db.get("address"), "phone": db.get("phone"),
             "open": minutes(db.get("open")), "close": minutes(db.get("close")),
            "step": SLOT_STEP, "barbers": barbers, "days": result,
            "services": [[s["id"], s["name"], s["price"], s["minutes"]]
                         for s in db.q("SELECT * FROM services WHERE active=1")]}


def url(user_id: int) -> str:
    raw = json.dumps(payload(user_id), ensure_ascii=False, separators=(",", ":")).encode()
    return f"{WEBAPP_URL}?d={base64.urlsafe_b64encode(raw).decode()}"
