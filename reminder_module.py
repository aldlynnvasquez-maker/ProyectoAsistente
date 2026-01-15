import sqlite3
from contextlib import closing
from typing import List, Tuple, Optional, Dict
from datetime import datetime

def _connect(db_path: str):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(db_path: str):
    with closing(_connect(db_path)) as conn:
        cur = conn.cursor()
        cur.execute(
            '''CREATE TABLE IF NOT EXISTS reminders (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   title TEXT NOT NULL,
                   due_at TEXT NOT NULL,
                   created_at TEXT NOT NULL,
                   done INTEGER NOT NULL DEFAULT 0
               )'''
        )
        conn.commit()

def add_reminder(db_path: str, title: str, due_at: datetime) -> int:
    with closing(_connect(db_path)) as conn:
        cur = conn.cursor()
        cur.execute(
            'INSERT INTO reminders (title, due_at, created_at, done) VALUES (?, ?, ?, 0)',
            (title, due_at.isoformat(), datetime.utcnow().isoformat())
        )
        conn.commit()
        return cur.lastrowid

def list_upcoming(db_path: str) -> List[Dict]:
    with closing(_connect(db_path)) as conn:
        cur = conn.cursor()
        cur.execute('SELECT * FROM reminders WHERE done=0 ORDER BY due_at ASC')
        rows = cur.fetchall()
        return [dict(r) for r in rows]

def mark_done(db_path: str, reminder_id: int) -> bool:
    with closing(_connect(db_path)) as conn:
        cur = conn.cursor()
        cur.execute('UPDATE reminders SET done=1 WHERE id=?', (reminder_id,))
        conn.commit()
        return cur.rowcount > 0

def delete_reminder(db_path: str, reminder_id: int) -> bool:
    with closing(_connect(db_path)) as conn:
        cur = conn.cursor()
        cur.execute('DELETE FROM reminders WHERE id=?', (reminder_id,))
        conn.commit()
        return cur.rowcount > 0

def get_due_reminders(db_path: str, now_iso: str):
    with closing(_connect(db_path)) as conn:
        cur = conn.cursor()
        cur.execute('SELECT * FROM reminders WHERE done=0 AND due_at<=? ORDER BY due_at ASC', (now_iso,))
        rows = cur.fetchall()
        return [dict(r) for r in rows]

def delete_reminder(db_path, reminder_id):
    """Elimina un recordatorio por su ID."""
    import sqlite3
    from contextlib import closing

    try:
        with closing(sqlite3.connect(db_path)) as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
            conn.commit()
            return True
    except Exception as e:
        print(f"Error al eliminar recordatorio: {e}")
        return False

def delete_all_vencidos(db_path):
    """Elimina todos los recordatorios vencidos (done = 1)."""
    import sqlite3
    from contextlib import closing

    try:
        with closing(sqlite3.connect(db_path)) as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM reminders WHERE done = 1")
            conn.commit()
            return True
    except Exception as e:
        print(f"Error eliminando vencidos: {e}")
        return False

def list_all(db_path: str):
    """Devuelve todos los recordatorios (hechos y no hechos)."""
    with closing(_connect(db_path)) as conn:
        cur = conn.cursor()
        cur.execute('SELECT * FROM reminders ORDER BY due_at ASC')
        rows = cur.fetchall()
        return [dict(r) for r in rows]

def list_vencidos(db_path: str):
    """Devuelve vencidos (done=1) más recientes primero para historial."""
    with closing(_connect(db_path)) as conn:
        cur = conn.cursor()
        cur.execute('SELECT * FROM reminders WHERE done=1 ORDER BY due_at DESC')
        rows = cur.fetchall()
        return [dict(r) for r in rows]
