from io import BytesIO
import unittest

from PIL import Image

from app.services.avatar_service import AvatarError, encode_avatar, MAX_UPLOAD
from app.services.auth_service import display_name, password_error


class AccountTests(unittest.TestCase):
    def image(self, format="PNG"):
        stream = BytesIO()
        Image.new("RGB", (640, 480), "orange").save(stream, format)
        return stream.getvalue()

    def test_name_and_password_policy_shared(self):
        self.assertEqual(display_name("  Đoàn   Hiếu "), "Đoàn Hiếu")
        self.assertIsNone(display_name("x" * 61))
        self.assertTrue(password_error("short", "hi@example.org", "Hiếu"))

    def test_valid_formats_become_square_webp(self):
        for format in ("JPEG", "PNG", "WEBP"):
            converted = encode_avatar(self.image(format), (.25, .0, .5))
            with Image.open(BytesIO(converted)) as output:
                self.assertEqual((output.format, output.size), ("WEBP", (256, 256)))
                self.assertNotIn("exif", output.info)
            self.assertLessEqual(len(converted), 100_000)

    def test_reject_non_images_oversized_and_invalid_crop(self):
        for data, crop in ((b"<svg/>", None), (b"x" * (MAX_UPLOAD + 1), None),
                           (self.image(), (float("nan"), 0, 1)), (self.image(), (1.75, 0, .75))):
            with self.assertRaises(AvatarError):
                encode_avatar(data, crop)

    def test_limits_pixels_and_honors_exif_orientation(self):
        stream = BytesIO()
        Image.new("RGB", (4000, 3500), "white").save(stream, "PNG")
        with self.assertRaises(AvatarError):
            encode_avatar(stream.getvalue())
        raw = Image.new("RGB", (480, 256), "red")
        raw.paste("blue", (240, 0, 480, 256))
        exif = raw.getexif()
        exif[274] = 6  # Xoay 90 độ: nửa phải chuyển xuống dưới.
        stream = BytesIO()
        raw.save(stream, "JPEG", exif=exif)
        with Image.open(BytesIO(encode_avatar(stream.getvalue(), (.5, 1, .5)))) as result:
            r, _, b = result.getpixel((128, 128))
            self.assertGreater(b, r)
