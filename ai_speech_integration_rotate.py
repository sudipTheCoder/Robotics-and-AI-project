"""
Emma — Voice + AI integration with servo control.

Features:
 - VOSK offline STT (listen_with_vosk)
 - google.generativeai (Gemini) for general replies (gemini_api)
 - pyttsx3 for local TTS (speak_with_pyttsx3)
 - SerialObject-based servo control (move_servo, gestures, rotate)
 - Deterministic ignoring of creator/owner questions
"""

import os
import sys
import time
import json
import vosk
import pyaudio
import pyttsx3
import google.generativeai as genai
from time import sleep
from cvzone.SerialModule import SerialObject


# ------------------- Config / paths -------------------
VOSK_MODEL_PATH = "../Resources/vosk-model-en-in-0.5/vosk-model-en-in-0.5"  # change if needed
SAMPLE_RATE = 16000
LISTEN_TIMEOUT = 6  # seconds to wait for a phrase
# Gemini API key (replace with your valid key)
GENAI_API_KEY = "AIzaSyB3UQpiCf-258DOKDo_i9d2BopiFdnLlSY"

# ------------------- Ensure resources exist -------------------
if not os.path.isdir(VOSK_MODEL_PATH):
    raise FileNotFoundError(f"VOSK model not found at {VOSK_MODEL_PATH}")

# ------------------- Hardware / Serial init -------------------
arduino = SerialObject(digits=3)

# default servo positions [LServo, RServo, HServo]
last_positions = [180, 0, 90]

# ------------------- TTS init -------------------
engine = pyttsx3.init()
engine.setProperty('rate', 150)

def speak_with_pyttsx3(text):
    if not text:
        return
    try:
        engine.say(text)
        engine.runAndWait()
    except Exception as e:
        print("TTS error:", e)

# small helper to speak but also sleep a bit afterwards to avoid mic picking up the TTS
def speak_and_pause(text, pause_after=0.45):
    speak_with_pyttsx3(text)
    # short pause so the microphone doesn't immediately pick up the TTS output
    time.sleep(pause_after)

# ------------------- Gemini (genai) init -------------------
genai.configure(api_key=GENAI_API_KEY)

def gemini_api(text):
    try:
        model_obj = genai.GenerativeModel(model_name="gemini-2.5-flash")
        response = model_obj.generate_content(text)
        out = getattr(response, "text", None)
        if not out:
            out = str(response)
        return out.strip()
    except Exception as e:
        print("Gemini API error:", e)
        return "Sorry, I couldn't reach the AI model right now. Please try again."

# ------------------- Servo movement (smooth interpolation) -------------------
def move_servo(target_positions, delay=0.0005):
    global last_positions
    if not isinstance(target_positions, (list, tuple)) or len(target_positions) != 3:
        print("move_servo: invalid target_positions:", target_positions)
        return
    diffs = [abs(int(target_positions[i]) - int(last_positions[i])) for i in range(3)]
    max_steps = max(diffs)
    if max_steps == 0:
        return
    for step in range(1, max_steps + 1):
        current_positions = []
        for i in range(3):
            start = int(last_positions[i])
            end = int(target_positions[i])
            val = start + (end - start) * (step / max_steps)
            current_positions.append(int(round(val)))
        try:
            arduino.sendData(current_positions)
        except Exception as e:
            print("Arduino send error:", e, "positions:", current_positions)
        sleep(delay)
    last_positions[:] = [int(target_positions[0]), int(target_positions[1]), int(target_positions[2])]

# ------------------- Gestures / actions -------------------
def hello_gesture():
    global last_positions
    orig = last_positions[:]
    move_servo([orig[0], 180, orig[2]])
    for _ in range(3):
        move_servo([orig[0], 150, orig[2]])
        move_servo([orig[0], 180, orig[2]])
    move_servo([orig[0], orig[1], orig[2]])

def rotate_hand_clockwise():
    orig = last_positions[:]
    move_servo([orig[0], 130, orig[2]], delay=0.002)
    move_servo([orig[0], 180, orig[2]], delay=0.002)
    move_servo([orig[0], 130, orig[2]], delay=0.002)
    move_servo([orig[0], orig[1], orig[2]], delay=0.002)

def rotate_hand_counterclockwise():
    orig = last_positions[:]
    move_servo([orig[0], 50, orig[2]], delay=0.002)
    move_servo([orig[0], 0, orig[2]], delay=0.002)
    move_servo([orig[0], 50, orig[2]], delay=0.002)
    move_servo([orig[0], orig[1], orig[2]], delay=0.002)

