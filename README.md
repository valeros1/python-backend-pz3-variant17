# Практическая работа №3 — вариант 17

HTTP API принимает задачи преобразования GIF в WebM и сохраняет их в SQLite.
Отдельный процесс `src.worker` периодически читает ожидающие задачи,
последовательно запускает консольную утилиту `src.converter` и сохраняет
результат в таблице `responses`. API возвращает созданную `Query` сразу
после записи в базу.

## Установка

Нужен Python 3.13. Из корня проекта:

```bash
make install
make test
make lint
make coverage
```

`make test` проверяет конвертер, SQLite-модель, HTTP API, SSE-клиент и
отдельный worker. `make coverage` выводит отчёт по ветвям кода `src` и
завершается ошибкой, если покрытие меньше 100%. Входные GIF создаются кодом;
бинарные файлы в Git не хранятся.

## Настройки

Без личного файла настроек используется `config.example.json`. Чтобы
изменить значения, скопируйте его в `config.json`. Этот файл исключён
из Git.

| Поле | Назначение |
| --- | --- |
| `username`, `password` | Учётные данные HTTP Basic |
| `database` | Путь к общему файлу SQLite для сервера и worker |
| `poll_interval` | Интервал N в секундах при отсутствии задач |
| `test_mode` | Если `true`, worker сохраняет ответ `test` без запуска FFmpeg |

Для преобразования файлов `test_mode` должен быть `false`.

## Запуск двух примеров

Сначала подготовьте GIF и запустите HTTP-сервер:

```bash
make examples
make run
```

В другом терминале отправьте два GIF. В ответе у каждой Query будет
`executing=0`, а список Response пока пуст:

```bash
.venv/bin/python -m examples.worker_demo submit
```

В третьем терминале запустите отдельный процесс, который обработает
ожидающие задачи и запишет этапы работы в стандартный вывод:

```bash
make worker
```

Когда в журнале worker появятся две строки `Response сохранена`, во
втором терминале получите WebM-файлы:

```bash
.venv/bin/python -m examples.worker_demo results
```

Файлы появятся в `build/examples/worker-two_frames.webm` и
`build/examples/worker-eight_frames.webm`. Остановите непрерывный worker
клавишами `Ctrl+C`. Для одного прохода без ожидания можно использовать
`make worker-once`.

## Асинхронный клиент и SSE

Запустите сервер командой `make run`. В другом терминале отправьте GIF:

```bash
.venv/bin/python -m examples.async_demo build/examples/two_frames.gif
```

Можно указать путь к своему GIF. Пример создаст `Query` и будет ждать
события SSE. Чтобы увидеть `SSE: pending`, запустите worker в третьем
терминале после отправки файла:

```bash
make worker
```

После события `SSE: done` клиент получит `Response` и запишет видео в
`build/examples/async-two_frames.webm`. Для своего GIF имя результата
строится из имени входного файла. SSE сообщает состояние задачи по одному
открытому HTTP-соединению; преобразование выполняет тот же worker.

## Устройство

| Файл | Назначение |
| --- | --- |
| `src/server.py` | HTTP-маршруты; `POST /api/submit-query` только сохраняет Query |
| `src/model.py` | Типы записей Member, Query, Response и ReportRow |
| `src/sqlite_model.py` | Таблицы `members`, `queries`, `responses` и операции с ними |
| `src/worker.py` | Опрос базы, запуск конвертера, сохранение результата, журнал stdout |
| `src/converter.py` | Чтение GIF из stdin и вывод WebM в stdout через FFmpeg |
| `src/client.py` | Методы Python-клиента для существующего XML API |
| `examples/async_demo.py` | Ожидание результата через SSE и сохранение WebM |
| `tests/` | Интеграционные проверки и другие сценарии покрытия ветвей |
| `src/config.py` | Загрузка и проверка настроек |
| `examples/worker_demo.py` | Отправка двух GIF и сохранение двух WebM |

Незавершённая Query не имеет записи Response. Worker помечает выполняемую
задачу `executing=1`; после сохранения Response поле становится `0`.
Если worker перезапустить, он снова найдёт задачи без Response.
