# PrivAiTe

**Ваш агент читает `.env`-файлы, логи и вывод команд, и всё прочитанное уходит провайдеру LLM.** PrivAiTe — локальный прокси: он заменяет секреты и персональные данные в каждом запросе до того, как запрос покинет вашу машину, а в ответе возвращает их на место.

> **Это форк.** Он сделан на основе [crp4222/PrivAiTe](https://github.com/crp4222/PrivAiTe), но отличается от него: больше языков, национальные номера документов, нет списка моделей. [Чем отличается](https://github.com/danielabelski/PrivAiTe/blob/main/README.ru.md#об-этом-форке). Все команды установки на этой странице ставят форк.

English version: [README.md](https://github.com/danielabelski/PrivAiTe/blob/main/README.md). Этот файл — русская копия, оба меняются вместе.

```text
# your agent reads and sends:
OPENAI_API_KEY=sk-demo-fake000
DB_PASSWORD=demo-pass-4821
ADMIN_EMAIL=marie@example.com
# the provider receives:
OPENAI_API_KEY=<SECRET_PVT_1>
DB_PASSWORD=<SECRET_PVT_2>
ADMIN_EMAIL=<EMAIL_ADDRESS_PVT_1>
```

Это реальный вывод движка с конфигом из поставки, а не макет. В ответе каждый плейсхолдер снова становится настоящим значением, в том числе при стриминге, поэтому агент может пользоваться паролем, которого провайдер не видел. Насовсем маскируются только номера карт и коды CVV. Чтобы и секреты удалялись насовсем, задайте для `SECRET` метод `redact`, это [настройка по типу](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#entity-overrides-per-type-methods). Распознавание идёт локально и работает по принципу «насколько получится», без гарантий: [модель угроз](https://github.com/danielabelski/PrivAiTe/blob/main/README.ru.md#модель-угроз) говорит, что не покрыто.

По умолчанию PrivAiTe работает на двух путях. **Синхронный** за миллисекунды скрывает данные в каждом запросе по правилам, словарю имён и всему уже выученному. **Асинхронный** запускает в фоне собственную модель PrivAiTe, [`crp4222/privaite-pii-minilm`](https://huggingface.co/crp4222/privaite-pii-minilm), и через локальную базу учит первый путь новым именам, секретам и адресам. [Как это работает и чего стоит](https://github.com/danielabelski/PrivAiTe/blob/main/README.ru.md#об-этом-форке).

## Об этом форке

[danielabelski/PrivAiTe](https://github.com/danielabelski/PrivAiTe) — самостоятельный форк [crp4222/PrivAiTe](https://github.com/crp4222/PrivAiTe) на основе его версии 0.8.5. Главные языки — английский, испанский, русский и сербский, затем языки стран, где действуют GDPR и российский 152-ФЗ; вторая цель — низкая задержка для агентских CLI.

| Что добавляет форк | Как включить |
|---|---|
| **Личные номера по правилам**, рядом с названием или по контрольной цифре: SSN и ITIN (США), CURP, RFC, NSS и INE (Мексика), DNI, NIE и номер соцстрахования (Испания), ИНН и СНИЛС, сербский JMBG; паспорта и водительские права рядом со своим словом | включено сразу |
| **Дата рождения** рядом со словами «дата рождения» или такими же по-английски и по-испански; остальные даты остаются читаемыми | включено сразу |
| **Больше форматов секретов**: ключи DigitalOcean, SendGrid, Slack app, Yandex Cloud, Tavily, Groq и NVIDIA, временные ключи AWS, поля `passphrase`, 64 формата из Gitleaks | включено сразу |
| **Пароли вне полей**: в предложении (русский, английский, испанский) и в командах вроде `mysql -p`, `sshpass -p` и `curl -u` | включено сразу |
| **PIN и коды безопасности карт** сразу после своего слова (`PIN`, `пин-код`, `NIP`, `CVV`, `CVC`), на русском, английском и испанском; PIN возвращается в ответе, код карты маскируется насовсем, как её номер | включено сразу |
| **Номера устройств и автомобилей**: IMEI, ICCID и национальные форматы номерных знаков | включено сразу |
| **Нет списка моделей**: имя любой модели уходит вашему провайдеру или роутеру без изменений, а `GET /v1/models` возвращает его список | включено в конфиге OpenAI ниже; в других — [`model_name: "*"`](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#any-model-of-an-upstream-router) |
| **[Адреса](https://github.com/danielabelski/PrivAiTe/blob/main/docs/detection.md#street-addresses)**: улица с номером дома на английском, испанском, русском, немецком, французском и португальском | включены сразу |
| **Русские имена во всех падежах** | включены сразу |
| **Словарь имён**: 90 166 имён и фамилий Европы, США, России и Балкан; маскируются только полные имена, а не отдельные слова. Полному имени после обращения («Mr», «г-жа») и известному имени с незнакомой фамилией запись фамилии в словаре не нужна | включён сразу |
| **Распространение имён**: имя, найденное один раз, маскируется во всём запросе | `pii.propagate_names` |
| **Два пути**: правила отвечают сразу, а MiniLM в фоне изучает новые имена, секреты и адреса и записывает их в локальную базу | [включено сразу](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#adaptive-preset-the-default) |

Плейсхолдеры тоже выглядят иначе: здесь `<PERSON_PVT_1>`, в оригинале `<PERSON_1>`. Полный список — в [списке изменений](https://github.com/danielabelski/PrivAiTe/blob/main/CHANGELOG.md).

**Как всё работает по умолчанию: два пути и база обучения.**

| | Когда | Что делает |
|---|---|---|
| **Синхронный путь** | до отправки каждого запроса | Правила, словарь из 90 166 имён и всё уже выученное скрывают данные. Модель здесь не запускается, поэтому медиана — несколько миллисекунд |
| **Асинхронный путь** | после запроса, в отдельном процессе | Модель MiniLM от PrivAiTe изучает тот же текст и находит новые имена, секреты и адреса |
| **База обучения** | связывает оба пути | Хранит найденное моделью MiniLM в виде хешей с ключом, а не текстом. В следующем запросе такое значение будет скрыто |

Всё это включено без настроек: ключ, базу и зашифрованную очередь первый запуск создаёт сам. В режиме шлюза собственный промпт агента проходит те же два пути.

**Чем за это приходится платить.** Имя, секрет или адрес, которых нет ни в правилах, ни в словаре, могут дойти до провайдера, пока не выучены. Больше ничего не выучивается: даты (кроме подписанной даты рождения), одиночные имена, а также города и страны без улицы и номера дома не скрываются намеренно. Если найти больше с первого упоминания важнее скорости, задайте `preset: onnx` ([сравнение](https://github.com/danielabelski/PrivAiTe/blob/main/README.ru.md#бенчмарк)).

**Не смешивайте два проекта.** `pip install privaite`, `ghcr.io/crp4222/privaite`, `crp4222/privaite` на Docker Hub и страница в каталоге Open WebUI — это оригинал, без этих изменений. Форка нет ни на PyPI, ни на Docker Hub. С версии 0.9.0 нумерация у форка своя, поэтому одинаковый номер в двух проектах не означает одинаковый код. О проблемах форка пишите в [его Issues](https://github.com/danielabelski/PrivAiTe/issues).

**Теги образа:** `0.13.0` и `latest` — релизы для amd64 и arm64; `main` — последний коммит, только amd64. В них схема по умолчанию с двумя путями. Те же теги с `-full` (`0.13.0-full`, `latest-full`) содержат ещё и модели [других пресетов](https://github.com/danielabelski/PrivAiTe/blob/main/README.ru.md#другие-пресеты): те запускаются только из образа `-full`.

## Посмотреть в работе одной командой, без API-ключа

```bash
docker run --rm ghcr.io/danielabelski/privaite:0.13.0 python -m privaite verify
```

```text
  value                                          where                  direct   proxied
  Marie Dupont                                   message text             LEAK     clean
  marie.dupont@example.com                       tool-call argument       LEAK     clean
  4111 1111 1111 1111                            tool-call argument       LEAK     clean
  SERVICE_API_KEY=sk-demo-0000-not-a-real-key    tool output              LEAK     clean
RESULT: PASSED, every planted value was replaced before the request left.
```

Команда поднимает одноразового провайдера на 127.0.0.1, отправляет ему один и тот же запрос в формате агента напрямую и через PrivAiTe и печатает, что было в теле каждого запроса: каждое подложенное значение показывает `LEAK` при прямой отправке и `clean` через прокси. Около 30 секунд на CPU ноутбука после загрузки образа (около 1,5 ГБ на диске вместе с моделью распознавания). Команда проверяет и обучение: имя, которого нет ни в правилах, ни в словаре, должно скрыться, когда его выучит модель. Через pip `privaite verify` делает то же после установки ниже; первый запуск скачивает модель (около 120 МБ). Команда завершается с ненулевым кодом, если значение утекло: [docs/verify.md](https://github.com/danielabelski/PrivAiTe/blob/main/docs/verify.md).

## Быстрый старт

**Docker:** модель распознавания встроена в образ, поэтому он работает офлайн. `PRIVAITE_API_KEYS` — ключ, который ваш клиент отправляет в PrivAiTe (любое значение); `OPENAI_API_KEY` — ваш настоящий ключ провайдера, он остаётся в контейнере.
```bash
docker run -d -p 8400:8400 -v privaite-state:/state -e PRIVAITE_API_KEYS=change-me -e OPENAI_API_KEY=sk-... ghcr.io/danielabelski/privaite:0.13.0
```

Контейнер готов, когда `http://localhost:8400/ready` отвечает 200. В томе `privaite-state` лежат ключ и всё выученное: с ним они переживут обновление контейнера. Нужно около 1,5 ГБ памяти.

**pip** (Python 3.11–3.13): тот же прокси с тем же конфигом из поставки, он пересылает в OpenAI имя любой модели.
```bash
python -m pip install "privaite @ https://github.com/danielabelski/PrivAiTe/archive/refs/tags/v0.13.0.tar.gz"
curl -fsSLO https://raw.githubusercontent.com/danielabelski/PrivAiTe/v0.13.0/config/privaite.openai.yaml
OPENAI_API_KEY=sk-... PRIVAITE_API_KEYS=change-me python -m privaite --config privaite.openai.yaml
```

Первый запуск скачивает модель распознавания (около 120 МБ) и создаёт ключ и базу в `~/.privaite`. В Windows PowerShell используйте `curl.exe`, а ключи задайте перед последней командой: `$env:OPENAI_API_KEY="sk-..."; $env:PRIVAITE_API_KEYS="change-me"`.

**Подключение:** направьте любой OpenAI-совместимый клиент на `http://localhost:8400/v1` с ключом `change-me` (из Open WebUI в Docker: `http://host.docker.internal:8400/v1`). Для Ollama, Azure или другого провайдера [напишите свой конфиг](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md) и [подключите его в Docker](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#docker-with-a-custom-config). Примеры клиентов — в [`examples/`](https://github.com/danielabelski/PrivAiTe/tree/main/examples/).

## Другие пресеты

Схема по умолчанию с двумя путями не требует настройки. Если одни клиенты ходят к провайдеру, а другие через ваш собственный прокси, запустите её как [один обучающий процесс и два прокси](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#one-learner-two-proxies). Всё остальное включается одной строкой в конфиге, `pii.preset`:

| Пресет | Что делает вместо неё | Docker | pip |
|---|---|---|---|
| `onnx` | Большая модель проверяет каждый запрос до отправки. Находит больше с первого упоминания и умеет [блокировать типы](https://github.com/danielabelski/PrivAiTe/blob/main/docs/policy.md); медленнее, около 4 ГБ памяти, ничему не учится | образ `-full` | один раз скачать модели spaCy |
| `light` | Правила и spaCy, без собственной модели; около 2,5 ГБ памяти | образ `-full` | так же |
| `minilm` | MiniLM от PrivAiTe проверяет каждый запрос до отправки, ничему не учится; около 3 ГБ памяти | образ `-full` и `pii.detectors.minilm.backend: onnx_int8` | так же |
| `ultrafast` | То же на Apple Neural Engine, для агентских CLI на Mac | недоступен | только macOS, нужен [набор `ane`](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#privaite-minilm-model) |

Например, `onnx` в Docker:
```bash
curl -fsSL https://raw.githubusercontent.com/danielabelski/PrivAiTe/v0.13.0/config/privaite.openai.yaml | sed 's/preset: "adaptive"/preset: "onnx"/' > privaite.yaml
docker run -d -p 8400:8400 -e PRIVAITE_API_KEYS=change-me -e OPENAI_API_KEY=sk-... -v "$PWD/privaite.yaml:/app/config/privaite.yaml:ro" ghcr.io/danielabelski/privaite:0.13.0-full
```

Через pip возьмите тот же `privaite.yaml`, скачайте нужные ему модели spaCy и запустите:
```bash
python -m privaite download-models --config privaite.yaml
OPENAI_API_KEY=sk-... PRIVAITE_API_KEYS=change-me python -m privaite --config privaite.yaml
```

В Windows скачайте файл через `curl.exe -fsSLo privaite.yaml` и измените в нём строку `preset:` вручную. Сравнение: [бенчмарк](https://github.com/danielabelski/PrivAiTe#benchmark) и [распознавание](https://github.com/danielabelski/PrivAiTe/blob/main/docs/detection.md#presets).

## Claude Code и Codex

[![Комикс на английском: как установить PrivAiTe и работать через него с Claude Code, Codex и OpenCode](https://raw.githubusercontent.com/danielabelski/PrivAiTe/main/docs/comic/privaite-agents.png)](https://github.com/danielabelski/PrivAiTe/blob/main/docs/comic/privaite-agents.svg)

Режим шлюза (включается явно, по умолчанию выключен) говорит на родных протоколах агентских CLI. Он очищает каждый запрос, включая результаты инструментов и аргументы вызовов, передаёт собственную авторизацию CLI вышестоящему провайдеру без изменений и восстанавливает ответ.

Сохраните это как `privaite.yaml`:
```yaml
gateway:
  enabled: true
  anthropic:
    base_url: "https://api.anthropic.com/v1"
```

Запустите контейнер только на localhost, затем выполните `ANTHROPIC_BASE_URL=http://localhost:8400 claude` (PowerShell: `$env:ANTHROPIC_BASE_URL="http://localhost:8400"; claude`):
```bash
docker run -d -p 127.0.0.1:8400:8400 -v privaite-state:/state -e PRIVAITE_API_KEYS=change-me -v "$PWD/privaite.yaml:/app/config/privaite.yaml:ro" ghcr.io/danielabelski/privaite:0.13.0
```

OpenCode работает с API-ключами: [его настройка](https://github.com/danielabelski/PrivAiTe/blob/main/docs/gateway.md#opencode). Поддержка Codex в бете; настройка, сканируемая поверхность и ограничения — в [docs/gateway.md](https://github.com/danielabelski/PrivAiTe/blob/main/docs/gateway.md). В перехвате реальных сессий на репозитории с 24 подложенными значениями Claude Code при прямой работе отправил провайдеру 24 из 24, а Codex — 20 из 24. Через шлюз с пресетом `onnx` на маленьком примере не дошло ни одного, на большой сессии дошли 2 из 24; пресет по умолчанию, `adaptive`, там не измеряли: [замер](https://github.com/danielabelski/PrivAiTe/blob/main/docs/agent-leak-measurement.md).

- **Измерено, а не обещано.** Эти цифры не доказывают отсутствие утечек на произвольном трафике агентов.
- **Защищается исходящий трафик, а не агент.** CLI хранит настоящие значения в своём контексте и локальных журналах.
- **Собственный промпт агента тоже сканируется.** Claude Code кладёт ваш `CLAUDE.md` в поле `system`, Codex использует `instructions`; оба скрываются как обычное сообщение. Определения инструментов не сканируются. `gateway.scrub_system: false` это отключает; с другими пресетами сканирование выключено, пока вы не зададите `true`.
- **Маршруты шлюза открыты.** Они принимают запрос без значения из `PRIVAITE_API_KEYS`, а сервер по умолчанию слушает `0.0.0.0` без ограничения частоты: привяжите его к localhost или не открывайте порт в недоверенные сети.

## Что он делает

- **Читает внутри JSON.** Аргументы вызовов инструментов разбираются и очищаются по значениям; результаты инструментов и текстовые части мультимодальных сообщений сканируются как любое сообщение.
- **Восстанавливает ответ, включая стриминг**, в тексте, вызовах инструментов и рассуждениях.
- **Закрывается при ошибке и работает локально.** Если распознавание падает, запрос блокируется, а не пересылается. Распознавание идёт на вашей машине без телеметрии: страница [исходящих соединений](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md#outbound-connections) перечисляет, что пытались отправить зависимости и как это отключено.

## Бенчмарк

**Персональные данные и пароли, режим по умолчанию.** Здесь только то, что указывает на человека: даты, одиночные имена, номера счетов и судебных дел не считаются, потому что режим по умолчанию намеренно их не скрывает.

| Что | В тесте | С первого упоминания | После обучения | `minilm` перед каждым запросом |
|---|---|---|---|---|
| Полные имена | 385 | 82% | **97%** | 95% |
| Почта и телефоны | 19 | 95% | 95% | 100% |
| Личные документы (SSN, ITIN, паспорт, водительские права) | 40 | 78% | 78% | 95% |
| Пароли | 6 | 33% | 83% | 83% |
| **Всего** | 450 | **82%** | **95%** | 95% |

Доля значений, скрытых полностью, на трёх корпусах, описанных ниже. Подписи документов и правило для имён после обращения («Mr», «Dr.») добавлены после просмотра этого теста, а большинство обращений стоит в его судебных решениях, поэтому на других текстах ждите меньше: на четырёх других корпусах с первого упоминания скрывается от 24% до 71% полных имён. Шести паролей слишком мало для выводов; из 55 размеченных паролей и ключей API в четырёх корпусах (включая эти шесть) правила скрывают с первого упоминания 37. PIN и коды карт посчитаны отдельно: правила скрывают 28 из 38 размеченных в двух из этих корпусов, по формулировкам которых правило и писалось, а выучить остальные модель не может.

**Те же данные в сравнении с другими инструментами.** В каждой строке одни и те же 450 значений.

| Решение | Скрыто персональных данных и паролей | Точность | Задержка (медиана) |
|---|---|---|---|
| `adaptive` (по умолчанию) | 82% с первого упоминания, 95% после обучения\*\* | **95,1%** | **6 мс**\*\* |
| `minilm` (та же модель перед каждым запросом) | **95%** | 83,5% | 88 мс |
| `ultrafast` (то же, Neural Engine) | 90% | 85,4% | 17 мс |
| `onnx` (включается явно) | **95%** | 66,5% | 196 мс |
| `light` | 76% | 64,1% | 60 мс |
| Guardrail Presidio в LiteLLM\* | 87% | 73,6% | 60 мс |
| LLM Guard (Anonymize) | 71% | 51,9% | 256 мс |

Значения взяты из 3 корпусов [privaite-bench](https://github.com/crp4222/privaite-bench), на которых модель PrivAiTe не обучалась: 627 англоязычных документов, размеченных их авторами, — TAB (127 судебных решений), PIILO (200 студенческих эссе) и Privy (300 синтетических API-запросов). Значение засчитывается, только если скрыт каждый его символ. **Точность** — доля замаскированных символов, принадлежащих любой размеченной сущности, на TAB и Privy (PIILO размечает лишь часть своих персональных данных). **Задержка** — на документ на Apple M1 Pro, на CPU, кроме `ultrafast`. \*Распознавание у него от Presidio: строка — Presidio 2.2.364 сам по себе, в процессе, без HTTP-перехода guardrail; аргументы вызовов инструментов этот guardrail не читает ([измерено](https://github.com/danielabelski/PrivAiTe/blob/main/docs/comparison.md#the-tool-call-gap-measured)). \*\*Измерено на другой машине (ПК с Windows), поэтому задержку можно сравнивать лишь примерно. «После обучения» — расчётная оценка для повторно отправленного текста, когда модель его уже изучила.

Строка `adaptive` — версия 0.13.0; остальные посчитаны по опубликованным прогонам privaite-bench (PrivAiTe 0.8.5). Все 8 корпусов, 25 систем и все размеченные типы, включая те, что режим по умолчанию оставляет открытыми: [RESULTS.md](https://github.com/crp4222/privaite-bench/blob/main/RESULTS.md). Подробности о модели, включая ложные срабатывания на коде: [распознавание](https://github.com/danielabelski/PrivAiTe/blob/main/docs/detection.md#privaite-minilm).

## Интеграции

- **Фильтр Open WebUI** ([настройка](https://github.com/danielabelski/PrivAiTe/blob/main/integrations/openwebui/README.md)): движок внутри процесса, без отдельного прокси. Open WebUI отправляет запросы заголовков, тегов и продолжений без фильтров, поэтому с облачной моделью используйте отдельный прокси: он видит и эти запросы.
- **Guardrail для LiteLLM** ([настройка](https://github.com/danielabelski/PrivAiTe/blob/main/integrations/litellm/README.md)): собственный guardrail для команд, уже работающих через прокси LiteLLM. Он анонимизирует запросы и восстанавливает ответы на лету, включая аргументы вызовов инструментов, которые встроенный guardrail Presidio в LiteLLM не сканирует.

## Модель угроз

PrivAiTe делает **локальную псевдонимизацию**, а не анонимизацию: соответствие настоящих значений плейсхолдерам живёт в памяти на время запроса. Пресет по умолчанию также хранит на диске хеши выученных значений с ключом и зашифрованную очередь запросов, ожидающих изучения; ключ лежит в той же папке, поэтому защитите её. Опциональное локальное хранилище сохраняет зашифрованные соответствия до 7 дней. Он защищает от того, что провайдер сохранит, использует для обучения или залогирует ваши исходные значения: для всего, что нашёл детектор, провайдер получает плейсхолдеры — в тексте сообщений, аргументах вызовов инструментов и текстовых частях мультимодальных сообщений. Он не защищает от:

- **Пропущенных распознаваний.** Распознавание статистическое; значение, которое оно не узнало, доходит до провайдера (см. [бенчмарк](https://github.com/danielabelski/PrivAiTe/blob/main/README.ru.md#бенчмарк)).
- **Неизвестных форматов секретов:** незнакомые имена полей, закодированные или разбитые значения, голые значения без контекста поля, например PIN или код карты отдельным аргументом инструмента.
- **Повторной идентификации.** Окружающий текст может оставаться узнаваемым («генеральный директор `<ORG_PVT_1>`, ушедший в отставку в марте»), а провайдер может сопоставлять запросы внутри сессии.
- **Скомпрометированной локальной машины.** Соответствие и исходный текст лежат в локальной памяти.
- **Модели, выдумавшей значение** вместо копирования плейсхолдера: тогда восстанавливать нечего.
- **Самого агента в режиме шлюза.** CLI хранит настоящие значения у себя, а определения его инструментов пересылаются без сканирования.

Для GDPR или HIPAA рассматривайте это как псевдонимизацию плюс минимизацию передачи; контролёром данных остаётесь вы. Полная версия, включая то, что необязательный кэш распознавания держит в памяти: [docs/threat-model.md](https://github.com/danielabelski/PrivAiTe/blob/main/docs/threat-model.md).

## Документация

- **Пресеты:** схема по умолчанию и [другие пресеты](https://github.com/danielabelski/PrivAiTe/blob/main/README.ru.md#другие-пресеты), с замерами. [Пресеты](https://github.com/danielabelski/PrivAiTe/blob/main/docs/detection.md#presets)
- **Свои типы и жёсткие блокировки:** регулярные `custom_patterns`, `allow_list` для строк, которые только похожи на персональные данные, судьба каждого типа и `block_entities` для того, что не должно уйти никогда. [Ваша политика, ваши типы](https://github.com/danielabelski/PrivAiTe/blob/main/docs/policy.md)
- **Что сканируется, а что нет:** точные поля запроса. [Справочник API](https://github.com/danielabelski/PrivAiTe/blob/main/docs/api.md#what-gets-anonymized)
- **Всё остальное:** [распознавание](https://github.com/danielabelski/PrivAiTe/blob/main/docs/detection.md), [конфигурация](https://github.com/danielabelski/PrivAiTe/blob/main/docs/configuration.md), [очистка персональных данных перед вызовом LLM](https://github.com/danielabelski/PrivAiTe/blob/main/docs/redact-pii-before-llm.md), [список изменений](https://github.com/danielabelski/PrivAiTe/blob/main/CHANGELOG.md). Документация на английском. Для разработки: склонируйте репозиторий, затем следуйте [CONTRIBUTING.md](https://github.com/danielabelski/PrivAiTe/blob/main/CONTRIBUTING.md).

## Лицензия

BSD 3-Clause, как и у [оригинального проекта](https://github.com/crp4222/PrivAiTe), авторы которого написали большую часть этого кода. См. [LICENSE](https://github.com/danielabelski/PrivAiTe/blob/main/LICENSE).
