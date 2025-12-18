"""
AI-Speech Integration code:
  1 - Speech to text (VOSK)
  2 - Generate AI response (google.generativeai as genai)
  3 - Text-to-speech (pyttsx3)
"""

import vosk
import pyaudio
import json
import pygame
import google.generativeai as genai
import pyttsx3
import time
import sys
import os

# ------------------- Config / paths -------------------
VOSK_MODEL_PATH = "../Resources/vosk-model-en-in-0.5/vosk-model-en-in-0.5"
# check this path
LISTEN_SOUND = "../Resources/listen.mp3"   # optional
CONVERT_SOUND = "../Resources/convert.mp3" # optional

# Make sure model path exists
if not os.path.isdir(VOSK_MODEL_PATH):
    raise FileNotFoundError(f"VOSK model not found at {VOSK_MODEL_PATH}. Download and set correct path.")

# ------------------- Initialize audio/UI -------------------
# pygame used only for small UI sound effects (optional)
pygame.mixer.init()

def play_sound_if_exists(path):
    if path and os.path.isfile(path):
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
            # do not block long; just short beep allowed
            while pygame.mixer.music.get_busy():
                pygame.time.Clock().tick(10)
        except Exception as e:
            print("play_sound error:", e)

# ------------------- VOSK init -------------------
model = vosk.Model(VOSK_MODEL_PATH)
# use 16000 sample rate (matches model)
SAMPLE_RATE = 16000
recognizer = vosk.KaldiRecognizer(model, SAMPLE_RATE)

# ------------------- Configure Gemini (google.generativeai) -------------------
# Replace with your real API key. Keep it secret.
genai.configure(api_key="AIzaSyB3UQpiCf-258DOKDo_i9d2BopiFdnLlSY")

# ------------------- pyttsx3 init -------------------
engine = pyttsx3.init()
# optional voice / rate tweaks
engine.setProperty('rate', 150)  # speed (words per minute)
# engine.setProperty('voice', 'some-voice-id')  # optional: list voices to choose

def speak_with_pyttsx3(text):
    """
    Speak text synchronously using pyttsx3.
    """
    if not text:
        return
    engine.say(text)
    engine.runAndWait()

# ------------------- AI generation -------------------
def gemini_api(text):
    """
    Calls google.generativeai. If that fails, returns a fallback string.
    Adjust this to your preferred model call signature if needed.
    """
    try:
        # Using the pattern you had; some genai versions may differ.
        model_obj = genai.GenerativeModel(model_name="gemini-2.5-flash")
        # generate_content may require structured args depending on genai version
        response = model_obj.generate_content(text)
        # Some responses expose `.text` or `.result` — handle defensively:
        resp_text = ""
        if hasattr(response, "text"):
            resp_text = response.text
        elif isinstance(response, dict) and "text" in response:
            resp_text = response["text"]
        else:
            # best-effort stringify
            resp_text = str(response)
        return resp_text.strip()
    except Exception as e:
        print("Gemini API error:", e)
        # safe fallback so the loop continues rather than breaking
        return "Sorry, I couldn't reach the AI model right now. Please try again."

# ------------------- Speech-to-Text (VOSK) -------------------
def listen_with_vosk(timeout_seconds=10):
    """
    Listen from microphone and return the recognized text.
    Returns empty string on silence/timeout.
    """
    pa = pyaudio.PyAudio()
    try:
        stream = pa.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=SAMPLE_RATE,
            input=True,
            frames_per_buffer=4096
        )
    except Exception as e:
        pa.terminate()
        raise RuntimeError("Failed to open microphone stream: " + str(e))

    stream.start_stream()
    print("Listening... (speak now)")
    play_sound_if_exists(LISTEN_SOUND)

    start_time = time.time()
    final_text = ""
    try:
        while True:
            if time.time() - start_time > timeout_seconds:
                # timeout — return whatever we have or empty
                break
            try:
                data = stream.read(4096, exception_on_overflow=False)
            except Exception as e:
                print("Stream read error:", e)
                continue

            if len(data) == 0:
                continue

            if recognizer.AcceptWaveform(data):
                play_sound_if_exists(CONVERT_SOUND)
                result = recognizer.Result()
                # the result is a JSON string with a "text" field
                try:
                    result_json = json.loads(result)
                    final_text = result_json.get("text", "")
                except Exception:
                    final_text = result
                print("Recognized:", final_text)
                break
            # else partial result could be obtained by recognizer.PartialResult()
        # end while
    finally:
        try:
            stream.stop_stream()
            stream.close()
        except Exception:
            pass
        pa.terminate()

    return final_text.strip()

# ------------------- Main loop -------------------
if __name__ == "__main__":
    print("Starting AI-Speech loop. Press Ctrl+C to quit.")
    try:
        while True:
            text = listen_with_vosk(timeout_seconds=12)
            if not text:
                print("No speech detected (timeout or silence). Try again.")
                continue

            # Generate AI response
            print("Sending to AI...")
            ai_response = gemini_api(text)
            print("AI says:", ai_response)

            # Speak response using pyttsx3
            speak_with_pyttsx3(ai_response)

            # small pause to avoid echo / re-trigger
            time.sleep(0.5)

    except KeyboardInterrupt:
        print("\nExiting on user interrupt.")
        try:
            engine.stop()
        except Exception:
            pass
        sys.exit(0)
