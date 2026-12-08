import io
import mimetypes
from datetime import timedelta
from typing import BinaryIO

import boto3
from botocore.config import Config
from pydub import AudioSegment

from censor.config import settings


class ObjectStorage:
    def __init__(self):
        self.client = boto3.client(
            service_name="s3",
            aws_access_key_id=settings.R2_ACCESS_KEY_ID,
            aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY,
            endpoint_url=settings.R2_ENDPOINT_URL,
            region_name="auto",
            config=Config(signature_version="s3v4"),
        )
        self.bucket_name = settings.R2_BUCKET_NAME

    def upload_file(self, file: BinaryIO, key: str, content_type: str | None) -> None:
        file.seek(0)
        extra_args = {"ContentType": content_type} if content_type else None
        self.client.upload_fileobj(
            Fileobj=file,
            Bucket=self.bucket_name,
            Key=key,
            ExtraArgs=extra_args,
        )

    def download_file(self, key: str) -> BinaryIO:
        # response = self.client.get_object(Bucket=self.bucket_name, Key=key)
        # body = response["Body"]
        # try:
        #     return BytesIO(body.read())
        # finally:
        #     body.close()
        buf = io.BytesIO()
        self.client.download_fileobj(Bucket=self.bucket_name, Key=key, Fileobj=buf)
        buf.seek(0)
        return buf

    def get_file_url(self, key: str, expiry: timedelta = timedelta(hours=1)) -> str:
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket_name, "Key": key},
            ExpiresIn=int(expiry.total_seconds()),
        )

    def upload_audio(self, audio: AudioSegment, key: str, format: str) -> None:
        audio_file = io.BytesIO()
        audio.export(audio_file, format=format)
        audio_file.seek(0)
        content_type = mimetypes.guess_type(f"audio.{format}")[0]
        self.upload_file(audio_file, key, content_type)

    def download_audio(self, key: str) -> AudioSegment:
        return AudioSegment.from_file(self.download_file(key))


storage = ObjectStorage()
