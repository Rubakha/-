"""Движок интервью: детерминированный сценарий. Ничего не придумывает, проверяет правдоподобие чисел."""
from datetime import date

from ..materials import DENSITY, MATERIAL_NAMES
from ..norms import load_norms

UNKNOWN = {"не знаю", "незнаю", "?"}


def _num(t: str) -> float:
    try:
        return float(t.replace(",", ".").replace(" ", "").replace("₽", ""))
    except ValueError:
        raise ValueError("Нужно число, например 1500 или 2,5.") from None


class Interview:
    def __init__(self):
        self.ops = load_norms()["operations"]
        self.op_keys = list(self.ops)
        self.company = ""
        self.machines: list = []
        self.norms: dict = {}
        self.prices: dict = {}
        self.general: dict = {}
        self.unknowns: list = []
        self.warnings: list = []
        self._cur: dict = {}
        self._queue = [("company", "Как называется предприятие? (для документа)")]
        self.finished = False

    # --- вопросы -------------------------------------------------------
    def _machine_questions(self):
        ops = "\n".join(f"{i}. {self.ops[k]['name']}" for i, k in enumerate(self.op_keys, 1))
        return [("m_name", "Как называется станок или рабочее место? (например «Лазер Bodor»)"),
                ("m_section", "На каком участке он стоит? (например «Заготовительный»)"),
                ("m_ops", "Какие операции на нём делают? Напишите номера через запятую:\n" + ops),
                ("m_rate", "Сколько стоит час работы станка, ₽/ч (амортизация, электричество, обслуживание)? "
                           "Не знаете: оцените как расходы за месяц / часы работы за месяц."),
                ("m_worker", "Сколько платите рабочему, ₽/ч? Или «не знаю»."),
                ("m_len", "Максимальная длина заготовки, мм? Или «не знаю»."),
                ("m_thick", "Максимальная толщина, мм? Или «не знаю».")]

    def next_question(self) -> str | None:
        return self._queue[0][1] if self._queue else None

    def current_id(self) -> str | None:
        return self._queue[0][0] if self._queue else None

    # --- ответы --------------------------------------------------------
    def answer(self, text: str) -> str | None:
        """Возвращает текст ошибки (вопрос остаётся) или None. Предупреждения кладёт в self.warnings."""
        if not self._queue:
            return "Интервью закончено."
        qid = self._queue[0][0]
        t = text.strip()
        unknown = t.lower() in UNKNOWN
        try:
            nxt = self._apply(qid, t, unknown)
        except ValueError as e:
            return str(e)
        self._queue.pop(0)
        self._queue[0:0] = nxt
        if not self._queue:
            self.finished = True
        return None

    def _opt(self, qid, t, unknown):
        if unknown:
            self.unknowns.append(qid + (f" ({self._cur.get('name', '')})" if self._cur else ""))
            return None
        v = _num(t)
        if v < 0:
            raise ValueError("Значение не может быть отрицательным.")
        return v

    def _apply(self, qid, t, unknown):  # noqa: C901
        if qid == "company":
            if not t:
                raise ValueError("Напишите название.")
            self.company = t[:120]
            return self._machine_questions()
        if qid == "m_name":
            if not t or unknown:
                raise ValueError("Нужно название станка.")
            self._cur = {"name": t[:80]}
        elif qid == "m_section":
            self._cur["section"] = "" if unknown else t[:80]
        elif qid == "m_ops":
            try:
                idx = [int(x) for x in t.replace(";", ",").split(",") if x.strip()]
                codes = [self.op_keys[i - 1] for i in idx if 1 <= i <= len(self.op_keys)]
                if not codes or len(codes) != len(idx):
                    raise ValueError
            except ValueError:
                raise ValueError(f"Номера от 1 до {len(self.op_keys)}, через запятую.") from None
            self._cur["ops"] = sorted(set(codes), key=self.op_keys.index)
        elif qid == "m_rate":
            if unknown:
                raise ValueError("Без этого числа не посчитать стоимость. Оцените: расходы на станок за месяц / часы работы.")
            v = _num(t)
            if v <= 0:
                raise ValueError("Больше нуля.")
            if v < 50 or v > 50000:
                self.warnings.append(f"{self._cur['name']}: стоимость часа {v:g} ₽ выглядит необычно, проверьте.")
            self._cur["machine_rate"] = v
        elif qid == "m_worker":
            self._cur["worker_rate"] = self._opt(qid, t, unknown) or 0.0
        elif qid == "m_len":
            self._cur["max_length_mm"] = self._opt(qid, t, unknown)
        elif qid == "m_thick":
            self._cur["max_thickness_mm"] = self._opt(qid, t, unknown)
            self.machines.append(self._cur)
            self._cur = {}
            return [("more_machine", "Есть ещё станок или рабочее место? (да/нет)")]
        elif qid == "more_machine":
            if t.lower() in ("да", "yes", "д"):
                return self._machine_questions()
            if t.lower() not in ("нет", "no", "н"):
                raise ValueError("Ответьте «да» или «нет».")
            used = [k for k in self.op_keys if any(k in m["ops"] for m in self.machines)]
            q = []
            for k in used:
                n = self.ops[k]
                q.append((f"norm:{k}", f"Норма: {n['name']}. Сколько минут на единицу ({n['driver_name']})? Или «не знаю»."))
                q.append((f"setup:{k}", f"Подготовительное время на партию для «{n['name']}», мин? Или «не знаю»."))
            return q + [("p_material", "Какой металл покупаете? Один из: " + ", ".join(MATERIAL_NAMES[k] + f" ({k})" for k in DENSITY)
                         + ". Напишите код (например steel).")]
        elif qid.startswith("norm:"):
            k = qid[5:]
            v = self._opt(qid, t, unknown)
            if v is not None:
                if v > 600:
                    self.warnings.append(f"{self.ops[k]['name']}: {v:g} мин на единицу очень много, проверьте единицы.")
                self.norms[k] = {"min_per_unit": v, "setup_min": 0.0,
                                 "section": next((m["section"] for m in self.machines if k in m["ops"]), "")}
        elif qid.startswith("setup:"):
            k = qid[6:]
            v = self._opt(qid, t, unknown)
            if k in self.norms and v is not None:
                self.norms[k]["setup_min"] = v
        elif qid == "p_material":
            if t.lower() not in DENSITY:
                raise ValueError("Не знаю такой материал. Коды: " + ", ".join(DENSITY))
            self._cur = {"material": t.lower()}
            return [("p_grade", "Марка (например Ст3, 12Х18Н10Т) или «-», если цена одна на весь материал.")]
        elif qid == "p_grade":
            self._cur["grade"] = "" if t == "-" else t[:60]
            return [("p_price", "Цена за килограмм, ₽/кг? (Если у поставщика цена за тонну, поделите на 1000.)")]
        elif qid == "p_price":
            v = _num(t)
            if v <= 0:
                raise ValueError("Больше нуля.")
            if v > 3000:
                self.warnings.append(f"Цена {v:g} ₽/кг очень высокая: не указана ли цена за тонну?")
            self.prices[(self._cur["material"], self._cur["grade"])] = {"price": v, "date": date.today().isoformat()}
            self._cur = {}
            return [("more_price", "Добавить цену на другой металл или марку? (да/нет)")]
        elif qid == "more_price":
            if t.lower() in ("да", "yes", "д"):
                return [("p_material", "Какой металл? Код (steel, stainless, aluminium, copper, brass, titanium).")]
            if t.lower() not in ("нет", "no", "н"):
                raise ValueError("Ответьте «да» или «нет».")
            return [("g_overhead", "Накладные расходы, % к себестоимости? Или «не знаю».")]
        elif qid == "g_overhead":
            v = self._opt(qid, t, unknown)
            if v is not None:
                self.general["overhead_pct"] = v
            return [("g_reserve", "Запас металла на отход, %? Или «не знаю».")]
        elif qid == "g_reserve":
            v = self._opt(qid, t, unknown)
            if v is not None:
                self.general["reserve_pct"] = v
        return []

    # --- результат -----------------------------------------------------
    def profile(self) -> dict:
        return {"norms": self.norms, "machines": self.machines, "prices": self.prices, "general": self.general}
