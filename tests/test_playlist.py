"""Regression tests for the Matrix IPTV RS playlist pipeline."""
import tempfile
import unittest
from pathlib import Path

from scripts.validate_playlist import validate
from scripts.build_playlist import category, key


class PlaylistValidationTests(unittest.TestCase):
    def write_playlist(self, body):
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False)
        with handle:
            handle.write(body)
        self.addCleanup(Path(handle.name).unlink, missing_ok=True)
        return handle.name

    def test_accepts_valid_entries_and_radio_group(self):
        entries = [
            f'#EXTINF:-1 tvg-id="tv-{i}" group-title="Brasil - Notícias",Canal {i}\nhttps://example.com/{i}.m3u8'
            for i in range(10)
        ]
        entries.append(
            '#EXTINF:-1 tvg-id="radio-browser-abc" group-title="Rádios - RS",Rádio Teste\nhttps://radio.example/stream'
        )
        count, radios = validate(self.write_playlist("#EXTM3U\n" + "\n".join(entries)))
        self.assertEqual(count, 11)
        self.assertEqual(radios, 1)

    def test_rejects_radio_browser_entry_outside_radio_group(self):
        body = (
            "#EXTM3U\n"
            '#EXTINF:-1 tvg-id="radio-browser-abc" group-title="Brasil - Música",Rádio Teste\n'
            "https://radio.example/stream\n"
        )
        with self.assertRaisesRegex(ValueError, "fora da categoria"):
            validate(self.write_playlist(body))

    def test_rejects_unattached_url(self):
        with self.assertRaisesRegex(ValueError, "sem #EXTINF"):
            validate(self.write_playlist("#EXTM3U\nhttps://example.com/stream"))

    def test_rejects_duplicate_urls(self):
        body = "#EXTM3U\n" + "\n".join(
            f'#EXTINF:-1 group-title="Brasil - Notícias",Canal {i}\nhttps://example.com/same'
            for i in range(10)
        )
        with self.assertRaisesRegex(ValueError, "duplicada"):
            validate(self.write_playlist(body))

    def test_radio_and_tv_namespaces_do_not_collide(self):
        tv = {"meta": "#EXTINF:-1,Gaúcha", "url": "https://tv.example/live"}
        radio = {
            "meta": '#EXTINF:-1 group-title="Rádios - RS",Gaúcha',
            "url": "https://radio.example/live",
            "mode": "radio-rs",
        }
        self.assertNotEqual(key(tv), key(radio))

    def test_radio_category_is_kept_separate(self):
        record = {
            "meta": '#EXTINF:-1 group-title="Rádios - Brasil",Rádio Exemplo',
            "mode": "radio-br",
        }
        self.assertEqual(category(record), "Rádios - Brasil")


if __name__ == "__main__":
    unittest.main()
