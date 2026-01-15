# scheduler_module.py
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime
from reminder_module import list_upcoming
from tts_module import speak
import config

scheduler = BackgroundScheduler()

def check_reminders():
    """Anuncia recordatorios vencidos; no marca done (lo hará el front al mostrar popup)."""
    reminders = list_upcoming(config.DB_PATH)
    now = datetime.now()

    for r in reminders:
        try:
            due = datetime.fromisoformat(r["due_at"])
        except Exception:
            continue

        if due <= now:
            # Estilo amigable
            message = f"Hey, recuerda esto: {r['title']}."
            print(f"🕒 {message}")
            try:
                speak(message, enabled=config.TTS_ENABLED)
            except Exception as e:
                print(f"TTS error: {e}")

def start_scheduler():
    scheduler.add_job(
        check_reminders,
        "interval",
        seconds=30,   # revisa cada 30 segundos
        id="reminder_checker",
        replace_existing=True
    )
    scheduler.start()
    print("✅ Programador de recordatorios iniciado.")

