"""SQLite Database Layer, Authentication, Progress & Curriculum Management for CodeQuest Odyssey."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from curriculum_c import (
    ACHIEVEMENTS,
    CHEAT_SHEET,
    DAILY_CHALLENGE_BANK,
    LEVELS,
    SAMPLE_EXERCISES,
    SHOP_ITEMS,
    WORLDS,
)

DB_PATH = Path(__file__).with_name("codequest_backend.db")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def today_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def hash_password(password: str, salt: Optional[str] = None) -> Tuple[str, str]:
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_hex.encode("utf-8"), 120_000)
    return dk.hex(), salt_hex


def verify_password(password: str, salt: str, expected_hash: str) -> bool:
    computed, _ = hash_password(password, salt)
    return hmac.compare_digest(computed, expected_hash)


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                avatar_style TEXT NOT NULL DEFAULT 'VISOR_CYAN',
                active_skin_id TEXT NOT NULL DEFAULT 'skin_cyber_cyan',
                xp INTEGER NOT NULL DEFAULT 0,
                coins INTEGER NOT NULL DEFAULT 100,
                current_level INTEGER NOT NULL DEFAULT 1,
                streak_days INTEGER NOT NULL DEFAULT 1,
                last_active_day TEXT NOT NULL DEFAULT '',
                difficulty_mode TEXT NOT NULL DEFAULT 'ADAPTIVE',
                sound_enabled INTEGER NOT NULL DEFAULT 1,
                music_enabled INTEGER NOT NULL DEFAULT 1,
                sfx_enabled INTEGER NOT NULL DEFAULT 1,
                is_guest INTEGER NOT NULL DEFAULT 0,
                role TEXT NOT NULL DEFAULT 'user',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS lessons (
                level_number INTEGER PRIMARY KEY,
                world_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                topic TEXT NOT NULL,
                payload_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_progress (
                user_id INTEGER NOT NULL,
                level_number INTEGER NOT NULL,
                unlocked INTEGER NOT NULL DEFAULT 0,

                completed INTEGER NOT NULL DEFAULT 0,
                stars INTEGER NOT NULL DEFAULT 0,
                best_score INTEGER NOT NULL DEFAULT 0,
                quiz_completed INTEGER NOT NULL DEFAULT 0,
                coding_completed INTEGER NOT NULL DEFAULT 0,
                interactive_nodes_fixed INTEGER NOT NULL DEFAULT 0,
                attempts INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_id, level_number),
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS achievements (
                user_id INTEGER NOT NULL,
                achievement_id TEXT NOT NULL,
                unlocked INTEGER NOT NULL DEFAULT 0,
                progress INTEGER NOT NULL DEFAULT 0,
                target INTEGER NOT NULL DEFAULT 1,
                unlocked_at TEXT,
                PRIMARY KEY (user_id, achievement_id),
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS daily_activity (
                user_id INTEGER NOT NULL,
                day_key TEXT NOT NULL,
                xp_earned INTEGER NOT NULL DEFAULT 0,
                missions_solved INTEGER NOT NULL DEFAULT 0,
                daily_challenge_claimed INTEGER NOT NULL DEFAULT 0,
                daily_challenge_completed INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (user_id, day_key),
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS shop_unlocks (
                user_id INTEGER NOT NULL,
                item_id TEXT NOT NULL,
                unlocked_at TEXT NOT NULL,
                PRIMARY KEY (user_id, item_id),
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS progress_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                level_number INTEGER NOT NULL DEFAULT 0,
                title TEXT NOT NULL,
                xp_delta INTEGER NOT NULL DEFAULT 0,
                coins_delta INTEGER NOT NULL DEFAULT 0,
                details TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS support_tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT NOT NULL,
                category TEXT NOT NULL,
                subject TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'SUBMITTED',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS players (
                username TEXT PRIMARY KEY,
                email TEXT NOT NULL,
                xp INTEGER NOT NULL DEFAULT 0,
                coins INTEGER NOT NULL DEFAULT 100,
                current_level INTEGER NOT NULL DEFAULT 1,
                badges INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );
            """
        )
        columns = {
        
    row["name"]
            for row in conn.execute("PRAGMA table_info(users)").fetchall()
        }
        if "role" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'user'")
        # Seed / refresh C programming lessons table
        for lvl in LEVELS:
            conn.execute(
                """
                INSERT INTO lessons (level_number, world_id, title, topic, payload_json)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(level_number) DO UPDATE SET
                    world_id=excluded.world_id,
                    title=excluded.title,
                    topic=excluded.topic,
                    payload_json=excluded.payload_json
                """,
                (lvl["level_number"], lvl["world_id"], lvl["title"], lvl["topic"], json.dumps(lvl)),
            )
        conn.commit()