def rotate_head_left():
    orig = last_positions[:]
    move_servo([orig[0], orig[1], 60], delay=0.001)
    sleep(0.25)
    move_servo([orig[0], orig[1], orig[2]], delay=0.001)

def rotate_head_right():
    orig = last_positions[:]
    move_servo([orig[0], orig[1], 120], delay=0.001)
    sleep(0.25)
    move_servo([orig[0], orig[1], orig[2]], delay=0.001)

def reset_position():
    move_servo([180, 0, 90], delay=0.001)

# ------------------- VOSK init -------------------
model = vosk.Model(VOSK_MODEL_PATH)
recognizer = vosk.KaldiRecognizer(model, SAMPLE_RATE)

def listen_with_vosk(timeout_seconds=LISTEN_TIMEOUT):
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
        print("Microphone open error:", e)
        return ""
    stream.start_stream()
    print("Listening... (speak now)")
    start_time = time.time()
    final_text = ""
    try:
        while True:
            if time.time() - start_time > timeout_seconds:
                break
            try:
                data = stream.read(4096, exception_on_overflow=False)
            except Exception as e:
                print("Stream read error:", e)
                continue
            if len(data) == 0:
                continue
            if recognizer.AcceptWaveform(data):
                result = recognizer.Result()
                try:
                    result_json = json.loads(result)
                    final_text = result_json.get("text", "")
                except Exception:
                    final_text = result
                print("Recognized:", final_text)
                break
    finally:
        try:
            stream.stop_stream()
            stream.close()
        except Exception:
            pass
        pa.terminate()
    return final_text.strip()

# ------------------- Command dispatcher (voice commands) -------------------
def handle_command(text):
    if not text:
        return True  # nothing heard; continue main loop

    t = text.lower().strip()
    print("Heard command:", t)

    # 1) Ignore creator/owner questions (explicit requirement)
    if any(q in t for q in [
        "who made you",
        "who created you",
        "who built you",
        "who is your creator",
        "who is your maker"
    ]):
        print("my creator is sudip.")
        # do not reply or call Gemini
        return True

    # 2) Direct commands for gestures and movement
    if any(p in t for p in ["hello emma", "wave", "hello"]):
        print("Action: hello_gesture")
        speak_and_pause("Hello")
        hello_gesture()
        return True

    if ("rotate" in t and "hand" in t) or ("rotate" in t and "arm" in t) or "rotate your hand" in t or "rotate hand" in t:
        # choose direction
        if any(d in t for d in ["counter", "anti", "left"]):
            print("Action: rotate_hand_counterclockwise")
            speak_and_pause("Rotating hand counterclockwise")
            rotate_hand_counterclockwise()
        else:
            print("Action: rotate_hand_clockwise")
            speak_and_pause("Rotating hand")
            rotate_hand_clockwise()
        return True

    if ("rotate" in t and "head" in t) or ("turn head" in t) or ("rotate head" in t):
        if "left" in t:
            print("Action: rotate_head_left")
            speak_and_pause("Turning my head left")
            rotate_head_left()
        elif "right" in t:
            print("Action: rotate_head_right")
            speak_and_pause("Turning my head right")
            rotate_head_right()
        else:
            print("Action: rotate_head (default)")
            speak_and_pause("Turning my head")
            rotate_head_right()
            sleep(0.15)
            rotate_head_left()
        return True

    if any(p in t for p in ["reset", "home position", "go home", "reset position"]):
        print("Action: reset")
        speak_and_pause("Resetting position")
        reset_position()
        return True

    if any(p in t for p in ["stop", "be quiet", "shut up"]):
        print("Action: stop - neutral")
        speak_and_pause("Okay")
        reset_position()
        return True

    # 3) If we reach here, user didn't issue a local command — send to Gemini
    print("No local command matched, sending to Gemini.")
    ai_response = gemini_api(t)
    print("Gemini replied:", ai_response)
    # speak Gemini reply
    speak_and_pause(ai_response)
    return True

# ------------------- Main loop -------------------
if __name__ == "__main__":
    print("Emma AI-Voice control starting. Say commands like 'ai rotate your hand', 'rotate head left', 'wave', or ask general questions.'")
    speak_and_pause("Emma is ready", pause_after=0.6)
    try:
        while True:
            heard = listen_with_vosk(timeout_seconds=LISTEN_TIMEOUT)
            # show exact transcription for debugging
            print("Transcription:", repr(heard))
            handle_command(heard)
            # guard small pause before next listen to reduce immediate re-trigger
            sleep(0.15)
    except KeyboardInterrupt:
        print("Exiting on user interrupt.")
        speak_with_pyttsx3("Goodbye")
        sys.exit(0)
