# Рынок: ИИ-технолог по PDF-чертежу (6 декабря 2026)
Собрал субагент веб-поиском. [П] = по источнику, [Д] = предположение. Сайты t-j.ru, sostav.ru, infostart.ru, paperlessparts.com не открылись из сессии: по ним данные из сниппетов поиска. Цены нигде не найдены.

## Что есть
**РФ, САПР ТП (без чтения PDF) [П]:** ВЕРТИКАЛЬ (АСКОН) [буклет](https://ascon.ru/source/info_materials/2025/ВЕРТИКАЛЬ/Листовка_ВЕРТИКАЛЬ_23.2.pdf); ADEM CAPP [руководство](https://adem.ru/assets/files/downloads/rukovodstva_pol'zovatelya/rukovodstva_-_modul'_capp_chast'_1/ADEMCAPP1.pdf); T-FLEX Технология [ComNews](https://www.comnews.ru/content/219748/2022-04-12/2022-w15/t-flex-tekhnologiya-17-novye-vozmozhnosti-komponenta-kompleksa-t-flex-plm); СПРУТ-ТП (подтверждено слабо). Нужны настройка баз и нормативов на заводе, сценария «кинул PDF, получил оценку» нет [Д].

**РФ, ИИ по чертежам (по сниппетам):** «ИИ-Технолог» на [Infostart](https://infostart.ru/marketplace/2642770/) (нормы, маршруты, себестоимость, интеграция с 1С); заводской кейс [t-j.ru](https://t-j.ru/kak-ii-pomogaet-zavodam/) (ИИ на серверах завода, ближайший аналог нашей идеи); OSMI IT [кейс](https://workspace.ru/cases/ii-dlya-konstruktorskih-chertezhey/) (F1 = 0,85, метрика вендора).

**Мир:** aPriori (3D, цена по запросу); [Paperless Parts Wingman](https://www.paperlessparts.com/press/paperless-parts-launches-wingman-2-0-to-bring-deeper-print-intelligence-to-the-quoting-workflow/) (чтение чертежей для расчёта цены); CADDi (оцифровка чертежей); Xometry, Protolabs, Fictiv: 2D идёт на ручной разбор. Исследования: [ML-оценка по 2D](https://arxiv.org/html/2508.12440v1), [GD&T через VLM](https://arxiv.org/pdf/2411.03707v1).

## Инструменты для сборки
pdfplumber (MIT, не OCR); PyMuPDF (AGPL или платная коммерческая); PaddleOCR (Apache 2.0, русский; качество на чертежах мерить самим); мультимодальные LLM для чтения рендера; aiogram 3 (MIT) или python-telegram-bot (LGPL); OR-Tools (Apache 2.0) для раскроя и расписания [Д]. Открытой библиотеки норм времени не нашли.

## Выводы
- Ниша [Д]: лёгкий вход через Telegram без внедрения, уточняющие вопросы, калибровка по фактическим часам завода. Но в РФ «ИИ-Технолог» и заводские внедрения уже есть.
- Риски: точность чтения чертежей, нормы зависят от завода, плохие сканы, лицензия AGPL у PyMuPDF, конфиденциальность чертежей в облачных LLM.
- Рекомендация агента [Д]: замерить точность на 20–30 реальных чертежах завода против расчёта технолога; запросить демо у «ИИ-Технолога» и OSMI IT.
