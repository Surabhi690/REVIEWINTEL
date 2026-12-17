"""Photo uploads for reviews and profile pictures. The file's own bytes decide its type."""
import secrets

from fastapi import HTTPException, UploadFile

from ..config import get_settings


def image_type(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "webp"
    return None


async def save_image(file: UploadFile, limit_mb: int) -> str:
    limit = limit_mb * 1_000_000
    data = await file.read(limit + 1)
    kind = image_type(data)
    if not kind or len(data) > limit:
        raise HTTPException(422, f"Upload a JPG, PNG or WebP image under {limit_mb} MB.")
    folder = get_settings().upload_dir
    folder.mkdir(exist_ok=True)
    name = f"{secrets.token_hex(16)}.{kind}"
    (folder / name).write_bytes(data)
    return name


def delete_image(name: str) -> None:
    if name:
        (get_settings().upload_dir / name).unlink(missing_ok=True)
