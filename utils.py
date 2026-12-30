from datetime import datetime

import db
from slots import FMT

WEEK = ["Dush", "Sesh", "Chor", "Pay", "Juma", "Shan", "Yak"]


def money(n: int) -> str:
    return f"{n:,}".replace(",", " ") + " so'm"


def day_name(d) -> str:
    return f"{WEEK[d.weekday()]} {d.day:02}.{d.month:02}"


def when(start: str) -> str:
    d = datetime.strptime(start, FMT)
    return f"{day_name(d)} soat {d:%H:%M}"


def booking_row(booking_id: int):
    return db.one("SELECT b.*, br.name barber, u.name client, u.phone FROM bookings b "
                  "JOIN barbers br ON br.id=b.barber_id JOIN users u ON u.id=b.user_id "
                  "WHERE b.id=?", booking_id)
