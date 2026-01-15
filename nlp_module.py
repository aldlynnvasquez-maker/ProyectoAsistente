from __future__ import annotations
import re
from datetime import datetime, timedelta
from typing import Optional, Tuple
from zoneinfo import ZoneInfo
import dateparser

# =========================
# Configuración de zona horaria
# =========================
LIMA_TZ = ZoneInfo("America/Lima")


# =========================
# Validación de frases
# =========================
_BAD_SINGLE_WORDS = {
    "hola", "holi", "buenas", "ok", "okay", "vale", "ya", "sip", "nop", "no", "sí",
    "gracias", "thanks", "thank you", "jaja", "jajaja", "ajá", "aja", "mmm", "eh",
    "que tal", "qué tal", "buenos días", "buenas tardes", "buenas noches",
}

def is_meaningful_command(text: str) -> bool:
    """
    True si el texto parece una tarea real; filtra saludos/ruido.
    """
    if not text or not isinstance(text, str):
        return False
    t = text.strip().lower()

    if len(t) < 3 or re.fullmatch(r"\d+", t):
        return False
    if t in _BAD_SINGLE_WORDS:
        return False
    if re.fullmatch(r"[\W_]+", t):  # solo símbolos/emojis
        return False

    verbos = [
        "pagar", "llamar", "enviar", "mandar", "recordar", "comprar", "ir", "tomar",
        "revisar", "agendar", "anotar", "avisar", "estudiar", "leer", "cita", "médico",
        "medico", "dentista", "renovar", "recoger", "preparar", "hacer", "escribir",
        "presentar", "imprimir", "caminar", "correr", "limpiar", "lavar", "conectar",
        "desconectar", "pedir", "solicitar", "reunion", "reunión", "pago", "transferir"
    ]
    if any(v in t for v in verbos):
        return True

    patrones_accion = [
        r"\bmañana\b", r"\bpasado\s+mañana\b",
        r"\bel\s+(lunes|martes|mi[eé]rcoles|miercoles|jueves|viernes|s[aá]bado|sabado|domingo)\b",
        r"\ben\s+\d+\s+(min|minutos?|horas?|d[ií]as?)\b",
        r"\ba\s+las\s+\d{1,2}(:\d{2})?\b",
    ]
    if any(re.search(p, t) for p in patrones_accion):
        return True

    return len(t.split()) >= 2


# =========================
# Ambigüedad (para pedir AM/PM)
# =========================
def is_ambiguous_time(text: str) -> bool:
    """
    True solo si HAY una hora (HH:MM o 'a las X' o 'X horas') pero
    NO hay am/pm NI periodo (mañana/tarde/noche/medianoche/mediodía).
    NUNCA pide aclaración si es un comando relativo ('en 5 minutos', etc.).
    """
    if not text or not isinstance(text, str):
        return False
    t = text.lower()

    # Relativos -> no pedir aclaración
    if re.search(r"\ben\s*\d+\s*(minutos?|mins?|m|horas?|h|d[ií]as?|d)\b", t):
        return False

    # ¿Hay hora real?
    has_hhmm = (
        re.search(r"\b\d{1,2}:\d{2}\b", t) or
        re.search(r"\ba\s+las\s+\d{1,2}(\s+en\s+punto)?\b", t) or
        re.search(r"\b\d{1,2}\s*(?:horas?|h)\b", t)
    )
    if not has_hhmm:
        return False

    # ¿Ya tiene indicador claro?
    has_ampm = re.search(r"\b(am|pm|a\.m\.|p\.m\.)\b", t) is not None
    has_period = any(p in t for p in [
        "de la mañana", "en la mañana", "por la mañana",
        "de la tarde", "en la tarde", "por la tarde",
        "de la noche", "en la noche", "por la noche",
        "a medianoche", "al mediodía", "al mediodia", "a mediodía", "a mediodia",
        "de la madrugada", "en la madrugada", "por la madrugada",
    ])

    return (not has_ampm) and (not has_period)


# =========================
# Utilidades de tiempo
# =========================
def _now() -> datetime:
    return datetime.now(LIMA_TZ)

def _to_naive_local(dt_aware: datetime) -> datetime:
    """Devuelve naive (sin tz) porque tu app guarda naive."""
    return dt_aware.replace(tzinfo=None)

def _apply_am_pm(hour: int, ampm: Optional[str]) -> int:
    if ampm is None:
        return hour
    ampm = ampm.lower().replace(".", "")
    if ampm in ("pm", "p m"):
        if 1 <= hour <= 11:
            return hour + 12
        if hour == 12:
            return 12
    if ampm in ("am", "a m"):
        if hour == 12:
            return 0
    return hour

