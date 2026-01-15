import speech_recognition as sr

def listen_and_recognize(lang: str = "es-ES") -> str:
    """
    Escucha al usuario desde el micrófono y convierte la voz en texto usando Google Speech Recognition.
    Retorna el texto reconocido o una cadena vacía si hay error.
    """
    recognizer = sr.Recognizer()

    with sr.Microphone() as source:
        print("🎙️ Habla ahora... (presiona Ctrl+C para cancelar)")
        recognizer.pause_threshold = 0.8
        audio = recognizer.listen(source)

    try:
        print("🧠 Procesando el audio...")
        text = recognizer.recognize_google(audio, language=lang)
        print(f"✅ Has dicho: {text}")
        return text
    except sr.UnknownValueError:
        print("❌ No se entendió el audio. Intenta de nuevo.")
        return ""
    except sr.RequestError:
        print("⚠️ No se pudo conectar con el servicio de reconocimiento (verifica tu conexión).")
        return ""

