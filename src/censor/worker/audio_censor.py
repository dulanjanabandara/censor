from pathlib import Path
from typing import Any, cast
from uuid import UUID

import whisperx
from better_profanity import profanity
from celery import Task
from pydub import AudioSegment
from pydub.generators import Sine
from sqlalchemy.orm import sessionmaker
from sqlmodel import Session, create_engine

# from rich import print_json
from censor.api.schemas.audio import Word
from censor.config import settings
from censor.database.models import Audio, AudioStatus
from censor.object_storage import storage


class AudioCensor(Task):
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

        # self._asr_model: Any = whisperx.load_model(
        #     self.model_name,
        #     self.device,
        #     compute_type=self.compute_type,
        # )
        # self._alignment_model, self._alignment_metadata = whisperx.load_align_model(
        #     language_code=self.language,
        #     device=self.device,
        # )

        self._asr_model: Any = None
        self._alignment_model, self._alignment_metadata = None, None
        self.punctuation_table = str.maketrans("", "", ".,!?;:()[]{}\"'")
        self.engine = create_engine(url=settings.DB_URL.replace("asyncpg", "psycopg2"))
        self.session_local = sessionmaker(
            bind=self.engine, class_=Session, expire_on_commit=False
        )

    def transcribe_audio(self, audio_path: str) -> list[Word]:
        """Return timestamped, word-aligned transcript segments for an audio file."""

        if self._asr_model is None:
            self._asr_model = whisperx.load_model(
                self.model_name,
                self.device,
                compute_type=self.compute_type,
            )

        if self._alignment_model is None or self._alignment_metadata is None:
            self._alignment_model, self._alignment_metadata = whisperx.load_align_model(
                language_code=self.language,
                device=self.device,
            )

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

    def detect_profanity(
        self, word_segments: list[Word], user_list: list[str] | None
    ) -> list[Word]:
        """Mark each word segment according to the profanity filter."""
        flagged_segments = []
        for segment in word_segments:
            # Remove punctuation marks from the word using string translation
            word = segment["word"].translate(self.punctuation_table)

            flagged_segment = segment.copy()
            flagged_segment["flagged"] = profanity.contains_profanity(
                segment["word"]
            ) or (user_list is not None and word.lower() in user_list)
            flagged_segments.append(flagged_segment)

        return flagged_segments

    def render_audio(
        self,
        input_path: str,
        output_path: str,
        word_segments: list[Word],
        beep: bool = True,
        sound_effect_path: str | None = None,
    ) -> None:
        """Replace flagged words with a beep, sound effect, or silence."""
        # audio = AudioSegment.from_file(input_path)
        audio = storage.download_audio(input_path)
        mute_intervals: list[tuple[int, int]] = []

        for segment in word_segments:
            if not segment.get("flagged", False):
                continue

            start_ms = max(0, round(segment["start"] * 1000))
            end_ms = min(len(audio), round(segment["end"] * 1000))
            if start_ms < end_ms:
                mute_intervals.append((start_ms, end_ms))

        merged_intervals: list[tuple[int, int]] = []
        for start_ms, end_ms in sorted(mute_intervals):
            if merged_intervals and start_ms <= merged_intervals[-1][1]:
                previous_start, previous_end = merged_intervals[-1]
                merged_intervals[-1] = (previous_start, max(previous_end, end_ms))
            else:
                merged_intervals.append((start_ms, end_ms))

        output_audio: AudioSegment = audio
        if merged_intervals:
            sound_effect: AudioSegment | None = None
            if not beep and sound_effect_path is not None:
                # sound_effect = (
                #     AudioSegment.from_file(sound_effect_path)
                #     .set_frame_rate(audio.frame_rate)
                #     .set_channels(audio.channels)
                #     .set_sample_width(audio.sample_width)
                # )
                sound_effect = storage.download_audio(sound_effect_path)
                if sound_effect is None:
                    raise TypeError("sound_effect_path did not produce audio")
                if not isinstance(sound_effect, AudioSegment):
                    raise TypeError(
                        "sound_effect_path did not produce an audio segment"
                    )
                if len(sound_effect) == 0:
                    raise ValueError("sound_effect_path must contain audio")

            output_audio = cast(
                AudioSegment,
                audio[: merged_intervals[0][0]],
            )
            for index, (start_ms, end_ms) in enumerate(merged_intervals):
                if index > 0:
                    gap = cast(
                        AudioSegment,
                        audio[merged_intervals[index - 1][1] : start_ms],
                    )
                    output_audio = output_audio + gap
                if beep:
                    replacement = Sine(
                        1000,
                        sample_rate=audio.frame_rate,
                    ).to_audio_segment(
                        duration=end_ms - start_ms,
                        volume=-3,
                    )
                elif sound_effect is not None:
                    duration_ms = end_ms - start_ms
                    repetitions = (duration_ms + len(sound_effect) - 1) // len(
                        sound_effect
                    )
                    replacement = (sound_effect * repetitions)[:duration_ms]
                    if not isinstance(replacement, AudioSegment):
                        raise TypeError("sound effect repetition did not produce audio")
                else:
                    replacement = AudioSegment.silent(
                        duration=end_ms - start_ms,
                        frame_rate=audio.frame_rate,
                    )
                replacement = replacement.set_channels(audio.channels).set_sample_width(
                    audio.sample_width,
                )
                output_audio = output_audio + replacement
            output_audio = output_audio + cast(
                AudioSegment,
                audio[merged_intervals[-1][1] :],
            )

        output_format = Path(output_path).suffix.lstrip(".").lower()
        if not output_format:
            raise ValueError("output_path must have a file extension")
        if output_format == "m4a":
            output_format = "mp4"

        # output_audio.export(output_path, format=output_format)
        storage.upload_audio(audio, output_path, format=output_format)

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        del exc, task_id, einfo
        id = args[0] if args else kwargs.get("id")
        if id is not None:
            with self.session_local() as session:
                audio = session.get(Audio, UUID(id))
                if audio is not None:
                    audio.status = AudioStatus.FAILED
                    session.add(audio)
                    session.commit()


# if __name__ == "__main__":
#     ac = AudioCensor()
#     words = ac.transcribe_audio("./sample.m4a")

#     ac.mute_audio(
#         input_path="./sample.m4a",
#         output_path="./sample-censored.m4a",
#         word_segments=ac.detect_profanity(words),
#         beep=True,
#     )

#     print_json(data=ac.detect_profanity(words))