def _prefer_pm_if_ambiguous(base_date: datetime, hour: int, minute: int) -> datetime:
    """
    Si no dicen AM/PM y llega aquí (caso raro porque el app ya pidió aclaración),
    preferimos PM hoy; si ya pasó, mañana.
    """
    now = _now()
    if 1 <= hour <= 12:
        pm_hour = hour + 12 if hour != 12 else 12
        candidate = base_date.replace(hour=pm_hour, minute=minute, second=0, microsecond=0)
        if candidate > now:
            return candidate
        return candidate + timedelta(days=1)
    else:
        candidate = base_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if candidate > now:
            return candidate
        return candidate + timedelta(days=1)

def _ensure_not_past(dt_aware: datetime) -> datetime:
    """No dejar en pasado (tolerancia 30s)."""
    now = _now()
    if (dt_aware - now).total_seconds() < -30:
        return now + timedelta(minutes=1)
    return dt_aware

def _default_hour_for_text(text: str) -> int:
    """
    Hora por defecto cuando NO se especifica hora pero se menciona un periodo.
    """
    t = text.lower()
    if "a medianoche" in t:
        return 0
    if any(p in t for p in ["al mediodía", "al mediodia", "a mediodía", "a mediodia"]):
        return 12
    if any(p in t for p in ["de la noche", "en la noche", "por la noche"]):
        return 20
    if any(p in t for p in ["de la tarde", "en la tarde", "por la tarde"]):
        return 15
    # mañana/madrugada → 9:00 por defecto
    return 9

def _has_morning_phrase(t: str) -> bool:
    t = t.lower()
    return any(p in t for p in ["de la mañana", "en la mañana", "por la mañana"])

def _has_afternoon_phrase(t: str) -> bool:
    t = t.lower()
    return any(p in t for p in ["de la tarde", "en la tarde", "por la tarde"])

def _has_night_phrase(t: str) -> bool:
    t = t.lower()
    return any(p in t for p in ["de la noche", "en la noche", "por la noche"])


# =========================
# Texto de tarea (conserva natural)
# =========================
def _strip_triggers_keep_natural(text: str) -> str:
    """
    Quita sólo gatillos al inicio (recuérdame/hey asistente/por favor/recordatorio...).
    Mantiene el resto tal cual (incluye 'mañana', 'en 5 minutos', etc.).
    """
    t = text.strip()
    triggers = [
        r"^\s*recu[eé]rdame\s*,?\s*",
        r"^\s*recordatorio\s*[:,-]?\s*",
        r"^\s*hey\s+(asistente|assistant)\s*,?\s*",
        r"^\s*por\s+favor\s*,?\s*",
    ]
    for pat in triggers:
        t = re.sub(pat, "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s+", " ", t).strip()
    return t if t else "Tarea sin descripción"


# =========================
# Días y meses
# =========================
WEEKDAYS = {
    "lunes": 0, "martes": 1, "miércoles": 2, "miercoles": 2, "jueves": 3,
    "viernes": 4, "sábado": 5, "sabado": 5, "domingo": 6
}
MONTHS = {
    'enero': 1, 'febrero': 2, 'marzo': 3, 'abril': 4, 'mayo': 5, 'junio': 6,
    'julio': 7, 'agosto': 8, 'septiembre': 9, 'octubre': 10, 'noviembre': 11, 'diciembre': 12
}

def _next_weekday(base: datetime, weekday: int, force_next_week: bool) -> datetime:
    days_ahead = weekday - base.weekday()
    if days_ahead <= 0:
        days_ahead += 7
    if force_next_week and days_ahead == 7:
        days_ahead = 7
    return base + timedelta(days=days_ahead)


