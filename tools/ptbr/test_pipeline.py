#!/usr/bin/env python3
import ctypes
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "ptbr"))
import apply as pipeline
import audit_mod
import harmonize_final
import move_names
import package_mod
import verify_mod as vm
from verify_mod import reference_units


class PipelineTest(unittest.TestCase):
    def test_escape_preserves_line_break_and_control(self):
        # Given
        text = "Olá\\n{F000:BE01:}{F000:0002:0001} resto {literal}"

        # When
        escaped = pipeline.escape_msg(text)

        # Then
        expected = [ord(c) for c in "Olá"] + [0xFFFE, 0xF000, 0xBE01, 0, 0xF000, 0x0002, 1, 1] + [ord(c) for c in " resto {literal}"]
        self.assertEqual(reference_units(escaped), expected)
        self.assertEqual(pipeline.validate_translation(text, text), None)

    def test_validation_rejects_literal_backslash_outside_newline(self):
        # Given
        en = "Line one\\nLine two"
        bad_translations = [
            "Linha um\\da linha dois",
            "Linha um\\\\\\nLinha dois",
            "Caminho C:\\temp\\nLinha dois",
            "Termina com barra\\",
            "Escape \\_ inválido\\nLinha dois",
        ]

        # When
        problems = [pipeline.validate_translation(en, tr) for tr in bad_translations]

        # Then
        for problem in problems:
            self.assertIsNotNone(problem)
            self.assertIn("backslash", problem)
        with self.assertRaises(ValueError):
            pipeline.escape_msg("Voltar\\barra")

    def test_validation_accepts_valid_newline_marker(self):
        # Given
        en = "One\\nTwo{F000:BE00:}\\nThree"
        tr = "Um\\nDois{F000:BE00:}\\nTrês"

        # When
        problem = pipeline.validate_translation(en, tr)
        escaped = pipeline.escape_msg(tr)

        # Then
        self.assertIsNone(problem)
        self.assertEqual(pipeline.escape_msg("a\\nb"), "a\\nb")
        self.assertEqual(
            reference_units(escaped),
            reference_units("Um\\nDois{BE00}\\nTrês"),
        )

    def test_validation_rejects_be_cluster_absent_from_source(self):
        # Given
        en = "First page.{F000:BE01:}\\nSecond page line one{F000:BE00:}\\nsecond line.{F000:BE01:}"
        stacked_tr = "Primeira página.\\nLinha inicial da página dois\\nlinha final.{F000:BE01:}{F000:BE00:}{F000:BE01:}"
        loader_stacked_tr = stacked_tr.replace("{F000:BE01:}", "{BE01}").replace("{F000:BE00:}", "{BE00}")

        # When
        problem_store = pipeline.validate_translation(en, stacked_tr)
        problem_loader = pipeline.validate_translation(
            "First page.{BE01}\\nSecond page line one{BE00}\\nsecond line.{BE01}",
            loader_stacked_tr,
        )

        # Then
        self.assertIsNotNone(problem_store)
        self.assertIn("BE tag cluster", problem_store)
        self.assertIsNotNone(problem_loader)

    def test_validation_rejects_shifted_trailing_be01_and_accepts_source_positions(self):
        # Given
        en = "Ah, wanderer!\\nSurprised?{F000:BE01:}\\nCastle of science{F000:BE00:}\\npower!{F000:BE01:}\\nKnowledge!"
        good_tr = "Ah, andarilho!\\nSurpreso?{F000:BE01:}\\nCastelo da ciência{F000:BE00:}\\npoder!{F000:BE01:}\\nConhecimento!"
        shifted_tr = "Ah, andarilho!\\nSurpreso?{F000:BE01:}\\nCastelo científico{F000:BE00:}\\nÉ uma\\nmanifestação!{F000:BE01:}"
        en_end_clear = "Hello.{F000:BE01:}"
        tr_end_clear = "Olá.{F000:BE01:}"

        # When / Then
        self.assertIsNone(pipeline.validate_translation(en, good_tr))
        self.assertIsNotNone(pipeline.validate_translation(en, shifted_tr))
        self.assertIsNone(pipeline.validate_translation(en_end_clear, tr_end_clear))
        self.assertIsNotNone(pipeline.validate_translation(en_end_clear, "Olá."))

    def test_validation_rejects_lowercase_be01_moved_to_eof(self):
        # Given
        en = "A{be01}\\nB"
        tr = "A\\nB{be01}"

        # When
        problem = pipeline.validate_translation(en, tr)

        # Then
        self.assertIsNotNone(problem)
        self.assertIn("BE01", problem)

    def test_validation_rejects_lowercase_be_cluster(self):
        # Given
        en = "Texto sem cluster"
        tr = "Texto{be01}{be00}{be01} fim"

        # When
        problem = pipeline.validate_translation(en, tr)

        # Then
        self.assertIsNotNone(problem)
        self.assertIn("BE tag cluster", problem)

    def test_validation_rejects_eof_be01_when_source_has_inline_be(self):
        # Given
        en = "A{F000:BE01:} inline\\nB"
        tr = "A\\nB{F000:BE01:}"

        # When
        problem = pipeline.validate_translation(en, tr)

        # Then
        self.assertIsNotNone(problem)
        self.assertIn("BE01", problem)

    def test_validation_rejects_be_cluster_when_source_has_inline_be(self):
        # Given
        en = "A{F000:BE01:} inline {F000:BE00:} more{F000:BE01:} end"
        tr = "Um{F000:BE01:}{F000:BE00:}{F000:BE01:} fim"

        # When
        problem = pipeline.validate_translation(en, tr)

        # Then
        self.assertIsNotNone(problem)
        self.assertIn("BE tag cluster", problem)

    def test_validation_accepts_inline_be_mirroring_source(self):
        # Given
        en = "A{F000:BE01:} inline\\nB"
        tr = "Um{F000:BE01:} texto\\nB"

        # When
        problem = pipeline.validate_translation(en, tr)

        # Then
        self.assertIsNone(problem)

    def test_validation_accepts_be00_at_source_positions(self):
        # Given
        en = "Page one{F000:BE00:}\\nPage two line one{F000:BE00:}\\nPage two line two{F000:BE01:}"
        tr = "Página um{F000:BE00:}\\nLinha um da página dois{F000:BE00:}\\nLinha dois da página dois{F000:BE01:}"

        # When
        problem = pipeline.validate_translation(en, tr)

        # Then
        self.assertIsNone(problem)

    def test_validation_accepts_lowercase_be01_at_eof_when_source_ends_with_be01(self):
        # Given
        en = "Hello.{be01}"
        tr = "Olá.{BE01}"

        # When
        problem = pipeline.validate_translation(en, tr)

        # Then
        self.assertIsNone(problem)

    def test_validation_rejects_structure_damage(self):
        self.assertIsNotNone(
            pipeline.validate_translation("a\\nb", "a b")
        )
        self.assertIsNotNone(
            pipeline.validate_translation("{F000:0001:0002}", "{F000:0001}")
        )
        self.assertIsNotNone(
            pipeline.validate_translation("ok", "linha real\nquebrada")
        )

    def test_apply_keeps_valid_and_mop_fills_only_missing(self):
        scratch_root = ROOT / "build-ptbr-tests"
        scratch_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch_root) as tmp:
            work = Path(tmp) / "work"
            batch = work / "batches" / "mop_0001"
            batch.mkdir(parents=True)
            mod = Path(tmp) / "mod"
            units = {
                "53:1": {"bank": 53, "index": 1, "en": "Use it"},
                "53:2": {"bank": 53, "index": 2, "en": "Line one\\nLine two"},
            }
            manifest = {
                "version": 1,
                "batch_size": 40,
                "units": units,
                "batches": {
                    "mop_0001": {"dir": str(batch), "ids": list(units)},
                },
                "bank_counts": {"53": {"total": 2, "target": 2}},
            }
            (work / "manifest.json").write_text(json.dumps(manifest))
            (work / "translations.json").write_text("{}")
            (batch / "out_1.jsonl").write_text(
                json.dumps({"id": "53:1", "tr": "Usar"}) + "\n"
                + json.dumps({"id": "53:2", "tr": "Linha um sem quebra"}) + "\n"
            )
            subprocess.check_call([
                sys.executable, str(ROOT / "tools" / "ptbr" / "apply.py"),
                "--work", str(work), "--mod", str(mod), "--allow-partial",
            ])
            store = json.loads((work / "translations.json").read_text())
            self.assertEqual(store, {"53:1": "Usar"})
            self.assertTrue((batch / "errors.json").exists())
            msg = (mod / "a" / "0" / "0" / "2" / "53.msg").read_text()
            self.assertEqual(msg, "1 = Usar\n")

            (batch / "CLAIMED").unlink(missing_ok=True)
            created = json.loads(subprocess.check_output([
                sys.executable, str(ROOT / "tools" / "ptbr" / "mopup.py"),
                "--work", str(work), "--count", "1",
            ]))
            self.assertEqual(len(created), 1)
            input_rows = (Path(created[0]["dir"]) / "input.jsonl").read_text().splitlines()
            self.assertEqual([json.loads(row)["id"] for row in input_rows], ["53:2"])

            (batch / "out_1.jsonl").write_text(
                json.dumps({"id": "53:2", "tr": "Linha um\\nLinha dois"}) + "\n"
            )
            subprocess.check_call([
                sys.executable, str(ROOT / "tools" / "ptbr" / "apply.py"),
                "--work", str(work), "--mod", str(mod),
            ])
            coverage = json.loads((work / "coverage.json").read_text())
            self.assertEqual(coverage["missing"], 0)
            msg = (mod / "a" / "0" / "0" / "2" / "53.msg").read_text()
            self.assertEqual(msg, "1 = Usar\n2 = Linha um\\nLinha dois\n")

    def test_review_batch_overrides_existing_translation(self):
        scratch_root = ROOT / "build-ptbr-tests"
        scratch_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch_root) as tmp:
            work = Path(tmp) / "work"
            batch = work / "batches" / "mop_0001"
            batch.mkdir(parents=True)
            mod = Path(tmp) / "mod"
            units = {"1:2": {"bank": 1, "index": 2, "en": "Team Plasma"}}
            manifest = {
                "version": 1,
                "batch_size": 40,
                "units": units,
                "batches": {"mop_0001": {"dir": str(batch), "ids": list(units)}},
                "bank_counts": {"1": {"total": 1, "target": 1}},
            }
            (work / "manifest.json").write_text(json.dumps(manifest))
            (work / "translations.json").write_text(json.dumps({"1:2": "Team Plasma"}))
            created = json.loads(subprocess.check_output([
                sys.executable, str(ROOT / "tools" / "ptbr" / "review_prepare.py"),
                "--work", str(work), "--max-batches", "1",
            ]))
            self.assertEqual(created["created"], 1)
            review = json.loads((work / "manifest.json").read_text())["batches"][created["batches"][0]["bid"]]
            review_dir = Path(review["dir"])
            (review_dir / "out_1.jsonl").write_text(
                json.dumps({"id": "1:2", "tr": "Equipe Plasma"}, ensure_ascii=False) + "\n"
            )
            subprocess.check_call([
                sys.executable, str(ROOT / "tools" / "ptbr" / "apply.py"),
                "--work", str(work), "--mod", str(mod), "--reingest",
            ])
            store = json.loads((work / "translations.json").read_text())
            self.assertEqual(store["1:2"], "Equipe Plasma")
            second = json.loads(subprocess.check_output([
                sys.executable, str(ROOT / "tools" / "ptbr" / "review_prepare.py"),
                "--work", str(work),
            ]))
            self.assertEqual(second["created"], 0)

    def test_harmonize_unifies_repeats_and_respects_context(self):
        # Given
        clean = "Retire seu presente com o entregador\\nem qualquer Centro Pokémon."
        awkward = "Por favor, retire seu presente\\ncom o entregador em qualquer Centro Pokémon."
        units = {
            "a:0": {"bank": 80, "index": 0, "en": "Please pick up your gift\\nfrom here"},
            "a:1": {"bank": 80, "index": 1, "en": "Please pick up your gift\\nfrom here"},
            "b:0": {"bank": 0, "index": 0, "en": "Male"},
            "b:1": {"bank": 234, "index": 0, "en": "Male"},
            "c:0": {"bank": 183, "index": 0, "en": "It may cause the target\\nto flinch."},
        }
        store = {
            "a:0": clean,
            "a:1": awkward,
            "b:0": "Masculino",
            "b:1": "Macho",
            "c:0": "Pode fazer o alvo\\nhesitar.",
        }

        # When
        result, _ = harmonize_final.harmonize(units, set(), store)

        # Then
        self.assertEqual(result["a:0"], result["a:1"])
        self.assertNotEqual(result["b:0"], result["b:1"])
        self.assertIn("recuar", result["c:0"])
        self.assertNotIn("hesitar", result["c:0"])

    def test_harmonize_only_resets_numeric_control_formats(self):
        # Given
        units = {
            "d:0": {"bank": 85, "index": 0, "en": "{F000:0201:0001}/{F000:0201:0002}"},
            "d:1": {"bank": 166, "index": 6, "en": "デバッグバトル"},
            "d:2": {"bank": 220, "index": 0, "en": "Burgundy"},
            "d:3": {"bank": 220, "index": 1, "en": "None"},
        }
        store = {
            "d:0": "{F000:0201:0002}/{F000:0201:0001}",
            "d:1": "BATALHA DEBUG",
            "d:2": "Borgonha",
            "d:3": "Nenhum",
        }

        # When
        result, _ = harmonize_final.harmonize(units, set(), store)

        # Then
        self.assertEqual(result["d:0"], "{F000:0201:0001}/{F000:0201:0002}")
        self.assertEqual(result["d:1"], "BATALHA DEBUG")
        self.assertEqual(result["d:2"], "Burgundy")
        self.assertEqual(result["d:3"], "Nenhum")

    def test_store_only_apply_keeps_store_over_stale_batch_output(self):
        # Given
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            work = base / "work"
            mod = base / "mod"
            batch_dir = work / "batches" / "mop_0001"
            batch_dir.mkdir(parents=True)
            (batch_dir / "input.jsonl").write_text('{"id":"1:0","en":"Hello"}' + "\n")
            (batch_dir / "out_1.jsonl").write_text('{"id":"1:0","tr":"Velho"}' + "\n")
            manifest = {
                "units": {"1:0": {"bank": 1, "index": 0, "en": "Hello"}},
                "batches": {
                    "mop_0001": {
                        "dir": str(batch_dir),
                        "ids": ["1:0"],
                        "parts": [{"file": "out_1.jsonl", "from": 0, "to": 0}],
                    }
                },
                "bank_counts": {"1": {"target": 1}},
            }
            (work / "manifest.json").write_text(json.dumps(manifest))
            (work / "translations.json").write_text(json.dumps({"1:0": "Novo"}))

            # When
            subprocess.check_call([
                sys.executable, str(ROOT / "tools" / "ptbr" / "apply.py"),
                "--work", str(work), "--mod", str(mod), "--store-only",
            ])

            # Then
            self.assertEqual(
                json.loads((work / "translations.json").read_text()), {"1:0": "Novo"}
            )
            self.assertIn("0 = Novo", (mod / "a/0/0/2/1.msg").read_text())

    def test_validation_rejects_empty_special_units_surrogates_and_separators(self):
        # Given / When / Then
        self.assertIsNotNone(pipeline.validate_translation("Hello", "  "))
        self.assertIsNone(pipeline.validate_translation("", ""))
        self.assertIsNotNone(pipeline.validate_translation("Hi", "Ola\ufffeSim"))
        self.assertIsNotNone(pipeline.validate_translation("Hi", "A\uf000 mundo"))
        self.assertIsNotNone(pipeline.validate_translation("Hi", "A{U+F000}"))
        self.assertIsNotNone(pipeline.validate_translation("Hi", "A{U+FFFE}"))
        self.assertIsNotNone(pipeline.validate_translation("Hi", "Hi\ud800there"))
        self.assertIsNotNone(pipeline.validate_translation("Hi", "Hi\u2028there"))
        self.assertIsNotNone(pipeline.validate_translation("Hi", "Hi\x85there"))
        self.assertIsNone(pipeline.validate_translation("Ok", "Certo"))

    def test_gender_symbols_map_to_game_units_in_escape_and_c_parser(self):
        # Given
        escaped = pipeline.escape_msg("♂")
        escaped_f = pipeline.escape_msg("♀")

        # When
        with tempfile.TemporaryDirectory() as tmp:
            lib = vm.load_library(Path(tmp))
            lines = vm.MsgLines()
            err = ctypes.create_string_buffer(256)
            payload = pipeline.escape_msg("a ♂ b ♀ c").encode("utf-8")
            data = b"0 = " + payload + b"\n"
            rc = lib.bw_msg_parse(data, len(data), ctypes.byref(lines), err, len(err))

            self.assertEqual(rc, 0, err.value)
            units = [lines.lines[0].units[i] for i in range(lines.lines[0].len)]
            expected_units = [ord(c) for c in "a "] + [0x246D] + [ord(c) for c in " b "] + [0x246E] + [ord(c) for c in " c"]
            self.assertEqual(units, expected_units)
            lib.bw_msg_lines_free(ctypes.byref(lines))

        # Then
        self.assertEqual(escaped, "{U+246D}")
        self.assertEqual(escaped_f, "{U+246E}")
        self.assertEqual(reference_units(escaped), [0x246D])

    def test_harmonize_never_seeds_missing_store_units_or_overwrites(self):
        # Given
        units = {
            "80:0": {"bank": 80, "index": 0, "en": "Pokémon Center"},
            "80:1": {"bank": 80, "index": 1, "en": "Pokémon Center"},
            "80:2": {"bank": 80, "index": 2, "en": "Pokémon Center"},
        }
        store = {"80:0": "Centro Pokémon"}

        # When
        result, _ = harmonize_final.harmonize(units, set(), store)

        # Then
        self.assertEqual(result, {"80:0": "Centro Pokémon"})

    def test_incremental_apply_ingests_only_new_or_changed_files(self):
        # Given
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            work = base / "work"
            mod = base / "mod"
            b1 = work / "batches" / "mop_0001"
            b2 = work / "batches" / "mop_0002"
            b1.mkdir(parents=True)
            b2.mkdir(parents=True)
            (b1 / "out_1.jsonl").write_text('{"id":"1:0","tr":"Inicial"}\n')
            (b2 / "out_1.jsonl").write_text('{"id":"1:1","tr":"Pronto"}\n')
            manifest = {
                "units": {
                    "1:0": {"bank": 1, "index": 0, "en": "Hello"},
                    "1:1": {"bank": 1, "index": 1, "en": "World"},
                },
                "batches": {
                    "mop_0001": {"dir": str(b1), "ids": ["1:0"], "parts": [{"file": "out_1.jsonl", "from": 0, "to": 0}]},
                    "mop_0002": {"dir": str(b2), "ids": ["1:1"], "parts": [{"file": "out_1.jsonl", "from": 0, "to": 0}]},
                },
                "bank_counts": {"1": {"target": 2}},
            }
            (work / "manifest.json").write_text(json.dumps(manifest))
            (work / "translations.json").write_text("{}")

            # When
            for _ in range(2):
                subprocess.check_call([
                    sys.executable, str(ROOT / "tools" / "ptbr" / "apply.py"),
                    "--work", str(work), "--mod", str(mod),
                ], stdout=subprocess.DEVNULL)
            store = json.loads((work / "translations.json").read_text())
            store["1:0"] = "Harmonizado"
            (work / "translations.json").write_text(json.dumps(store, ensure_ascii=False))
            subprocess.check_call([
                sys.executable, str(ROOT / "tools" / "ptbr" / "apply.py"),
                "--work", str(work), "--mod", str(mod),
            ], stdout=subprocess.DEVNULL)
            store_after = json.loads((work / "translations.json").read_text())
            (b2 / "out_1.jsonl").write_text('{"id":"1:1","tr":"Atualizado"}\n')
            subprocess.check_call([
                sys.executable, str(ROOT / "tools" / "ptbr" / "apply.py"),
                "--work", str(work), "--mod", str(mod),
            ], stdout=subprocess.DEVNULL)
            store_final = json.loads((work / "translations.json").read_text())

            # Then
            self.assertEqual(store_after, {"1:0": "Harmonizado", "1:1": "Pronto"})
            self.assertEqual(store_final, {"1:0": "Harmonizado", "1:1": "Atualizado"})

    def test_package_mod_rejects_symlinks_and_non_allowlisted_files(self):
        # Given
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            mod = base / "mod"
            (mod / "a").mkdir(parents=True)
            secret = base / "secret.nds"
            secret.write_bytes(b"ROM bytes")
            (mod / "a" / "evil.msg").symlink_to(secret)
            (mod / "eidos_mod.txt").write_text("mod\n")

            # When / Then
            with self.assertRaises(SystemExit):
                package_mod.add_tree([], mod, "ptbr")
            (mod / "a" / "evil.msg").unlink()
            (mod / "a" / "dump.bin").write_bytes(b"\x00\x01")
            with self.assertRaises(SystemExit):
                package_mod.add_tree([], mod, "ptbr")

    def test_schedule_assign_is_exclusive(self):
        # Given
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            bdir = work / "batches" / "b1"
            bdir.mkdir(parents=True)
            (bdir / "CLAIMED").write_text("in-progress\n")
            (work / "manifest.json").write_text(json.dumps({"batches": {"b1": {}}}))
            sched = str(ROOT / "tools" / "ptbr" / "schedule.py")

            # When
            subprocess.check_call([sys.executable, sched, "--work", str(work), "--assign", "b1:sessA"], stdout=subprocess.DEVNULL)
            second = subprocess.run([sys.executable, sched, "--work", str(work), "--assign", "b1:sessB"], capture_output=True)

            # Then
            self.assertNotEqual(second.returncode, 0)
            self.assertEqual((bdir / "STARTED").read_text().strip(), "sessA")

    def test_schedule_assign_refuses_empty_started_marker(self):
        # Given
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            bdir = work / "batches" / "b1"
            bdir.mkdir(parents=True)
            (bdir / "CLAIMED").write_text("in-progress\n")
            (bdir / "STARTED").write_text("")
            (work / "manifest.json").write_text(json.dumps({"batches": {"b1": {}}}))

            # When
            res = subprocess.run([
                sys.executable, str(ROOT / "tools" / "ptbr" / "schedule.py"),
                "--work", str(work), "--assign", "b1:sessB",
            ], capture_output=True)

            # Then
            self.assertNotEqual(res.returncode, 0)
            self.assertEqual((bdir / "STARTED").read_text(), "")

    def test_apply_reflow_respects_legacy_guard_and_partial_coverage(self):
        # Given: non-empty store without ledger (legacy) and partial coverage
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            work = base / "work"
            mod = base / "mod"
            bdir = work / "batches" / "mop_0001"
            bdir.mkdir(parents=True)
            (bdir / "out_1.jsonl").write_text('{"id":"53:1","tr":"Velho"}\n')
            (work / "manifest.json").write_text(json.dumps({
                "units": {
                    "53:1": {"bank": 53, "index": 1, "en": "Alpha"},
                    "53:2": {"bank": 53, "index": 2, "en": "Beta"},
                },
                "batches": {"mop_0001": {"dir": str(bdir), "ids": ["53:1"], "parts": [{"file": "out_1.jsonl", "from": 0, "to": 0}]}},
                "bank_counts": {"53": {"target": 2}},
            }))
            (work / "translations.json").write_text(json.dumps({"53:1": "Harmonizado"}))
            (work / "reflow-map.json").write_text(json.dumps({"53:1": ["53:1"]}))
            reflow_dir = base / "reflow"
            (reflow_dir / "reflow_001").mkdir(parents=True)
            (reflow_dir / "reflow_001" / "out_1.jsonl").write_text(json.dumps({"id": "53:1", "tr": "Novo reflow"}) + "\n")
            cmd = [
                sys.executable, str(ROOT / "tools" / "ptbr" / "apply_reflow.py"),
                "--work", str(work), "--mod", str(mod), "--reflow-dir", str(reflow_dir),
            ]

            # When without --reingest on legacy store
            legacy = subprocess.run(cmd + ["--confirm-propagation"], capture_output=True)

            # Then refuses and leaves store intact
            self.assertNotEqual(legacy.returncode, 0)
            self.assertEqual(json.loads((work / "translations.json").read_text()), {"53:1": "Harmonizado"})

            # When with explicit --reingest on partial coverage (53:2 untranslated)
            ok = subprocess.run(cmd + ["--confirm-propagation", "--reingest"], capture_output=True)

            # Then succeeds (partial allowed for reflow merge) and store is updated
            self.assertEqual(ok.returncode, 0, ok.stderr.decode())
            store = json.loads((work / "translations.json").read_text())
            self.assertEqual(store["53:1"], "Novo reflow")
            self.assertNotIn("53:2", store)

    def test_legacy_store_without_ledger_is_protected_and_reingest_is_explicit(self):
        # Given
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            work = base / "work"
            mod = base / "mod"
            bdir = work / "batches" / "mop_0001"
            bdir.mkdir(parents=True)
            (bdir / "out_1.jsonl").write_text('{"id":"1:0","tr":"Raw"}\n')
            (work / "manifest.json").write_text(json.dumps({
                "units": {"1:0": {"bank": 1, "index": 0, "en": "Hello"}},
                "batches": {"mop_0001": {"dir": str(bdir), "ids": ["1:0"], "parts": [{"file": "out_1.jsonl", "from": 0, "to": 0}]}},
                "bank_counts": {"1": {"target": 1}},
            }))
            (work / "translations.json").write_text(json.dumps({"1:0": "Revisado"}))
            cmd = [sys.executable, str(ROOT / "tools" / "ptbr" / "apply.py"), "--work", str(work), "--mod", str(mod)]

            # When
            plain = subprocess.run(cmd, capture_output=True)
            after_plain = json.loads((work / "translations.json").read_text())

            # Then
            self.assertNotEqual(plain.returncode, 0)
            self.assertEqual(after_plain, {"1:0": "Revisado"})

            # When explicit reingest is requested
            subprocess.check_call(cmd + ["--reingest"], stdout=subprocess.DEVNULL)

            # Then
            self.assertEqual(json.loads((work / "translations.json").read_text()), {"1:0": "Raw"})
            self.assertTrue((work / "applied_outputs.json").exists())

    def test_errors_json_is_kept_when_file_is_skipped_by_ledger(self):
        # Given
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            work = base / "work"
            mod = base / "mod"
            bdir = work / "batches" / "mop_0001"
            bdir.mkdir(parents=True)
            (bdir / "out_1.jsonl").write_text('{"id":"1:0","tr":""}\n')
            (work / "manifest.json").write_text(json.dumps({
                "units": {"1:0": {"bank": 1, "index": 0, "en": "Hello"}},
                "batches": {"mop_0001": {"dir": str(bdir), "ids": ["1:0"], "parts": [{"file": "out_1.jsonl", "from": 0, "to": 0}]}},
                "bank_counts": {"1": {"target": 1}},
            }))
            (work / "translations.json").write_text("{}")
            cmd = [sys.executable, str(ROOT / "tools" / "ptbr" / "apply.py"), "--work", str(work), "--mod", str(mod), "--allow-partial"]

            # When
            subprocess.check_call(cmd, stdout=subprocess.DEVNULL)
            subprocess.check_call(cmd, stdout=subprocess.DEVNULL)

            # Then
            saved = json.loads((bdir / "errors.json").read_text())
            self.assertEqual(len(saved), 1)
            self.assertIn("empty", saved[0]["error"])

    def test_package_rejects_rom_renamed_msg_and_fake_nro(self):
        # Given
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            mod = base / "mod"
            (mod / "a").mkdir(parents=True)
            rom_like = b"\xff\xfe\x00\x01Nintendo DS cartridge image\x00" * 32
            (mod / "a" / "99.msg").write_bytes(rom_like)
            (mod / "eidos_mod.txt").write_text("mod\n")

            # When / Then
            with self.assertRaises(SystemExit):
                package_mod.add_tree([], mod, "ptbr")
            (mod / "a" / "99.msg").write_bytes("0 = OK".encode("utf-8"))
            fake_nro = base / "fake.nro"
            fake_nro.write_bytes(b"\x00" * 64)
            rc = subprocess.run([
                sys.executable, str(ROOT / "tools" / "ptbr" / "package_mod.py"),
                "--mod", str(mod), "--nro", str(fake_nro), "--out-dir", str(base / "out"),
            ], capture_output=True)
            self.assertNotEqual(rc.returncode, 0)

    def test_audit_counts_repeated_private_use_glyphs_consistently(self):
        # Given
        unit_lists = [[ord("A"), 0xE000, 0xFFFE, 0xE000], [0xE000]]
        cmaps = [[], []]
        for c in cmaps:
            c.append(type("NoGlyphCmap", (), {"lookup": staticmethod(lambda code: None)})())

        # When
        missing = audit_mod.count_missing_glyphs(unit_lists, cmaps)

        # Then
        self.assertEqual(missing, {"U+0041": 1, "U+E000": 3})

    def test_prepare_secondary_archive_seed_and_apply_isolation(self):
        # Given
        scratch_root = ROOT / "build-ptbr-tests"
        scratch_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch_root) as tmp:
            base = Path(tmp)
            source = base / "source"
            source.mkdir()
            (source / "0.txt").write_text(
                "0\tHello world\n1\tNo Answer\n2\t{F000:BE01:}\n3\tAnother line\n",
                encoding="utf-8",
            )
            (source / "5.txt").write_text("0\tDirect speech\n", encoding="utf-8")

            seed_store_path = base / "seed_store.json"
            seed_manifest_path = base / "seed_manifest.json"
            seed_store_path.write_text(json.dumps({"99:4": "Olá mundo"}), encoding="utf-8")
            seed_manifest_path.write_text(json.dumps({
                "units": {"99:4": {"bank": 99, "index": 4, "en": "Hello world"}},
            }), encoding="utf-8")

            work = base / "work"
            mod = base / "mod"
            (mod / "a" / "0" / "0" / "2").mkdir(parents=True)
            sentinel = mod / "a" / "0" / "0" / "2" / "99.msg"
            sentinel.write_text("4 = Não tocar\n", encoding="utf-8")

            # When
            subprocess.check_call([
                sys.executable, str(ROOT / "tools" / "ptbr" / "prepare.py"),
                "--source", str(source), "--work", str(work),
                "--archive", "a/0/0/3",
                "--seed-store", str(seed_store_path),
                "--seed-manifest", str(seed_manifest_path),
            ], stdout=subprocess.DEVNULL)

            manifest = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
            for batch in manifest["batches"].values():
                batch_dir = Path(batch["dir"])
                rows = [json.loads(line) for line in (batch_dir / "input.jsonl").read_text(encoding="utf-8").splitlines()]
                (batch_dir / "out_1.jsonl").write_text(
                    "".join(json.dumps({"id": r["id"], "tr": "Linha PT " + r["id"]}) + "\n" for r in rows),
                    encoding="utf-8",
                )
            subprocess.check_call([
                sys.executable, str(ROOT / "tools" / "ptbr" / "apply.py"),
                "--work", str(work), "--mod", str(mod),
            ], stdout=subprocess.DEVNULL)

            # Then
            all_ids = sorted(uid for b in manifest["batches"].values() for uid in b["ids"])
            self.assertEqual(len(manifest["units"]), 3)
            self.assertEqual(len(manifest["batches"]), 2)
            self.assertEqual(all_ids, ["0:3", "5:0"])
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "4 = Não tocar\n")
            self.assertEqual(list((mod / "a" / "0" / "0" / "2").glob("*.msg")), [sentinel])
            self.assertEqual(
                (mod / "a" / "0" / "0" / "3" / "0.msg").read_text(encoding="utf-8"),
                "0 = Olá mundo\n3 = Linha PT 0:3\n",
            )

    def test_dedupe_fanout_and_keep_other_banks(self):
        # Given
        scratch_root = ROOT / "build-ptbr-tests"
        scratch_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch_root) as tmp:
            base = Path(tmp)
            source = base / "source"
            source.mkdir()
            (source / "235.txt").write_text(
                "1\tA small seed Pokemon\\nlives in the forest\n2\tSame text again\n",
                encoding="utf-8",
            )
            (source / "236.txt").write_text("1\tA small seed Pokemon\\nlives in the forest\n", encoding="utf-8")

            work = base / "work"
            mod = base / "mod"
            (mod / "a" / "0" / "0" / "2").mkdir(parents=True)
            keep_msg = mod / "a" / "0" / "0" / "2" / "5.msg"
            keep_msg.write_text("0 = Existente\n", encoding="utf-8")

            subprocess.check_call([
                sys.executable, str(ROOT / "tools" / "ptbr" / "prepare.py"),
                "--source", str(source), "--work", str(work),
                "--banks", "235-236", "--dedupe",
            ], stdout=subprocess.DEVNULL)

            manifest = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
            # Unique strings: only 2 batch units despite 3 target units
            self.assertEqual(len(manifest["units"]), 3)
            all_batch_ids = sorted(uid for b in manifest["batches"].values() for uid in b["ids"])
            self.assertEqual(len(all_batch_ids), 2)

            # Two batch units have different en; write matching PT
            for b in manifest["batches"].values():
                bdir = Path(b["dir"])
                rows = [json.loads(l) for l in (bdir / "input.jsonl").read_text().splitlines() if l.strip()]
                out_lines = []
                for r in rows:
                    nl = "\\n" if "\\n" in r["en"] else ""
                    tr = ("Traducao A" + nl + "fim") if r["id"] == all_batch_ids[0] else ("Traducao B" + nl + "fim")
                    out_lines.append(json.dumps({"id": r["id"], "tr": tr}) + "\n")
                (bdir / "out_1.jsonl").write_text("".join(out_lines))

            subprocess.check_call([
                sys.executable, str(ROOT / "tools" / "ptbr" / "apply.py"),
                "--work", str(work), "--mod", str(mod), "--keep-other-banks",
            ], stdout=subprocess.DEVNULL)

            # Then
            self.assertEqual(keep_msg.read_text(encoding="utf-8"), "0 = Existente\n")
            b235 = (mod / "a" / "0" / "0" / "2" / "235.msg").read_text()
            b236 = (mod / "a" / "0" / "0" / "2" / "236.msg").read_text()
            self.assertEqual(len(b235.splitlines()), 2)
            self.assertEqual(len(b236.splitlines()), 1)
            self.assertIn("1 = ", b235)

    def test_verify_ui_text_against_real_c_loader(self):
        # Given
        import verify_ui_text as vt

        scratch_root = ROOT / "build-ptbr-tests"
        scratch_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch_root) as tmp:
            tmp_path = Path(tmp)
            lib = vt.load_c_lib(tmp_path)
            ui = tmp_path / "ui_text.txt"
            rows = [
                ("BAG", "MOCHILA"),
                ("PWR %d  ACC %d", "POD %d  PRE %d"),
                ("Name=Tag", "Nome=Tag"),
                ("Back\\slash", "Voltar\\barra"),
                ("One\\ntwo", "Um\\ndois"),
            ]
            text = "\n".join(
                f"{vt.ui_escape_field(en, True)} = {vt.ui_escape_field(tr, False)}"
                for en, tr in rows
            ) + "\n"
            ui.write_text(text, encoding="utf-8")

            # When
            n = vt.verify_with_c(lib, ui)

            # Then
            self.assertEqual(n, 5)
            self.assertIsNone(vt.validate_ui_tr("Save %d of %d", "Salvo %d de %d"))
            self.assertIsNone(vt.validate_ui_tr("One\\ntwo", "Um\\ndois"))
            self.assertIsNotNone(vt.validate_ui_tr("Save %d of %d", "Salvo %u de %d"))
            self.assertIsNotNone(vt.validate_ui_tr("Save %d", "Salvar %s"))
            self.assertIsNotNone(vt.validate_ui_tr("Save", "Salvar\\ncom\\x"))



