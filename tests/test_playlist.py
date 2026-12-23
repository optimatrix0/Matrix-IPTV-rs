"""Regression tests for the Matrix IPTV RS playlist pipeline."""
import re
import tempfile
import unittest
from pathlib import Path

from scripts.validate_playlist import validate
from scripts.build_playlist import (
    category, key, merge_channel_streams, is_rs_regional, filter_verified_brazil_records,
)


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


    def test_verified_brazil_source_filters_non_brazil_and_non_24_7(self):
        records = [
            {"meta": '#EXTINF:-1 tvg-id="TVCAJUIWEB.br@HD",TV CAJUI WEB', "url": "https://example.com/cajui.m3u8"},
            {"meta": '#EXTINF:-1 tvg-id="KuriakosCine.pt@SD",Kuriakos Cine', "url": "https://example.com/pt.m3u8"},
            {"meta": '#EXTINF:-1 tvg-id="Canal25Jundiai.br@SD",Canal 25 [Not 24/7]', "url": "https://example.com/limited.m3u8"},
            {"meta": '#EXTINF:-1,ge Fast (1080p)', "url": "https://example.com/ge.m3u8"},
        ]
        filtered = filter_verified_brazil_records(records)
        self.assertEqual([r["url"] for r in filtered], [
            "https://example.com/cajui.m3u8",
            "https://example.com/ge.m3u8",
        ])

    def test_runtime_fast_channels_get_a_dedicated_category(self):
        record = {
            "meta": '#EXTINF:-1 tvg-id="runtime-4676",Runtime Ação',
            "mode": "fast-br",
        }
        self.assertEqual(category(record), "BR - FAST")

    def test_gospel_cartoon_is_in_animation_and_religious_categories(self):
        record = {
            "meta": '#EXTINF:-1 tvg-id="GospelCartoon.br@SD",Gospel Cartoon',
            "url": "https://example.com/gospel.m3u8",
        }
        self.assertEqual(category(record), "BR - Animações")
        from scripts.build_playlist import categories
        self.assertEqual(categories(record), ["BR - Animações", "BR - Religiosos"])

    def test_multicategory_channel_is_emitted_in_both_groups(self):
        record = {
            "meta": '#EXTINF:-1 tvg-id="GospelCartoon.br@SD",Gospel Cartoon',
            "url": "https://example.com/gospel.m3u8",
            "directives": [],
            "mode": "all",
        }
        merged = merge_channel_streams([record])
        groups = [re.search(r'group-title="([^"]+)"', item["meta"]).group(1) for item in merged]
        self.assertEqual(groups, ["BR - Animações", "BR - Religiosos"])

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
            "meta": '#EXTINF:-1 tvg-id="radio-abc" group-title="Rádios - BR",Rádio Exemplo',
            "mode": "radio-br",
        }
        self.assertEqual(category(record), "Rádios - BR")

    def test_city_named_regional_channel_is_detected(self):
        record = {
            "meta": '#EXTINF:-1 tvg-id="TVCamaraIjui.br",TV Câmara de Ijuí',
            "url": "https://example.com/ijui.m3u8",
        }
        self.assertTrue(is_rs_regional(record, ["Ijuí", "Redentora"]))


    def test_regional_category_is_first_for_opentv(self):
        record = {
            "meta": '#EXTINF:-1 tvg-id="TVERS.br",TVE RS',
            "mode": "regional",
        }
        self.assertEqual(category(record), "01 - RS - Regionais")


    def test_regional_channels_are_first_in_playlist_order(self):
        records = [
            {
                "meta": '#EXTINF:-1 tvg-id="SBT.br",SBT',
                "url": "https://example.com/sbt.m3u8",
                "directives": [],
                "mode": "all",
            },
            {
                "meta": '#EXTINF:-1 tvg-id="TVERS.br",TVE RS',
                "url": "https://example.com/tve.m3u8",
                "directives": [],
                "mode": "regional",
            },
        ]
        merged = merge_channel_streams(records)
        self.assertIn('group-title="01 - RS - Regionais"', merged[0]["meta"])

    def test_backup_streams_share_one_channel_identity_and_group(self):
        records = [
            {
                "meta": '#EXTINF:-1 tvg-id="SBT.br@SD" group-title="BR - General",SBT (720p)',
                "url": "https://primary.example/sbt.m3u8",
                "directives": [],
                "source": "IPTV-org",
                "mode": "all",
            },
            {
                "meta": '#EXTINF:-1 tvg-id="SBT.br" group-title="Backups",SBT (1080p) [Backup - Nexus]',
                "url": "https://backup.example/sbt.m3u8",
                "directives": [],
                "source": "Nexus Backup",
                "mode": "all",
            },
        ]
        merged = merge_channel_streams(records)
        self.assertEqual(len(merged), 2)
        self.assertEqual(merged[0]["meta"], merged[1]["meta"])
        self.assertIn('tvg-id="SBT.br@SD"', merged[0]["meta"])
        self.assertIn('group-title="BR - General"', merged[0]["meta"])
        self.assertNotIn("Backups", merged[1]["meta"])
        self.assertNotIn("[Backup", merged[1]["meta"])

    def test_english_source_categories_are_translated_to_brazilian_portuguese(self):
        cases = {
            "Classic": "BR - Clássicos",
            "Culture": "BR - Cultura",
            "Education": "BR - Educação",
            "Entertainment": "BR - Entretenimento",
            "Family": "BR - Família",
            "General": "BR - Geral",
            "Legislative": "BR - Legislativo",
            "Outdoor": "BR - Ao ar livre",
            "Shop": "BR - Compras",
            "Undefined": "BR - Sem categoria",
        }
        for source_group, expected in cases.items():
            with self.subTest(source_group=source_group):
                record = {
                    "meta": f'#EXTINF:-1 tvg-id="canal.br" group-title="BR - {source_group}",Canal',
                    "url": "https://example.com/live.m3u8",
                    "mode": "all",
                }
                self.assertEqual(category(record), expected)

    def test_tve_rs_is_labelled_as_tv_brasil_affiliate(self):
        record = {
            "meta": '#EXTINF:-1 tvg-id="TVERS.br@SD",TVE RS (1080p)',
            "url": "https://example.com/tve.m3u8",
            "directives": [],
            "mode": "regional",
        }
        merged = merge_channel_streams([record])
        self.assertEqual(len(merged), 1)
        self.assertIn("TVE RS (afiliada da TV Brasil)", merged[0]["meta"])
        self.assertIn('group-title="01 - RS - Regionais"', merged[0]["meta"])

    def test_globo_sao_paulo_is_named_clearly(self):
        record = {
            "meta": '#EXTINF:-1 tvg-id="TVGloboSaoPaulo.br@SD" group-title="Brasil - Undefined",TV Globo Sao Paulo',
            "url": "https://example.com/globo.m3u8",
            "directives": [],
            "source": "IPTV-org",
            "mode": "all",
        }
        merged = merge_channel_streams([record])
        self.assertEqual(len(merged), 1)
        self.assertIn("Globo Nacional (TV Globo São Paulo)", merged[0]["meta"])
        self.assertIn('group-title="01 - RS - Regionais"', merged[0]["meta"])

    def test_stream_checker_keeps_http_200_and_206_and_removes_failures(self):
        from scripts.check_streams import filter_working_entries

        entries = [
            {"url": "https://ok.example/live", "meta": "Canal A"},
            {"url": "https://partial.example/live", "meta": "Canal B"},
            {"url": "https://dead.example/live", "meta": "Canal C"},
        ]
        statuses = {
            "https://ok.example/live": (True, 200, "acessível"),
            "https://partial.example/live": (True, 206, "acessível"),
            "https://dead.example/live": (False, 404, "HTTP 404"),
        }
        filtered = filter_working_entries(entries, checker=lambda url: statuses[url])
        self.assertEqual([item["url"] for item in filtered], [
            "https://ok.example/live",
            "https://partial.example/live",
        ])

    def test_stream_checker_checks_duplicate_url_only_once(self):
        from scripts.check_streams import filter_working_entries

        calls = []
        entries = [
            {"url": "https://same.example/live", "meta": "Canal A"},
            {"url": "https://same.example/live", "meta": "Canal A backup"},
        ]

        def checker(url):
            calls.append(url)
            return True, 200, "acessível"

        filtered = filter_working_entries(entries, checker=checker)
        self.assertEqual(len(filtered), 2)
        self.assertEqual(calls, ["https://same.example/live"])


if __name__ == "__main__":
    unittest.main()
