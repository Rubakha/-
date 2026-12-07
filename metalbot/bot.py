"""Telegram-слой. Токен METALBOT_TOKEN. Состояние в памяти, файлы чертежей нигде не сохраняются."""
import logging
import os

from .extract import MAX_BYTES, extract_job
from .flow import Session, apply_correction
from .materials import BLANK_TYPES, MATERIAL_NAMES
from .report import build_report

log = logging.getLogger("metalbot")
SESSIONS: dict = {}
WELCOME = ("Пришлите чертёж детали в PDF (до 10 МБ). Я прочитаю размеры и материал, покажу, что понял, "
           "задам уточняющие вопросы и выдам: материал и массу, инструмент, часы, черновик техпроцесса.\n"
           "Не отправляйте чертежи, которые нельзя передавать третьим лицам: они уходят на распознавание в нейросеть. "
           "Цифры проверяйте, техпроцесс утверждает технолог.")


BTN_NEW = "Новый чертёж"
BTN_DB = "База данных"


def db_text(norms: dict | None = None) -> str:
    """Раздел «База данных»: пока показывает нормы, по которым идёт расчёт."""
    from .norms import is_placeholder, load_norms
    norms = norms or load_norms()
    L = ["БАЗА ДАННЫХ (версия 1)", "Нормы времени, по которым считаю:"]
    for k, n in norms["operations"].items():
        L.append(f"- {n['name']}: {n['min_per_unit']:g} мин на единицу ({n['driver_name']}), подготовка {n['setup_min']:g} мин")
    if is_placeholder(norms):
        L.append("\nЭто условные нормы-заглушка, НЕ нормы вашего завода.")
    L.append("Скоро: станки, персонал, нормы вашего цеха, история чертежей. Что добавить первым?")
    return "\n".join(L)


def summary(job) -> str:
    L = ["Что я понял по чертежу:"]
    L.append(f"- Деталь: {job.name or '?'}")
    L.append(f"- Материал: {MATERIAL_NAMES.get(job.material, '?')}, марка: {job.grade or '?'}")
    L.append(f"- Заготовка: {BLANK_TYPES.get(job.blank_type, '?')}, размеры: {job.blank_dims or '?'} мм")
    L.append(f"- Количество: {job.qty or '?'}")
    L.append("- Операции: " + (", ".join(o.key for o in job.operations) or "не определены"))
    if job.uncertain:
        L.append("Сомневаюсь в: " + ", ".join(sorted(job.uncertain)))
    return "\n".join(L)


def run():
    import telebot
    token = os.getenv("METALBOT_TOKEN")
    if not token:
        raise SystemExit("Задайте METALBOT_TOKEN")
    bot = telebot.TeleBot(token)
    menu = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    menu.row(BTN_NEW, BTN_DB)

    @bot.message_handler(commands=["start", "help"])
    def start(m):
        bot.send_message(m.chat.id, WELCOME, reply_markup=menu)

    @bot.message_handler(func=lambda m: m.text == BTN_NEW)
    def new_drawing(m):
        SESSIONS.pop(m.chat.id, None)
        bot.send_message(m.chat.id, "Пришлите чертёж детали в PDF (до 10 МБ).", reply_markup=menu)

    @bot.message_handler(func=lambda m: m.text == BTN_DB)
    def database(m):
        bot.send_message(m.chat.id, db_text(), reply_markup=menu)

    @bot.message_handler(content_types=["document"])
    def doc(m):
        d = m.document
        if not (d.mime_type == "application/pdf" or (d.file_name or "").lower().endswith(".pdf")):
            return bot.reply_to(m, "Нужен PDF.")
        if d.file_size and d.file_size > MAX_BYTES:
            return bot.reply_to(m, "Файл больше 10 МБ.")
        bot.send_message(m.chat.id, "Читаю чертёж, это до минуты...")
        try:
            job = extract_job(bot.download_file(bot.get_file(d.file_id).file_path))
        except Exception as e:  # noqa: BLE001
            log.exception("extract failed")
            return bot.send_message(m.chat.id, f"Не смог прочитать чертёж ({type(e).__name__}). Попробуйте другой файл.")
        s = SESSIONS[m.chat.id] = Session(job)
        bot.send_message(m.chat.id, summary(job) + "\n\nЕсли что-то неверно, пришлите исправление "
                         "в виде «поле: значение», например «количество: 20». Иначе отвечайте на вопросы.")
        _ask(bot, m.chat.id, s)

    @bot.message_handler(content_types=["text"])
    def text(m):
        s = SESSIONS.get(m.chat.id)
        if not s:
            return bot.send_message(m.chat.id, WELCOME)
        if not s.current:
            return bot.send_message(m.chat.id, "Жду PDF нового чертежа.")
        fix = apply_correction(s, m.text)
        if fix is None:
            bot.send_message(m.chat.id, "Исправил.\n" + summary(s.job))
            return _ask(bot, m.chat.id, s)
        if fix != "not_correction":
            return bot.send_message(m.chat.id, fix)
        err = s.answer(m.text)
        if err:
            return bot.send_message(m.chat.id, err)
        _ask(bot, m.chat.id, s)

    log.info("metalbot started")
    bot.infinity_polling()


def _ask(bot, chat_id, s):
    q = s.next_question()
    if q:
        return bot.send_message(chat_id, q)
    try:
        bot.send_message(chat_id, build_report(s.job))
    except ValueError as e:
        bot.send_message(chat_id, f"Не могу посчитать: {e}")
    SESSIONS.pop(chat_id, None)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run()