def _init_user_records(conn: sqlite3.Connection, user_id: int):
    now = utc_now_iso()
    today = today_key()
    for lvl in range(1, 11):
        conn.execute(
            """
            INSERT OR IGNORE INTO user_progress (user_id, level_number, unlocked, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, lvl, 1 if lvl == 1 else 0, now),
        )
    for ach in ACHIEVEMENTS:
        conn.execute(
            """
            INSERT OR IGNORE INTO achievements (user_id, achievement_id, unlocked, progress, target)
            VALUES (?, ?, 0, 0, ?)
            """,
            (user_id, ach["id"], ach["target"]),
        )
    conn.execute(
        "INSERT OR IGNORE INTO shop_unlocks (user_id, item_id, unlocked_at) VALUES (?, 'skin_cyber_cyan', ?)",
        (user_id, now),
    )
    conn.execute(
        "INSERT OR IGNORE INTO daily_activity (user_id, day_key, xp_earned, missions_solved) VALUES (?, ?, 0, 0)",
        (user_id, today),
    )
    conn.execute(
        """
        INSERT INTO progress_history (user_id, event_type, level_number, title, xp_delta, coins_delta, details, created_at)
        VALUES (?, 'ACCOUNT_CREATED', 1, 'Joined CodeQuest Odyssey', 0, 100, 'Initialized Cyra-C starter armor & 100 coins', ?)
        """,
        (user_id, now),
    )


def _create_session(conn: sqlite3.Connection, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    exp = now + timedelta(days=30)
    conn.execute(
        "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (token, user_id, now.isoformat(), exp.isoformat()),
    )
    return token


def _serialize_user(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "username": row["username"],
         "role": row["role"],
        "email": row["email"],
        "avatar_style": row["avatar_style"],
        "active_skin_id": row["active_skin_id"],
        "xp": row["xp"],
        "coins": row["coins"],
        "current_level": row["current_level"],
        "streak_days": row["streak_days"],
        "last_active_day": row["last_active_day"],
        "difficulty_mode": row["difficulty_mode"],
        "sound_enabled": bool(row["sound_enabled"]),
        "music_enabled": bool(row["music_enabled"]),
        "sfx_enabled": bool(row["sfx_enabled"]),
        "is_guest": bool(row["is_guest"]),
        "created_at": row["created_at"],
    }


def register_user(username: str, email: str, password: str, avatar_style: str = "VISOR_CYAN", is_guest: bool = False) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    clean_user = username.strip()
    clean_email = email.strip()
    if len(clean_user) < 3:
        return None, "Username must be at least 3 characters."
    if "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        return None, "Please enter a valid email address."
    if len(password) < 4:
        return None, "Password must be at least 4 characters."

    pw_hash, salt = hash_password(password)
    now = utc_now_iso()
    today = today_key()
    with get_conn() as conn:
        if conn.execute("SELECT 1 FROM users WHERE username = ?", (clean_user,)).fetchone():
            return None, f"Username '{clean_user}' is already registered."
        if conn.execute("SELECT 1 FROM users WHERE email = ?", (clean_email,)).fetchone():
            return None, f"Email '{clean_email}' is already registered."
        cur = conn.execute(
            """
            INSERT INTO users (username, email, password_hash, salt, avatar_style, last_active_day, is_guest, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (clean_user, clean_email, pw_hash, salt, avatar_style, today, 1 if is_guest else 0, now, now),
        )
        uid = cur.lastrowid
        _init_user_records(conn, uid)
        token = _create_session(conn, uid)
        row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        conn.commit()
    return {"token": token, "user": _serialize_user(row)}, None


def login_user(identifier: str, password: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    clean = identifier.strip()
    if not clean or not password:
        return None, "Username/email and password are required."
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ? OR email = ?", (clean, clean)).fetchone()
        if not row:
            return None, f"No account found for '{clean}'."
        if not verify_password(password, row["salt"], row["password_hash"]):
            return None, "Incorrect password. Please try again."

        today = today_key()
        last_day = row["last_active_day"]
        streak = row["streak_days"]
        if last_day and last_day != today:
            try:
                prev_dt = datetime.strptime(last_day, "%Y-%m-%d").date()
                curr_dt = datetime.strptime(today, "%Y-%m-%d").date()
                streak = streak + 1 if (curr_dt - prev_dt).days == 1 else 1
            except ValueError:
                streak += 1
        conn.execute(
            "UPDATE users SET last_active_day = ?, streak_days = ?, updated_at = ? WHERE id = ?",
            (today, streak, utc_now_iso(), row["id"]),
        )
        conn.execute(
            "INSERT OR IGNORE INTO daily_activity (user_id, day_key, xp_earned, missions_solved) VALUES (?, ?, 0, 0)",
            (row["id"], today),
        )
        token = _create_session(conn, row["id"])
        updated = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()
        conn.commit()
    return {"token": token, "user": _serialize_user(updated)}, None


def guest_session() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    suffix = secrets.token_hex(2).upper()
    username = f"Ranger_{suffix}"
    email = f"guest_{suffix.lower()}@codequest.local"
    return register_user(username, email, "guest1234", "VISOR_CYAN", is_guest=True)


def reset_password(identifier: str, new_password: str) -> Tuple[bool, str]:
    clean = identifier.strip()
    if len(new_password) < 4:
        return False, "New password must be at least 4 characters."
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ? OR email = ?", (clean, clean)).fetchone()
        if not row:
            return False, f"No account matches '{clean}'."
        pw_hash, salt = hash_password(new_password)
        conn.execute(
            "UPDATE users SET password_hash = ?, salt = ?, updated_at = ? WHERE id = ?",
            (pw_hash, salt, utc_now_iso(), row["id"]),
        )
        conn.commit()
    return True, "Password updated successfully."


def get_user_by_token(token: Optional[str]) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT u.* FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token = ?
            """,
            (token,),
        ).fetchone()
        return _serialize_user(row) if row else None


def logout_token(token: Optional[str]):
    if not token:
        return
    with get_conn() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        conn.commit()


def update_profile(user_id: int, username: Optional[str], avatar_style: Optional[str]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            return None, "User not found."
        new_name = (username or row["username"]).strip()
        if len(new_name) < 3:
            return None, "Username must be at least 3 characters."
        dup = conn.execute("SELECT id FROM users WHERE username = ? AND id != ?", (new_name, user_id)).fetchone()
        if dup:
            return None, f"Username '{new_name}' is already taken."
        new_avatar = avatar_style or row["avatar_style"]
        conn.execute(
            "UPDATE users SET username = ?, avatar_style = ?, updated_at = ? WHERE id = ?",
            (new_name, new_avatar, utc_now_iso(), user_id),
        )
        updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        conn.commit()
    return _serialize_user(updated), None


def update_settings(user_id: int, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            return None
        conn.execute(
            """
            UPDATE users SET
                difficulty_mode = ?,
                sound_enabled = ?,
                music_enabled = ?,
                sfx_enabled = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                str(data.get("difficulty_mode", row["difficulty_mode"])),
                1 if data.get("sound_enabled", bool(row["sound_enabled"])) else 0,
                1 if data.get("music_enabled", bool(row["music_enabled"])) else 0,
                1 if data.get("sfx_enabled", bool(row["sfx_enabled"])) else 0,
                utc_now_iso(),
                user_id,
            ),
        )
        updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        conn.commit()
    return _serialize_user(updated)


