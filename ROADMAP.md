# Bazaltix Analytics · Roadmap

[README](README.md) · [English](#english) · [Bazaltix](https://github.com/pvtarget-glitch/Bazaltix-Foundation/blob/main/CATALOG.md)

Порядок работ предварительный. Дата выпуска не назначена.

- [ ] **1.** Подготовить лёгкий JavaScript-счётчик и локальный приём событий с явным перечнем полей.
- [ ] **2.** Показать посещаемость, источники переходов, популярные страницы и UTM-метки.
- [ ] **3.** Добавить цели, конверсии и воронки для пользовательских событий.
- [ ] **4.** Настроить сроки хранения, удаление данных и исключение чувствительных параметров URL.
- [ ] **5.** Проверить отчёты на контрольном наборе событий и исключить передачу значений полей форм.

### Сценарий приёмки

Владелец сайта сравнивает две рекламные кампании по UTM-меткам и смотрит, сколько посещений привело к отправке формы.

Сначала проверить этот сценарий без дополнительных интеграций. После отключения связанного сервиса локальные данные должны оставаться доступными.

## English

The order is provisional. No release date has been set.

- [ ] **1.** Build a lightweight JavaScript tracker and a local collector with an explicit field allowlist.
- [ ] **2.** Report visits, referrers, popular pages and UTM tags.
- [ ] **3.** Add goals, conversion rates and funnels for custom events.
- [ ] **4.** Configure retention, deletion and exclusion of sensitive URL parameters.
- [ ] **5.** Reconcile reports against a known event set and exclude form field values from collection.

### Acceptance scenario

A site owner compares two campaigns using UTM tags and checks how many visits led to form submissions.

Verify the standalone scenario before enabling any optional integration. After disconnecting a partner, local data must remain accessible.
