import random
from datetime import datetime, timedelta
from aiogram import Router, types, F
from aiogram.filters import Command

from config import ADMIN_ID
from database import (
    get_random_riddle, get_riddle_by_id, add_points, mark_solved_and_reward,
    get_or_create_user, get_user, get_top, count_riddles, count_by_category,
    get_or_create_daily, try_daily_solve, daily_leaderboard, daily_solved_count,
    add_favorite, remove_favorite, get_favorites, get_user_achievements,
    get_preferred_difficulty, create_duel, finish_duel
)
from keyboards import (
    main_menu, back_to_menu, riddle_actions, categories_menu, 
    duel_menu, daily_menu, favorites_menu
)

router = Router()
active = {}       
cat_cache = {}    
duel_queue = []   
active_duels = {} 
active_puzzles = {} 

def get_active_daily_date():
    msk_now = datetime.utcnow() + timedelta(hours=3)
    if msk_now.hour < 13:
        return (msk_now - timedelta(days=1)).strftime("%Y-%m-%d")
    else:
        return msk_now.strftime("%Y-%m-%d")

# --- БАЗОВЫЕ КОМАНДЫ ---
@router.message(Command("start"))
async def cmd_start(message: types.Message):
    await get_or_create_user(message.from_user.id, message.from_user.username)
    count = await count_riddles()
    await message.answer(
        f"Привет! Я бот-загадочник. 🧩\nВ базе уже {count} загадок.\n\nРешай, собирай очки и поднимайся в топе.",
        reply_markup=main_menu()
    )

@router.callback_query(F.data == "menu")
async def back_to_main(cb: types.CallbackQuery):
    active.pop(cb.from_user.id, None)
    active_puzzles.pop(cb.from_user.id, None)
    await cb.message.edit_text("Главное меню:", reply_markup=main_menu())

# --- ЗАГАДКИ ---
@router.callback_query(F.data == "random_riddle")
async def send_random(cb: types.CallbackQuery):
    await _send_riddle(cb, category=None)

@router.callback_query(F.data.startswith("cat_"))
async def send_by_category(cb: types.CallbackQuery):
    short_id = cb.data.replace("cat_", "")
    cat_name = cat_cache.get(short_id)
    if not cat_name:
        await cb.answer("Категория устарела. Нажмите «Категории» заново.", show_alert=True)
        return
    await _send_riddle(cb, category=cat_name)

@router.callback_query(F.data == "skip_riddle")
async def skip_riddle(cb: types.CallbackQuery):
    user_id = cb.from_user.id
    cat = active.get(user_id, {}).get("category")
    await _send_riddle(cb, category=cat)

async def _send_riddle(cb: types.CallbackQuery, category=None):
    user_id = cb.from_user.id
    diff = await get_preferred_difficulty(user_id)
    
    current_id = active.get(user_id, {}).get("id")
    exclude_list = [current_id] if current_id else []

    row = await get_random_riddle(category=category, exclude_ids=exclude_list, difficulty=diff)
    
    if not row:
        await cb.message.edit_text("Загадок в этой категории пока нет 😔", reply_markup=back_to_menu())
        return

    rid, text, answer = row[0], row[1], row[2]
    alt = row[5] if len(row) > 5 else ""
    cat = row[6] if len(row) > 6 else "Разное"

    active[user_id] = {
        "type": "riddle", "id": rid, "answer": answer, 
        "alt": alt or "", "text": text, "category": category
    }

    await cb.message.edit_text(f"📂 Категория: {cat}\n\n❓ {text}", reply_markup=riddle_actions(rid))

# --- ПОДСКАЗКИ И ИЗБРАННОЕ ---
@router.callback_query(F.data.startswith("hint_"))
async def show_hint(cb: types.CallbackQuery):
    rid = int(cb.data.replace("hint_", ""))
    riddle = await get_riddle_by_id(rid)
    if not riddle:
        await cb.answer("Загадка не найдена.", show_alert=True)
        return
    hint = riddle[4] if len(riddle) > 4 else ""
    solution = riddle[3] if len(riddle) > 3 else ""
    hint_text = hint or solution
    if hint_text:
        await cb.answer(f"💡 Подсказка: {hint_text}", show_alert=True)
    else:
        await cb.answer("💡 Подсказок нет. Думайте!", show_alert=True)