def get_full_progress(user_id: int) -> Dict[str, Any]:
    with get_conn() as conn:
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        prog_rows = conn.execute("SELECT * FROM user_progress WHERE user_id = ? ORDER BY level_number ASC", (user_id,)).fetchall()
        ach_rows = conn.execute("SELECT * FROM achievements WHERE user_id = ?", (user_id,)).fetchall()
        daily_rows = conn.execute("SELECT * FROM daily_activity WHERE user_id = ? ORDER BY day_key DESC LIMIT 14", (user_id,)).fetchall()
        shop_rows = conn.execute("SELECT item_id FROM shop_unlocks WHERE user_id = ?", (user_id,)).fetchall()
        hist_rows = conn.execute("SELECT * FROM progress_history WHERE user_id = ? ORDER BY id DESC LIMIT 30", (user_id,)).fetchall()
    return {
        "user": _serialize_user(user) if user else None,
        "level_progress": [dict(r) for r in prog_rows],
        "achievements": [dict(r) for r in ach_rows],
        "daily_activity": [dict(r) for r in daily_rows],
        "shop_unlocks": [r["item_id"] for r in shop_rows],
        "history": [dict(r) for r in hist_rows],
    }


def _evaluate_achievements(conn: sqlite3.Connection, user_id: int, total_xp: int) -> List[str]:
    unlocked_now: List[str] = []
    prog = conn.execute("SELECT * FROM user_progress WHERE user_id = ?", (user_id,)).fetchall()
    completed_levels = [r["level_number"] for r in prog if r["completed"]]
    max_completed = max(completed_levels) if completed_levels else 0
    completed_count = len(completed_levels)
    total_bugs = sum(r["interactive_nodes_fixed"] for r in prog)

    targets = {
        "first_boot": 1 if 1 in completed_levels else 0,
        "bug_hunter": total_bugs,
        "forge_master": max_completed if all(l in completed_levels for l in (1, 2, 3, 4)) else min(completed_count, 3),
        "loop_tamer": max_completed if all(l in completed_levels for l in range(1, 7)) else min(completed_count, 5),
        "pointer_adept": max_completed if all(l in completed_levels for l in range(1, 9)) else min(completed_count, 7),
        "realm_restorer": completed_count,
        "xp_collector": total_xp,
    }
    now = utc_now_iso()
    for spec in ACHIEVEMENTS:
        aid = spec["id"]
        val = targets.get(aid, 0)
        row = conn.execute(
            "SELECT * FROM achievements WHERE user_id = ? AND achievement_id = ?",
            (user_id, aid),
        ).fetchone()
        if not row:
            continue
        if not row["unlocked"] and val >= spec["target"]:
            conn.execute(
                "UPDATE achievements SET unlocked = 1, progress = ?, unlocked_at = ? WHERE user_id = ? AND achievement_id = ?",
                (spec["target"], now, user_id, aid),
            )
            conn.execute("UPDATE users SET coins = coins + ? WHERE id = ?", (spec["bonus_coins"], user_id))
            conn.execute(
                """
                INSERT INTO progress_history (user_id, event_type, level_number, title, xp_delta, coins_delta, details, created_at)
                VALUES (?, 'BADGE_UNLOCKED', 0, ?, 0, ?, ?, ?)
                """,
                (user_id, f"Badge: {spec['title']}", spec["bonus_coins"], spec["description"], now),
            )
            unlocked_now.append(spec["title"])
        elif not row["unlocked"] and val > row["progress"]:
            conn.execute(
                "UPDATE achievements SET progress = ? WHERE user_id = ? AND achievement_id = ?",
                (val, user_id, aid),
            )
    return unlocked_now


