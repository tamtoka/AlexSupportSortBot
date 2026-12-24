import logging
import os
import re
import sqlite3
import time
from pathlib import Path

from dotenv import load_dotenv

from bot.http import APIError
from bot.telegram import Telegram
from database.messages import Messages
from llm.classifier import ClassificationError, Classifier


ROOT = Path(__file__).resolve().parents[1]
MAX_TEXT_LENGTH = 1500
LOGGER = logging.getLogger(__name__)


def handle(update, telegram, classifier, messages):
    message = update.get("message", {})
    chat = message.get("chat", {})
    sender = message.get("from", {})
    if chat.get("type") != "private" or not sender:
        return

    chat_id = chat["id"]
    user_id = sender["id"]
    text = message.get("text", "").strip()
    command = text.split(maxsplit=1)[0].split("@", 1)[0] if text.startswith("/") else None
    if command in ("/start", "/help"):
        telegram.send(
            chat_id,
            "Пришлите вымышленное обращение в поддержку. Я отправлю текст в OpenAI, "
            "выберу категорию и сохраню результат. Для учебной проверки используйте "
            "вымышленные обращения. Команда /history показывает последние 5 результатов.",
        )
        return
    if command == "/history":
        rows = messages.history(user_id)
        history = [
            f"{date[:16].replace('T', ' ')} UTC · {category} · {confidence:.0%}\n"
            f"{text[:160]}{'…' if len(text) > 160 else ''}"
            for text, category, confidence, date in rows
        ]
        telegram.send(chat_id, "\n\n".join(history) or "У вас пока нет классифицированных сообщений.")
        return
    if command:
        telegram.send(chat_id, "Доступные команды: /help и /history.")
        return
    if not text or len(text) > MAX_TEXT_LENGTH:
        telegram.send(chat_id, f"Пришлите текстовое сообщение длиной от 1 до {MAX_TEXT_LENGTH} символов.")
        return

    message_id = message["message_id"]
    saved = messages.get(chat_id, message_id)
    if saved is None:
        try:
            result = classifier.classify(text)
        except (APIError, ClassificationError) as exc:
            LOGGER.warning("%s", exc)
            telegram.send(chat_id, "Не удалось классифицировать сообщение. Попробуйте отправить его ещё раз.")
            return
        messages.save(chat_id, message_id, user_id, text, result)
        saved = (result.category, result.confidence)

    category, confidence = saved
    telegram.send(chat_id, f"Категория: {category}\nОценка модели: {confidence:.0%}")


def poll(telegram, classifier, messages):
    offset = 0
    retry_delay = 2
    while True:
        try:
            updates = telegram.updates(offset)
            retry_delay = 2
        except APIError as exc:
            if exc.status in (401, 404, 409):
                raise SystemExit(f"{exc}. Проверьте токен и убедитесь, что бот запущен в одном экземпляре.") from None
            LOGGER.warning("%s. Повтор через %s с.", exc, retry_delay)
            time.sleep(retry_delay)
            retry_delay = min(retry_delay * 2, 60)
            continue

        for update in updates:
            try:
                handle(update, telegram, classifier, messages)
            except APIError as exc:
                LOGGER.warning("%s. Повтор отправки при следующем опросе.", exc)
                time.sleep(2)
                break
            except sqlite3.Error:
                LOGGER.error("Ошибка SQLite. Повтор обработки при следующем опросе.")
                time.sleep(2)
                break
            offset = update["update_id"] + 1


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    load_dotenv(ROOT / ".env")
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token) or not key:
        raise SystemExit("Укажите токен Telegram и ключ OpenAI в .env или переменных окружения.")

    model = os.environ.get("OPENAI_MODEL", "").strip() or "gpt-6-luna"
    data_dir = Path(os.environ.get("STATE_DIRECTORY") or ROOT / "data")
    LOGGER.info("Запускаю опрос Telegram.")
    poll(Telegram(token), Classifier(key, model), Messages(data_dir / "messages.sqlite3"))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        LOGGER.info("Бот остановлен.")