@router.callback_query(F.data.startswith("fav_"))
async def add_to_fav(cb: types.CallbackQuery):
    rid = int(cb.data.replace("fav_", ""))
    try:
        await add_favorite(cb.from_user.id, rid)
        await cb.answer("⭐ Загадка добавлена в избранное!", show_alert=True)
    except Exception:
        await cb.answer("Вы уже добавили эту загадку.", show_alert=True)

@router.callback_query(F.data == "favorites")
async def show_favorites(cb: types.CallbackQuery):
    favs = await get_favorites(cb.from_user.id)
    if not favs:
        await cb.message.edit_text("У вас пока нет избранных загадок.", reply_markup=back_to_menu())
        return
    text = "⭐ <b>Ваши избранные:</b>\n\n"
    for i, fav in enumerate(favs, 1):
        t = fav[1] if isinstance(fav, (tuple, list)) else fav.get('text', 'Загадка')
        text += f"{i}. {t[:50]}...\n"
    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=favorites_menu())

# --- КАТЕГОРИИ, ПРОФИЛЬ, ТОП ---
@router.callback_query(F.data == "categories")
async def show_categories(cb: types.CallbackQuery):
    cats = await count_by_category()
    cat_cache.clear()
    for i, (cat_name, count) in enumerate(cats):
        cat_cache[str(i)] = cat_name
    await cb.message.edit_text("Выберите категорию:", reply_markup=categories_menu(cats))

@router.callback_query(F.data == "profile")
async def show_profile(cb: types.CallbackQuery):
    user = await get_user(cb.from_user.id)
    achievements = await get_user_achievements(cb.from_user.id)
    if not user:
        await get_or_create_user(cb.from_user.id, cb.from_user.username)
        user = await get_user(cb.from_user.id)

    if isinstance(user, dict):
        points, streak, solved = user.get('points', 0), user.get('streak', 0), user.get('solved_count', 0)
    else:
        points = user[2] if len(user) > 2 else 0
        streak = user[3] if len(user) > 3 else 0
        solved = user[4] if len(user) > 4 else 0

    text = f"👤 <b>Профиль</b>\nИмя: {cb.from_user.full_name}\nОчки: {points}\nРешено: {solved}\nСерия: {streak} 🔥\n\n"
    text += f"🏆 Достижения: {len(achievements)} шт." if achievements else "Достижений пока нет."
    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=back_to_menu())

@router.callback_query(F.data == "top")
async def show_top(cb: types.CallbackQuery):
    top_users = await get_top(10)
    if not top_users:
        await cb.message.edit_text("Топ пока пуст. Решите первую загадку!", reply_markup=back_to_menu())
        return
    text = "🏆 <b>Топ-10 игроков:</b>\n\n"
    for i, user_data in enumerate(top_users, 1):
        if isinstance(user_data, dict):
            username, points = user_data.get('username', 'Аноним'), user_data.get('points', 0)
        else:
            username = user_data[0] if len(user_data) > 0 else 'Аноним'
            points = user_data[1] if len(user_data) > 1 else 0
        name = f"@{username}" if username else "Аноним"
        text += f"{i}. {name} — {points} очков\n"
    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=back_to_menu())

