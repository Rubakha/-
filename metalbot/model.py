"""Данные задания и проверка того, что вернула нейросеть. Любому числу с чертежа нужно подтверждение человека."""
from dataclasses import dataclass, field

from .materials import BLANK_DIMS, BLANK_TYPES, DENSITY

DEFAULT_RESERVE_PCT = 10.0  # допущение, показываем в отчёте; пользователь может задать своё


@dataclass
class Operation:
    key: str                      # ключ из таблицы норм
    driver_value: float = 1.0     # длина реза, число отверстий, сложность и т.п.
    tools: list = field(default_factory=list)   # черновик инструмента, подтверждает технолог
    note: str = ""


@dataclass
class Job:
    name: str = ""
    material: str = ""            # ключ из DENSITY
    grade: str = ""               # марка по чертежу, например «Ст3», «12Х18Н10Т»
    blank_type: str = ""
    blank_dims: dict = field(default_factory=dict)
    qty: int = 0
    reserve_pct: float | None = None   # None = не задан, возьмём допущение
    operations: list = field(default_factory=list)
    coating: str = ""
    deadline: str = ""
    uncertain: set = field(default_factory=set)  # поля, в которых ИИ не уверен
    answered: set = field(default_factory=set)   # поля, подтверждённые человеком

    def missing_fields(self) -> list:
        m = []
        if not self.material:
            m.append("material")
        if self.blank_type not in BLANK_TYPES:
            m.append("blank_type")
        else:
            m += [k for k in BLANK_DIMS[self.blank_type] if not self.blank_dims.get(k)]
        if self.qty <= 0:
            m.append("qty")
        return m


def _num(v):
    try:
        x = float(str(v).replace(",", ".").replace(" ", ""))
        return x if x == x else None
    except (TypeError, ValueError):
        return None


def job_from_dict(d: dict) -> Job:
    """Мягкая проверка: неизвестное отбрасываем, непонятное оставляем пустым и помечаем."""
    j = Job(name=str(d.get("name") or "")[:120], grade=str(d.get("grade") or "")[:60],
            coating=str(d.get("coating") or "")[:120], deadline=str(d.get("deadline") or "")[:60])
    mat = str(d.get("material") or "").lower()
    j.material = mat if mat in DENSITY else ""
    bt = str(d.get("blank_type") or "").lower()
    j.blank_type = bt if bt in BLANK_TYPES else ""
    if j.blank_type:
        for k in BLANK_DIMS[j.blank_type]:
            x = _num((d.get("blank_dims") or {}).get(k))
            if x and x > 0:
                j.blank_dims[k] = x
    q = _num(d.get("qty"))
    j.qty = int(q) if q and q > 0 else 0
    j.uncertain = {str(x) for x in (d.get("uncertain") or [])}
    from .norms import load_norms
    keys = load_norms()["operations"].keys()
    for o in d.get("operations") or []:
        if isinstance(o, dict) and o.get("key") in keys:
            v = _num(o.get("driver_value"))
            j.operations.append(Operation(
                key=o["key"], driver_value=v if v is not None and v >= 0 else 1.0,
                tools=[str(t)[:80] for t in (o.get("tools") or [])][:6], note=str(o.get("note") or "")[:200]))
    return j
