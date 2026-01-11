import assemblyai as aai
from dotenv import load_dotenv
import os
import time

load_dotenv()
aai.settings.api_key = os.getenv("ASSEMBLY_AI")

class Transcription:

    @staticmethod
    def Transcrire(audio_url: str):
        # Création config
        config = aai.TranscriptionConfig(
            speech_model=aai.SpeechModel.universal,
            speaker_labels=True,
            language_code="fr"
        )

        transcriber = aai.Transcriber(config=config)

        # Transcription (ASYNC, sans poll)
        transcript = transcriber.transcribe(audio_url)

        # Boucle simple pour attendre la fin
        while transcript.status not in ["completed", "error"]:
            time.sleep(5)
            transcript = transcriber.get_transcript(transcript.id)

        if transcript.status == "error":
            raise RuntimeError(transcript.error)

        # Résultat par speakers
        result = {}
        for utt in transcript.utterances:
            speaker = f"Speaker_{utt.speaker}"
            result.setdefault(speaker, [])
            start_s = round(utt.start / 1000, 3)
            end_s = round(utt.end / 1000, 3)
            result[speaker].append((utt.text, start_s, end_s))

        return result
