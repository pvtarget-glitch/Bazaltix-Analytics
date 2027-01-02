<img src="assets/logo.svg" alt="Bazaltix Analytics" width="72" height="72">

# Bazaltix Analytics

**0.5.0** · [English](#english) · [Roadmap](ROADMAP.md) · [MIT](LICENSE) · `#EC4899`

Локальная аналитика для нескольких сайтов в одном контейнере. Сравнивайте рекламные кампании по доле визитов с заявкой. Счётчик работает без cookies, внешних CDN и аккаунтов в облаке. Панель на русском языке.

![Обзор сайта с демонстрационными данными](assets/preview.png)

## Центр уведомлений Hub

Лента показывает одно событие на сайт, если вчера достигнута последняя настроенная цель, и отдельно сообщает о росте или падении посещаемости хотя бы вдвое. Сравнение идёт с семью предыдущими днями при среднем от 10 визитов и наличии данных за первый день периода. Нужен срок хранения не менее девяти дней. Границы дня по UTC. После полуночи сводка меняется. Адреса и идентификаторы посетителей остаются в Analytics.

Для подключения настройте [единый вход Hub 0.20.0](https://github.com/pvtarget-glitch/Bazaltix-Hub/blob/main/SSO.md) и назначьте локальный аккаунт. Приложение работает самостоятельно без Hub и Notify.

## Установка на Linux

Понадобятся Git, OpenSSL, Docker Engine с Compose v2.

```bash
git clone https://github.com/pvtarget-glitch/Bazaltix-Analytics.git
cd Bazaltix-Analytics
./setup.sh
```

Откройте [127.0.0.1:8130](http://127.0.0.1:8130). Скрипт один раз выводит пароль и сохраняет его в локальном файле `.env`. Не публикуйте его. Порт меняется через ANALYTICS_PORT. Для обновления после резервного копирования выполните `git pull --ff-only && ./setup.sh`.

### Проверка без своего сайта

1. При первом входе нажмите «Проверить на демосайте». Если в панели уже есть другие сайты, добавьте адрес самой панели как отдельный сайт.
2. В «Счётчик и цели» задайте шаги `start,form_sent` и сохраните.
3. Откройте демосайт по ссылке над отчётом. Нажмите «Начать», затем «Отправить тестовую заявку».
4. Вернитесь в панель и нажмите «Обновить». Для первого визита ожидается по одному прохождению каждого шага и 100 % конверсии.
5. Для сравнения откройте ссылку в другой вкладке без opener, заменив `utm_campaign=demo` на `utm_campaign=second` и сохранив фрагмент после #. Оставьте форму без отправки. В отчёте будет два визита и одна конверсия.

Демо создаёт реальные тестовые события только у локального сайта. Удалите его через настройки, когда закончите проверку.

### Подключение сайта

Для внешних посетителей разместите Analytics за HTTPS на доступном им адресе. Откройте панель именно по этому адресу перед копированием кода. Адрес 127.0.0.1 пригоден только на этом компьютере.

Добавьте точный адрес сайта вместе с протоколом и портом, без пути. Для www и основного домена потребуются отдельные записи. Скопируйте сгенерированный скрипт в шаблон HTML перед закрывающим head. При наличии CSP разрешите домен аналитики в script-src и connect-src. Для SPA вызовите `window.bzTrack?.('view')` после смены маршрута. Первую загрузку скрипт учитывает автоматически.

В обработчике успешного ответа сервера после отправки формы вызовите

```js
window.bzTrack?.('form_sent')
```

Имена событий содержат латинские буквы, цифры, дефис или подчёркивание и начинаются с буквы. До 48 символов. Счётчик не слушает ввод или отправку форм автоматически. Вызов до загрузки скрипта будет пропущен. Блокировщики и закрытие вкладки могут повлиять на измерения.

### Методика и приватность

- Визит определяется случайным идентификатором в sessionStorage на 30 минут бездействия. В полночь UTC начинается новый визит. При недоступном хранилище идентификатор живёт только на текущей странице. Визиты не равны числу людей.
- Цель — последнее событие в настройках. Визит с целью учитывается один раз независимо от остальных шагов. Воронка требует до пяти шагов в заданном порядке. Изменения настроек применяются ко всей доступной истории.
- Источник и UTM берутся из первого события визита. Отчёт показывает до 100 комбинаций и по 10 популярных страниц, доменов и событий. Периоды включают сегодняшний день UTC.
- Счётчик передаёт путь, домен источника, имя события, идентификатор визита и только utm_source, utm_medium, utm_campaign из параметров. Фрагмент ссылки и содержимое полей не передаются. Сервер хранит хеш идентификатора с сайтом и датой. IP и User-Agent не записываются приложением в SQLite. Проверьте журналы своего прокси.
- Проверьте имена страниц, событий и метки перед запуском. Они могут содержать персональные данные. На страницах с приватными путями задайте фиксированный `data-path="/profile"` на теге счётчика или отключите его. Счётчик учитывает DNT и GPC. При необходимости активируйте его только после получения согласия.
- Данные хранятся 90 дней по умолчанию, диапазон 1–730 дней. Очистка при старте и раз в час. Сокращение срока сразу удаляет старые записи. Удаление сайта удаляет его историю из активной базы.

### Эксплуатация

Один процесс Uvicorn, один администратор. Сессии живут до 12 часов и сбрасываются после перезапуска. Для внешних сайтов публичными должны быть только GET `/static/tracker.js` и POST `/api/collect/*`. Проксируйте заголовок Origin. Идентификатор сайта публичен, проверка Origin ограничивает браузерные запросы. Произвольный HTTP-клиент может подделать событие. Ограничьте частоту и размер запросов на прокси, контролируйте диск и доступ к панели. Сборщик принимает до 2048 байт на событие.

Данные находятся в томе analytics_data. Для согласованной резервной копии остановите сервис, скопируйте весь каталог /app/data с ограничением доступа и запустите сервис. Не удаляйте том при обновлении. [Проверка сервера](http://127.0.0.1:8130/api/health) · [Манифест](http://127.0.0.1:8130/.well-known/bazaltix.json).

### Разработка с Python 3.12

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m unittest -v
export ADMIN_PASSWORD="$(openssl rand -hex 16)"
echo "$ADMIN_PASSWORD"
uvicorn main:app --host 127.0.0.1 --port 8130 --no-access-log
```

### Интеграции

[Подключение CMS, Forms и CRM с проверкой на тестовом заказе](INTEGRATIONS.md)

| Продукт | Сценарий |
| --- | --- |
| [CMS](https://github.com/pvtarget-glitch/Bazaltix-CMS) | Отслеживание после согласия, встроенная форма на главной |
| [Forms](https://github.com/pvtarget-glitch/Bazaltix-Forms) | Событие отправки без содержимого анкеты |
| [CRM](https://github.com/pvtarget-glitch/Bazaltix-CRM) | Агрегированные конверсии в заказы при разрешённой обработке |

[План разработки](ROADMAP.md)

## English

Bazaltix Analytics 0.5.0 is a standalone website analytics dashboard in Russian. It uses FastAPI, SQLite and a cookie-free tracker. Run `./setup.sh` with Docker Compose v2 and OpenSSL. Sign in at [localhost:8130](http://127.0.0.1:8130) with the generated password. Keep .env private. Try the built-in demo or register an exact site origin and copy its script into the page head. Call `window.bzTrack?.('form_sent')` only after a successful submission.

The tracker uses a sessionStorage identifier, resets after 30 minutes of inactivity and groups visits by UTC day. Reports use first-touch UTM attribution. The last event is counted once per converting visit. Funnels require ordered steps. Avoid sensitive paths, tags and event names. Use a fixed data-path for private routes. Default retention is 90 days. Back up /app/data with the service stopped. For external sites use HTTPS, restrict administration and rate-limit the public collector. Events may be spoofed. Optional CMS, embedded Forms and CRM outcomes are supported. See [integration instructions](INTEGRATIONS.md).

## Bazaltix

[Каталог приложений · Application catalog](https://github.com/pvtarget-glitch/Bazaltix-Foundation/blob/main/CATALOG.md)

[Foundation](https://github.com/pvtarget-glitch/Bazaltix-Foundation) · [CMS](https://github.com/pvtarget-glitch/Bazaltix-CMS) · [CRM](https://github.com/pvtarget-glitch/Bazaltix-CRM) · [Forms](https://github.com/pvtarget-glitch/Bazaltix-Forms) · [Docs](https://github.com/pvtarget-glitch/Bazaltix-Docs) · [Desk](https://github.com/pvtarget-glitch/Bazaltix-Desk) · [Portal](https://github.com/pvtarget-glitch/Bazaltix-Portal) · [Monitor](https://github.com/pvtarget-glitch/Bazaltix-Monitor) · [Hub](https://github.com/pvtarget-glitch/Bazaltix-Hub) · [Flow](https://github.com/pvtarget-glitch/Bazaltix-Flow)


## Единый вход через Bazaltix Hub

По умолчанию выключен. Для подключения используйте [инструкцию Hub](https://github.com/pvtarget-glitch/Bazaltix-Hub/blob/main/SSO.md) и команду `python3 pair.py enable analytics` в каталоге Hub. Единственная роль admin даёт полный доступ ко всем сайтам панели. Билет действует 30 секунд и используется один раз. Сеанс продукта действует до 15 минут. Локальный вход продолжает работать при остановке Hub. Не публикуйте .env и резервные копии.

Optional [Hub sign-in](https://github.com/pvtarget-glitch/Bazaltix-Hub/blob/main/SSO.md) is disabled by default. Local authentication remains independent. Hub grants an existing local identity for up to 15 minutes.

### Диагностика Hub · 0.4.0

`GET /api/v1/outcomes/check` проверяет ключ партнёра из Forms. `POST /api/v1/outcomes/test` проверяет ключ и формат события и возвращает значение `ref` в поле `receipt`. Приёмник не проверяет привязку к реальному посещению и не записывает конверсии. Для проверки полного пути выполните обычную отправку с тестового сайта.

**English.** Hub 0.8.0 can validate a partner key and send a synthetic outcome. The diagnostic endpoint returns a receipt without linking a visit or modifying reports.
