import unittest

from config import lineup_for_round
from data.closeout import closeout_rounds, load_closeout
from data.race_knowledge import load_dossier, dossier_to_text
from data.race_store import load_index

class CloseoutTests(unittest.TestCase):
    def test_classifications_cover_each_round_and_roster(self):
        archive = closeout_rounds()
        self.assertEqual(set(archive), {21, 22, 23})
        for n, weekend in archive.items():
            lineup = lineup_for_round(n)
            self.assertEqual(len(lineup), 22)
            self.assertIn("CAM", lineup)
            self.assertNotIn("OCO", lineup)
            for session in ("Q", "R"):
                rows = weekend["sessions"][session]["rows"]
                self.assertEqual(len(rows), 22)
                self.assertEqual({r["code"] for r in rows}, set(lineup))
                self.assertEqual([r["pos"] for r in rows], list(range(1, 23)))

    def test_final_standings(self):
        snapshot = load_closeout()
        self.assertEqual(snapshot["final_round"], 23)
        self.assertEqual((snapshot["driver_standings"][0]["code"], snapshot["driver_standings"][0]["points"]), ("ANT", 442))
        self.assertEqual((snapshot["constructor_standings"][0]["team"], snapshot["constructor_standings"][0]["points"]), ("Mercedes", 736))

    def test_classifications_not_fingerprints(self):
        for n in closeout_rounds():
            dossier = load_dossier(n)
            self.assertEqual(dossier["metadata"]["coverage"], "telemetry_and_classification")
            text = dossier_to_text(dossier, "race results and upgrades")
            self.assertIn("OBSERVED R CLASSIFICATION", text)
            self.assertIn("AUTHORITATIVE WEEKEND UPGRADE INVENTORY", text)
            self.assertIn("CLASSIFICATION AND TELEMETRY COVERAGE", text)
            self.assertEqual(set(dossier["performance_snapshot"]["sessions"]), {"Q", "R"})
            self.assertEqual(dossier["prediction_review"]["status"], "available")
        index = load_index()
        self.assertTrue(all(m["n_fingerprints"] > 0 for m in index.values()))

    def test_upgrade_inventory(self):
        from data.upgrade_history import UPGRADE_HISTORY
        from app.data_loader import get_upgrade_timeline
        for n, count in [(21, 13), (22, 1), (23, 3)]:
            entries = [e for e in UPGRADE_HISTORY if e["round"] == n]
            self.assertEqual(sum(e["declared_parts"] for e in entries), count)
            self.assertTrue(all(not e["affects_prediction"] for e in entries))
            self.assertTrue(all(not e["incoming"] for e in get_upgrade_timeline() if e["round"] == n))

    def test_vegas_dns_not_finisher(self):
        from analysis.compare import compare_session
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        import json
        from pathlib import Path
        actual = json.loads(Path("store/predictions/2026_LasVegas_actual.json").read_text())
        with patch("analysis.compare.load_actual_results", return_value=actual), patch("analysis.compare._save_actual_results"), redirect_stdout(StringIO()) as output:
            self.assertTrue(compare_session("LasVegas", "race"))
        self.assertIn("18 finishers", output.getvalue())
        self.assertIn("Non-starters (1): ALB", output.getvalue())

    def test_commentary_and_forecast_labels(self):
        import json
        from pathlib import Path
        notes = json.loads(Path("data/commentary.json").read_text())
        self.assertEqual([x["round"] for x in notes], list(range(1, 24)))
        for circuit in ("LasVegas", "Qatar", "AbuDhabi"):
            for session in ("quali", "race"):
                pred = json.loads(Path(f"store/predictions/2026_{circuit}_{session}_prediction.json").read_text())
                self.assertTrue(any("Retrospective closeout" in note for note in pred["methodology_notes"]))

    def test_real_reference_required(self):
        from unittest.mock import patch
        import pandas as pd
        from pipeline.race_pipeline import run_race_pipeline
        with patch("pipeline.race_pipeline.load_telemetry",
                   return_value=pd.DataFrame({"Source": ["Synthetic"]})):
            with self.assertRaisesRegex(RuntimeError, "Real reference telemetry unavailable"):
                run_race_pipeline("LasVegas")

    def test_source_refs_resolve(self):
        for n in closeout_rounds():
            d = load_dossier(n)
            ids = {s["id"] for s in d["sources"]}
            for session in d["sessions"].values():
                for moment in session["key_moments"]:
                    self.assertTrue(set(moment["source_refs"]) <= ids)


if __name__ == "__main__":
    unittest.main()
