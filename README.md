# Классификация обращений в поддержку

Учебный Telegram-бот относит сообщение к одной из четырёх категорий через OpenAI API. Команда `/history` показывает пять последних результатов отправителя. Бот работает в личных чатах. Для демонстрации используйте вымышленные обращения, поскольку исходный текст сохраняется в SQLite и передаётся в OpenAI.

| Категория | Пример |
|---|---|
| `payment` | Не могу оплатить заказ |
| `technical` | Приложение зависает при входе |
| `refund` | Хочу вернуть деньги за подписку |
| `other` | Есть ли у вас семейный тариф? |

## Запуск на Windows

Нужны Python 3.12 или новее, токен от [BotFather](https://t.me/BotFather) и [ключ OpenAI API](https://platform.openai.com/api-keys). Запустите команды из папки проекта.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Заполните `TELEGRAM_BOT_TOKEN` и `OPENAI_API_KEY` в локальном `.env`. Параметр `OPENAI_MODEL` задаёт модель, которая должна поддерживать Structured Outputs. Затем запустите бота.

```powershell
.\.venv\Scripts\python.exe -m bot
```

Для одного токена запускайте один экземпляр бота. Бот получает сообщения исходящими запросами к Telegram. Входящий порт и домен не требуются.

## Пример классификации

Короткий фрагмент промпта из [prompts/classify.txt](prompts/classify.txt).

> Ты классифицируешь сообщения клиентов службы поддержки. Выбери одну категорию по основной просьбе клиента.
>
> Верни только JSON с полями category и confidence. confidence — твоя оценка от 0 до 1.

Полный промпт описывает четыре категории: `payment`, `technical`, `refund` и `other`. Текст клиента «Не могу оплатить заказ» передаётся отдельно. При контрольном запросе GPT‑6 Luna вернула следующий результат.

```json
{"category": "payment", "confidence": 0.99}
```

`confidence` — оценка модели. Фактическое число может отличаться. После успешной классификации `/history` покажет дату UTC, категорию, оценку и фрагмент сообщения. При сбое API или некорректном ответе бот предлагает отправить текст ещё раз. Неуспешная попытка в историю не попадает.

## Структура

- `bot/` получает обновления Telegram, обрабатывает команды и отправляет ответы.
- `llm/` вызывает OpenAI Responses API и проверяет JSON.
- `database/` ведёт таблицу `messages` и ограничивает историю записями текущего пользователя.
- `prompts/` содержит инструкции для модели.
- `deploy/` содержит юнит systemd для Хельсинки.

## Запуск на VPS

Скопируйте исходники без `.env`, `.venv` и `data` в `/opt/message-classifier`. Код и виртуальное окружение должны быть доступны на чтение службе systemd.

```sh
cd /opt/message-classifier
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
sudoedit /etc/message-classifier.env
sudo chmod 600 /etc/message-classifier.env
sudo install -m 0644 deploy/message-classifier.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now message-classifier.service
sudo journalctl -u message-classifier.service -n 30 --no-pager
```

Файл `/etc/message-classifier.env` должен содержать те же переменные, что и `.env.example`. Служба хранит базу в каталоге состояния systemd `message-classifier`. После запуска отправьте боту тестовый текст, затем `/history`.