# --- ЧЕЛЛЕНДЖ ---
@router.callback_query(F.data == "daily")
async def daily_challenge(cb: types.CallbackQuery):
    active_date = get_active_daily_date()
    daily_data = await get_or_create_daily(active_date)
    
    if not daily_data:
        await cb.message.edit_text("Ошибка создания челленджа.", reply_markup=back_to_menu())
        return

    if isinstance(daily_data, int):
        riddle = await get_riddle_by_id(daily_data)
        if not riddle:
            await cb.message.edit_text("Загадка дня не найдена.", reply_markup=back_to_menu())
            return
        rid, text, answer = riddle[0], riddle[1], riddle[2]
        alt = riddle[5] if len(riddle) > 5 else ""
    elif isinstance(daily_data, (tuple, list)):
        rid, text, answer = daily_data[0], daily_data[1], daily_data[2]
        alt = daily_data[5] if len(daily_data) > 5 else ""
    else:
        rid, text, answer, alt = daily_data.get('id'), daily_data.get('text'), daily_data.get('answer'), daily_data.get('alt_answers', '')

    active[cb.from_user.id] = {"type": "daily", "id": rid, "answer": answer, "alt": alt or "", "text": text, "date": active_date}
    
    solved = await daily_solved_count(active_date)
    await cb.message.edit_text(
        f"🔥 <b>Загадка дня</b> (от {active_date})\n\n❓ {text}\n\nУже решили: {solved} чел.\n<i>Следующая загадка появится в 13:00 МСК.</i>", 
        parse_mode="HTML", reply_markup=daily_menu()
    )

# --- ЛИДЕРЫ ДНЯ (Исправлено) ---
@router.callback_query(F.data == "daily_top")
async def show_daily_top(cb: types.CallbackQuery):
    active_date = get_active_daily_date()
    try:
        top = await daily_leaderboard(active_date, limit=10)
    except Exception:
        top = None
        
    if not top:
        await cb.message.edit_text("Сегодня еще никто не решил челлендж.", reply_markup=daily_menu())
        return
    
    text = f"🏆 <b>Лидеры за {active_date}:</b>\n\n"
    for i, u in enumerate(top, 1):
        name = u[0] if isinstance(u, (tuple, list)) else u.get('username', 'Аноним')
        text += f"{i}. @{name}\n"
    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=daily_menu())

# --- ДУЭЛИ ---
@router.callback_query(F.data == "duel")
async def duel_menu_handler(cb: types.CallbackQuery):
    await cb.message.edit_text("⚔️ <b>Дуэли 1 на 1</b>\n\nСразись с другим игроком! Кто первый ответит — победит и получит +50 очков.", parse_mode="HTML", reply_markup=duel_menu())

@router.callback_query(F.data == "duel_search")
async def search_duel(cb: types.CallbackQuery):
    user_id = cb.from_user.id
    if user_id in duel_queue:
        await cb.answer("Вы уже в очереди! Ждите...", show_alert=True)
        return
    if not duel_queue:
        duel_queue.append(user_id)
        await cb.message.edit_text("🔍 Ищем соперника... Подождите.", reply_markup=back_to_menu())
        return

    opponent_id = duel_queue.pop(0)
    if opponent_id == user_id:
        await cb.answer("Нельзя играть самим с собой.", show_alert=True)
        return

    row = await get_random_riddle()
    if not row:
        await cb.message.edit_text("Нет загадок для дуэли!", reply_markup=back_to_menu())
        return

    rid, text, answer = row[0], row[1], row[2]
    alt = row[5] if len(row) > 5 else ""
    active_duels[user_id] = {"opponent": opponent_id, "answer": answer, "alt": alt or "", "rid": rid}
    active_duels[opponent_id] = {"opponent": user_id, "answer": answer, "alt": alt or "", "rid": rid}

    text_msg = f"⚔️ <b>Соперник найден!</b>\nКто быстрее ответит, тот и победит!\n\n❓ {text}"
    try:
        await cb.bot.send_message(opponent_id, text_msg, parse_mode="HTML")
        await cb.message.edit_text(text_msg, parse_mode="HTML", reply_markup=back_to_menu())
    except Exception:
        await cb.message.edit_text("Не удалось связаться с соперником.", reply_markup=back_to_menu())

