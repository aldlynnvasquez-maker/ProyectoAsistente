// ===================== NOTIFICACIONES =====================
function showNotification(type, title, message) {
    const area = document.getElementById("notification-area");
    const box = document.createElement("div");
    box.className = `notification ${type}`;
    box.innerHTML = `<strong>${title}</strong><p>${message}</p>`;
    area.appendChild(box);
    setTimeout(() => box.remove(), 8000);
}

// ===================== ENVÍO DEL FORMULARIO AJAX =====================
let lastCommand = ""; // Para ambigüedad AM/PM

document.getElementById("reminder-form").addEventListener("submit", async (e) => {
    e.preventDefault();

    const formData = new FormData(e.target);
    const command = formData.get("command").trim();
    lastCommand = command;
    if (!command) return;

    const res = await fetch("/add", { method: "POST", body: formData });
    const data = await res.json();

    if (data.status === "clarify") {
        showClarifyPopup(command);
        return;
    }
    if (data.status === "success") {
        showNotification("success", "✅ Guardado", data.message);
        setTimeout(() => location.reload(), 1200);
    } else {
        showNotification("error", "⚠️ Error", data.message);
    }
});

// ===================== ELIMINAR RECORDATORIO =====================
document.querySelectorAll(".delete-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
        const id = btn.getAttribute("data-id");
        const res = await fetch(`/delete/${id}`, { method: "POST" });
        const data = await res.json();
        if (data.status === "success") {
            showNotification("deleted", "🗑️ Eliminado", data.message);
            setTimeout(() => location.reload(), 800);
        }
    });
});

// ===================== MICRÓFONO VOZ =====================
const voiceBtn = document.getElementById("voice-btn");
const commandInput = document.getElementById("command");

if ("webkitSpeechRecognition" in window) {
    const recognition = new webkitSpeechRecognition();
    recognition.lang = "es-ES";
    recognition.continuous = false;
    recognition.interimResults = false;
    voiceBtn.onclick = () => recognition.start();
    recognition.onresult = (event) => {
        commandInput.value = event.results[0][0].transcript;
    };
} else {
    voiceBtn.style.display = "none";
}

// ===================== POPUP RECORDATORIO =====================
const ding = document.getElementById("notif-audio"); // sonido tipo WhatsApp
function playDing() {
    try { ding.currentTime = 0; ding.play(); } catch (e) {}
}

function showReminderPopup(text, onClose) {
    const popup = document.getElementById("reminder-popup");
    const popupText = document.getElementById("popup-text");
    popupText.textContent = text;
    popup.classList.remove("hidden");

    // Cierre por botón
    const closeBtn = document.getElementById("popup-close");
    const closeHandler = () => {
        popup.classList.add("hidden");
        closeBtn.removeEventListener("click", closeHandler);
        if (typeof onClose === "function") onClose();
    };
    closeBtn.addEventListener("click", closeHandler);

    // Cierre automático a los 5s
    setTimeout(() => {
        if (!popup.classList.contains("hidden")) {
            popup.classList.add("hidden");
            closeBtn.removeEventListener("click", closeHandler);
            if (typeof onClose === "function") onClose();
        }
    }, 5000);
}

// ===================== POPUP AMBIGÜEDAD AM/PM =====================
function showClarifyPopup(commandText) {
    lastCommand = commandText;
    document.getElementById("clarify-popup").classList.remove("hidden");
}
function closeClarifyPopup() {
    document.getElementById("clarify-popup").classList.add("hidden");
}
document.getElementById("clarify-am").addEventListener("click", () => resendWithClarification("am"));
document.getElementById("clarify-pm").addEventListener("click", () => resendWithClarification("pm"));
document.getElementById("clarify-cancel").addEventListener("click", () => {
    closeClarifyPopup();
    showNotification("warning", "Cancelado", "No se guardó el recordatorio");
});
async function resendWithClarification(period) {
    const newText = `${lastCommand} ${period}`;
    const fd = new FormData();
    fd.append("command", newText);
    const res = await fetch("/add", { method: "POST", body: fd });
    const data = await res.json();
    if (data.status === "success") {
        showNotification("success", "✅ Listo", data.message);
        closeClarifyPopup();
        setTimeout(() => location.reload(), 1000);
    } else {
        showNotification("error", "⚠️ Error", "No se pudo guardar");
    }
}

// ===================== LIMPIAR VENCIDOS =====================
const clearBtn = document.getElementById("clear-vencidos-btn");
if (clearBtn) {
    clearBtn.addEventListener("click", async () => {
        const res = await fetch("/delete_all_vencidos", { method: "POST" });
        const data = await res.json();
        if (data.status === "success") {
            showNotification("deleted", "🗑️ Historial limpiado", "Se eliminaron todos los vencidos");
            setTimeout(() => location.reload(), 800);
        }
    });
}

// ===================== COLA DE POPUPS (UNO A LA VEZ) =====================
let dueQueue = [];
let showingDue = false;

function enqueueDue(items) {
    // Evitar duplicados por id
    const existing = new Set(dueQueue.map(x => x.id));
    items.forEach(it => { if (!existing.has(it.id)) dueQueue.push(it); });
    showNextDue();
}

async function markDone(id) {
    try { await fetch(`/mark_done/${id}`, { method: "POST" }); } catch (e) {}
}

function showNextDue() {
    if (showingDue) return;
    const item = dueQueue.shift();
    if (!item) return;

    showingDue = true;
    playDing();                  // 🔊 sonido
    markDone(item.id);           // ✅ opción C: marcar done al MOSTRAR popup (no antes)
    showReminderPopup(item.title, () => {
        showingDue = false;
        showNextDue();           // mostrar el siguiente si hubiera cola
        // Recargar suave para que el item pase a Vencidos sin molestar
        setTimeout(() => location.reload(), 400);
    });
}

// ===================== POLLING A /api/due =====================
async function pollDueReminders() {
    try {
        const res = await fetch("/api/due");
        const data = await res.json();
        if (data && data.status === "ok" && Array.isArray(data.due) && data.due.length) {
            enqueueDue(data.due);
        }
    } catch (e) {
        console.log("Error en polling:", e);
    }
}

// Intervalo (puedes subir a 15000 en producción)
setInterval(pollDueReminders, 5000);
pollDueReminders();

