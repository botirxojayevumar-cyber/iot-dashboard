# AI-Assisted Development of a Real-Time IoT Monitoring Dashboard

Real-time веб-дашборд (Flask + paho-mqtt) для данных Arduino UNO R4 WiFi, разработанный
с помощью RAG-агента для генерации кода, с тестами, Docker и Jenkins CI/CD.

![dashboard](docs/dashboard_screenshot.png)

## Структура проекта

```
iot-dashboard/
├── app.py                      # точка входа (python app.py)
├── dashboard/
│   ├── config.py               # брокер, топики, единицы измерения (через env-переменные)
│   ├── processing.py           # разбор MQTT-payload, проверка топиков
│   ├── store.py                # потокобезопасное хранилище (threading.Lock)
│   ├── mqtt_client.py          # MQTT-подписчик в фоновом потоке, авто-переподключение
│   ├── web.py                  # Flask: HTML-страница + JSON API
│   ├── templates/index.html
│   └── static/dashboard.js, style.css   # обновление раз в секунду без перезагрузки
├── tests/                      # 53 unit-теста pytest (без брокера и Arduino)
├── tools/
│   ├── mqtt_investigate.py     # Task 1: исследование топиков + отчёт
│   └── simulator.py            # имитатор Arduino для демо без железа
├── agent/
│   ├── agent.py                # Task 2-3: RAG Coding Agent
│   ├── knowledge_base/*.md     # база знаний RAG (7 документов)
│   └── prompts/*.md            # промпты разработки
├── docs/TASK1_MQTT_REPORT.md
├── requirements.txt, requirements-dev.txt
├── Dockerfile, .dockerignore, docker-compose.yml
└── Jenkinsfile                 # Task 7
```

## Быстрый старт

Один клик: **Windows** — `start_demo.bat`, **macOS/Linux** — `./start_demo.sh` (порт 5050: на Mac порт 5000 занят AirPlay)
(создаёт venv, ставит зависимости, запускает тесты, RAG-поиск и дашборд, открывает браузер).
Для своего брокера: `start_demo.bat localhost`.

Вручную:

```bash
pip install -r requirements-dev.txt
python -m pytest -v                       # тесты
python app.py                             # http://localhost:5000  (брокер 192.168.232.253)
MQTT_HOST=localhost python app.py         # другой брокер
```

