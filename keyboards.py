"""Rangli tugmalar: style = success (yashil), primary (ko'k), danger (qizil)."""
from aiogram.types import (InlineKeyboardButton, InlineKeyboardMarkup,
                           KeyboardButton, ReplyKeyboardMarkup, WebAppInfo)

from config import WEBAPP_URL

GREEN, BLUE, RED = "success", "primary", "danger"


def btn(text: str, data: str, style: str = BLUE) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data, style=style)


def kb(*rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[r for r in rows if r])


def grid(buttons: list, width: int = 2) -> list:
    return [buttons[i:i + width] for i in range(0, len(buttons), width)]


def back(data: str):
    return [btn("⬅️ Orqaga", data, RED)]


BOOK, SERVICES, MINE, GALLERY = "✂️ Bron qilish", "💈 Xizmatlar", "📋 Bronlarim", "📸 Galereya"
BONUS, CONTACT = "🎁 Bonusim", "📞 Aloqa"
RESULT = "⭐ Natijam"
APP, OPEN_APP, HOME = "📱 Onlayn bron", "📲 Ilovani ochish", "⬅️ Menyu"
MENU_TEXTS = {BOOK, SERVICES, MINE, GALLERY, BONUS, CONTACT}


def footer() -> ReplyKeyboardMarkup:
    def b(t, s):
        return KeyboardButton(text=t, style=s)
    app = [[b(APP, GREEN), b(RESULT, GREEN)] if WEBAPP_URL else [b(RESULT, GREEN)]]
    return ReplyKeyboardMarkup(resize_keyboard=True, is_persistent=True, keyboard=app + [
        [b(BOOK, GREEN), b(SERVICES, GREEN)],
        [b(MINE, BLUE), b(GALLERY, BLUE)],
        [b(BONUS, BLUE), b(CONTACT, BLUE)],
    ])


def app_kb(url: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[
        [KeyboardButton(text=OPEN_APP, web_app=WebAppInfo(url=url), style=GREEN)],
        [KeyboardButton(text=HOME, style=RED)]])


def phone_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[
        [KeyboardButton(text="📱 Raqamni yuborish", request_contact=True, style=GREEN)]])
