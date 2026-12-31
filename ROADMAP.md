# Bazaltix Analytics · Roadmap

[README](README.md) · [English](#english) · [Bazaltix](https://github.com/pvtarget-glitch/Bazaltix-Foundation/blob/main/CATALOG.md)

0.2.0 · Самостоятельная аналитика сайтов.

- [x] **1.** Подготовить лёгкий JavaScript-счётчик и локальный приём событий с явным перечнем полей.
- [x] **2.** Показать посещаемость, источники переходов, популярные страницы и UTM-метки.
- [x] **3.** Добавить цели, конверсии и воронки для пользовательских событий.
- [x] **4.** Настроить сроки хранения, удаление данных и исключение чувствительных параметров URL.
- [x] **5.** Проверить отчёты на контрольном наборе событий и исключить передачу значений полей форм.

- [x] **6.** Подключить CMS, Forms и агрегированные результаты CRM с разрешения владельца.

### Сценарий приёмки

Владелец сайта сравнивает две рекламные кампании по UTM-меткам и смотрит, сколько посещений привело к отправке формы.

Сначала проверить этот сценарий без дополнительных интеграций. После отключения связанного сервиса локальные данные должны оставаться доступными.

## English

0.2.0 · Standalone site analytics.

- [x] **1.** Build a lightweight JavaScript tracker and a local collector with an explicit field allowlist.
- [x] **2.** Report visits, referrers, popular pages and UTM tags.
- [x] **3.** Add goals, conversion rates and funnels for custom events.
- [x] **4.** Configure retention, deletion and exclusion of sensitive URL parameters.
- [x] **5.** Reconcile reports against a known event set and exclude form field values from collection.

- [x] **6.** Integrate CMS, Forms and aggregated CRM outcomes with owner permission.

### Acceptance scenario

A site owner compares two campaigns using UTM tags and checks how many visits led to form submissions.

Verify the standalone scenario before enabling any optional integration. After disconnecting a partner, local data must remain accessible.
