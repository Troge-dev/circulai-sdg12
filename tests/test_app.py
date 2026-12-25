# Unit and FastAPI integration tests for CirculAI.
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from pydantic import ValidationError

import main
from agent.workflow import MAX_DECISIONS, decide, execute_tool
from tools.registry import TOOLS
from tools.retrieval import load_passages, search_sdg_policy
from tools.waste_audit import (
    calculate_waste_impact,
    recommend_5r_interventions,
    score_circularity_readiness,
)


# Tests tool registration, RAG search, math checks, and API endpoints.
class TestCirculAIBackend(unittest.TestCase):
    def test_four_tools_registered_and_strict_schema(self):
        self.assertEqual(
            set(TOOLS.keys()),
            {
                "search_sdg_policy",
                "calculate_waste_impact",
                "score_circularity_readiness",
                "recommend_5r_interventions",
            },
        )
        for name, tool in TOOLS.items():
            decl = tool.declaration(name)
            self.assertNotIn("additionalProperties", decl["parameters"])

        with self.assertRaises(ValidationError):
            TOOLS["calculate_waste_impact"].inputs.model_validate(
                {
                    "stream_name": "PET Cups",
                    "daily_units": 350,
                    "unit_weight_grams": 12,
                    "unit_cost_php": 2.5,
                    "operating_days_per_year": 300,
                    "diversion_rate_pct": 60,
                    "extra_field": "blocked",
                }
            )

    def test_rag_loads_pdfs_and_md_without_ra9003_duplicate(self):
        passages = load_passages()
        sources = {p["source"] for p in passages}
        collections = {p["collection"] for p in passages}
        self.assertIn("denr_dao_2023_02_ra_11898_epr_irr.pdf", sources)
        self.assertIn("un_sdg12_extended_report_2026.pdf", sources)
        self.assertNotIn("ra_9003_ecological_solid_waste_management_act.md", sources)
        self.assertNotIn("SOURCES.md", sources)
        self.assertTrue({"un_sdg", "circular_framework", "ph_policy"}.issubset(collections))

        for query in ("DAO 2023-02 EPR recovery", "Target 12.5 recycling", "RA 9003 segregation"):
            res = search_sdg_policy(query)
            self.assertGreater(res["count"], 0, f"No matches for {query}")
            self.assertLess(len(json.dumps(res, ensure_ascii=False)), 4000)
            counts: dict[str, int] = {}
            for m in res["matches"]:
                counts[m["source"]] = counts.get(m["source"], 0) + 1
                self.assertLessEqual(counts[m["source"]], 2)

    def test_decimal_waste_impact_precision_and_validation(self):
        cafe = calculate_waste_impact("PET Cups", 350, 12, 2.50, 300, 60)
        self.assertEqual(cafe["annual_baseline_kg"], "1260.00")
        self.assertEqual(cafe["annual_diverted_kg"], "756.00")
        self.assertEqual(cafe["gross_material_spend_avoided_php"], "157500.00")

        canteen = calculate_waste_impact("Food Waste", 450, 100, 5.0, 240, 50, "food_organics")
        self.assertEqual(canteen["annual_diverted_kg"], "5400.00")
        self.assertEqual(canteen["gross_material_spend_avoided_php"], "270000.00")

        for bad_args in (
            ("PET", 0, 12, 2.5, 300, 60),
            ("PET", 100, -5, 2.5, 300, 60),
            ("PET", 100, 12, 2.5, 400, 60),
            ("PET", 100, 12, 2.5, 300, 110),
        ):
            with self.assertRaises(ValueError):
                calculate_waste_impact(*bad_args)

    def test_readiness_and_5r_for_both_settings(self):
        r = score_circularity_readiness("sme_cafe", True, False, True, False, False)
        self.assertEqual(r["readiness_score"], 50)
        self.assertEqual(r["maturity_tier"], "Transitional")
        self.assertEqual(len(r["priority_gaps"]), 3)

        sme_rec = recommend_5r_interventions("sme_cafe", "plastic_packaging")
        campus_rec = recommend_5r_interventions("university_campus", "food_organics")
        self.assertTrue(any("BYO" in s for s in sme_rec["prioritized_actions"]))
        self.assertTrue(any("canteen" in s.lower() or "campus" in s.lower() for s in campus_rec["prioritized_actions"]))

    def test_fastapi_endpoints_and_workflow_guards(self):
        client = TestClient(main.app)
        home = client.get("/")
        self.assertEqual(home.status_code, 200)

        sess = client.get("/api/session")
        self.assertEqual(sess.status_code, 200)
        self.assertTrue(sess.json()["configured"])

        rst = client.post("/api/reset")
        self.assertEqual(rst.status_code, 200)
        self.assertEqual(rst.json(), {"messages": []})

        over_limit = decide(
            {
                "query": "test",
                "history": [],
                "observations": [],
                "decision": {},
                "steps": MAX_DECISIONS,
                "answer": "",
                "model_used": "",
            }
        )
        self.assertIn("step limit", over_limit["answer"].lower())

        bad_tool = execute_tool(
            {
                "query": "test",
                "history": [],
                "observations": [],
                "decision": {"tool": "nonexistent_tool", "args": {}},
                "steps": 1,
                "answer": "",
                "model_used": "",
            }
        )
        self.assertEqual(bad_tool["observations"][0]["result"]["status"], "error")

        bad_args = execute_tool(
            {
                "query": "test",
                "history": [],
                "observations": [],
                "decision": {"tool": "calculate_waste_impact", "args": {"stream_name": "PET", "daily_units": -5}},
                "steps": 1,
                "answer": "",
                "model_used": "",
            }
        )
        self.assertEqual(bad_args["observations"][0]["result"]["status"], "error")

    def test_mocked_chat_roundtrip_updates_session_memory(self):
        client = TestClient(main.app)
        with patch(
            "main.reply",
            return_value={"answer": "Mocked SDG 12 response", "tools": ["calculate_waste_impact"], "steps": 2, "model": "mock"},
        ):
            res = client.post("/api/chat", json={"message": "Audit 100 cups"})
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json()["tools"], ["calculate_waste_impact"])
        hist = client.get("/api/session").json()["messages"]
        self.assertEqual(len(hist), 2)
        self.assertEqual(hist[0]["content"], "Audit 100 cups")

    def test_deepseek_fallback_when_gemini_fails(self):
        from agent.controller import choose

        fake_resp = SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"choices": [{"message": {"content": "DeepSeek SDG 12 backup reply", "tool_calls": []}}]},
        )
        env = {"LLM_PROVIDER": "gemini", "GEMINI_API_KEY": "fake-g", "DEEPSEEK_API_KEY": "fake-ds", "DEEPSEEK_MODEL": "deepseek-flash"}
        with patch.dict(os.environ, env, clear=False), patch("agent.controller.model", side_effect=RuntimeError("429 RESOURCE_EXHAUSTED")), patch("agent.controller.time.sleep"), patch("agent.controller.httpx.post", return_value=fake_resp):
            res = choose({"query": "How can my cafe cut waste?", "history": [], "observations": []})
            self.assertEqual(res["model"], "deepseek-flash")
            self.assertEqual(res["answer"], "DeepSeek SDG 12 backup reply")


if __name__ == "__main__":
    unittest.main(verbosity=2)
