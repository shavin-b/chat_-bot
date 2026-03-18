import sys
import pyaudiowpatch as pyaudio
sys.modules['pyaudio'] = pyaudio 
import speech_recognition as sr
import pyttsx3
import screen_brightness_control as sbc
import subprocess
import time
from google import genai  # NEW LIBRARY

# --- CONFIGURATION ---
WAKE_WORD = "friday"
GEMINI_API_KEY = "AIzaSyBp9m4ZjqckkMrCruzQBApXsX2JbfPXJ6s" 

class FridayAI:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.stop_flag = False
        self.voice_id = None
        
        # Initialize NEW Gemini Client
        self.client = genai.Client(api_key=GEMINI_API_KEY)
        
        # Get voice ID
        temp_engine = pyttsx3.init()
        voices = temp_engine.getProperty('voices')
        self.voice_id = voices[1].id if len(voices) > 1 else voices[0].id
        del temp_engine

    def speak(self, text: str):
        print(f"Friday: {text}")
        try:
            engine = pyttsx3.init()
            engine.setProperty('voice', self.voice_id)
            engine.setProperty('rate', 200)
            engine.say(text)
            engine.runAndWait()
            engine.stop()
        except Exception as e:
            print(f"Speech Error: {e}")

    def get_gemini_response(self, prompt: str, max_retries=3):
        delay = 2
        for attempt in range(max_retries):
            try:
                # We use the highly-available Lite model to prevent the 429 quota crash
                response = self.client.models.generate_content(
                    model="gemini-2.5-flash-lite", 
                    contents=f"Answer in one short sentence: {prompt}"
                )
                return response.text
            except Exception as e:
                if '429' in str(e):
                    print(f"System: Rate limit hit. Retrying in {delay} seconds (Attempt {attempt + 1}/{max_retries})...")
                    time.sleep(delay)
                    delay *= 2  # Exponential backoff: waits 2s, then 4s, then 8s
                else:
                    # Catches any other API errors without crashing the whole script
                    print(f"Gemini Error: {e}")
                    return "I am having trouble accessing my database."
                    
        return "I am still locked out of the database. Please check my API quota limits."
    def set_brightness(self, level: int):
        try:
            sbc.set_brightness(level)
            self.speak(f"Setting brightness to {level} percent.")
        except:
            self.speak("Manual override required for display hardware.")

    def execute_command(self, text: str):
        command = text.replace(WAKE_WORD, "").strip()
        if not command:
            self.speak("Listening, boss.")
            return

        # Brightness Controls
        if any(word in command for word in ["max", "full", "100"]):
            self.set_brightness(100)
        elif any(word in command for word in ["dim", "minimum", "low"]):
            self.set_brightness(10)
        elif any(word in command for word in ["increase", "brighter", "up"]):
            current = sbc.get_brightness()[0]
            self.set_brightness(min(100, current + 20))
        elif any(word in command for word in ["decrease", "darker", "down"]):
            current = sbc.get_brightness()[0]
            self.set_brightness(max(0, current - 20))
        elif any(word in command for word in ["goodbye", "sleep", "offline"]):
            self.speak("Going offline. Goodbye.")
            self.stop_flag = True
        else:
            # Question for Gemini
            answer = self.get_gemini_response(command)
            self.speak(answer)

    def run(self):
        self.speak("Friday systems online.")
        
        # --- NEW: Hardcode the sensitivity ---
        # Stop the mic from becoming hyper-sensitive in a quiet room
        self.recognizer.dynamic_energy_threshold = False 
        
        # Set a higher baseline (Default is 300). 
        # Increase this to 500 or 600 if it still picks up background noise.
        self.recognizer.energy_threshold = 400 

        while not self.stop_flag:
            try:
                with sr.Microphone() as source:
                    # Give it a full second (instead of 0.5) to calibrate to the room's current silence
                    self.recognizer.adjust_for_ambient_noise(source, duration=1.0)
                    
                    print(f"--- Waiting for '{WAKE_WORD}' ---")
                    
                    # timeout: How long to wait for someone to START speaking
                    # phrase_time_limit: Max length of the command (stops long rambles)
                    audio = self.recognizer.listen(source, timeout=5, phrase_time_limit=5)
                    
                    raw_text = self.recognizer.recognize_google(audio).lower()
                    
                    if WAKE_WORD in raw_text:
                        print(f"User: {raw_text}")
                        self.execute_command(raw_text)

            # Silently ignore when nobody talks (prevents console spam)
            except sr.WaitTimeoutError:
                continue
            # Silently ignore when it hears a noise but can't make out words
            except sr.UnknownValueError:
                continue
            # Catch anything else so the loop doesn't break
            except Exception as e:
                continue
if __name__ == "__main__":
    bot = FridayAI()
    bot.run()