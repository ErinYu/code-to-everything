"""Offline regression checks for the v0.5 study. No model client is called."""

import json
import os
import unittest
from unittest.mock import patch

from paper.v05 import analysis

from . import followup, followup_actions, providers, report
from .agent import episode_protocol
from .providers import CLAUDE, GEMINI


class ProviderTests(unittest.TestCase):
    def test_generated_code_excludes_non_text_blocks(self):
        result = providers.decode(
            CLAUDE,
            {
                "model": CLAUDE,
                "stop_reason": "end_turn",
                "content": [
                    {"type": "thinking", "thinking": "ignore"},
                    {"type": "text", "text": "print(1)"},
                ],
                "usage": {"output_tokens": 7},
            },
        )
        self.assertEqual(result["content"], "print(1)")
        self.assertEqual(result["finish_reason"], "stop")
        self.assertNotIn("ignore", json.dumps(result))

    def test_hidden_tokens_count_toward_cap_but_never_execute(self):
        result = providers.decode(
            GEMINI,
            {
                "modelVersion": GEMINI,
                "candidates": [
                    {
                        "finishReason": "MAX_TOKENS",
                        "content": {"parts": [{"thought": True, "text": "ignore"}]},
                    }
                ],
                "usageMetadata": {"thoughtsTokenCount": 32768},
            },
        )
        self.assertEqual(result["usage"], {"output_tokens": 32768})
        self.assertEqual(result["content"], "")
        self.assertEqual(result["finish_reason"], "length")

    def test_wrong_model_or_missing_candidate_rejected(self):
        with self.assertRaises(ValueError):
            providers.decode(GEMINI, {"candidates": []})
        with self.assertRaises(ValueError):
            providers.decode(
                CLAUDE,
                {
                    "model": "different",
                    "stop_reason": "end_turn",
                    "content": [],
                    "usage": {"output_tokens": 0},
                },
            )
        with self.assertRaises(ValueError):
            episode_protocol(GEMINI, 6)

    def test_no_redirect_or_credential_in_url(self):
        self.assertIsNone(providers.NoRedirect().redirect_request())
        for url in ("http://example.org", "https://user@example.org", "https://example.org/?q=a"):
            with self.subTest(url=url), patch.dict(os.environ, ANTHROPIC_BASE_URL=url):
                with self.assertRaises(ValueError):
                    providers.client(CLAUDE, 32768)


class ResultsTests(unittest.TestCase):
    def test_paired_results_do_not_depend_on_row_order(self):
        rows = report.read()
        pairs = analysis.paired(rows)
        self.assertEqual(pairs, analysis.paired(rows[::-1]))
        with self.assertRaises(ValueError):
            analysis.paired(rows[1:])
        self.assertEqual(
            (pairs["both"], pairs["gains"], pairs["losses"], pairs["neither"]), (11, 9, 0, 4)
        )
        self.assertEqual(pairs["gain_actions"], {4: 1, 5: 4, 6: 4})
        self.assertEqual(pairs["no_file_before_gain"], 8)
        self.assertEqual(pairs["paired_median_change"], -1024.5)

    def test_calibration_denominator_and_actions(self):
        rows = report.read()
        outcomes = analysis.calibration(rows)
        self.assertEqual(
            (outcomes["submitted"], outcomes["valid"], outcomes["missed"]), (41, 39, 3)
        )
        self.assertEqual((outcomes["calibrated_pass"], outcomes["missed_pass"]), (36, 0))
        pro, flash = analysis.diagnostics(rows).values()
        self.assertEqual((pro["capped_actions"], pro["affected_episodes"]), (23, 22))
        self.assertEqual((flash["capped_actions"], flash["affected_episodes"]), (23, 23))
        self.assertEqual((flash["markup"], flash["recovered"], flash["net_replay"]), (10, 8, 0))

    def test_followup_matches_original_freeze(self):
        self.assertEqual(json.loads(followup.LOCK.read_bytes()), followup.commitment())
        for model in followup.MODELS:
            self.assertEqual(episode_protocol(model, 2), followup.commitment()["protocol"])

    def test_followup_cannot_change_primary_denominator(self):
        rows = followup.read()
        self.assertEqual(len(rows), 48)
        with self.assertRaises(ValueError):
            report.validate(report.read() + rows)
        with self.assertRaises(ValueError):
            report.validate([rows[1], *rows[1:]], followup.CONDITIONS)
        with self.assertRaises(ValueError):
            report.validate([dict(rows[0], passed=1, valid=0), *rows[1:]], followup.CONDITIONS)

    def test_action_totals_match_episodes(self):
        rows = followup.read()
        followup_actions.analyze(rows)
        with self.assertRaises(ValueError):
            followup_actions.analyze(
                [dict(rows[0], output_tokens=rows[0]["output_tokens"] + 1), *rows[1:]]
            )

    def test_release_numbers_and_interruption_sensitivity(self):
        study = analysis.analyze()
        panel = study["conditions"]
        self.assertEqual([r["passed"] for r in panel], [11, 3, 1, 1, 20, 0, 1])
        self.assertEqual([r["timed_out"] for r in panel], [1, 1, 0, 0, 0, 0, 1])
        self.assertEqual(panel[0]["excluding_interruptions"]["rate"], 11 / 23)
        self.assertEqual(panel[0]["upper_bound"], 0.5)
        self.assertEqual(panel[-1]["excluding_interruptions"]["rate"], 1 / 23)
        self.assertEqual(panel[-1]["upper_bound"], 2 / 24)
        late = study["calibration"]["followup"]
        self.assertEqual((late["valid"], late["calibrated_pass"], late["missed_pass"]), (6, 1, 0))
        claude, gemini = study["later_actions"].values()
        self.assertEqual(claude["second_empty_dict_no_file"], 3)
        self.assertEqual((gemini["second_capped"], gemini["above_requested_budget"]), (9, 5))
