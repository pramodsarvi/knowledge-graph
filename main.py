import os
import uuid
import subprocess
import time
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from src.graph import graph
from openai import OpenAI

# Load environment variables
load_dotenv()

def record_audio(filename="input.wav"):
    print("\nPrepare to speak...")
    # Small delay to ensure user is ready
    time.sleep(0.5)
    
    # Start recording using arecord (standard on Linux)
    # 16kHz, Monte, 16-bit is standard for ASR
    print("Recording... Press ENTER to stop.")
    try:
        process = subprocess.Popen(
            ["arecord", "-f", "S16_LE", "-r", "16000", "-c", "1", "-t", "wav", filename], 
            stdout=subprocess.DEVNULL, 
            stderr=subprocess.DEVNULL
        )
        
        # Wait for user input to stop
        input()
        
    except FileNotFoundError:
        print("Error: 'arecord' not found. Please install alsa-utils.")
        return False
    finally:
        # Ensure process is terminated
        if 'process' in locals():
            process.terminate()
            process.wait()
    
    print("Recording stopped.")
    return True

def transcribe_audio(filename="input.wav"):
    try:
        client = OpenAI()
        with open(filename, "rb") as audio_file:
            print("Transcribing...")
            transcription = client.audio.transcriptions.create(
                model="whisper-1", 
                file=audio_file
            )
        return transcription.text
    except Exception as e:
        print(f"Error during transcription: {e}")
        return None

def main():
    print("Graph Agent Initialized.")
    print("Type 'exit' to quit.")
    print("Type 'v' or 'voice' to switch to voice input mode for a turn.")
    
    user_id = "user_123"
    conversation_id = str(uuid.uuid4())
    
    # Initialize state
    state = {
        "messages": [],
        "user_id": user_id,
        "conversation_id": conversation_id
    }
    
    while True:
        user_input = input("\nUser (text or 'v'): ")
        
        if user_input.lower() in ["exit", "quit"]:
            break
            
        if user_input.lower() in ["v", "voice"]:
            # Record audio
            audio_file = "user_input.wav"
            if record_audio(audio_file):
                transcribed_text = transcribe_audio(audio_file)
                if transcribed_text:
                    print(f"Transcribed: {transcribed_text}")
                    user_input = transcribed_text
                    # Clean up
                    if os.path.exists(audio_file):
                        os.remove(audio_file)
                else:
                    continue
            else:
                continue

        # Add user message to state
        state["messages"].append(HumanMessage(content=user_input))
        
        # Run the graph
        try:
            result = graph.invoke(state)
            
            # Update state with result
            state = result
            
            # Print the last message (assistant response)
            if state["messages"]:
                last_message = state["messages"][-1]
                print(f"Assistant: {last_message.content}")
        except Exception as e:
            print(f"Error invoking graph: {e}")

if __name__ == "__main__":
    main()