def record_interactive(user_id: int, level_number: int, nodes_fixed: int, bonus_coins: int) -> Dict[str, Any]:
    now = utc_now_iso()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM user_progress WHERE user_id = ? AND level_number = ?",
            (user_id, level_number),
        ).fetchone()
        prev_fixed = row["interactive_nodes_fixed"] if row else 0
        new_fixed = max(prev_fixed, nodes_fixed)
        conn.execute(
            """
            INSERT INTO user_progress (user_id, level_number, unlocked, interactive_nodes_fixed, updated_at)
            VALUES (?, ?, 1, ?, ?)
            ON CONFLICT(user_id, level_number) DO UPDATE SET
                interactive_nodes_fixed = MAX(user_progress.interactive_nodes_fixed, excluded.interactive_nodes_fixed),
                updated_at = excluded.updated_at
            """,
            (user_id, level_number, new_fixed, now),
        )
        if bonus_coins > 0:
            conn.execute("UPDATE users SET coins = coins + ?, updated_at = ? WHERE id = ?", (bonus_coins, now, user_id))
            conn.execute(
                """
                INSERT INTO progress_history (user_id, event_type, level_number, title, xp_delta, coins_delta, details, created_at)
                VALUES (?, 'MAP_NODE', ?, ?, 0, ?, ?, ?)
                """,
                (user_id, level_number, f"Level {level_number} Grid Action", bonus_coins, f"Nodes fixed: {new_fixed}", now),
            )
        user = conn.execute("SELECT xp FROM users WHERE id = ?", (user_id,)).fetchone()
        _evaluate_achievements(conn, user_id, user["xp"])
        conn.commit()
    return get_full_progress(user_id)


