"""Фоновые задачи: ежедневный отчёт администратору.

Работает и при вызове scheduler_loop(bot), и при scheduler_loop(bot, db, admin_id):
недостающие аргументы подтягиваются из config/database.
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone

log = logging.getLogger(__name__)

REPORT_HOUR_UTC = 18


def _resolve_admin_id(admin_id):
    if admin_id is not None:
        return admin_id
    try:
        from config import ADMIN_ID
        return ADMIN_ID
    except Exception:
        log.warning("ADMIN_ID не найден в config — отчёт отправляться не будет")
        return None


def _resolve_db(db):
    if db is not None:
        return db
    try:
        import database
        for name in ("db", "database", "DB"):
            obj = getattr(database, name, None)
            if obj is not None:
                return obj
    except Exception:
        log.warning("Не удалось получить объект БД из database.py")
    return None


async def scheduler_loop(bot, db=None, admin_id=None) -> None:
    admin_id = _resolve_admin_id(admin_id)
    db = _resolve_db(db)
    log.info("Планировщик запущен (admin_id=%s, db=%s)", admin_id, type(db).__name__ if db else None)

    while True:
        try:
            now = datetime.now(timezone.utc)
            target = now.replace(hour=REPORT_HOUR_UTC, minute=0, second=0, microsecond=0)
            if target <= now:
                target = target + timedelta(days=1)
            wait = (target - now).total_seconds()
            log.info("Следующий отчёт через %.0f сек", wait)
            await asyncio.sleep(wait)

            if admin_id is None:
                log.warning("Отчёт пропущен: admin_id не задан")
                continue

            text = "<b>📊 Отчёт за сутки</b>\n"
            try:
                if db is not None and hasattr(db, "get_daily_stats"):
                    stats = await db.get_daily_stats()
                    text += (
                        f"Пользователей: {stats.get('users', '—')}\n"
                        f"Решено загадок: {stats.get('solved', '—')}\n"
                        f"Дуэлей: {stats.get('duels', '—')}\n"
                        f"Дейликов: {stats.get('daily', '—')}"
                    )
                else:
                    text += "Статистика недоступна (нет db.get_daily_stats)."
            except Exception:
                log.exception("Не удалось получить статистику")
                text += "Ошибка получения статистики."

            try:
                await bot.send_message(admin_id, text, parse_mode="HTML")
                log.info("Отчёт админу отправлен")
            except Exception:
                log.exception("Не удалось отправить отчёт админу")
        except asyncio.CancelledError:
            log.info("Планировщик остановлен")
            raise
        except Exception:
            log.exception("Ошибка в планировщике, продолжаем через 1 час")
            await asyncio.sleep(3600)
