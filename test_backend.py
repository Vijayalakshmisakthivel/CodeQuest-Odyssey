"""Unit & Integration Tests for CodeQuest Odyssey Backend, C Sandbox, DB, and AI."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ai_assistant
import db
from c_sandbox import execute_c_code
from curriculum_c import LEVELS, SAMPLE_EXERCISES
from server import validate_c_against_spec


class TestCSandboxAndCurriculum(unittest.TestCase):
    def test_all_ten_c_missions_pass(self):
        self.assertEqual(len(LEVELS), 10)
        for lvl in LEVELS:
            m = lvl["mission"]
            res = validate_c_against_spec(m["solution_code"], m["expected_outputs"], m["required_keywords"])
            self.assertTrue(res["passed"], f"Level {lvl['level_number']} failed: {res['feedback']}")

    def test_all_sample_c_exercises_pass(self):
        for s in SAMPLE_EXERCISES:
            res = validate_c_against_spec(s["starter_code"], s["expected_outputs"], [])
            self.assertTrue(res["passed"], f"Sample {s['id']} failed: {res['feedback']}")

    def test_pointers_and_structs_arrow(self):
        code = """
        #include <stdio.h>
        struct Core { int id; int power; };
        void boost(struct Core *c, int add) {
            c->power += add;
        }
        int main() {
            struct Core c = {5, 100};
            boost(&c, 75);
            printf("%d:%d\\n", c.id, c.power);
            return 0;
        }
        """
        res = execute_c_code(code)
        self.assertTrue(res.success, res.error_message)
        self.assertEqual(res.output_lines, ["5:175"])

    def test_infinite_loop_blocked(self):
        code = """
        #include <stdio.h>
        int main() {
            int i = 0;
            while (i >= 0) { i++; }
            return 0;
        }
        """
        res = execute_c_code(code)
        self.assertFalse(res.success)
        self.assertIn("infinite loop", res.error_message.lower())

    def test_security_blocks_system(self):
        code = """
        #include <stdio.h>
        int main() { system("dir"); return 0; }
        """
        res = execute_c_code(code)
        self.assertFalse(res.success)
        self.assertIn("blocked", res.error_message.lower())


class TestDatabaseAndAI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        db.DB_PATH = Path(self.tmp.name) / "test_codequest.db"
        db.init_db()

    def tearDown(self):
        self.tmp.cleanup()

    def test_auth_progress_daily_and_leaderboard(self):
        reg, err = db.register_user("CyraTester", "cyra@test.dev", "pass1234")
        self.assertIsNone(err)
        token = reg["token"]
        uid = reg["user"]["id"]

        user = db.get_user_by_token(token)
        self.assertEqual(user["username"], "CyraTester")

        db.record_quiz(uid, 1, 100)
        prog = db.complete_level(uid, 1, stars=3)
        self.assertGreater(prog["user"]["xp"], 0)
        self.assertTrue(any(p["level_number"] == 2 and p["unlocked"] for p in prog["level_progress"]))

        daily_res, derr = db.complete_daily_challenge(uid)
        self.assertIsNone(derr)
        self.assertGreater(daily_res["user"]["xp"], prog["user"]["xp"])

        lb = db.get_leaderboard()
        self.assertEqual(lb[0]["username"], "CyraTester")

    def test_ai_assistant_endpoints(self):
        exp = ai_assistant.explain_concept(8, "Pointers", "How does *p work?")
        self.assertIn("Pointers", exp["explanation"])
        hint = ai_assistant.give_hint(1, "int main() {}", "")
        self.assertTrue(len(hint["hint"]) > 10)
        err_exp = ai_assistant.explain_error("int x = 5", "Expected ';' after variable declaration", 1)
        self.assertIn("semicolon", err_exp["explanation"].lower())
        prac = ai_assistant.generate_practice(9)
        self.assertEqual(len(prac["question"]["options"]), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
