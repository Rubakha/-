"""Чтение чертежа: PDF -> картинки + текстовый слой -> Claude (зрение) -> JSON -> Job.
Нужен ANTHROPIC_API_KEY. Без ключа бот просит ввести данные вручную."""
import base64
import io
import json
import os
import re

from .model import Job, job_from_dict
from .norms import load_norms

MODEL = os.getenv("METALBOT_MODEL", "claude-sonnet-4-5")
MAX_PAGES = 3
MAX_BYTES = 10 * 1024 * 1024

PROMPT = """Ты помощник технолога. По чертежу (картинки и текст ниже) заполни JSON. Ничего не выдумывай:
если значения нет на чертеже, оставь null или не пиши поле, а имя поля добавь в "uncertain".
Поля:
- name: название детали из основной надписи
- material: одно из steel, stainless, aluminium, copper, brass, titanium
- grade: марка материала как на чертеже (строкой)
- blank_type: plate | round | square | pipe (какая заготовка нужна)
- blank_dims: размеры заготовки в мм. plate: length_mm,width_mm,thickness_mm; round: diameter_mm,length_mm; square: side_mm,length_mm; pipe: diameter_mm,wall_mm,length_mm. Размеры заготовки = габарит детали, припуск не добавляй.
- qty: количество деталей, если указано на чертеже
- coating: покрытие, если указано
- operations: список {key, driver_value, tools, note}. key из: __KEYS__. driver_value: длина реза в м (cutting), число отверстий (drilling), число гибов (bending), длина шва в м (welding), площадь в м2 (coating), сложность 1-3 (turning, milling, fitting). tools: короткие названия инструмента (например «сверло Ø8,5»), note: что делается.
- uncertain: список полей, в которых не уверен.
Верни только JSON, без пояснений."""


def pdf_to_inputs(pdf_bytes: bytes):
    """Возвращает (список PNG в base64, текстовый слой)."""
    import pdfplumber
    if len(pdf_bytes) > MAX_BYTES:
        raise ValueError("файл больше 10 МБ")
    images, texts = [], []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages[:MAX_PAGES]:
            texts.append(page.extract_text() or "")
            buf = io.BytesIO()
            page.to_image(resolution=130).original.convert("RGB").save(buf, "PNG")
            images.append(base64.b64encode(buf.getvalue()).decode())
    return images, "\n".join(texts)[:6000]


def parse_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("модель не вернула JSON")
    return json.loads(m.group(0))


def extract_job(pdf_bytes: bytes, client=None) -> Job:
    images, text = pdf_to_inputs(pdf_bytes)
    if client is None:
        import anthropic
        key = os.getenv("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError("нет ANTHROPIC_API_KEY")
        client = anthropic.Anthropic(api_key=key)
    content = [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b}} for b in images]
    prompt = PROMPT.replace("__KEYS__", ", ".join(load_norms()["operations"]))
    content.append({"type": "text", "text": prompt + "\n\nТекстовый слой PDF:\n" + (text or "(пусто)")})
    resp = client.messages.create(model=MODEL, max_tokens=1500, messages=[{"role": "user", "content": content}])
    return job_from_dict(parse_json(resp.content[0].text))
