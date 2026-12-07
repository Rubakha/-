"""Диалог уточняющих вопросов. Чистая логика без Telegram, чтобы её можно было тестировать."""
from .materials import MATERIAL_NAMES
from .model import DEFAULT_RESERVE_PCT, Job

FIELD_LABELS = {
    "material": "материал", "blank_type": "тип заготовки", "length_mm": "длина, мм", "width_mm": "ширина, мм",
    "thickness_mm": "толщина, мм", "diameter_mm": "диаметр, мм", "side_mm": "сторона, мм", "wall_mm": "стенка, мм",
    "qty": "количество, шт",
}
QUESTIONS = {
    "qty": "Сколько деталей в партии? (число)",
    "material": "Материал? Напишите: сталь, нержавеющая, алюминий, медь, латунь или титан.",
    "grade": "Марка материала (например Ст3, 12Х18Н10Т, АМг6)? Если не знаете, напишите «-».",
    "reserve_pct": f"Запас на отход, %? Напишите число или «-», тогда возьму допущение {DEFAULT_RESERVE_PCT:g}%.",
    "coating": "Покрытие или покраска? Напишите, какое, или «нет».",
    "deadline": "Нужный срок? Например «до 20.12» или «не важен».",
}
_MAT_WORDS = {"сталь": "steel", "нержав": "stainless", "алюм": "aluminium", "медь": "copper",
              "латун": "brass", "титан": "titanium"}


class Session:
    def __init__(self, job: Job):
        self.job = job
        self.current: str | None = None

    def _pending(self) -> list:
        j = self.job
        order = ["qty", "material", "grade", "reserve_pct", "coating", "deadline"]
        out = []
        for f in order:
            if f in ("qty", "material"):
                if f in j.missing_fields():
                    out.append(f)
            elif f == "grade":
                if not j.grade and f not in j.answered:
                    out.append(f)
            elif f == "reserve_pct":
                if j.reserve_pct is None and f not in j.answered:
                    out.append(f)
            elif f not in j.answered and not getattr(j, f):
                out.append(f)
        return out

    def next_question(self) -> str | None:
        p = self._pending()
        self.current = p[0] if p else None
        return QUESTIONS[self.current] if self.current else None

    def answer(self, text: str) -> str | None:
        """Принимает ответ на текущий вопрос. Возвращает текст ошибки или None."""
        f, t, j = self.current, text.strip(), self.job
        if not f:
            return "Сейчас вопросов нет."
        if f == "qty":
            try:
                n = int(float(t.replace(",", ".")))
            except ValueError:
                return "Нужно целое число, например 20."
            if n <= 0 or n > 100000:
                return "Количество от 1 до 100000."
            j.qty = n
        elif f == "material":
            key = next((v for w, v in _MAT_WORDS.items() if w in t.lower()), None)
            if not key:
                return "Не понял. Варианты: " + ", ".join(MATERIAL_NAMES.values()) + "."
            j.material = key
        elif f == "grade":
            j.grade = "" if t in ("-", "") else t[:60]
        elif f == "reserve_pct":
            if t == "-":
                j.reserve_pct = None
            else:
                try:
                    x = float(t.replace(",", ".").replace("%", ""))
                except ValueError:
                    return "Нужно число, например 10, или «-»."
                if not 0 <= x <= 100:
                    return "Запас от 0 до 100%."
                j.reserve_pct = x
        elif f == "coating":
            j.coating = "" if t.lower() in ("нет", "-") else t[:120]
        elif f == "deadline":
            j.deadline = "" if t.lower() in ("не важен", "-") else t[:60]
        j.answered.add(f)
        self.current = None
        return None


_CORR = {"количество": "qty", "материал": "material", "марка": "grade", "запас": "reserve_pct",
         "покрытие": "coating", "срок": "deadline"}
_DIMS = {"длина": "length_mm", "ширина": "width_mm", "толщина": "thickness_mm", "диаметр": "diameter_mm",
         "сторона": "side_mm", "стенка": "wall_mm"}


def apply_correction(session: Session, text: str) -> str | None:
    """«поле: значение». Возвращает ошибку или None; None и без разбора, если это не исправление."""
    if ":" not in text:
        return "not_correction"
    name, _, val = text.partition(":")
    name = name.strip().lower()
    j = session.job
    if name in _DIMS:
        try:
            x = float(val.replace(",", ".").strip())
        except ValueError:
            return "Размер должен быть числом в мм."
        if x <= 0:
            return "Размер больше нуля."
        j.blank_dims[_DIMS[name]] = x
        return None
    if name in _CORR:
        prev, session.current = session.current, _CORR[name]
        err = session.answer(val)
        session.current = prev if err else session.current
        return err
    return "not_correction"