# =========================
# Extractor de hora
# =========================
def _extract_time(text: str):
    """
    Devuelve (hour, minute, ampm, explicit_ampm: bool) o None.
    Reglas:
      - Para horas tipo '6' exigimos el prefijo 'a las ' (evita confundir '20' del día).
      - HH:MM siempre válido.
      - '8 horas con 10'/'8 h y 5' válido.
      - Periodos naturales definen AM/PM.
    """
    t = text.lower()

    # Periodos absolutos
    if "a medianoche" in t:
        return (12, 0, "am", True)  # 00:00
    if any(p in t for p in ["al mediodía", "al mediodia", "a mediodía", "a mediodia"]):
        return (12, 0, "pm", True)  # 12:00

    # Periodos relativos
    period = None
    if any(x in t for x in ["de la mañana", "en la mañana", "por la mañana"]):
        period = "am"
    elif any(x in t for x in ["de la tarde", "en la tarde", "por la tarde"]):
        period = "pm"
    elif any(x in t for x in ["de la noche", "en la noche", "por la noche"]):
        period = "pm"
    elif any(x in t for x in ["de la madrugada", "en la madrugada", "por la madrugada"]):
        period = "am"

    # 1) HH:MM (am/pm opcional)
    m = re.search(r"\b(\d{1,2})\s*:\s*(\d{2})\b\s*(am|pm|a\.m\.|p\.m\.)?", t)
    if m:
        h = int(m.group(1)); mi = int(m.group(2)); ampm = m.group(3)
        if period and not ampm:
            ampm = period
        return (h, mi, ampm, ampm is not None or period is not None)

    # 2) “a las 6” (am/pm opcional)  ← EXIGIMOS “a las ”
    m = re.search(r"\ba\s+las\s+(\d{1,2})\b\s*(am|pm|a\.m\.|p\.m\.)?", t)
    if m:
        h = int(m.group(1)); ampm = m.group(2)
        if period and not ampm:
            ampm = period
        return (h, 0, ampm, ampm is not None or period is not None)

    # 3) “8 horas con 10” / “8 h y 5”
    m = re.search(
        r"\b(\d{1,2})\s*(?:horas?|h)\s*(?:con|y)?\s*(\d{1,2})?\s*(?:minutos?|mins?|m)?\s*(am|pm|a\.m\.|p\.m\.)?",
        t
    )
    if m:
        h = int(m.group(1)); mi = int(m.group(2)) if m.group(2) else 0; ampm = m.group(3)
        if period and not ampm:
            ampm = period
        return (h, mi, ampm, ampm is not None or period is not None)

    return None


