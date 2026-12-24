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

### Автоматическое обновление на Хельсинки

В VPS Хельсинки 1 vCPU и около 1 ГиБ памяти. Бот работает как лёгкая служба
systemd на Ubuntu 24.04. Он опрашивает Telegram исходящими запросами, поэтому
для бота не нужны отдельный домен и входящий порт. GitHub Actions проверяет
каждый push в `main`. Таймер на VPS примерно раз в минуту проверяет результат
workflow для текущего коммита `main` и устанавливает только успешно проверенный
коммит. VPS сам забирает код по HTTPS, ключ SSH в GitHub не требуется.

После первого ручного запуска из предыдущего раздела установите таймер из
корневого каталога исходников. Команды рассчитаны на первую установку.

```sh
sudo git init --bare /opt/message-classifier/source.git
sudo install -d /opt/message-classifier/releases /usr/local/libexec \
  /etc/systemd/system/message-classifier.service.d
sudo ln -s /opt/message-classifier /opt/message-classifier/current
sudo install -m 0644 deploy/update-release.py /usr/local/libexec/message-classifier-update.py
sudo install -m 0644 deploy/release-directory.conf \
  /etc/systemd/system/message-classifier.service.d/release-directory.conf
sudo install -m 0644 deploy/message-classifier-update.service \
  deploy/message-classifier-update.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now message-classifier-update.timer
sudo systemctl start message-classifier-update.service
```

После push откройте Actions → Release to Helsinki. После успешной проверки
сверьте SHA с именем каталога, покажите ответ на `/help` в Telegram и проверьте
состояние службы.

```sh
readlink -f /opt/message-classifier/current
sudo journalctl -u message-classifier-update.service -n 25 --no-pager
systemctl is-active message-classifier.service
```

Таймер сохраняет прежний выпуск и при сбое запуска возвращает его и ставит
обновления на паузу. Виртуальное окружение общее. Изменения в
`requirements.txt` требуют ручного обновления окружения и базового файла
`/opt/message-classifier/requirements.txt` после проверки совместимости.

### Откат и восстановление

Остановите таймер, дождитесь завершения активного обновления и укажите полный
SHA предыдущего рабочего выпуска. Для возврата к исходной установке используйте
`/opt/message-classifier` как каталог выпуска.

```sh
sudo touch /opt/message-classifier/deploy-paused
sudo systemctl stop message-classifier-update.timer
while systemctl is-active --quiet message-classifier-update.service || [ "$(systemctl is-active message-classifier-update.service)" = activating ]; do sleep 1; done
release=/opt/message-classifier/releases/ПОЛНЫЙ_SHA
test -f "$release/bot/__main__.py" &&
  sudo ln -s "$release" /opt/message-classifier/.rollback-next &&
  sudo mv -Tf /opt/message-classifier/.rollback-next /opt/message-classifier/current &&
  sudo systemctl restart message-classifier.service
```

Ответ `/help` подтверждает, что бот снова читает и отправляет сообщения.
После исправления в `main` удалите файл паузы и запустите таймер снова.

Перед резервным копированием SQLite остановите службу. Сохраните каталог
`/var/lib/private/message-classifier` целиком в закрытом хранилище, затем
запустите службу. Для восстановления остановите службу, верните копию этого
каталога с исходными правами и запустите службу снова. Проверьте `/history`
с тестового аккаунта. При переносе на новый VPS сначала установите службу
по инструкции выше и перенесите `/etc/message-classifier.env` отдельно
с правами `0600`. Токен, ключ OpenAI и базу не добавляйте в Git.
