from datetime import date, datetime, time, timedelta

import db
from config import DAYS_AHEAD, SLOT_STEP

FMT = "%Y-%m-%d %H:%M"


def _at(day: date, hhmm: str) -> datetime:
    return datetime.combine(day, time.fromisoformat(hhmm))


def free_slots(barber_id: int, day: date, minutes: int, skip_id: int = 0) -> list[datetime]:
    if db.one("SELECT 1 FROM days_off WHERE day=?", day.isoformat()):
        return []
    cur, end = _at(day, db.get("open")), _at(day, db.get("close"))
    busy = []
    lunch = db.get("lunch")
    if lunch != "-":
        a, b = lunch.split("-")
        busy.append((_at(day, a), _at(day, b)))
    for r in db.q("SELECT start, minutes FROM bookings WHERE barber_id=? AND status='active' "
                  "AND start LIKE ? AND id<>?", barber_id, f"{day.isoformat()}%", skip_id):
        s = datetime.strptime(r["start"], FMT)
        busy.append((s, s + timedelta(minutes=r["minutes"])))
    result, length, now = [], timedelta(minutes=minutes), db.now()
    while cur + length <= end:
        if cur > now and not any(cur < b and a < cur + length for a, b in busy):
            result.append(cur)
        cur += timedelta(minutes=SLOT_STEP)
    return result


def days() -> list[date]:
    today = db.now().date()
    off = {r["day"] for r in db.q("SELECT day FROM days_off")}
    return [d for d in (today + timedelta(i) for i in range(DAYS_AHEAD)) if d.isoformat() not in off]
