import os
import tempfile
import threading

from fastapi import Body, FastAPI, File, UploadFile

from brain import Brain

app = FastAPI()
# Delete this file to make everyone forget their fights
brain = Brain(experiencePath=os.path.join(os.path.dirname(os.path.abspath(__file__)), "experience.json"))
brainLock = threading.Lock()
speech = None
speechError = "Whisper is still loading"


def loadSpeech():
    """Load Whisper in the background, so the brain works at once and also without a microphone."""
    global speech, speechError
    try:
        from speech_engine import SpeechEngine
        speech = SpeechEngine(model_size="base")
    except Exception as error:
        speechError = f"Voice is off: {error}"
        print(speechError)


# These are plain functions, not async, so transcribing never holds up /think

@app.post("/think")
def think(world: dict = Body(...)):
    with brainLock:
        return brain.think(world)


@app.post("/process_audio")
def processAudio(file: UploadFile = File(...)):
    if speech is None:
        return {"status": "error", "message": speechError}

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as audio:
        audio.write(file.file.read())
    try:
        text = speech.transcribe(audio.name)
        print(f"User said: {text}")
        with brainLock:
            commands = brain.hearVoice(text)
        if commands:
            return {"status": "success", "command": ", ".join(commands)}
        return {"status": "ignored", "reason": "No intent found"}
    except Exception as error:
        print(f"Error processing: {error}")
        return {"status": "error", "message": str(error)}
    finally:
        os.remove(audio.name)


if __name__ == "__main__":
    import uvicorn
    threading.Thread(target=loadSpeech, daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=8000, access_log=False)
