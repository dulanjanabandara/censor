from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import Json

from censor.api.dependencies import AudioServiceDep, UserDep
from censor.api.schemas.audio import AudioRead, CensorOptions, SubtitleOptions
from censor.object_storage import storage
from censor.utils import get_file_path

router = APIRouter(prefix="/audio", tags=["audio"])


@router.get("/", response_model=list[AudioRead])
async def read_all_audios(service: AudioServiceDep, user: UserDep):
    return user.audios


@router.get("/{audio_id}", response_model=AudioRead)
async def read_audio(audio_id: UUID, service: AudioServiceDep, user: UserDep):
    audio = await service.get_audio(audio_id)

    if not audio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Audio not found"
        )

    return audio


@router.post("/", response_model=AudioRead)
async def submit_audio(
    audio_file: UploadFile,
    options: Annotated[Json[CensorOptions], Form()],
    service: AudioServiceDep,
    user: UserDep,
):
    return await service.add_audio(audio_file, user, options)


@router.patch("/{audio_id}", response_model=AudioRead)
async def update_audio(
    audio_id: UUID,
    options: CensorOptions,
    service: AudioServiceDep,
    user: UserDep,
) -> AudioRead:
    audio = await service.update_audio(
        audio_id,
        user,
        options,
    )
    return AudioRead.model_validate(audio)


@router.post("/{audio_id}/subtitles")
async def download_subtitles(
    audio_id: UUID, options: SubtitleOptions, service: AudioServiceDep, user: UserDep
) -> PlainTextResponse:
    subtitles = await service.download_subtitle(audio_id, user, options)
    return PlainTextResponse(
        content=subtitles,
        media_type="application/x-subrip",
        headers={"Content-Disposition": f'attachment; filename="{audio_id}.srt"'},
    )


@router.get("/{audio_id}/download")
async def download_audio(audio_id: UUID, service: AudioServiceDep):
    audio = await service.get_audio(audio_id)

    if not audio or not audio.censored_file_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Audio not found"
        )

    # path = get_file_path(audio.censored_file_path)
    # return FileResponse(path)

    # presigned url
    url = storage.get_file_url(audio.censored_file_path)

    return {"file_url": url}
