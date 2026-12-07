# metalbot, этап 1
Чертёж PDF → подтверждение данных → вопросы → материал и масса, инструмент, часы, черновик техпроцесса.
- Считает код (`materials.py`, `norms.py`), нейросеть только читает чертёж (`extract.py`).
- Нормы и цены: профиль завода в Excel (кнопка «База данных» присылает шаблон; загружает только METALBOT_ADMIN_ID). Без профиля нормы условные (`data/norms_default.json`).
- Запуск: `pip install pyTelegramBotAPI anthropic pdfplumber`; `METALBOT_TOKEN`, `ANTHROPIC_API_KEY`; `python -m metalbot.bot`.
- Расчёт без Telegram: `python -m metalbot.cli metalbot/example_job.json`.
- Тесты: `python -m pytest tests/test_metalbot.py -q`.
- Не проверено на реальном чертеже и реальном API: в тестах ответ модели подставной.
- Интервью клиента: `metalbot/interview/` (сценарий, промпты, выгрузка профиля в Excel). Пробный прогон: `python -m metalbot.interview.cli профиль.xlsx`.