def record_quiz(user_id: int, level_number: int, score_percent: int) -> Dict[str, Any]:
    now = utc_now_iso()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM user_progress WHERE user_id = ? AND level_number = ?",
            (user_id, level_number),
        ).fetchone()
        already = bool(row and row["quiz_completed"])
        xp_bonus = 30 if not already and score_percent >= 50 else 0
        conn.execute(
            """
            INSERT INTO user_progress (user_id, level_number, unlocked, quiz_completed, best_score, updated_at)
            VALUES (?, ?, 1, 1, ?, ?)
            ON CONFLICT(user_id, level_number) DO UPDATE SET
                quiz_completed = 1,
                best_score = MAX(user_progress.best_score, excluded.best_score),
                updated_at = excluded.updated_at
            """,
            (user_id, level_number, score_percent, now),
        )
        if xp_bonus > 0:
            conn.execute("UPDATE users SET xp = xp + ?, updated_at = ? WHERE id = ?", (xp_bonus, now, user_id))
            today = today_key()
            conn.execute(
                """
                INSERT INTO daily_activity (user_id, day_key, xp_earned, missions_solved) VALUES (?, ?, ?, 0)
                ON CONFLICT(user_id, day_key) DO UPDATE SET xp_earned = daily_activity.xp_earned + excluded.xp_earned
                """,
                (user_id, today, xp_bonus),
            )
        conn.execute(
            """
            INSERT INTO progress_history (user_id, event_type, level_number, title, xp_delta, coins_delta, details, created_at)
            VALUES (?, 'QUIZ_PASSED', ?, ?, ?, 0, ?, ?)
            """,
            (user_id, level_number, f"Level {level_number} C Quiz", xp_bonus, f"Score: {score_percent}%", now),
        )
        user = conn.execute("SELECT xp FROM users WHERE id = ?", (user_id,)).fetchone()
        _evaluate_achievements(conn, user_id, user["xp"])
        conn.commit()
    return get_full_progress(user_id)


