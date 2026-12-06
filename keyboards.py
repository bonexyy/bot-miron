from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

def main_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="🔥 Челлендж", callback_data="daily")
    builder.button(text="⚔️ Дуэль", callback_data="duel")
    builder.button(text="🎲 Загадка", callback_data="random_riddle")
    builder.button(text="📂 Категории", callback_data="categories")
    builder.button(text="🧩 Пазл", callback_data="puzzle")
    builder.button(text="⭐ Избранное", callback_data="favorites")
    builder.button(text="👤 Профиль", callback_data="profile")
    builder.button(text="🏆 Топ", callback_data="top")
    builder.adjust(2, 1, 2, 2)
    return builder.as_markup()

def back_to_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 В меню", callback_data="menu")
    return builder.as_markup()

def riddle_actions(riddle_id):
    builder = InlineKeyboardBuilder()
    builder.button(text="💡 Подсказка", callback_data=f"hint_{riddle_id}")
    builder.button(text="⭐ В избранное", callback_data=f"fav_{riddle_id}")
    builder.button(text="⏭ Пропустить", callback_data="skip_riddle")
    builder.button(text="🔙 В меню", callback_data="menu")
    builder.adjust(2, 2)
    return builder.as_markup()

def categories_menu(categories):
    builder = InlineKeyboardBuilder()
    for i, (cat_name, count) in enumerate(categories):
        # Используем индексы для обхода лимита Telegram в 64 байта
        builder.button(text=f"{cat_name} ({count})", callback_data=f"cat_{i}")
    builder.button(text="🔙 В меню", callback_data="menu")
    builder.adjust(2)
    return builder.as_markup()

def daily_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="🏆 Лидеры дня", callback_data="daily_top")
    builder.button(text="🔙 В меню", callback_data="menu")
    builder.adjust(1)
    return builder.as_markup()

def duel_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="🔍 Найти соперника", callback_data="duel_search")
    builder.button(text="🔙 В меню", callback_data="menu")
    builder.adjust(1)
    return builder.as_markup()

def favorites_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 В меню", callback_data="menu")
    return builder.as_markup()