from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, UploadFile, status

from censor.api.dependencies import AudioServiceDep
from censor.api.schemas import AudioRead

router = APIRouter()


@router.get("/audio/{audio_id}", response_model=AudioRead)
async def read_audio(audio_id: UUID, service: AudioServiceDep):
    audio = await service.get_audio(audio_id)

    if not audio:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio not found")

    return audio


@router.post("/audio", response_model=AudioRead)
async def submit_audio(
    request: Request,
    audio_file: UploadFile,
    service: AudioServiceDep
):
    audio = await service.add_audio(audio_file)
    # audio, filename = AudioService(session).add_audio(audio_file)

    # return {
    #     "message": f"Received audio file: {filename}",
    #     "data": {
    #         "id": audio.id,
    #         "url": str(
    #             request.url_for(
    #                 "uploads",
    #                 path=f"censored_{filename}",
    #             )
    #         ),
    #     },
    # }
    return audio