class MoveNamesTest(unittest.TestCase):
    OFFICIAL_COUNT = 248
    OFFICIAL_SHA256 = "95aed72687384f964607d66548b515cba91ed16f01416b2c79e34d90477a7b33"

    @classmethod
    def setUpClass(cls):
        cls.moves = move_names.load_moves()
        cls.names = [move["name"] for move in cls.moves]
        cls.banks = move_names.build_banks(cls.names)

    def read_mod_bank(self, bank):
        path = ROOT / "mods" / "ptbr" / "a" / "0" / "0" / "2" / f"{bank}.msg"
        return path.read_bytes().decode("utf-8")

    def test_table_is_complete_unique_and_within_the_limit(self):
        # Given / When
        problems = move_names.find_name_problems(self.names)

        # Then
        self.assertEqual(len(self.names), 560)
        self.assertEqual(problems, [])
        self.assertEqual(len({name.casefold() for name in self.names}), 560)
        self.assertLessEqual(max(map(len, self.names)), 23)

    def test_name_rules_report_duplicates_and_long_names(self):
        # Given
        names = list(self.names)
        names[2] = names[1].upper()
        names[3] = "N" * 24

        # When
        problems = move_names.find_name_problems(names)

        # Then
        self.assertEqual(len(problems), 2)
        self.assertIn("repeats move 1", problems[0])
        self.assertIn("24 characters", problems[1])

    def test_official_names_are_unchanged(self):
        # Given
        official = [
            f"{index}={move['name']}"
            for index, move in enumerate(self.moves) if move["source"] == "go"
        ]

        # When
        digest = hashlib.sha256("\n".join(official).encode("utf-8")).hexdigest()

        # Then
        self.assertEqual(len(official), self.OFFICIAL_COUNT)
        self.assertEqual(digest, self.OFFICIAL_SHA256)
        samples = {
            11: "Agarramento Compressor", 15: "Cortar", 19: "Voar", 57: "Surfar",
            55: "Revólver d'Água", 136: "Chute de Pulo Alto", 185: "Ataque Dissimulado",
            529: "Furação", 542: "Furacão",
        }
        self.assertEqual({index: self.names[index] for index in samples}, samples)

    def test_capital_bank_matches_the_name_bank(self):
        # Given
        names, capitals = self.banks[203], self.banks[286]

        # When / Then
        self.assertEqual(len(names), 560)
        self.assertEqual(len(capitals), 560)
        self.assertEqual((names[0], capitals[0]), ("-----", ""))
        self.assertEqual(capitals[1:], [name.upper() for name in names[1:]])

    def test_each_used_line_contains_its_move(self):
        # Given
        lines = self.banks[13]
        subjects = (
            "{F000:0101:0000} usou",
            "O {F000:0101:0000} selvagem usou",
            "O {F000:0101:0000} inimigo usou",
        )

        # When / Then
        self.assertEqual(len(lines), 1680)
        for index, line in enumerate(lines[3:], 3):
            expected = f"{subjects[index % 3]}\\n{self.names[index // 3]}!"
            self.assertEqual(line, expected, f"13:{index}")

    def test_mod_and_store_match_the_table(self):
        # Given
        store = json.loads(
            (ROOT / "data" / "ptbr" / "translations.json").read_text(encoding="utf-8")
        )

        # When / Then
        for bank, lines in self.banks.items():
            expected = "".join(
                f"{index} = {pipeline.escape_msg(text)}\n" for index, text in enumerate(lines)
            )
            self.assertEqual(self.read_mod_bank(bank), expected, f"bank {bank}")
        self.assertEqual([store[f"13:{index}"] for index in range(1680)], self.banks[13])


if __name__ == "__main__":
    unittest.main()