# --- ПАЗЛ ---
@router.callback_query(F.data == "puzzle")
async def start_puzzle(cb: types.CallbackQuery):
    PUZZLE_WORDS = ["ЗАГАДКА", "ИНТЕРНЕТ", "ТЕЛЕГРАМ", "ПРОГРАММА", "КОМПЬЮТЕР", "БИБЛИОТЕКА"]
    word = random.choice(PUZZLE_WORDS)
    scrambled = "".join(random.sample(word, len(word)))
    active_puzzles[cb.from_user.id] = word
    await cb.message.edit_text(f"🧩 <b>Анаграмма</b>\n\nОтгадайте слово:\n\n👉 <b>{scrambled}</b> 👈\n\nНапишите ответ в чат! (+15 очков)", parse_mode="HTML", reply_markup=back_to_menu())

# --- ОБРАБОТКА ТЕКСТОВЫХ ОТВЕТОВ ---
@router.message(F.text)
async def handle_answer(message: types.Message):
    user_id = message.from_user.id
    text = message.text.lower().strip()

    # 1. ДУЭЛЬ
    if user_id in active_duels:
        duel = active_duels[user_id]
        if text == str(duel["answer"]).lower() or (duel["alt"] and text == str(duel["alt"]).lower()):
            await add_points(user_id, 50)
            try:
                duel_id = await create_duel(user_id, duel["opponent"], duel["rid"], message.chat.id)
                await finish_duel(duel_id, user_id)
            except Exception: pass
            
            await message.answer("🏆 <b>Вы победили в дуэли!</b> +50 очков.", parse_mode="HTML")
            try:
                await message.bot.send_message(duel["opponent"], "❌ Вы проиграли дуэль.", reply_markup=main_menu())
            except Exception: pass
            
            active_duels.pop(user_id, None)
            active_duels.pop(duel["opponent"], None)
        else:
            await message.answer("❌ Неправильно. Попробуйте еще раз!")
        return

    # 2. ПАЗЛ
    if user_id in active_puzzles:
        if text == active_puzzles[user_id].lower():
            await add_points(user_id, 15)
            await message.answer("✅ <b>Пазл собран!</b> +15 очков.", parse_mode="HTML")
            active_puzzles.pop(user_id, None)
            await message.answer("В меню:", reply_markup=main_menu())
        else:
            await message.answer("❌ Неправильно. Попробуйте еще раз!")
        return

    # 3. ЗАГАДКА / ЧЕЛЛЕНДЖ
    if user_id in active and active[user_id].get("type") in ("riddle", "daily"):
        user_data = active[user_id]
        
        if text == str(user_data["answer"]).lower() or (user_data["alt"] and text == str(user_data["alt"]).lower()):
            if user_data["type"] == "riddle":
                await message.answer("✅ <b>Правильно!</b> +10 очков.", parse_mode="HTML")
                await mark_solved_and_reward(user_id, user_data["id"], 10)
            else:
                active_date = user_data.get("date", get_active_daily_date())
                try:
                    is_first_time = await try_daily_solve(active_date, user_id)
                except Exception as e:
                    print(f"DB Error: {e}")
                    is_first_time = True 
                
                if is_first_time:
                    await message.answer("✅ <b>Правильно!</b> +15 очков за челлендж.", parse_mode="HTML")
                    await add_points(user_id, 15)
                else:
                    await message.answer("✅ Верно! Но вы <b>уже решали</b> эту загадку дня. Очки не начислены. Ждите обновления в 13:00 МСК.", parse_mode="HTML")
            
            active.pop(user_id, None)
            await message.answer("Хочешь еще?", reply_markup=main_menu())
        else:
            await message.answer("❌ Неправильно. Попробуй еще раз!")
        return

    # 4. ЕСЛИ НЕТ АКТИВНОЙ ЗАГАДКИ (Защита от игнора)
    await message.answer(
        "Я не вижу активной загадки. Возможно, она уже была решена или вы вышли в меню.\nНажмите кнопку ниже, чтобы начать!",
        reply_markup=main_menu()
    )