from uuid import UUID

from celery import Celery
from sqlmodel import Session

from censor.config import settings
from censor.database.models import Audio, AudioStatus, SoundEffect
from censor.utils import get_file_path
from censor.worker.audio_censor import AudioCensor

celery_app = Celery("tasks", broker=settings.BROKER_URL)


def _get_audio(session: Session, audio_id: str) -> Audio:
    audio = session.get(Audio, UUID(audio_id))
    if audio is None:
        raise LookupError(f"Audio {audio_id} not found")
    return audio


def _mark_failed(session: Session, audio: Audio) -> None:
    audio.status = AudioStatus.FAILED
    session.add(audio)
    session.commit()


@celery_app.task(
    base=AudioCensor,
    bind=True,
    name="censor.worker.task.transcribe_audio_task",
)
def transcribe_audio_task(self: AudioCensor, audio_id: str) -> None:
    with self.session_local() as session:
        audio = _get_audio(session, audio_id)
        audio.status = AudioStatus.PROCESSING
        session.add(audio)
        session.commit()

        try:
            transcription = self.transcribe_audio(audio.file_path)
        except Exception:
            _mark_failed(session, audio)
            raise

        audio.transcription = transcription
        audio.credits_reserved -= audio.duration
        audio.credits_used += audio.duration
        session.add(audio)
        session.commit()


@celery_app.task(
    base=AudioCensor,
    bind=True,
    name="censor.worker.task.detect_profanity_task",
)
def detect_profanity_task(self: AudioCensor, audio_id: str) -> None:
    with self.session_local() as session:
        audio = _get_audio(session, audio_id)
        audio.status = AudioStatus.PROCESSING
        session.add(audio)
        session.commit()

        if audio.transcription is None:
            _mark_failed(session, audio)
            raise ValueError(f"Audio {audio_id} has no stored transcription")

        try:
            audio.transcription = self.detect_profanity(
                audio.transcription,
                audio.user_list,
            )
        except Exception:
            _mark_failed(session, audio)
            raise

        audio.credits_reserved -= audio.duration
        audio.credits_used += audio.duration
        session.add(audio)
        session.commit()


@celery_app.task(
    base=AudioCensor,
    bind=True,
    name="censor.worker.task.render_audio_task",
)
def render_audio_task(self: AudioCensor, audio_id: str) -> None:
    with self.session_local() as session:
        audio = _get_audio(session, audio_id)
        audio.status = AudioStatus.PROCESSING
        session.add(audio)
        session.commit()

        if audio.transcription is None:
            _mark_failed(session, audio)
            raise ValueError(f"Audio {audio_id} has no stored transcription")

        sound_effect_path = None
        if not audio.use_beep and audio.sound_effect_id is not None:
            sound_effect = session.get(SoundEffect, audio.sound_effect_id)
            if sound_effect is None:
                _mark_failed(session, audio)
                raise LookupError(f"Sound effect {audio.sound_effect_id} not found")
            sound_effect_path = get_file_path(sound_effect.file_path)

        output_file_path = f"censored_{audio.file_path}"
        try:
            self.render_audio(
                input_path=audio.file_path,
                output_path=output_file_path,
                word_segments=audio.transcription,
                beep=audio.use_beep,
                sound_effect_path=sound_effect_path,
            )
        except Exception:
            _mark_failed(session, audio)
            raise

        audio.censored_file_path = output_file_path
        audio.status = AudioStatus.COMPLETED
        audio.credits_reserved -= audio.duration
        audio.credits_used += audio.duration
        session.add(audio)
        session.commit()
