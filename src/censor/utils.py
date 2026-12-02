from fastapi import HTTPException, UploadFile

UPLOADS_DIR = "data/uploads"

def get_file_path(filename: str) -> str:
    return f"{UPLOADS_DIR}/{filename}"


def save_file(upload_file: UploadFile):
    if not upload_file.filename:
        raise HTTPException(status_code=400, detail="The uploaded audio file must have a filename")

    path = get_file_path(upload_file.filename)
    with open(path, "wb") as buffer:
        buffer.write(upload_file.file.read())
    return path