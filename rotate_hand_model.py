"""
Emma voice control (no sensors) — listen and perform servo actions.

Requirements:
 - vosk
 - pyaudio
 - pyttsx3
 - cvzone (for SerialObject) and your Arduino listening on the serial port
 - a VOSK model folder at ../Resources/vosk-model-small-en-us-0.15 (or change path below)
"""

import vosk
import pyaudio
import json
import pyttsx3
from time import sleep
from cvzone.SerialModule import SerialObject

# ------------------- Init hardware & TTS -------------------
arduino = SerialObject(digits=3)

# Default servo positions (LServo, RServo, HServo)
last_positions = [180, 0, 90]

# TTS engine
engine = pyttsx3.init()
def speak(text):
    try:
        engine.say(text)
        engine.runAndWait()
    except Exception as e:
        print("TTS error:", e)

# ------------------- Fixed move_servo (smooth interpolation) -------------------
def move_servo(target_positions, delay=0.0005):
    """
    Smooth smooth interpolation to target_positions = [L, R, H]
    """
    global last_positions
    if not isinstance(target_positions, (list, tuple)) or len(target_positions) != 3:
        print("move_servo: invalid target_positions:", target_positions)
        return

    # calculate absolute differences
    diffs = [abs(int(target_positions[i]) - int(last_positions[i])) for i in range(3)]
    max_steps = max(diffs)
    if max_steps == 0:
        return

    # step from 1..max_steps inclusive using float interpolation and rounding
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

    # finalize last_positions
    last_positions = [int(target_positions[0]), int(target_positions[1]), int(target_positions[2])]

# ------------------- Hello gesture (reuse) -------------------
def hello_gesture():
    global last_positions
    orig = last_positions[:]
    move_servo([orig[0], 180, orig[2]])
    for _ in range(3):
        move_servo([orig[0], 150, orig[2]])
        move_servo([orig[0], 180, orig[2]])
    move_servo([orig[0], orig[1], orig[2]])

# ------------------- Simple action helpers -------------------
def rotate_hand_clockwise():
    """Rotate hand/arm in a simple two-step rotation (no sensors)."""
    # remember original
    orig = last_positions[:]
    # swing right-hand out and rotate (simulate rotation by moving between two angles)
    move_servo([orig[0], 130, orig[2]], delay=0.002)  # out
    move_servo([orig[0], 180, orig[2]], delay=0.002)  # rotate/up
    move_servo([orig[0], 130, orig[2]], delay=0.002)
    move_servo([orig[0], orig[1], orig[2]], delay=0.002)  # return

def rotate_hand_counterclockwise():
    orig = last_positions[:]
    move_servo([orig[0], 50, orig[2]], delay=0.002)
    move_servo([orig[0], 0, orig[2]], delay=0.002)
    move_servo([orig[0], 50, orig[2]], delay=0.002)
    move_servo([orig[0], orig[1], orig[2]], delay=0.002)

def rotate_head_left():
    orig = last_positions[:]
    # head servo is index 2, move left (smaller angles)
    move_servo([orig[0], orig[1], 60], delay=0.001)
    sleep(0.25)
    move_servo([orig[0], orig[1], orig[2]], delay=0.001)

def rotate_head_right():
    orig = last_positions[:]
    # head servo index 2, move right (larger angles)
    move_servo([orig[0], orig[1], 120], delay=0.001)
    sleep(0.25)
    move_servo([orig[0], orig[1], orig[2]], delay=0.001)

def reset_position():
    move_servo([180, 0, 90], delay=0.001)

# ------------------- VOSK listening -------------------
VOSK_MODEL_PATH = "../Resources/vosk-model-small-en-us-0.22"
# adjust if needed
SAMPLE_RATE = 16000
CHUNK = 4096

# load model
try:
    model = vosk.Model(VOSK_MODEL_PATH)
    recognizer = vosk.KaldiRecognizer(model, SAMPLE_RATE)
except Exception as e:
    print("VOSK model load error:", e)
    raise

def listen_once():
    """
    Capture a single spoken phrase from microphone using VOSK and return lowercased text.
    """
    mic = pyaudio.PyAudio()
    try:
        stream = mic.open(format=pyaudio.paInt16, channels=1,
                          rate=SAMPLE_RATE, input=True,
                          frames_per_buffer=CHUNK)
    except Exception as e:
        print("Mic open error:", e)
        mic.terminate()
        return ""

    stream.start_stream()
    print("Listening for a command... (say a short command like 'ai rotate your hand')")

    text = ""
    try:
        while True:
            data = stream.read(CHUNK, exception_on_overflow=False)
            if recognizer.AcceptWaveform(data):
                res = recognizer.Result()
                try:
                    text = json.loads(res).get("text", "")
                except Exception:
                    text = ""
                break
            # else partial results keep listening (could implement timeout)
    except KeyboardInterrupt:
        print("Interrupted")
    except Exception as e:
        print("Listening error:", e)
    finally:
        try:
            stream.stop_stream()
            stream.close()
        except Exception:
            pass
        mic.terminate()

    print("Heard:", text)
    return text.lower().strip()

# ------------------- Command dispatcher -------------------
def handle_command(text):
    """
    Map recognized text to actions.
    """
    if not text:
        return

    # Basic normalization
    t = text.lower()

    # greetings / wave
    if any(p in t for p in ["hello emma", "wave", "hello"]):
        print("Action: hello_gesture")
        speak("Hello")
        hello_gesture()
        return

    # rotate hand (clockwise)
    if "rotate your hand" in t or "rotate hand" in t or ("rotate" in t and "hand" in t) or "rotate your arm" in t:
        # decide direction words
        if "counter" in t or "anti" in t or "left" in t:
            print("Action: rotate hand counterclockwise")
            speak("Rotating hand counterclockwise")
            rotate_hand_counterclockwise()
        else:
            print("Action: rotate hand clockwise")
            speak("Rotating hand")
            rotate_hand_clockwise()
        return

    # rotate head
    if "rotate head" in t or ("rotate" in t and "head" in t) or "turn head" in t:
        # decide left or right
        if "left" in t:
            print("Action: rotate head left")
            speak("Turning my head left")
            rotate_head_left()
        elif "right" in t:
            print("Action: rotate head right")
            speak("Turning my head right")
            rotate_head_right()
        else:
            # default small look left then right
            print("Action: rotate head right then left")
            speak("Turning my head")
            rotate_head_right()
            sleep(0.15)
            rotate_head_left()
        return

    # reset / home
    if any(p in t for p in ["reset", "home position", "go home", "reset position"]):
        print("Action: reset")
        speak("Resetting position")
        reset_position()
        return

    # stop / silence — go to neutral
    if any(p in t for p in ["stop", "be quiet", "shut up"]):
        print("Action: stop - go neutral")
        speak("Okay")
        reset_position()
        return

    # fallback
    print("Unknown command:", t)
    speak("Sorry, command not recognized.")

# ------------------- Main loop -------------------
if __name__ == "__main__":
    print("Emma Voice Control starting. Say commands like 'ai rotate your hand', 'rotate head left', 'wave', 'reset'.")
    speak("Emma is ready")
    try:
        while True:
            cmd = listen_once()
            handle_command(cmd)
            # small pause before listening again
            sleep(0.2)
    except KeyboardInterrupt:
        print("Exiting — goodbye.")
        speak("Goodbye")