# =========================
# Parser principal
# =========================
def extract_task_and_datetime(text: str) -> Tuple[Optional[str], Optional[datetime]]:
    """
    Devuelve:
      - título natural (texto exacto SIN 'recuérdame'; mantiene 'mañana/en 5 min', etc.)
      - datetime naive (interpretado en America/Lima)
    Si el texto es inválido, devuelve (None, None)
    """
    if not text or not isinstance(text, str):
        return None, None

    raw = text.strip()
    if not is_meaningful_command(raw):
        return None, None

    title_natural = _strip_triggers_keep_natural(raw)
    txt = raw.lower()
    now = _now()

    # --- 0) RELATIVOS: en X minutos/horas/días (opcional hora después)
    m = re.search(r"\ben\s*(\d+)\s*(minutos?|mins?|m)\b", txt)
    if m:
        minutes = int(m.group(1))
        dt_aware = now + timedelta(minutes=minutes)
        return title_natural, _to_naive_local(dt_aware.replace(second=0, microsecond=0))

    m = re.search(r"\ben\s*(\d+)\s*(horas?|h)\b", txt)
    if m:
        hours = int(m.group(1))
        dt_aware = now + timedelta(hours=hours)
        return title_natural, _to_naive_local(dt_aware.replace(second=0, microsecond=0))

    m = re.search(r"\ben\s*(\d+)\s*(d[ií]as?|d)\b", txt)
    if m:
        days = int(m.group(1))
        base = (now + timedelta(days=days)).replace(second=0, microsecond=0)
        hm = _extract_time(txt)
        if hm:
            hour, minute, ampm, explicit_ampm = hm
            if explicit_ampm:
                hour24 = _apply_am_pm(hour, ampm)
                dt_aware = base.replace(hour=hour24, minute=minute)
            else:
                dt_aware = _prefer_pm_if_ambiguous(base, hour, minute)
        else:
            dt_aware = base.replace(hour=_default_hour_for_text(txt), minute=0)
        return title_natural, _to_naive_local(_ensure_not_past(dt_aware))

    # --- 1) PASADO MAÑANA / MAÑANA (día relativo)
    if "pasado mañana" in txt:
        base = (now + timedelta(days=2)).replace(second=0, microsecond=0)
        hm = _extract_time(txt)
        if hm:
            hour, minute, ampm, explicit_ampm = hm
            if explicit_ampm:
                hour24 = _apply_am_pm(hour, ampm)
                dt_aware = base.replace(hour=hour24, minute=minute)
            else:
                dt_aware = _prefer_pm_if_ambiguous(base, hour, minute)
        else:
            dt_aware = base.replace(hour=_default_hour_for_text(txt), minute=0)
        return title_natural, _to_naive_local(_ensure_not_past(dt_aware))

    # ¡OJO! 'mañana' (tomorrow) NO debe disparar si el texto dice 'de la mañana' (morning)
    if ("mañana" in txt) and not _has_morning_phrase(txt):
        base = (now + timedelta(days=1)).replace(second=0, microsecond=0)
        hm = _extract_time(txt)
        if hm:
            hour, minute, ampm, explicit_ampm = hm
            if explicit_ampm:
                hour24 = _apply_am_pm(hour, ampm)
                dt_aware = base.replace(hour=hour24, minute=minute)
            else:
                dt_aware = _prefer_pm_if_ambiguous(base, hour, minute)
        else:
            dt_aware = base.replace(hour=_default_hour_for_text(txt), minute=0)
        return title_natural, _to_naive_local(_ensure_not_past(dt_aware))

    # --- 2) DÍAS DE LA SEMANA
    wd = re.search(r"\b(el|este|pr[oó]ximo)\s+(lunes|martes|mi[eé]rcoles|miercoles|jueves|viernes|s[aá]bado|sabado|domingo)\b", txt)
    if wd:
        qualifier = wd.group(1)
        dayname = wd.group(2)
        weekday = WEEKDAYS[dayname.replace("á","a").replace("é","e").replace("í","i").replace("ó","o").replace("ú","u")]
        base_date = _next_weekday(now, weekday, force_next_week=qualifier.startswith("pr"))
        hm = _extract_time(txt)
        if hm:
            hour, minute, ampm, explicit_ampm = hm
            if explicit_ampm:
                hour24 = _apply_am_pm(hour, ampm)
                dt_aware = base_date.replace(hour=hour24, minute=minute, second=0, microsecond=0)
            else:
                dt_aware = _prefer_pm_if_ambiguous(base_date, hour, minute)
        else:
            dt_aware = base_date.replace(hour=_default_hour_for_text(txt), minute=0, second=0, microsecond=0)
        return title_natural, _to_naive_local(_ensure_not_past(dt_aware))

    # --- 3) FECHA EXPLÍCITA "25 de octubre (de 2025)" con hora opcional
    md = re.search(
    r"\b(\d{1,2})\s+de\s+(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)(?:\s+(?:de|del)\s+(\d{4}))?\b",
    txt)
    if md:
        day = int(md.group(1))
        month = MONTHS[md.group(2)]
        year = int(md.group(3)) if md.group(3) else now.year
        try:
            base = datetime(year, month, day, tzinfo=LIMA_TZ)
        except ValueError:
            base = None

        if base:
            # Año automático si sin año y la fecha base ya pasó
            if base <= now and not md.group(3):
                base = base.replace(year=year + 1)

            hm = _extract_time(txt)
            if hm:
                hour, minute, ampm, explicit_ampm = hm
                if explicit_ampm:
                    hour24 = _apply_am_pm(hour, ampm)
                    dt_aware = base.replace(hour=hour24, minute=minute, second=0, microsecond=0)
                else:
                    dt_aware = _prefer_pm_if_ambiguous(base, hour, minute)
            else:
                default_hour = _default_hour_for_text(txt)
                dt_aware = base.replace(hour=default_hour, minute=0, second=0, microsecond=0)

            return title_natural, _to_naive_local(_ensure_not_past(dt_aware))

    # --- 4) HORA SUELTA HOY (si llega aquí sin aclaración)
    hm = _extract_time(txt)
    if hm:
        hour, minute, ampm, explicit_ampm = hm
        base = now.replace(second=0, microsecond=0)
        if explicit_ampm:
            hour24 = _apply_am_pm(hour, ampm)
            candidate = base.replace(hour=hour24, minute=minute)
            if candidate <= now:
                candidate += timedelta(days=1)
            dt_aware = candidate
        else:
            dt_aware = _prefer_pm_if_ambiguous(base, hour, minute)
        return title_natural, _to_naive_local(_ensure_not_past(dt_aware))

    # --- 5) Fallback dateparser (aware en Lima)
    dp = dateparser.parse(
        txt,
        languages=["es"],
        settings={
            "TIMEZONE": "America/Lima",
            "TO_TIMEZONE": "America/Lima",
            "PREFER_DATES_FROM": "future",
            "RETURN_AS_TIMEZONE_AWARE": True,
        }
    )
    if dp:
        return title_natural, _to_naive_local(_ensure_not_past(dp.replace(second=0, microsecond=0)))

    # --- 6) Nada entendible
    return None, None