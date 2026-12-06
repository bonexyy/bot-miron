import asyncio
import logging
import random
from gigachat import GigaChat
from config import GIGACHAT_CREDENTIALS, GIGACHAT_MODEL
# Импортируем ваши родные функции из database.py
from database import init_db, add_riddle 

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("generator.log", encoding="utf-8"), # Лог в файл
        logging.StreamHandler() # Лог в консоль
    ]
)
log = logging.getLogger(__name__)

# Темы и стили для разнообразия
TOPICS = [
    "Логика", "Математика", "Философия", "Физика", "Химия", 
    "История", "Литература", "Космос", "Природа", "Животные", 
    "Технологии", "IT", "Детектив", "Парадоксы", "Шарады", 
    "Ребусы", "Игра слов", "Анаграммы", "Омонимы", 
    "Фразеологизмы", "Смекалка", "Головоломки", "Загадки на ночь"
]

STYLES = [
    "в стихах", "в прозе", "короткая и емкая", "длинная и запутанная",
    "с подвохом", "на основе исторических фактов", "научная",
    "детская", "в стиле детектива", "абсурдная"
]

PROMPT_TEMPLATE = """Придумай ОДНУ очень сложную и уникальную загадку на русском языке.
Тема: {topic}
Стиль: {style}

Требования:
1. Она должна быть логически решаемой.
2. Она не должна быть широко известной.
3. Верни ответ СТРОГО в таком формате, без лишних слов:
ВОПРОС: <текст загадки>
ОТВЕТ: <одно слово или короткая фраза>
"""

async def generate_forever():
    log.info("Инициализация базы данных...")
    await init_db() # Ваша функция создания таблиц

    log.info("Подключение к GigaChat...")
    # verify_ssl_certs=False отключает предупреждения сертификатов на Windows
    async with GigaChat(credentials=GIGACHAT_CREDENTIALS, model=GIGACHAT_MODEL, verify_ssl_certs=False) as client:
        log.info("🚀 Генератор запущен! Можно идти пить чай. Для остановки нажмите Ctrl+C.")
        
        while True:
            topic = random.choice(TOPICS)
            style = random.choice(STYLES)
            prompt = PROMPT_TEMPLATE.format(topic=topic, style=style)
            
            log.info(f"Генерирую загадку: {topic} ({style})...")
            
            try:
                response = await client.achat(prompt)
                text = response.choices[0].message.content
                
                # Парсим ответ
                question = None
                answer = None
                for line in text.split('\n'):
                    line = line.strip()
                    if line.startswith("ВОПРОС:"):
                        question = line.replace("ВОПРОС:", "").strip()
                    elif line.startswith("ОТВЕТ:"):
                        answer = line.replace("ОТВЕТ:", "").strip()
                
                if question and answer:
                    # Вызываем вашу функцию добавления
                    try:
                        # В вашем database.py статус зависит от MODERATION_MODE.
                        # Если хотите сразу одобрять, убедитесь, что в .env стоит MODERATION_MODE=false
                        await add_riddle(
                            text=question,
                            answer=answer,
                            category=topic,
                            # source="GigaChat" # Если ваша функция принимает source, раскомментируйте
                        )
                        log.info(f"✅ Успешно добавлена: {question[:50]}...")
                    except Exception as db_err:
                        # Если сработал уникальный индекс хэша (дубликат)
                        log.warning(f"⚠️ Не добавлено (возможно, дубликат): {db_err}")
                else:
                    log.warning(f"⚠️ GigaChat вернул неверный формат: {text[:50]}...")
            
            except Exception as e:
                log.error(f"❌ Ошибка GigaChat или сети: {e}")
            
            # Пауза 15 секунд между запросами, чтобы не превысить лимиты API
            await asyncio.sleep(15)

if __name__ == "__main__":
    try:
        asyncio.run(generate_forever())
    except KeyboardInterrupt:
        log.info("Генератор остановлен вручную (Ctrl+C).")