def complete_level(user_id: int, level_number: int, stars: int = 3, bonus_xp: int = 0) -> Dict[str, Any]:
    spec = next((l for l in LEVELS if l["level_number"] == level_number), LEVELS[0])
    now = utc_now_iso()
    today = today_key()
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM user_progress WHERE user_id = ? AND level_number = ?",
            (user_id, level_number),
        ).fetchone()
        first_time = not (existing and existing["completed"])
        xp_earned = (spec["xp_reward"] if first_time else spec["xp_reward"] // 3) + max(0, bonus_xp)
        coins_earned = spec["coin_reward"] if first_time else spec["coin_reward"] // 3
        clamped_stars = max(1, min(3, stars))

        conn.execute(
            """
            INSERT INTO user_progress (user_id, level_number, unlocked, completed, coding_completed, stars, attempts, updated_at)
            VALUES (?, ?, 1, 1, 1, ?, 1, ?)
            ON CONFLICT(user_id, level_number) DO UPDATE SET
                unlocked = 1,
                completed = 1,
                coding_completed = 1,
                stars = MAX(user_progress.stars, excluded.stars),
                attempts = user_progress.attempts + 1,
                updated_at = excluded.updated_at
            """,
            (user_id, level_number, clamped_stars, now),
        )
        if level_number < 10:
            conn.execute(
                """
                INSERT INTO user_progress (user_id, level_number, unlocked, updated_at)
                VALUES (?, ?, 1, ?)
                ON CONFLICT(user_id, level_number) DO UPDATE SET unlocked = 1
                """,
                (user_id, level_number + 1, now),
            )
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        new_xp = user["xp"] + xp_earned
        new_coins = user["coins"] + coins_earned
        new_lvl = max(user["current_level"], min(10, level_number + 1))
        conn.execute(
            "UPDATE users SET xp = ?, coins = ?, current_level = ?, last_active_day = ?, updated_at = ? WHERE id = ?",
            (new_xp, new_coins, new_lvl, today, now, user_id),
        )
        conn.execute(
            """
            INSERT INTO daily_activity (user_id, day_key, xp_earned, missions_solved) VALUES (?, ?, ?, 1)
            ON CONFLICT(user_id, day_key) DO UPDATE SET
                xp_earned = daily_activity.xp_earned + excluded.xp_earned,
                missions_solved = daily_activity.missions_solved + 1
            """,
            (user_id, today, xp_earned),
        )
        conn.execute(
            """
            INSERT INTO progress_history (user_id, event_type, level_number, title, xp_delta, coins_delta, details, created_at)
            VALUES (?, 'LEVEL_COMPLETED', ?, ?, ?, ?, ?, ?)
            """,
            (user_id, level_number, f"Completed Lv.{level_number}: {spec['title']}", xp_earned, coins_earned, f"Earned {clamped_stars} star(s)", now),
        )
        newly_unlocked = _evaluate_achievements(conn, user_id, new_xp)
        conn.commit()
    progress = get_full_progress(user_id)
    progress["reward"] = {
        "xp_earned": xp_earned,
        "coins_earned": coins_earned,
        "stars": clamped_stars,
        "unlocked_achievements": newly_unlocked,
    }
    return progress


def get_daily_challenge(user_id: Optional[int]) -> Dict[str, Any]:
    today = today_key()
    day_num = int(today.replace("-", ""))
    challenge = DAILY_CHALLENGE_BANK[day_num % len(DAILY_CHALLENGE_BANK)]
    claimed = False
    completed = False
    if user_id:
        with get_conn() as conn:
            row = conn.execute(
                "SELECT daily_challenge_claimed, daily_challenge_completed FROM daily_activity WHERE user_id = ? AND day_key = ?",
                (user_id, today),
            ).fetchone()
            if row:
                claimed = bool(row["daily_challenge_claimed"])
                completed = bool(row["daily_challenge_completed"])
    return {
        "day_key": today,
        "completed": completed,
        "claimed": claimed,
        **challenge,
    }


def complete_daily_challenge(user_id: int) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    today = today_key()
    now = utc_now_iso()
    challenge = get_daily_challenge(user_id)
    if challenge["claimed"]:
        return None, "Today's Daily Challenge reward has already been claimed!"
    xp_bonus = challenge["xp_reward"]
    coin_bonus = challenge["coin_reward"]
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO daily_activity (user_id, day_key, xp_earned, missions_solved, daily_challenge_claimed, daily_challenge_completed)
            VALUES (?, ?, ?, 1, 1, 1)
            ON CONFLICT(user_id, day_key) DO UPDATE SET
                xp_earned = daily_activity.xp_earned + excluded.xp_earned,
                missions_solved = daily_activity.missions_solved + 1,
                daily_challenge_claimed = 1,
                daily_challenge_completed = 1
            """,
            (user_id, today, xp_bonus),
        )
        conn.execute(
            "UPDATE users SET xp = xp + ?, coins = coins + ?, updated_at = ? WHERE id = ?",
            (xp_bonus, coin_bonus, now, user_id),
        )
        conn.execute(
            """
            INSERT INTO progress_history (user_id, event_type, level_number, title, xp_delta, coins_delta, details, created_at)
            VALUES (?, 'DAILY_CHALLENGE', 0, ?, ?, ?, 'Daily C Challenge completed', ?)
            """,
            (user_id, challenge["title"], xp_bonus, coin_bonus, now),
        )
        user = conn.execute("SELECT xp FROM users WHERE id = ?", (user_id,)).fetchone()
        _evaluate_achievements(conn, user_id, user["xp"])
        conn.commit()
    prog = get_full_progress(user_id)
    prog["daily_reward"] = {"xp_earned": xp_bonus, "coins_earned": coin_bonus}
    return prog, None


def buy_or_equip_skin(user_id: int, item_id: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    item = next((s for s in SHOP_ITEMS if s["id"] == item_id), None)
    if not item:
        return None, "Unknown armor skin."
    now = utc_now_iso()
    with get_conn() as conn:
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        owned = conn.execute(
            "SELECT 1 FROM shop_unlocks WHERE user_id = ? AND item_id = ?",
            (user_id, item_id),
        ).fetchone()
        if owned:
            conn.execute("UPDATE users SET active_skin_id = ?, updated_at = ? WHERE id = ?", (item_id, now, user_id))
            msg = f"Equipped {item['name']}!"
        else:
            if user["coins"] < item["cost_coins"]:
                return None, f"Need {item['cost_coins'] - user['coins']} more coins to unlock {item['name']}."
            conn.execute(
                "INSERT INTO shop_unlocks (user_id, item_id, unlocked_at) VALUES (?, ?, ?)",
                (user_id, item_id, now),
            )
            conn.execute(
                "UPDATE users SET coins = coins - ?, active_skin_id = ?, updated_at = ? WHERE id = ?",
                (item["cost_coins"], item_id, now, user_id),
            )
            conn.execute(
                """
                INSERT INTO progress_history (user_id, event_type, level_number, title, xp_delta, coins_delta, details, created_at)
                VALUES (?, 'SKIN_UNLOCKED', 0, ?, 0, ?, 'Equipped new Cyra-C armor', ?)
                """,
                (user_id, f"Unlocked {item['name']}", -item["cost_coins"], now),
            )
            msg = f"Unlocked and equipped {item['name']}!"
        conn.commit()
    prog = get_full_progress(user_id)
    prog["message"] = msg
    return prog, None


def reset_user_progress(user_id: int) -> Dict[str, Any]:
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute("DELETE FROM user_progress WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM achievements WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM daily_activity WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM shop_unlocks WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM progress_history WHERE user_id = ?", (user_id,))
        conn.execute(
            "UPDATE users SET xp = 0, coins = 100, current_level = 1, active_skin_id = 'skin_cyber_cyan', updated_at = ? WHERE id = ?",
            (now, user_id),
        )
        _init_user_records(conn, user_id)
        conn.commit()
    return get_full_progress(user_id)


def get_leaderboard(limit: int = 50) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT u.id, u.username, u.xp, u.current_level, u.active_skin_id, u.streak_days,
                   (SELECT COUNT(*) FROM achievements a WHERE a.user_id = u.id AND a.unlocked = 1) AS badges
            FROM users u
            ORDER BY u.xp DESC, u.current_level DESC, u.id ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def save_support_ticket(user_id: Optional[int], username: str, category: str, subject: str, message: str) -> Dict[str, Any]:
    now = utc_now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO support_tickets (user_id, username, category, subject, message, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'SUBMITTED', ?)
            """,
            (user_id, username, category, subject, message, now),
        )
        conn.commit()
        tid = cur.lastrowid
    return {"id": tid, "status": "SUBMITTED", "created_at": now}


