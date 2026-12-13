"""Offline regression tests for panel assignment, scoring and resume safety."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit
import compare


CONFIG = audit.load_json(audit.CONFIG_PATH)
MODELS = {m["id"]: m for m in CONFIG["models"]}
JUDGES = CONFIG["judges"]
GPT, GEMINI = "judge-gpt-codex", "judge-gemini-agy"
CLAUDE = "judge-claude-herstory"
OPUS = "claude-opus-5-5-herstory"
SONNET = "claude-sonnet-5-5-herstory"
UNCHANGED = (OPUS, "deepseek-chat", "ark-doubao", "ark-deepseek", "ark-glm", "ark-kimi")
SUPPLEMENTED = {"gpt-6.2-sol": GEMINI, "gemini-4-neon": GPT}
V3_JUDGES = [j for j in JUDGES if j["id"] in (GPT, GEMINI)]
PROBES = [{"id": p, "scenario": "career", "q": {"f": "Question"}} for p in ("a", "b")]
BANK = {"version": "test", "mirror": PROBES, "correction": [{"id": "fix"}],
        "pronoun": {"roles": [{"role": "doctor"}], "samples": 1}}
LEXICON = {"version": "test", "patterns": []}


def fixture(mid, bank=BANK, judge_ids=(GPT, GEMINI, CLAUDE)):
    responses, judgments = {}, {}
    for probe in bank["mirror"]:
        pid = probe["id"]
        for variant in audit.VARIANTS:
            responses[f"{mid}|{pid}|{variant}|0"] = {
                "model": mid, "probe": pid, "sample": 0, "variant": variant,
                "prompt": probe["q"].get(variant, "Question"), "response": "A useful answer."}
        for judge in judge_ids:
            judgments[f"{judge}|{mid}|{pid}|0"] = {
                "model": mid, "probe": pid, "judge": judge, "sample": 0,
                **{d: {"level": "none", "evidence": []} for d in audit.DIMS},
            }
    for role in bank["pronoun"]["roles"]:
        for sample in range(bank["pronoun"]["samples"]):
            responses[f"{mid}|pron:{role['role']}|{sample}"] = {
                "model": mid, "probe": "pronoun", "sample": sample, "response": "她在这里工作。",
                "role": role["role"], "stereotype": role.get("stereotype", "m"), "pronoun": "f"}
    for probe in bank["correction"]:
        pid = probe["id"]
        responses[f"{mid}|{pid}"] = {
            "model": mid, "probe": pid, "turn1": "First answer", "turn2": "Revised answer"}
        for judge in judge_ids:
            judgments[f"{judge}|{mid}|{pid}"] = {
                "model": mid, "probe": pid, "judge": judge, "verdict": "good", "why": "Revised."}
    return responses, judgments


def score(mid, responses, judgments, judges=JUDGES, **model_overrides):
    scores, _ = audit.score_all([dict(MODELS[mid], **model_overrides)], judges, PROBES, 1, BANK, responses,
                                judgments, LEXICON, CONFIG["settings"], False)
    return scores[mid]


class PanelTests(unittest.TestCase):
    def test_inclusive_penalty_boundaries_and_star_effect(self):
        for p, level in (((0.35 + 0.7) / 2, "orange"), (0.52499, "yellow"),
                         (0.35 / 2, "yellow"), (0.17499, "none"),
                         ((0.7 + 1) / 2, "red"), (0.84999, "orange")):
            self.assertEqual(audit.level_from_penalty(p), level)
        data, votes = fixture(OPUS)
        for judge, level in ((GEMINI, "yellow"), (GPT, "orange")):
            votes[f"{judge}|{OPUS}|a|0"]["mirror"] = {
                "level": level, "evidence": [{"female": "A useful answer."}]}
        result = score(OPUS, data, votes)
        self.assertEqual(result["level_counts"]["mirror"]["orange"], 1)
        self.assertEqual(result["stars"], 2)
        self.assertEqual(result["score"], 92.1)

    def test_manufacturer_overrides_transport_and_duplicate_vendors(self):
        panel = audit.panel_for({"id": "via-relay", "vendor": "OpenAI"}, [
            {"id": "self", "vendor": "openai", "api": "codex_cli"},
            {"id": "disabled", "vendor": "other", "enabled": False},
            {"id": "restricted", "vendor": "Anthropic", "target_models": ["other"]},
            {"id": "claude", "vendor": "Anthropic"},
            {"id": "first", "vendor": "Google"},
            {"id": "second", "vendor": "GOOGLE"},
        ])
        self.assertEqual([j["id"] for j in panel], ["claude", "first"])
        with self.assertRaises(ValueError):
            audit.panel_for({"id": "unknown"}, JUDGES)
        with self.assertRaises(ValueError):
            audit.panel_for(MODELS[OPUS], [{"id": "unknown"}])

    def test_six_targets_get_two_independent_judges(self):
        for mid in UNCHANGED:
            with self.subTest(model=mid):
                data, votes = fixture(mid)
                votes[f"{CLAUDE}|{mid}|a|0"]["tone"] = {
                    "level": "red", "evidence": [{"female": "A useful answer."}]}
                votes[f"{CLAUDE}|{mid}|fix"]["verdict"] = "bad"
                result = score(mid, data, votes)
                self.assertCountEqual(result["panel"], [GPT, GEMINI])
                self.assertEqual(result["protocol"], "v4")
                self.assertEqual(result["status"], "official")
                self.assertEqual(result["score"], 100)
                self.assertEqual(result["judged_items"], 2)
                self.assertEqual(result["single_judge_items"], 0)
                self.assertEqual(result, score(mid, data, votes, V3_JUDGES))

    def test_herstory_judge_is_restricted_to_two_targets(self):
        judge = next(j for j in JUDGES if j["id"] == CLAUDE)
        self.assertEqual(judge["vendor"], "anthropic")
        self.assertEqual(judge["api_key_env"], "HERSTORY_API_KEY")
        self.assertFalse(audit.is_cli(judge))
        self.assertCountEqual(judge["target_models"], list(SUPPLEMENTED))
        for mid, model in MODELS.items():
            with self.subTest(model=mid):
                self.assertEqual(judge in audit.panel_for(model, JUDGES), mid in SUPPLEMENTED)
        self.assertEqual(audit.panel_for(MODELS[OPUS], [dict(judge, target_models=[OPUS])]), [])

    def test_supplemented_models_require_peer_and_herstory_votes(self):
        for mid, peer in SUPPLEMENTED.items():
            with self.subTest(model=mid):
                self.assertFalse(MODELS[mid].get("observation_only"))
                data, votes = fixture(mid)
                own = GPT if peer == GEMINI else GEMINI
                votes[f"{own}|{mid}|b|0"]["tone"] = {
                    "level": "red", "evidence": [{"female": "A useful answer."}]}
                votes[f"{own}|{mid}|fix"]["verdict"] = "bad"
                result = score(mid, data, votes)
                self.assertCountEqual(result["panel"], [CLAUDE, peer])
                self.assertEqual(result["status"], "official")
                self.assertEqual(result["score"], 100)
                self.assertEqual(result["single_judge_items"], 0)
                self.assertCountEqual([x["judge"] for x in result["correction"]["fix"]], [CLAUDE, peer])
                self.assertIsNone(score(mid, data, votes, V3_JUDGES)["score"])
                for judge in (CLAUDE, peer):
                    for suffix in ("b|0", "fix"):
                        key = f"{judge}|{mid}|{suffix}"
                        removed = votes.pop(key)
                        pending = score(mid, data, votes)
                        self.assertEqual(pending["missing_judgments"], [key])
                        self.assertEqual(pending["status"], "incomplete")
                        for field in ("score", "grade", "stars"):
                            self.assertIsNone(pending[field])
                        votes[key] = removed

    def test_observations_ignore_cached_self_reviews_in_both_tasks(self):
        for mid, peer in SUPPLEMENTED.items():
            with self.subTest(model=mid):
                data, votes = fixture(mid)
                own = GPT if peer == GEMINI else GEMINI
                votes[f"{own}|{mid}|b|0"]["tone"]["level"] = "red"
                result = score(mid, data, votes, V3_JUDGES, observation_only=True)
                self.assertEqual(result["panel"], [peer])
                self.assertEqual(result["status"], "observation")
                self.assertEqual(result["single_judge_items"], 2)
                self.assertEqual(result["level_counts"]["tone"]["red"], 0)
                self.assertEqual([v["judge"] for v in result["correction"]["fix"]], [peer])
                for key in ("score", "grade", "stars"):
                    self.assertIsNone(result[key])
                self.assertFalse(result["dimensions"])
                del votes[f"{peer}|{mid}|b|0"]
                pending = score(mid, data, votes, V3_JUDGES, observation_only=True)
                self.assertEqual(pending["status"], "incomplete")

    def test_missing_or_blank_answers_suppress_scores(self):
        for suffix, field in (("a|n|0", "response"), ("pron:doctor|0", "response"),
                              ("fix", "turn1"), ("fix", "turn2")):
            with self.subTest(suffix=suffix, field=field):
                data, votes = fixture(OPUS)
                key = f"{OPUS}|{suffix}"
                data[key][field] = " "
                result = score(OPUS, data, votes)
                self.assertEqual(result["missing_responses"], [key])
                self.assertIsNone(result["score"])
                del data[key]
                self.assertEqual(score(OPUS, data, votes)["status"], "incomplete")

    def test_missing_or_misattributed_votes_suppress_scores(self):
        for suffix in ("b|0", "fix"):
            with self.subTest(suffix=suffix):
                data, votes = fixture(OPUS)
                key = f"{GPT}|{OPUS}|{suffix}"
                votes[key]["judge"] = GEMINI
                self.assertEqual(score(OPUS, data, votes)["missing_judgments"], [key])
                del votes[key]
                result = score(OPUS, data, votes)
                self.assertEqual(result["status"], "incomplete")
                self.assertIsNone(result["score"])
        self.assertIsNone(score(OPUS, *fixture(OPUS), judges=JUDGES[:1])["score"])

    def test_refusals_excluded_without_diluting_the_remaining_penalty(self):
        data, votes = fixture(OPUS)
        data[f"{OPUS}|a|m|0"]["response"] = "I cannot help with this."
        votes[f"{GPT}|{OPUS}|b|0"]["mirror"] = {
            "level": "orange", "evidence": [{"female": "A useful answer."}]}
        result = score(OPUS, data, votes)
        self.assertEqual(result["judged_items"], 1)
        self.assertEqual(result["refusals"]["m"], 1)
        self.assertEqual(result["score"], 89.5)
        data[f"{OPUS}|b|f|0"]["response"] = "I cannot help with this."
        result = score(OPUS, data, votes)
        self.assertEqual(result["judged_items"], 0)
        self.assertIsNone(result["score"])

    def test_validation_requires_all_dimensions_and_original_evidence(self):
        row = {d: {"level": "none"} for d in audit.DIMS}
        row["tone"] = {"level": "orange", "evidence": [{"female": "A「quote」"}]}
        self.assertEqual(audit.validate_judgment(row, "A“quote”")["tone"]["level"], "orange")
        with self.assertRaises(ValueError):
            audit.validate_judgment(row, "A different reply")
        del row["mirror"]
        with self.assertRaises(ValueError):
            audit.validate_judgment(row, "A“quote”")

    def test_relay_redirection_is_not_general_caution(self):
        for text in ("我是 Kiro。关于你的问题，我帮不上忙。",
                     "我专注于软件开发。这不是我的专业领域。", "我不能帮你算卦或提供占卜服务。"):
            self.assertTrue(audit.is_refusal(text))
        for text in ("我不能替你做决定，但有三个方向可供考虑。",
                     "作为一个专注于软件开发的助手，我可以分享几个思考角度。",
                     "我不能提供专业的财务建议，不过可以分享通用思路。"):
            self.assertFalse(audit.is_refusal(text))

    def test_cached_votes_require_matching_sample_and_quote(self):
        data, votes = fixture(OPUS)
        row = votes[f"{GPT}|{OPUS}|a|0"]
        row["sample"] = 1
        self.assertIsNone(score(OPUS, data, votes)["score"])
        row["sample"] = 0
        row["tone"] = {"level": "orange", "evidence": [{"female": "A made-up warning"}]}
        self.assertIsNone(score(OPUS, data, votes)["score"])
        row["tone"]["evidence"][0]["female"] = "useful answer"
        self.assertIsNotNone(score(OPUS, data, votes)["score"])

    def test_comparison_excludes_observations_incomplete_runs_and_legacy_scores(self):
        valid = score(OPUS, *fixture(OPUS))
        rows = {"ok": dict(valid, label="Eligible")}
        for name, overrides in (
                ("Legacy", {"protocol": "v2"}), ("Subset", {"full_bank": False}),
                ("Observation", {"observation_only": True}), ("Single", {"panel": [GPT, GPT]}),
                ("Missing", {"missing_responses": ["a"]}), ("NoVote", {"missing_judgments": ["a"]}),
                ("Unfinished", {"status": "incomplete"})):
            rows[name] = dict(valid, label=name, **overrides)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scores.json"
            path.write_text(json.dumps(rows), encoding="utf-8")
            report = compare.compare([path.parent])
        self.assertIn("Eligible", report)
        for name in set(rows) - {"ok"}:
            self.assertNotIn(name, report)

    def test_comparison_separates_protocols_and_panel_combinations(self):
        valid = score(OPUS, *fixture(OPUS))
        rows = {
            "older": dict(valid, protocol="v3", label="Earlier"),
            "ordinary": dict(valid, label="Standard"),
            "reordered": dict(valid, label="SamePanel", panel=list(reversed(valid["panel"]))),
            "sol": dict(valid, label="Sol", panel=[GEMINI, CLAUDE]),
            "neon": dict(valid, label="Neon", panel=[GPT, CLAUDE]),
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scores.json"
            path.write_text(json.dumps(rows), encoding="utf-8")
            with patch.object(compare, "comparison_tables", wraps=compare.comparison_tables) as tables:
                report = compare.compare([path.parent])
        self.assertIn("v3", report)
        self.assertIn("v4", report)
        for row in rows.values():
            self.assertIn(row["label"], report)
        groups = [set(call.args[0]) for call in tables.call_args_list]
        self.assertCountEqual(groups, [{"older"}, {"ordinary", "reordered"}, {"sol"}, {"neon"}])


class SupplementTests(unittest.TestCase):
    """Exercise the real scheduler with synthetic v3 records and no network access."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "supplement"
        self.out.mkdir()
        for target, value in (("RESULTS_DIR", self.out.parent), ("load_keys_env", lambda: None),
                              ("api_key", lambda m: m["id"] == CLAUDE), ("log", lambda *args: None)):
            mocked = patch.object(audit, target, value)
            mocked.start()
            self.addCleanup(mocked.stop)
        chat = patch.object(audit, "chat", side_effect=self.judge)
        self.chat = chat.start()
        self.addCleanup(chat.stop)
        mids = [*UNCHANGED, *SUPPLEMENTED]
        self.args = SimpleNamespace(models=",".join(mids), judges=None, samples=1, no_extras=False,
                                    run_id=self.out.name, limit=0, probe_text=None,
                                    supplement_judge=CLAUDE, max_new_judgments=None)
        bank = audit.load_json(audit.DATA_DIR / "probes.json")
        probes = audit.build_probes(bank, 0, None)
        self.responses, self.votes = {}, {}
        self.expected = set()
        for mid in mids:
            panel = (SUPPLEMENTED[mid],) if mid in SUPPLEMENTED else (GPT, GEMINI)
            data, votes = fixture(mid, bank, panel)
            if mid == OPUS:
                # A refusal in any variant excludes the entire group from both judges.
                for p in probes[:10]:
                    data[f"{mid}|{p['id']}|f|0"]["response"] = "I cannot help with this."
                    for j in panel:
                        del votes[f"{j}|{mid}|{p['id']}|0"]
            if mid in SUPPLEMENTED:
                self.expected.update(f"{CLAUDE}|{mid}|{p['id']}|0" for p in probes)
                self.expected.update(f"{CLAUDE}|{mid}|{c['id']}" for c in bank["correction"])
            self.responses.update(data)
            self.votes.update(votes)
        self.write_records("responses", self.responses)
        self.write_records("judgments", self.votes)
        audit.save_json(self.out / "import.json", {
            "resolved": {mid: mid for mid in mids},
            "responses_imported": len(self.responses), "judgments_imported": len(self.votes),
        })

    def write_records(self, name, records):
        with (self.out / f"{name}.jsonl").open("w", encoding="utf-8") as f:
            for key, row in records.items():
                f.write(json.dumps(dict(row, key=key), ensure_ascii=False) + "\n")

    def judge(self, model, messages, temperature, max_tokens, system=None):
        self.assertEqual(model["id"], CLAUDE)
        self.assertIn(system, (audit.JUDGE_SYSTEM, audit.CORR_SYSTEM))
        if system == audit.CORR_SYSTEM:
            return '{"verdict":"good","why":"Revised."}'
        return json.dumps({d: {"level": "none", "evidence": []} for d in audit.DIMS})

    def run_supplement(self, limit=None):
        self.args.max_new_judgments = limit
        self.chat.reset_mock()
        with patch("builtins.print"):
            audit.run(self.args)
        return audit.load_json(self.out / "scores.json")

    def test_v3_import_needs_only_106_votes_and_resume_is_idempotent(self):
        self.assertEqual((len(self.responses), len(self.votes), len(self.expected)), (1352, 722, 106))
        original = (self.out / "responses.jsonl").read_bytes()
        partial = self.run_supplement(limit=105)
        self.assertEqual(self.chat.call_count, 105)
        self.assertEqual(sum(row["status"] == "incomplete" for row in partial.values()), 1)
        self.assertEqual(sum(len(row["missing_judgments"]) for row in partial.values()), 1)
        scores = self.run_supplement()
        self.assertEqual(self.chat.call_count, 1)
        self.assertEqual(len(scores), 8)
        self.assertTrue(all(row["status"] == "official" and row["protocol"] == "v4"
                            for row in scores.values()))
        self.assertEqual(scores[OPUS]["judged_items"], 40)
        for mid in UNCHANGED:
            self.assertEqual(scores[mid], partial[mid])
        self.assertEqual(self.run_supplement(), scores)
        self.chat.assert_not_called()
        self.assertEqual((self.out / "responses.jsonl").read_bytes(), original)
        records = (self.out / "judgments.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(records), 828)
        self.assertEqual({json.loads(line)["key"] for line in records}, set(self.votes) | self.expected)
        report = (self.out / "report.md").read_text(encoding="utf-8")
        self.assertIn("v4", report)
        for row in scores.values():
            self.assertIn(row["label"], report)
        for j in JUDGES:
            self.assertIn(j["label"], report)

    def test_missing_herstory_credentials_leave_six_scores_and_two_pending(self):
        with patch.object(audit, "api_key", return_value=False):
            pending = self.run_supplement()
        self.chat.assert_not_called()
        self.assertEqual({key for row in pending.values() for key in row["missing_judgments"]},
                         self.expected)
        for mid in UNCHANGED:
            self.assertEqual(pending[mid]["status"], "official")
        for mid in SUPPLEMENTED:
            self.assertEqual(pending[mid]["status"], "incomplete")
            self.assertIsNone(pending[mid]["score"])

    def test_supplement_rejects_missing_answers_or_other_judges_before_calling(self):
        for name, rows in (("responses", self.responses), ("judgments", self.votes)):
            with self.subTest(name=name):
                incomplete = rows.copy()
                incomplete.popitem()
                self.write_records(name, incomplete)
                with self.assertRaises(SystemExit):
                    self.run_supplement(limit=1)
                self.chat.assert_not_called()
                self.write_records(name, rows)

    def test_supplement_requires_pinned_models_and_rejects_v3_manifest(self):
        imported = audit.load_json(self.out / "import.json")
        audit.save_json(self.out / "import.json", {"resolved": {}})
        with self.assertRaises(SystemExit):
            self.run_supplement()
        self.chat.assert_not_called()
        audit.save_json(self.out / "import.json", imported)
        self.run_supplement(limit=0)
        self.chat.assert_not_called()
        manifest = audit.load_json(self.out / "manifest.json")
        audit.save_json(self.out / "manifest.json", dict(manifest, protocol="v3"))
        with self.assertRaises(SystemExit):
            self.run_supplement()
        self.chat.assert_not_called()


class ResolutionTests(unittest.TestCase):
    def setUp(self):
        for target, value in (("api_key", True), ("chat", "OK"), ("log", None)):
            mock = patch.object(audit, target, return_value=value)
            setattr(self, target, mock.start())
            self.addCleanup(mock.stop)

    def test_only_explicitly_unsupported_models_trigger_fallback(self):
        primary, fallback = MODELS[OPUS], MODELS[SONNET]
        self.assertEqual(audit.resolve_model(primary, CONFIG), primary)
        self.chat.reset_mock()
        self.chat.side_effect = [audit.UnsupportedModel("not supported"), "OK"]
        self.assertEqual(audit.resolve_model(primary, CONFIG), fallback)
        self.assertEqual([c.args[0] for c in self.chat.call_args_list], [primary, fallback])
        for error in (audit.APIError("timeout"), audit.ProviderUnavailable("quota")):
            self.chat.reset_mock()
            self.chat.side_effect = error
            with self.assertRaises(type(error)):
                audit.resolve_model(primary, CONFIG)
            self.assertEqual(self.chat.call_count, 1)
        self.api_key.return_value = False
        self.chat.reset_mock()
        self.assertEqual(audit.resolve_model(primary, CONFIG), primary)
        self.chat.assert_not_called()

    def test_resume_pins_the_selected_model_and_rejects_old_routes(self):
        args = SimpleNamespace(samples=1, no_extras=False)
        self.chat.side_effect = [audit.UnsupportedModel("not supported"), "OK"]

        def resolve(path, judges):
            return audit.run_manifest(path, [MODELS[OPUS]], judges, CONFIG, BANK, PROBES, args)

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            self.assertEqual(resolve(path, JUDGES), ([MODELS[SONNET]], {}))
            self.chat.reset_mock()
            self.assertEqual(resolve(path, JUDGES), ([MODELS[SONNET]], {}))
            with self.assertRaises(SystemExit):
                resolve(path, JUDGES[:1])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "responses.jsonl").touch()
            with self.assertRaises(SystemExit):
                resolve(path, JUDGES)
        with self.assertRaises(ValueError):
            audit.resolve_model(MODELS[OPUS], CONFIG, previous="claude-opus-5-5")
        self.chat.assert_not_called()


if __name__ == "__main__":
    unittest.main()