Демо без Arduino (поднимает Mosquitto + имитатор + дашборд на http://localhost:5050):

```bash
docker compose --profile demo up --build
```

(в этом режиме задайте `MQTT_HOST=broker`, например `MQTT_HOST=broker docker compose --profile demo up --build`).

---

## Task 1 — исследование MQTT

```bash
python tools/mqtt_investigate.py --host 192.168.232.253 --seconds 60 --all
```

Скрипт подписывается на 5 топиков (и `arduino/#` с `--all`), выводит каждое сообщение,
а затем записывает `docs/TASK1_MQTT_REPORT.md`: формат payload, пример, поля, типы данных,
min/max, частота отправки, предполагаемые единицы. **Запустить нужно в сети лаборатории** —
брокер доступен только там.

## Task 2 — RAG-база знаний

`agent/knowledge_base/` содержит документацию по всем требуемым темам:

| Файл | Тема |
|---|---|
| 01_mqtt_python_paho.md | MQTT в Python (paho-mqtt 2.x), переподключение, Modulino |
| 02_flask_web_apps.md | Flask, application factory, JSON API, test client |
| 03_json_processing.md | обработка JSON, валидация недоверенных данных |
| 04_concurrency_thread_safety.md | потоки, Lock, GIL, потокобезопасность |
| 05_realtime_web_visualization.md | polling/SSE/WebSocket, fetch, canvas-графики |
| 06_automated_testing_pytest.md | pytest, фикстуры, тестирование без железа |
| 07_docker_jenkins.md | Dockerfile, Jenkins pipeline |

Кроме того, `build-kb --download` скачивает официальную документацию (paho, Flask, Python
json/threading, MDN fetch/SSE, pytest) — список URL в `CONFIG["kb_sources"]`.

```bash
python agent/agent.py build-kb --download      # пересобрать индекс
python agent/agent.py search "reconnect after broker connection lost"
python agent/agent.py search "thread safe shared dictionary lock"
python agent/agent.py search "flask test client json response"
```

**Как работает RAG:** документы режутся на фрагменты (~900 символов с перекрытием 150),
для каждого строится TF-IDF-вектор, индекс сохраняется в `agent/rag_index.json`. При запросе
вектор запроса сравнивается с фрагментами по косинусному сходству, top-5 фрагментов
вставляются в промпт LLM вместе с текущими файлами проекта и задачей. Так модель
опирается на актуальную документацию (например, на API paho-mqtt **2.x**, который
отличается от 1.x), а не только на свои обучающие данные.

> Если в вашем курсе был свой `agent.py` (например, с ChromaDB/эмбеддингами), перенесите
> в него блок `CONFIG`, папку `knowledge_base/` и функции `develop` / `run_tests` / `publish` —
> логика та же.

## Task 3 — конфигурация агента

Всё настраивается в словаре `CONFIG` в начале `agent/agent.py`:

| Требование | Где |
|---|---|
| Исходные файлы приложения | `app_files`, `writable_dirs`, `writable_root_files` (запись вне них запрещена) |
| Параметры MQTT-брокера | `mqtt` (host, port, topics) |
| Промпты разработки | `system_prompt` + `agent/prompts/*.md` |
| Зависимости | `dependencies` |
| Команды тестирования | `test_commands` (compileall + pytest), `test_env` (`MQTT_ENABLED=0`) |
| Публикация в Git | `git` (remote, branch, префикс коммита, `require_approval`) |

LLM выбирается переменными окружения:

```bash
export AGENT_PROVIDER=ollama   AGENT_MODEL=qwen2.5-coder:7b   # локально, по умолчанию
export AGENT_PROVIDER=anthropic ANTHROPIC_API_KEY=...
export AGENT_PROVIDER=openai    OPENAI_API_KEY=...
```

Цикл `develop`: **RAG-поиск → генерация кода → запись файлов → compileall + pytest →
при ошибке вывод тестов отправляется обратно LLM (до 3 исправлений) → показ изменений →
вопрос человеку `Approve publication to GitHub? [y/N]` → git commit + push.**
Без «y» ничего не публикуется; при падающих тестах публикация заблокирована.

## Task 4 — приложение

```bash
python agent/agent.py develop --prompt-file agent/prompts/01_develop_dashboard.md
```

| Требование | Реализация |
|---|---|
| Подключение к брокеру | `MqttWorker.start()` — `connect_async` + `loop_start` (не блокирует запуск) |
| Подписка на 5 топиков | `on_connect` → `client.subscribe([...])` — повторяется после каждого переподключения |
| Обработка данных | `processing.parse_payload`: JSON-объект (вложенный → `accel.x`), число, `key=value` |
| Отображение в реальном времени | `dashboard.js` опрашивает `/api/sensors` раз в секунду, графики на canvas |
| Без перезагрузки страницы | `fetch()` + обновление DOM |
| Статус MQTT | `/api/status`, индикатор connected / reconnecting / error, счётчик переподключений |
| Некорректные сообщения | `MalformedPayloadError` ловится, считается, логируется; поток MQTT не падает |
| Восстановление соединения | paho авто-reconnect, `reconnect_delay_set(1, 30)`; проверено остановкой брокера |
| Работа без данных | карточки показывают «Waiting for data…», `/health` всегда 200 |

JSON API: `GET /health`, `/api/status`, `/api/sensors`, `/api/sensors/<name>`,
`/api/history/<name>?limit=N`.

Потоки: paho вызывает `on_message` в своём сетевом потоке, Flask обслуживает запросы в
других потоках; `SensorStore` защищает данные одним `threading.Lock` и отдаёт копии.

## Task 5 — тесты

```bash
python -m pytest -v
```

| Требование | Тесты |
|---|---|
| Обработка payload | `test_processing.py` (JSON, вложенный JSON, числа, key=value, bool) |
| Хранение и получение данных | `test_store.py` (история, лимит, устаревание, копии, многопоточность 8×500) |
| Некорректные сообщения | 11 вариантов: пусто, `null`, `{}`, массив, битый JSON, не-UTF-8, NaN, >4 КБ… |
| Неподдерживаемые топики | `test_unsupported_topics_rejected`, `test_unsupported_topic_is_ignored` |
| Доступность Flask | `test_dashboard_page_available`, `test_health`, статика |
| JSON API | `test_web.py` (все эндпоинты, 404 в JSON) |
| MQTT без брокера | `test_mqtt_client.py` — фейковый paho-клиент, connect/disconnect/reconnect |

Тесты не используют брокер и Arduino: `MQTT_ENABLED=0`, фейковый клиент через
`client_factory`, фейковые часы через `clock`.

## Task 6 — GitHub и Docker

Репозиторий проекта: https://github.com/botirxojayevumar-cyber/iot-dashboard

```bash
docker build -t iot-dashboard .
docker run -d -p 5050:5000 -e MQTT_HOST=192.168.232.253 iot-dashboard
```

Образ: `python:3.12-slim`, непривилегированный пользователь, `HEALTHCHECK` на `/health`.
Новый репозиторий:

```bash
git init -b main && git add . && git commit -m "IoT dashboard"
git remote add origin https://github.com/<user>/iot-dashboard.git
git push -u origin main
```

## Task 7 — Jenkins

**Готовый Jenkins в Docker** (плагины, пользователь и задача создаются автоматически, без мастера настройки):

```bash
cd jenkins
./start_jenkins.sh https://github.com/<user>/iot-dashboard.git                       # в лаборатории
./start_jenkins.sh https://github.com/<user>/iot-dashboard.git host.docker.internal  # дома, свой брокер
```

Jenkins: http://localhost:8080 (admin / admin). Задача `iot-dashboard` уже создана.

| Файл | Назначение |
|---|---|
| `jenkins/Dockerfile` | образ Jenkins LTS + Docker CLI + плагины |
| `jenkins/plugins.txt` | pipeline, git, junit, job-dsl, configuration-as-code, stage view |
| `jenkins/casc.yaml` | Configuration as Code: админ, глобальные переменные, pipeline-задача из SCM с `pollSCM` |
| `jenkins/start_jenkins.sh` | сборка и запуск; `JENKINS_HOME` монтируется по тому же пути, чтобы `docker run -v $WORKSPACE:/src` работал |

Этапы `Jenkinsfile`: **Checkout → Validate Python syntax (compileall) → Automated tests
(pytest в контейнере python:3.12-slim, JUnit-отчёт) → Build Docker image → Deploy
(контейнер `iot-dashboard`, порт 5080) → Verify (`curl /health`, `/`, `/api/status`)**.
Новые коммиты обнаруживаются автоматически через `pollSCM('H/2 * * * *')` (каждые 2 минуты).

Вручную (свой Jenkins): New Item → Pipeline → Pipeline script from SCM → Git → URL, ветка `*/main`,
Script Path `Jenkinsfile`; на агенте нужны `docker`, `curl`, `git`.

## Task 8 — сценарий демонстрации

1. `python tools/mqtt_investigate.py --seconds 30` — показать реальные данные Arduino.
2. `python agent/agent.py build-kb` и `python agent/agent.py search "paho reconnect"` — RAG.
3. `python agent/agent.py develop --prompt-file agent/prompts/02_add_alerts.md` — агент
   генерирует код, запускает тесты, исправляет ошибки, спрашивает подтверждение, пушит.
4. Jenkins автоматически видит коммит → тесты → сборка → деплой → проверка.
5. Открыть `http://localhost:5080/` — живые данные; покрутить knob / нажать кнопки;
   выключить Wi-Fi Arduino/брокер — статус «reconnecting», после восстановления — снова «connected».
