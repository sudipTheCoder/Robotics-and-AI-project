"""
Step 3: Text to Speech model (FREE - pyttsx3)
"""

import io
import pygame
import  pyttsx3

# Initialize pyttsx3
engine = pyttsx3.init()

# Function to play audio using pygame
def play_audio(audio_bytes):
    pygame.mixer.init()
    pygame.mixer.music.load(io.BytesIO(audio_bytes))
    pygame.mixer.music.play()
    while pygame.mixer.music.get_busy():
        pygame.time.Clock().tick(10)

# Function to convert text → audio bytes using pyttsx3
def pyttsx3_text_to_speech(text):
    # Save TTS output to an MP3 file
    engine.save_to_file(text, "temp_audio.mp3")
    engine.runAndWait()

    # Read MP3 as bytes
    with open("temp_audio.mp3", "rb") as f:
        audio_content = f.read()

    return audio_content

# Convert text → speech
text = "Hi, I'm a free pyttsx3 text to speech model."
response = pyttsx3_text_to_speech(text)

# Play generated audio
play_audio(response)
