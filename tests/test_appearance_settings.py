import base64
import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from typing import cast
from unittest.mock import patch

from fastapi import HTTPException, Request

from backend.app import main


class DummyRequest:
    headers = {}


def png_1x1():
    def chunk(kind, payload):
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
    pixel = zlib.compress(b"\x00\xff\x40\x20\xff")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixel) + chunk(b"IEND", b"")


def wallpaper_request(image_bytes, mime="image/png"):
    encoded = base64.b64encode(image_bytes).decode("ascii")
    return main.WallpaperIn(data_url=f"data:{mime};base64,{encoded}")


class AppearanceSettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data_patch = patch.object(main, "DATA_DIR", self.root)
        self.db_patch = patch.object(main, "DB_PATH", self.root / "focusflow.sqlite3")
        self.data_patch.start()
        self.db_patch.start()
        main.migrate()
        self.request = cast(Request, DummyRequest())

    def tearDown(self):
        self.db_patch.stop()
        self.data_patch.stop()
        self.temp.cleanup()

    def test_appearance_preferences_persist_and_are_validated(self):
        saved = main.save_setting(
            "appearance",
            main.SettingIn(value={"type": "simple", "mode": "light", "accent": "blue"}),
            self.request,
        )
        self.assertEqual(saved["value"], {"type": "simple", "mode": "light", "accent": "blue", "wallpaper_url": None})
        self.assertEqual(main.read_settings()["appearance"], saved["value"])
        for accent in ("purple", "pink"):
            color_saved = main.save_setting("appearance", main.SettingIn(value={"accent": accent}), self.request)
            self.assertEqual(color_saved["value"]["accent"], accent)

        with self.assertRaises(HTTPException) as invalid_accent:
            main.save_setting("appearance", main.SettingIn(value={"accent": "ultraviolet"}), self.request)
        self.assertEqual(invalid_accent.exception.status_code, 422)

        with self.assertRaises(HTTPException) as unsupported_key:
            main.save_setting("wallpaper_path", main.SettingIn(value={}), self.request)
        self.assertEqual(unsupported_key.exception.status_code, 400)

    def test_legacy_dark_and_glass_settings_map_without_rewriting_them(self):
        with main.connect() as db:
            db.execute("INSERT INTO settings(key,value) VALUES('theme',?)", (json.dumps({"name": "glass"}),))
        settings = main.read_settings()
        self.assertEqual(settings["appearance"], {"type": "wallpaper", "mode": "dark", "accent": "orange", "wallpaper_url": None})
        with main.connect() as db:
            self.assertEqual(json.loads(db.execute("SELECT value FROM settings WHERE key='theme'").fetchone()[0]), {"name": "glass"})

    def test_wallpaper_upload_stores_validated_image_locally_and_is_replaceable(self):
        first_image = png_1x1()
        result = main.upload_wallpaper(wallpaper_request(first_image), self.request)
        self.assertTrue(result["ok"])
        self.assertEqual(result["size_bytes"], len(first_image))
        gallery = main.list_wallpapers()
        self.assertEqual(len(gallery), 1)
        self.assertEqual((self.root / "wallpapers" / (gallery[0]["id"] + ".png")).read_bytes(), first_image)
        self.assertTrue(gallery[0]["selected"])
        self.assertEqual(main.read_settings()["appearance"]["wallpaper_url"], "/api/settings/wallpaper")
        self.assertEqual(main.read_settings()["appearance"]["type"], "wallpaper")
        self.assertEqual(Path(main.read_wallpaper().path), self.root / "wallpapers" / (gallery[0]["id"] + ".png"))

        with patch.object(main, "MAX_WALLPAPER_BYTES", len(first_image) - 1):
            with self.assertRaises(HTTPException) as too_large:
                main.upload_wallpaper(wallpaper_request(first_image), self.request)
        self.assertEqual(too_large.exception.status_code, 413)
        self.assertEqual((self.root / "wallpapers" / (gallery[0]["id"] + ".png")).read_bytes(), first_image)

    def test_wallpaper_type_and_origin_are_checked_before_save(self):
        with self.assertRaises(HTTPException) as invalid_type:
            main.upload_wallpaper(wallpaper_request(b"not an image", "image/png"), self.request)
        self.assertEqual(invalid_type.exception.status_code, 422)
        self.assertFalse((self.root / "theme-wallpaper.png").exists())

        foreign_request = cast(Request, type("ForeignRequest", (), {"headers": {"origin": "https://example.com"}})())
        with self.assertRaises(HTTPException) as foreign_origin:
            main.upload_wallpaper(wallpaper_request(png_1x1()), foreign_request)
        self.assertEqual(foreign_origin.exception.status_code, 403)

    def test_builtin_wallpaper_choice_is_persisted_and_validated(self):
        result = main.save_setting("wallpaper_builtin", main.SettingIn(value={"id": "black"}), self.request)
        self.assertEqual(result, {"ok": True})
        self.assertEqual(main.read_settings()["wallpaper_builtin"], {"id": "black"})
        with self.assertRaises(HTTPException) as invalid:
            main.save_setting("wallpaper_builtin", main.SettingIn(value={"id": "external"}), self.request)
        self.assertEqual(invalid.exception.status_code, 422)

    def test_removing_wallpaper_keeps_other_settings_files_and_records(self):
        main.save_setting("appearance", main.SettingIn(value={"type": "wallpaper", "mode": "light", "accent": "green"}), self.request)
        main.upload_wallpaper(wallpaper_request(png_1x1()), self.request)
        main.create_task(main.TaskIn(title="Keep me", estimated_minutes=30), self.request)
        other_file = self.root / "do-not-delete.txt"
        other_file.write_text("preserve", encoding="utf-8")

        result = main.delete_wallpaper(self.request)

        self.assertTrue(result["ok"])
        self.assertEqual(main.read_settings()["appearance"], {"type": "wallpaper", "mode": "light", "accent": "green", "wallpaper_url": None})
        self.assertEqual(main.tasks()[0]["title"], "Keep me")
        self.assertEqual(other_file.read_text(encoding="utf-8"), "preserve")
        self.assertEqual(main.list_wallpapers(), [])


    def test_gallery_limit_select_and_remove_only_target(self):
        uploaded = [main.upload_wallpaper(wallpaper_request(png_1x1()), self.request) for _ in range(6)]
        items = main.list_wallpapers()
        self.assertEqual(len(items), 5)
        self.assertTrue(all("/" not in item["id"] and item["id"].isalnum() for item in items))
        chosen = items[2]["id"]
        main.select_wallpaper(chosen, self.request)
        self.assertEqual([x["id"] for x in main.list_wallpapers() if x["selected"]], [chosen])
        keep = self.root / "unrelated.dat"
        keep.write_text("keep", encoding="utf-8")
        other_id = items[0]["id"]
        main.delete_gallery_wallpaper(other_id, self.request)
        self.assertFalse((self.root / "wallpapers" / (other_id + ".png")).exists())
        self.assertTrue(keep.exists())
        self.assertEqual([x["id"] for x in main.list_wallpapers() if x["selected"]], [chosen])

    def test_legacy_singleton_is_migrated_on_gallery_access(self):
        data = png_1x1()
        (self.root / "theme-wallpaper.png").write_bytes(data)
        main.save_setting("appearance", main.SettingIn(value={"type": "wallpaper"}), self.request)
        items = main.list_wallpapers()
        self.assertEqual(len(items), 1)
        self.assertFalse((self.root / "theme-wallpaper.png").exists())
        self.assertTrue((self.root / "wallpapers" / (items[0]["id"] + ".png")).exists())


if __name__ == "__main__":
    unittest.main()
