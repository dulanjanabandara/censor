from typing import Any

import whisperx
from rich import print_json


class AudioCensor:
    """Transcribe and align audio using models loaded once per instance."""

    def __init__(
        self,
        model_name: str = "small",
        language: str = "en",
        device: str = "cpu",
        compute_type: str = "int8",
        batch_size: int = 4,
    ) -> None:
        self.model_name: str = model_name
        self.language: str = language
        self.device: str = device
        self.compute_type: str = compute_type
        self.batch_size: int = batch_size

        self._asr_model: Any = whisperx.load_model(
            self.model_name,
            self.device,
            compute_type=self.compute_type,
        )
        self._alignment_model: Any
        self._alignment_metadata: Any
        (
            self._alignment_model,
            self._alignment_metadata,
        ) = whisperx.load_align_model(
            language_code=self.language,
            device=self.device,
        )

    def transcribe_audio(self, audio_path: str) -> list[dict[str, Any]]:
        """Return timestamped, word-aligned transcript segments for an audio file."""
        audio = whisperx.load_audio(audio_path)

        transcription = self._asr_model.transcribe(
            audio,
            batch_size=self.batch_size,
            language=self.language,
        )
        aligned_transcription = whisperx.align(
            transcription["segments"],
            self._alignment_model,
            self._alignment_metadata,
            audio,
            self.device,
            return_char_alignments=False,
        )

        # return transcription
        # return aligned_transcription
        return aligned_transcription["word_segments"]
      
ac = AudioCensor()
result = ac.transcribe_audio("./test-censor-1.m4a")

print_json(data=result)