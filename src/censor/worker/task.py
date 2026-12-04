from uuid import UUID

from celery import Celery

from censor.config import settings
from censor.database.models import Audio, AudioStatus
from censor.utils import get_file_path
from censor.worker.audio_censor import AudioCensor

celery_app = Celery("tasks", broker=settings.BROKER_URL)


@celery_app.task(
    base=AudioCensor,
    bind=True,
    name="censor.worker.task.censor_audio_task",
)
def censor_audio_task(self: AudioCensor, id: str) -> None:
    with self.session_local() as session:
        audio = session.get(Audio, UUID(id))
        if audio is None:
            raise LookupError(f"Audio {id} not found")

        audio.status = AudioStatus.PROCESSING
        session.add(audio)
        session.commit()

        input_path = get_file_path(audio.file_path)
        output_path = get_file_path(f"censored_{audio.file_path}")

        try:
            words = self.transcribe_audio(input_path)
            self.mute_audio(
                input_path=input_path,
                output_path=output_path,
                word_segments=self.detect_profanity(words),
            )
        except Exception:  # noqa: BLE001
            audio.status = AudioStatus.FAILED

        audio.censored_file_path = f"censored_{audio.file_path}"
        audio.status = AudioStatus.COMPLETED

        session.add(audio)
        session.commit()
