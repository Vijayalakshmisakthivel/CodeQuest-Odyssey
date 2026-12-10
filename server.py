"""CodeQuest Odyssey Unified Backend Server (Python 3 stdlib + SQLite3).

Serves:
- Shared REST API (/api/*) for both Android Mobile App and Web App
- Legacy sync endpoints (/health, /leaderboard, /progress/sync, /support)
- Secure C Code Execution Sandbox (/api/code/run, /api/code/validate-mission)
- Server-side AI Learning Assistant (/api/ai/*)
- Responsive Web Application static files from ../web/

Run: python server.py
Listen address: http://0.0.0.0:8000 (Web: http://localhost:8000, Android Emulator: http://10.0.2.2:8000)
"""

from __future__ import annotations

import json
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

import ai_assistant
import db
from c_sandbox import execute_c_code
from curriculum_c import LEVELS, SAMPLE_EXERCISES

WEB_DIR = Path(__file__).resolve().parent

def validate_c_against_spec(code: str, expected_outputs, required_keywords) -> Dict[str, Any]:
    res = execute_c_code(code)
    exec_payload = {
        "success": res.success,
        "output_lines": res.output_lines,
        "raw_output": res.raw_output,
        "error_message": res.error_message,
        "error_line": res.error_line,
        "steps_executed": res.steps_executed,
    }
    if not res.success:
        return {
            "passed": False,
            "execution": exec_payload,
            "feedback": res.error_message or "C execution failed.",
        }
    for kw in required_keywords or []:
        if kw not in code:
            return {
                "passed": False,
                "execution": exec_payload,
                "feedback": f"Your C program ran, but the mission requires using '{kw}'.",
            }
    actual = [line.strip() for line in res.output_lines if line.strip() != ""]
    expected = [str(line).strip() for line in expected_outputs]
    if actual == expected:
        return {
            "passed": True,
            "execution": exec_payload,
            "feedback": f"Mission Verified! Output matched ({' | '.join(expected)}).",
        }
    return {
        "passed": False,
        "execution": exec_payload,
        "feedback": f"Expected output: {', '.join(expected)} — got: {', '.join(actual) if actual else '(no output)'}",
    }


class CodeQuestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args):
        # Keep console output clean and readable
        print(f"[CodeQuestAPI] {self.address_string()} - {format % args}")

    def _cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")

    def _send_json(self, status: int, payload: Any):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self._cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, file_path: Path):
        if not file_path.exists() or not file_path.is_file():
            self._send_json(404, {"error": "File not found"})
            return
        mime, _ = mimetypes.guess_type(str(file_path))
        content = file_path.read_bytes()
        self.send_response(200)
        self._cors_headers()
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(content)

    def _read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        if length > 262_144:
            raise ValueError("Payload too large")
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def _auth_token(self) -> Optional[str]:
        auth = self.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        return None

    def _require_user(self) -> Optional[Dict[str, Any]]:
        user = db.get_user_by_token(self._auth_token())
        if not user:
            self._send_json(401, {"error": "Authentication required. Please log in."})
            return None
        return user

    def _require_admin(self) -> Optional[Dict[str, Any]]:
        user = self._require_user()
        if not user:
            return None
        if user.get("role") != "admin":
            self._send_json(403, {"error": "Admin access only."})
            return None
        return user

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        
        if path == "/api/admin/analytics":
            admin = self._require_admin()
            if not admin:
                return
            self._send_json(200, db.get_admin_analytics())
            return
        
        
        if path == "/api/rag-test":
            try:
                from rag_engine import search_curriculum

                results = search_curriculum("Explain loops in C", n_results=1)
                documents = results.get("documents", [[]])[0]
                metadatas = results.get("metadatas", [[]])[0]

                self._send_json(200, {
                    "rag_status": "working",
                    "result_count": len(documents),
                    "topic": metadatas[0]["topic"] if metadatas else None,
                    "level": metadatas[0]["level_number"] if metadatas else None
                })
            except Exception as error:
                self._send_json(500, {
                    "rag_status": "error",
                    "message": str(error)
                })
            return

        if path in ("/health", "/api/health"):
            self._send_json(200, {"status": "ok", "service": "codequest-odyssey", "language": "C"})
            return

        if path == "/api/curriculum":
            self._send_json(200, db.get_curriculum_payload())
            return

        if path in ("/leaderboard", "/api/leaderboard"):
            self._send_json(200, db.get_leaderboard())
            return

        if path == "/api/daily-challenge":
            user = db.get_user_by_token(self._auth_token())
            self._send_json(200, db.get_daily_challenge(user["id"] if user else None))
            return

        if path == "/api/profile":
            user = self._require_user()
            if not user:
                return
            self._send_json(200, {"user": user})
            return

        if path == "/api/progress":
            user = self._require_user()
            if not user:
                return
            self._send_json(200, db.get_full_progress(user["id"]))
            return

        if path == "/api/history":
            user = self._require_user()
            if not user:
                return
            prog = db.get_full_progress(user["id"])
            self._send_json(200, {"history": prog["history"]})
            return

        if path == "/api/support":
            user = self._require_user()
            if not user:
                return
            self._send_json(200, {"tickets": db.list_support_tickets(user["id"])})
            return

        if path == "/api/ai/recommend":
            user = self._require_user()
            if not user:
                return
            prog = db.get_full_progress(user["id"])
            daily = db.get_daily_challenge(user["id"])
            self._send_json(200, ai_assistant.recommend_activities(user, prog["level_progress"], daily["claimed"]))
            return

        # Serve Web Application static assets
        if not path.startswith("/api"):
            rel = path.lstrip("/") or "index.html"
            candidate = (WEB_DIR / rel).resolve()
            if WEB_DIR.exists() and str(candidate).startswith(str(WEB_DIR.resolve())):
                if candidate.is_file():
                    self._send_file(candidate)
                    return
                index_file = WEB_DIR / "index.html"
                if index_file.is_file() and "." not in Path(rel).name:
                    self._send_file(index_file)
                    return

        self._send_json(404, {"error": "Endpoint not found"})

    def do_PUT(self):
        path = urlparse(self.path).path
        try:
            data = self._read_json()
        except Exception:
            self._send_json(400, {"error": "Invalid JSON body"})
            return

        if path == "/api/profile":
            user = self._require_user()
            if not user:
                return
            updated, err = db.update_profile(user["id"], data.get("username"), data.get("avatar_style"))
            if err:
                self._send_json(400, {"error": err})
            else:
                self._send_json(200, {"user": updated})
            return

        if path == "/api/settings":
            user = self._require_user()
            if not user:
                return
            updated = db.update_settings(user["id"], data)
            self._send_json(200, {"user": updated})
            return

        self._send_json(404, {"error": "Endpoint not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            data = self._read_json()
        except Exception:
            self._send_json(400, {"error": "Invalid JSON body"})
            return

        # Auth endpoints
        if path == "/api/auth/register":
            res, err = db.register_user(
                str(data.get("username", "")),
                str(data.get("email", "")),
                str(data.get("password", "")),
                str(data.get("avatar_style", "VISOR_CYAN")),
            )
            if err:
                self._send_json(400, {"error": err})
            else:
                self._send_json(201, res)
            return
        if path == "/api/admin/login":
            res, err = db.login_user(
                str(data.get("identifier", "")),
                str(data.get("password", ""))
            )
            if err:
                self._send_json(401, {"error": "Invalid admin credentials."})
                return

            if res["user"].get("role") != "admin":
                db.logout_token(res["token"])
                self._send_json(403, {"error": "Admin access only."})
                return

            self._send_json(200, res)
            return

        if path == "/api/auth/login":
            res, err = db.login_user(str(data.get("identifier", "")), str(data.get("password", "")))
            if err:
                self._send_json(401, {"error": err})
            else:
                self._send_json(200, res)
            return

        if path == "/api/auth/guest":
            res, err = db.guest_session()
            if err:
                self._send_json(400, {"error": err})
            else:
                self._send_json(201, res)
            return

        if path == "/api/auth/logout":
            db.logout_token(self._auth_token())
            self._send_json(200, {"status": "logged_out"})
            return

        if path == "/api/auth/reset-password":
            ok, msg = db.reset_password(str(data.get("identifier", "")), str(data.get("new_password", "")))
            self._send_json(200 if ok else 400, {"status": "ok" if ok else "error", "message": msg})
            return

        # Secure C Execution Sandbox
        if path == "/api/code/run":
            code = str(data.get("code", ""))
            res = execute_c_code(code)
            self._send_json(
                200,
                {
                    "success": res.success,
                    "output_lines": res.output_lines,
                    "raw_output": res.raw_output,
                    "error_message": res.error_message,
                    "error_line": res.error_line,
                    "steps_executed": res.steps_executed,
                },
            )
            return

        if path == "/api/code/validate-mission":
            code = str(data.get("code", ""))
            level_num = data.get("level_number")
            sample_id = data.get("sample_id")
            if sample_id:
                sample = next((s for s in SAMPLE_EXERCISES if s["id"] == sample_id), None)
                if not sample:
                    self._send_json(404, {"error": "Sample exercise not found"})
                    return
                outcome = validate_c_against_spec(code, sample["expected_outputs"], [])
            else:
                lvl = next((l for l in LEVELS if l["level_number"] == int(level_num or 1)), LEVELS[0])
                m = lvl["mission"]
                outcome = validate_c_against_spec(code, m["expected_outputs"], m.get("required_keywords", []))
            self._send_json(200, outcome)
            return

        # Progress endpoints
        if path == "/api/progress/interactive":
            user = self._require_user()
            if not user:
                return
            prog = db.record_interactive(
                user["id"],
                int(data.get("level_number", 1)),
                int(data.get("nodes_fixed", 0)),
                int(data.get("bonus_coins", 0)),
            )
            self._send_json(200, prog)
            return

        if path == "/api/progress/quiz":
            user = self._require_user()
            if not user:
                return
            prog = db.record_quiz(
                user["id"],
                int(data.get("level_number", 1)),
                int(data.get("score_percent", 0)),
            )
            self._send_json(200, prog)
            return

        if path == "/api/progress/complete-level":
            user = self._require_user()
            if not user:
                return
            level_num = int(data.get("level_number", 1))
            stars = int(data.get("stars", 3))
            bonus_xp = int(data.get("bonus_xp", 0))
            code = data.get("code")
            if code is not None:
                lvl = next((l for l in LEVELS if l["level_number"] == level_num), LEVELS[0])
                m = lvl["mission"]
                outcome = validate_c_against_spec(str(code), m["expected_outputs"], m.get("required_keywords", []))
                if not outcome["passed"]:
                    self._send_json(400, {"error": outcome["feedback"], "validation": outcome})
                    return
            prog = db.complete_level(user["id"], level_num, stars, bonus_xp)
            self._send_json(200, prog)
            return

        if path == "/api/progress/reset":
            user = self._require_user()
            if not user:
                return
            self._send_json(200, db.reset_user_progress(user["id"]))
            return

        # Daily Challenge submission
        if path == "/api/daily-challenge/submit":
            user = self._require_user()
            if not user:
                return
            challenge = db.get_daily_challenge(user["id"])
            code = str(data.get("code", ""))
            outcome = validate_c_against_spec(code, challenge["expected_outputs"], challenge.get("required_keywords", []))
            if not outcome["passed"]:
                self._send_json(400, {"error": outcome["feedback"], "validation": outcome})
                return
            prog, err = db.complete_daily_challenge(user["id"])
            if err:
                self._send_json(400, {"error": err, "validation": outcome})
                return
            prog["validation"] = outcome
            self._send_json(200, prog)
            return

        # Shop / Armor Skins
        if path == "/api/shop/equip-or-buy":
            user = self._require_user()
            if not user:
                return
            prog, err = db.buy_or_equip_skin(user["id"], str(data.get("item_id", "")))
            if err:
                self._send_json(400, {"error": err})
            else:
                self._send_json(200, prog)
            return

        # AI Learning Assistant
        if path == "/api/ai/explain":
            res = ai_assistant.explain_concept(
                int(data.get("level_number", 1)),
                str(data.get("topic", "")),
                str(data.get("question", "")),
            )
            self._send_json(200, res)
            return

        if path == "/api/ai/hint":
            res = ai_assistant.give_hint(
                int(data.get("level_number", 1)),
                str(data.get("code", "")),
                str(data.get("error_message", "")),
            )
            self._send_json(200, res)
            return

        if path == "/api/ai/explain-error":
            res = ai_assistant.explain_error(
                str(data.get("code", "")),
                str(data.get("error_message", "")),
                data.get("error_line"),
            )
            self._send_json(200, res)
            return

        if path == "/api/ai/practice":
            res = ai_assistant.generate_practice(int(data.get("level_number", 1)))
            self._send_json(200, res)
            return
        
        # Bit-Spark AI Chat API
        if path == "/api/ai/chat":
            res = ai_assistant.chat_with_bitspark(
                str(data.get("question", "")),
                str(data.get("code", "")),
            )
            self._send_json(200, res)
            return


        # Support tickets
        if path in ("/support", "/api/support"):
            user = db.get_user_by_token(self._auth_token())
            uname = user["username"] if user else str(data.get("username", "Explorer"))
            saved = db.save_support_ticket(
                user["id"] if user else None,
                uname,
                str(data.get("category", "General")),
                str(data.get("subject", "")),
                str(data.get("message", "")),
            )
            self._send_json(201, {"status": "ticket_saved", **saved})
            return

        # Legacy sync endpoint for backwards compatibility
        if path == "/progress/sync":
            username = str(data.get("username", "")).strip()
            if not username:
                self._send_json(400, {"error": "username required"})
                return
            with db.get_conn() as conn:
                conn.execute(
                    """
                    UPDATE users SET
                        xp = MAX(xp, ?),
                        coins = ?,
                        current_level = MAX(current_level, ?),
                        updated_at = ?
                    WHERE username = ?
                    """,
                    (
                        int(data.get("xp", 0)),
                        int(data.get("coins", 100)),
                        int(data.get("current_level", 1)),
                        db.utc_now_iso(),
                        username,
                    ),
                )
                conn.commit()
            self._send_json(200, {"status": "synced", "username": username})
            return

        self._send_json(404, {"error": "Endpoint not found"})


def run_server(port: int = 8000):
    db.init_db()
    server = ThreadingHTTPServer(("0.0.0.0", port), CodeQuestHandler)
    print(f"CodeQuest Odyssey server listening on http://0.0.0.0:{port}")
    print(f"Web App: http://localhost:{port}")
    server.serve_forever()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    run_server(port)
