"""Xác minh và mã hóa lại ảnh, chỉ giữ WebP đã xử lý."""
from io import BytesIO
from math import isfinite
from threading import BoundedSemaphore

from PIL import Image, ImageOps

from app.database import DataSourceError

MAX_UPLOAD = 5 * 1024 * 1024
MAX_PIXELS = 12_000_000
MAX_OUTPUT = 100_000
_image_slot = BoundedSemaphore(1)


class AvatarError(ValueError):
    pass


def encode_avatar(data, crop=None):
    if not 0 < len(data) <= MAX_UPLOAD:
        raise AvatarError("Chọn ảnh có dung lượng tối đa 5 MB.")
    x, y, scale = crop if crop is not None else (.5, .5, 1)
    if not all(isfinite(v) for v in (x, y, scale)) or not (0 <= x <= 1 and 0 <= y <= 1 and .25 <= scale <= 1):
        raise AvatarError("Vùng cắt ảnh không hợp lệ.")
    if not _image_slot.acquire(blocking=False):
        raise DataSourceError("Xử lý ảnh đang bận.")
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as raw:
            if raw.width * raw.height > MAX_PIXELS or max(raw.size) > 8192:
                raise AvatarError("Ảnh vượt giới hạn 12 megapixel hoặc 8.192 px mỗi chiều.")
            if getattr(raw, "is_animated", False):
                raise AvatarError("Chỉ hỗ trợ ảnh tĩnh.")
            oriented = ImageOps.exif_transpose(raw)
            w, h = oriented.size
            side = max(1, round(min(w, h) * scale))
            left, top = round((w - side) * x), round((h - side) * y)
            image = oriented.crop((left, top, left + side, top + side)).resize((256, 256), Image.Resampling.LANCZOS)
            image = image.convert("RGB" if "A" not in image.getbands() else "RGBA")
            image.info.clear()
            for quality in (86, 74, 60, 45, 30):
                output = BytesIO()
                image.save(output, "WEBP", quality=quality)
                if output.tell() <= MAX_OUTPUT:
                    return output.getvalue()
    except (Image.DecompressionBombError, OSError, SyntaxError, OverflowError):
        raise AvatarError("Không đọc được ảnh JPG, PNG hoặc WebP hợp lệ.") from None
    finally:
        _image_slot.release()
    raise AvatarError("Không thể nén ảnh dưới 100 KB. Hãy chọn ảnh khác.")
