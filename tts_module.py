# tts_module.py
import pyttsx3
from queue import Queue
from threading import Thread

# ===================== CONFIG TTS =====================
ENGINE = pyttsx3.init()

# Forzar voz en español si está disponible
try:
    voices = ENGINE.getProperty("voices")
    es_voice_id = None
    for v in voices:
        name = (v.name or "").lower()
        vid = (v.id or "").lower()
        if "spanish" in name or "es_" in vid or "es-" in vid or "español" in name:
            es_voice_id = v.id
            break
    if es_voice_id:
        ENGINE.setProperty("voice", es_voice_id)
    else:
        print("⚠️ [TTS] No encontré voz en español. Uso la predeterminada.")
except Exception as e:
    print(f"⚠️ [TTS] No pude listar/seleccionar voces: {e}")

# Ajustes de tono
ENGINE.setProperty("rate", 170)   # velocidad
ENGINE.setProperty("volume", 1.0) # volumen máximo

# ===================== COLA Y WORKER =====================
_tts_queue: Queue[str] = Queue()
_worker_started = False

def _worker():
    while True:
        text = _tts_queue.get()
        try:
            ENGINE.say(text)
            ENGINE.runAndWait()
        except Exception as e:
            print(f"[TTS ERROR] {e}")
        finally:
            _tts_queue.task_done()

def _ensure_worker():
    global _worker_started
    if not _worker_started:
        t = Thread(target=_worker, daemon=True)
        t.start()
        _worker_started = True

# ===================== API PÚBLICA =====================
def speak(text: str, enabled: bool = True):
    """Encola un texto para ser hablado por un único motor TTS compartido."""
    if not enabled:
        return
    if not isinstance(text, str) or not text.strip():
        return
    _ensure_worker()
    _tts_queue.put(text.strip())

