from flask import Flask, render_template, request, jsonify
from datetime import datetime, timedelta
import re
import config

# DB helpers
from reminder_module import (
    init_db, add_reminder, list_upcoming, delete_reminder,
    get_due_reminders, mark_done, list_all, list_vencidos
)

# NLP & utils
from nlp_module import extract_task_and_datetime, is_meaningful_command, is_ambiguous_time
from scheduler_module import start_scheduler
from utils import format_datetime_es
from tts_module import speak  # <- cola TTS estable

app = Flask(__name__)

DB_PATH = config.DB_PATH
init_db(DB_PATH)


# ========= Validación de fecha =========
def validate_due_date(dt: datetime) -> tuple[bool, str]:
    now = datetime.now()
    if dt < now - timedelta(seconds=getattr(config, "MIN_LEAD_SECONDS", 30)):
        return False, "La fecha ya pasó. Corrige la hora, por favor."
    years = getattr(config, "MAX_YEARS_AHEAD", 2)
    limit = now + timedelta(days=365 * years)
    if dt > limit:
        return False, f"Sólo permito programar hasta {years} años hacia adelante."
    return True, ""


# ========= Home: Pendientes / Vencidos =========
@app.route('/')
def home():
    now = datetime.now()

    # Historial (done=1) → más recientes arriba
    vencidos = list_vencidos(DB_PATH)
    for r in vencidos:
        try:
            dt = datetime.fromisoformat(r['due_at'])
            r['due_at'] = format_datetime_es(dt)
        except Exception:
            pass

    # Pendientes: done=0 y due_at futuro; si due_at ya pasó pero sigue done=0,
    # lo mostramos visualmente en "vencidos" (para no perderlos) hasta que el front los marque.
    pendientes = []
    for r in list_all(DB_PATH):
        if r.get("done", 0) == 1:
            continue
        try:
            dt = datetime.fromisoformat(r["due_at"])
            if dt >= now:
                r["due_at"] = format_datetime_es(dt)
                pendientes.append(r)
            else:
                r_vis = dict(r)
                r_vis["due_at"] = format_datetime_es(dt)
                vencidos.insert(0, r_vis)
        except Exception:
            pendientes.append(r)

    return render_template("index.html", pendientes=pendientes, vencidos=vencidos)


# ========= Agregar =========
@app.route('/add', methods=['POST'])
def add_reminder_route():
    text = request.form.get('command', '').strip()

    if not is_meaningful_command(text):
        # Error amable (y hablado)
        speak("Ups, no entendí bien. Intenta decirlo de otra forma.", enabled=config.TTS_ENABLED)
        return jsonify({"status": "error", "message": "No entendí ningún recordatorio válido."})

    is_relative = re.search(r"\ben\s*\d+\s*(minutos?|mins?|m|horas?|h|d(i|í)as?)\b", text.lower())

    if not is_relative and is_ambiguous_time(text):
        # No hablamos aquí (lo pediste sin TTS en ambigüedad)
        return jsonify({"status": "clarify", "message": "¿Es por la mañana o por la noche?"})

    task, dt = extract_task_and_datetime(text)
    if not task or not dt:
        speak("Perdón, no pude entender la fecha u hora.", enabled=config.TTS_ENABLED)
        return jsonify({"status": "error", "message": "No pude entender la fecha u hora."})

    ok, err_msg = validate_due_date(dt)
    if not ok:
        speak(err_msg, enabled=config.TTS_ENABLED)
        return jsonify({"status": "error", "message": err_msg})

    added = add_reminder(DB_PATH, task, dt)
    if added:
        speak("Perfecto, ya está guardado.", enabled=config.TTS_ENABLED)
        return jsonify({"status": "success", "message": f"Recordatorio guardado: {task}"})

    speak("Uy, no pude guardarlo. Intenta de nuevo.", enabled=config.TTS_ENABLED)
    return jsonify({"status": "error", "message": "Error guardando recordatorio."})


# ========= Eliminar uno =========
@app.route('/delete/<int:reminder_id>', methods=['POST'])
def delete_reminder_route(reminder_id):
    deleted = delete_reminder(DB_PATH, reminder_id)
    if deleted:
        speak("Listo, lo eliminé.", enabled=config.TTS_ENABLED)
        return jsonify({"status": "success", "message": "Se eliminó correctamente."})
    speak("No pude eliminarlo, lo siento.", enabled=config.TTS_ENABLED)
    return jsonify({"status": "error", "message": "Error al eliminar."})


# ========= API: Due (NO marca done; opción C) =========
@app.route('/api/due')
def api_due():
    """
    Devuelve recordatorios vencidos (done=0 y due_at <= ahora local) para que el frontend
    muestre el popup. NO los marca como done aquí (opción C).
    """
    now_iso = datetime.now().isoformat()
    due = get_due_reminders(DB_PATH, now_iso)

    return jsonify({
        "status": "ok",
        "due": [{"id": r["id"], "title": r["title"]} for r in due]
    })


# ========= Marcar done (lo llama el frontend al mostrar el popup) =========
@app.route('/mark_done/<int:reminder_id>', methods=['POST'])
def mark_done_route(reminder_id):
    try:
        ok = mark_done(DB_PATH, reminder_id)
        return jsonify({"status": "success" if ok else "error"})
    except Exception as e:
        print("mark_done error:", e)
        return jsonify({"status": "error"}), 500


# ========= Limpiar todos los vencidos =========
@app.route('/delete_all_vencidos', methods=['POST'])
def delete_all_vencidos_route():
    from reminder_module import delete_all_vencidos
    ok = delete_all_vencidos(DB_PATH)
    if ok:
        speak("Historial de vencidos limpiado.", enabled=config.TTS_ENABLED)
        return jsonify({"status": "success", "message": "Historial limpiado."})
    speak("No pude limpiar el historial.", enabled=config.TTS_ENABLED)
    return jsonify({"status": "error", "message": "Error limpiando historial."})


# ========= Inicio =========
if __name__ == "__main__":
    start_scheduler()  # El scheduler habla solo cuando recuerda (ver scheduler_module.py)
    app.run(debug=True)