def list_support_tickets(user_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM support_tickets WHERE user_id = ? ORDER BY id DESC LIMIT 20",
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]
def get_admin_analytics() -> Dict[str, Any]:
    with get_conn() as conn:
        total_users = conn.execute(
            "SELECT COUNT(*) FROM users WHERE is_guest = 0"
        ).fetchone()[0]

        active_today = conn.execute(
            "SELECT COUNT(*) FROM users WHERE is_guest = 0 AND last_active_day = ?",
            (today_key(),)
        ).fetchone()[0]

        completed_levels = conn.execute(
            "SELECT COUNT(*) FROM user_progress WHERE completed = 1"
        ).fetchone()[0]

        tickets = conn.execute(
            "SELECT status, COUNT(*) AS count FROM support_tickets GROUP BY status"
        ).fetchall()

    return {
        "total_users": total_users,
        "active_today": active_today,
        "completed_levels": completed_levels,
        "feedback_by_status": {
            row["status"]: row["count"] for row in tickets
        }
    }

def get_curriculum_payload() -> Dict[str, Any]:
    return {
        "language": "C",
        "worlds": WORLDS,
        "levels": LEVELS,
        "achievements": ACHIEVEMENTS,
        "shop_items": SHOP_ITEMS,
        "sample_exercises": SAMPLE_EXERCISES,
        "cheat_sheet": CHEAT_SHEET,
    }
