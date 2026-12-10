"""AI-Powered Learning Assistance (Server-Side Only, Never Exposes API Keys).

Supports:
1. Explaining C programming concepts
2. Giving hints for coding problems
3. Explaining errors in simple beginner language
4. Generating dynamic practice questions
5. Recommending learning activities based on student progress

Uses GEMINI_API_KEY from environment when configured; otherwise provides a
deterministic pedagogical C tutor engine so all AI features remain 100% functional.
"""

from __future__ import annotations

import json
import os
import random
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from curriculum_c import LEVELS


def _call_gemini(prompt: str) -> Optional[str]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 1500},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    return parts[0].get("text", "").strip()
    except Exception as exc:
        print("Gemini error type:", type(exc).__name__)
        print("Gemini error code:", getattr(exc, "code", "N/A"))
        print("Gemini error reason:", getattr(exc, "reason", "N/A"))
        if isinstance(exc, urllib.error.HTTPError):
            print("Gemini error details:", exc.read().decode("utf-8", errors="replace"))
        return None
    return None


def _get_level(level_number: int) -> Dict[str, Any]:
    return next((l for l in LEVELS if l["level_number"] == level_number), LEVELS[0])


def explain_concept(level_number: int, topic: str = "", question: str = "") -> Dict[str, Any]:
    lvl = _get_level(level_number)
    target_topic = topic.strip() or lvl["title"]
    user_q = question.strip()

    prompt = (
        f"You are Bit-Spark, Cyra-C's friendly C programming tutor in CodeQuest Odyssey.\n"
        f"Topic: {target_topic} ({lvl['topic']}).\n"
        f"Student question: {user_q or 'Explain this C concept simply with a short code example.'}\n"
        f"Keep the explanation concise, clear for a beginner, and include a short valid C snippet."
    )
    llm_reply = _call_gemini(prompt)
    if llm_reply:
        return {"source": "gemini", "topic": target_topic, "explanation": llm_reply}

    # Pedagogical C tutor fallback
    extra = ""
    q_low = user_q.lower()
    if "pointer" in q_low or "*" in q_low or "&" in q_low:
        extra = "\n\nTip on Pointers: Use `&var` to get a variable's memory address, store it in `int *p = &var;`, and use `*p` to read or change the value at that address."
    elif "struct" in q_low:
        extra = "\n\nTip on Structs: Define `struct Name { ... };` (don't forget the trailing semicolon!), and access fields with `.` (or `->` on a struct pointer)."
    elif "loop" in q_low or "for" in q_low or "while" in q_low:
        extra = "\n\nTip on Loops: A `for (int i = 0; i < n; i++)` loop has three parts: start (`i = 0`), condition (`i < n`), and update (`i++`)."
    elif "array" in q_low:
        extra = "\n\nTip on Arrays: C arrays are 0-indexed! An array `int a[4]` has valid indices `0, 1, 2, 3`."
    elif "printf" in q_low or "format" in q_low:
        extra = "\n\nTip on printf: Match each specifier to its variable type: `%d` for `int`, `%.1f` for `float`, `%c` for `char`, `%s` for strings."

    text = (
        f"Bit-Spark C Tutor — {lvl['title']} ({lvl['topic']}):\n\n"
        f"{lvl['concept_explanation']}\n\n"
        f"Real-world analogy: {lvl['real_world_example']}\n\n"
        f"Example C Code:\n{lvl['lesson_code_example']}{extra}"
    )
    return {"source": "bit-spark-tutor", "topic": target_topic, "explanation": text}


def give_hint(level_number: int, code: str = "", error_message: str = "") -> Dict[str, Any]:
    lvl = _get_level(level_number)
    mission = lvl["mission"]

    prompt = (
        f"You are Bit-Spark, a friendly C programming tutor.\n"
        f"Mission: {mission['title']} — {mission['briefing']}\n"
        f"Student's C code:\n{code}\n"
        f"Error: {error_message or 'No error reported'}\n"
        "Analyze the student's actual code. "
        "Give a relevant hint based on missing requirements. "
        "If the code looks correct, congratulate the student. "
        "Never repeat an instruction that the student has already completed."
    )

    llm_reply = _call_gemini(prompt)
    if llm_reply:
        return {"source": "gemini", "hint": llm_reply}

    hints = []

    if error_message:
        hints.append(f"Fix this error first: {error_message}")

    if "#include" not in code:
        hints.append("Add #include <stdio.h> at the beginning.")

    if "main" not in code:
        hints.append("Add int main() to your program.")

    missing = [
        kw for kw in mission.get("required_keywords", [])
        if kw not in code
    ]

    for kw in missing:
        hints.append(f"Your mission requires: {kw}")

    if not hints:
        return {
            "source": "bit-spark-tutor",
            "hint": "Great work! Your required code elements are present. Compile and run your program to verify the output."
        }

    return {
        "source": "bit-spark-tutor",
        "hint": " ".join(hints)
    }
def explain_error(code: str = "", error_message: str = "", error_line: Optional[int] = None) -> Dict[str, Any]:
    prompt = (
        f"Explain this C programming error in simple, friendly language for a beginner and show how to fix it.\n"
        f"Error (line {error_line}): {error_message}\n"
        f"Code:\n{code}"
    )
    llm_reply = _call_gemini(prompt)
    if llm_reply:
        return {"source": "gemini", "explanation": llm_reply}

    err = (error_message or "").lower()
    line_prefix = f"On line {error_line}: " if error_line else ""
    if "expected ';'" in err or "semicolon" in err:
        msg = (
            f"{line_prefix}You forgot a semicolon `;` at the end of a C statement or struct definition. "
            "In C, almost every instruction (like `int x = 5;` or `printf(...);`) must end with `;`."
        )
    elif "undeclared variable" in err:
        msg = (
            f"{line_prefix}You used a variable name before declaring its type. "
            "Declare variables first, for example `int score = 0;` or `float rate = 1.5;`."
        )
    elif "infinite loop" in err or "step limit" in err:
        msg = (
            f"{line_prefix}Your loop kept running without stopping! "
            "Check your `while` or `for` loop condition and make sure your counter variable changes (like `i++`) on every pass."
        )
    elif "out of bounds" in err:
        msg = (
            f"{line_prefix}Your array index went past the end (or below 0) of the array. "
            "Remember: an array of size N only has valid indices `0` through `N - 1`."
        )
    elif "pointer" in err or "dereference" in err:
        msg = (
            f"{line_prefix}Your pointer wasn't pointing to a valid variable address. "
            "Initialize pointers with `&variable` (like `int *p = &hp;`) before using `*p`."
        )
    elif "division by zero" in err or "modulo by zero" in err:
        msg = f"{line_prefix}You tried to divide by 0, which is undefined in C. Make sure the divisor is non-zero."
    elif "unterminated string" in err:
        msg = f"{line_prefix}A text string started with `\"` but was missing its closing `\"` on the same line."
    elif "missing int main" in err:
        msg = "Your C program needs an `int main() { ... return 0; }` function as its starting point."
    else:
        msg = (
            f"{line_prefix}{error_message or 'Check your C syntax carefully.'} "
            "Verify matching `{ }` braces, `( )` parentheses, quotes `\"...\"`, and trailing `;` semicolons."
        )

    return {"source": "bit-spark-tutor", "explanation": msg}


PRACTICE_BANK: Dict[int, List[Dict[str, Any]]] = {
    1: [
        {
            "prompt": "What is printed by: printf(\"C\"); printf(\"99\");",
            "options": ["C99", "C\n99", "C 99", "Error"],
            "correct_index": 0,
            "explanation": "Without \\n, printf prints consecutively on the same line: C99.",
        },
        {
            "prompt": "Which character ends almost every C statement?",
            "options": [";", ":", ".", ","],
            "correct_index": 0,
            "explanation": "The semicolon ; terminates C statements.",
        },
    ],
    2: [
        {
            "prompt": "Which specifier prints a float with 2 decimal places?",
            "options": ["%.2f", "%2d", "%c", "%2s"],
            "correct_index": 0,
            "explanation": "%.2f formats a floating-point number to 2 decimal places.",
        },
        {
            "prompt": "Which declaration correctly stores a single character?",
            "options": ["char grade = 'B';", "char grade = \"B\";", "int grade = 'B';", "string grade = 'B';"],
            "correct_index": 0,
            "explanation": "char variables hold single-quoted character literals like 'B'.",
        },
    ],
    3: [
        {
            "prompt": "What does 9 / 2 evaluate to in C integer division?",
            "options": ["4", "4.5", "5", "1"],
            "correct_index": 0,
            "explanation": "Dividing two ints in C truncates the decimal part, giving 4.",
        },
        {
            "prompt": "What does (5 > 2 || 3 > 10) evaluate to in C?",
            "options": ["1", "0", "5", "10"],
            "correct_index": 0,
            "explanation": "Logical OR || returns 1 if at least one side is true.",
        },
    ],
    4: [
        {
            "prompt": "What prints if x = 12? if (x % 2 == 0) printf(\"EVEN\"); else printf(\"ODD\");",
            "options": ["EVEN", "ODD", "12", "Nothing"],
            "correct_index": 0,
            "explanation": "12 % 2 is 0, so the if branch runs and prints EVEN.",
        },
    ],
    5: [
        {
            "prompt": "How many iterations does for (int i = 1; i <= 5; i++) run?",
            "options": ["5", "4", "6", "1"],
            "correct_index": 0,
            "explanation": "It runs for i = 1, 2, 3, 4, 5 — five times.",
        },
    ],
    6: [
        {
            "prompt": "Given int a[4] = {2, 4, 6, 8}; what is a[0] + a[2]?",
            "options": ["8", "6", "10", "12"],
            "correct_index": 0,
            "explanation": "a[0] is 2 and a[2] is 6, so 2 + 6 = 8.",
        },
    ],
    7: [
        {
            "prompt": "If int f(int n) { return n * 3; }, what is f(4) + 2?",
            "options": ["14", "12", "6", "9"],
            "correct_index": 0,
            "explanation": "f(4) returns 12, and 12 + 2 = 14.",
        },
    ],
    8: [
        {
            "prompt": "Given int v = 10; int *p = &v; *p = 30;, what is v?",
            "options": ["30", "10", "40", "Address of v"],
            "correct_index": 0,
            "explanation": "*p modifies v directly at its memory address, changing v to 30.",
        },
    ],
    9: [
        {
            "prompt": "If struct Point *pt = &p;, which operator accesses member x through pt?",
            "options": ["pt->x", "pt.x", "pt&x", "*pt.x"],
            "correct_index": 0,
            "explanation": "Use the arrow operator -> when accessing struct fields via a pointer.",
        },
    ],
    10: [
        {
            "prompt": "Which combination best filters an array in C?",
            "options": ["A for loop with an if condition inside", "Only printf", "Multiple main() functions", "Removing semicolons"],
            "correct_index": 0,
            "explanation": "Iterate indices with for and test each element with if.",
        },
    ],
}


def generate_practice(level_number: int) -> Dict[str, Any]:
    lvl = _get_level(level_number)
    prompt = (
        f"Generate 1 fresh multiple-choice C programming practice question for topic: {lvl['title']} ({lvl['topic']}). "
        "Return strict JSON with keys: prompt, options (4 strings), correct_index (0-3), explanation."
    )
    llm_reply = _call_gemini(prompt)
    if llm_reply:
        try:
            cleaned = llm_reply.strip().strip("`")
            if cleaned.startswith("json"):
                cleaned = cleaned[4:].strip()
            parsed = json.loads(cleaned)
            if all(k in parsed for k in ("prompt", "options", "correct_index", "explanation")):
                return {"source": "gemini", "level_number": level_number, "question": parsed}
        except (ValueError, TypeError):
            pass

    pool = PRACTICE_BANK.get(level_number, []) + [
        {
            "prompt": q["prompt"] + (f"\n\n{q['code_snippet']}" if q.get("code_snippet") else ""),
            "options": q["options"],
            "correct_index": q["correct_index"],
            "explanation": q["explanation"],
        }
        for q in lvl["questions"]
    ]
    chosen = random.choice(pool)
    return {"source": "bit-spark-tutor", "level_number": level_number, "topic": lvl["title"], "question": chosen}


def recommend_activities(user: Dict[str, Any], progress_list: List[Dict[str, Any]], daily_claimed: bool) -> Dict[str, Any]:
    completed_nums = {p["level_number"] for p in progress_list if p.get("completed")}
    unlocked_incomplete = [p for p in progress_list if p.get("unlocked") and not p.get("completed")]
    low_quiz = [p for p in progress_list if p.get("quiz_completed") and p.get("best_score", 100) < 75]

    recs: List[Dict[str, Any]] = []
    if not daily_claimed:
        recs.append({
            "type": "DAILY_CHALLENGE",
            "title": "Complete Today's Daily C Challenge",
            "reason": f"Keep your {user.get('streak_days', 1)}-day streak alive and earn bonus XP & coins!",
            "target_level": user.get("current_level", 1),
        })

    if unlocked_incomplete:
        nxt = min(unlocked_incomplete, key=lambda p: p["level_number"])
        lvl = _get_level(nxt["level_number"])
        if not nxt.get("quiz_completed"):
            recs.append({
                "type": "QUIZ",
                "title": f"Take Lv.{lvl['level_number']} Quiz: {lvl['title']}",
                "reason": "Test your understanding of " + lvl["topic"] + " before tackling the coding mission.",
                "target_level": lvl["level_number"],
            })
        recs.append({
            "type": "MISSION",
            "title": f"Play Lv.{lvl['level_number']}: {lvl['mission']['title']}",
            "reason": f"Unlock {lvl['xp_reward']} XP and advance deeper into Synthetica.",
            "target_level": lvl["level_number"],
        })

    if low_quiz:
        q_lvl = _get_level(low_quiz[0]["level_number"])
        recs.append({
            "type": "REVIEW",
            "title": f"Review Lv.{q_lvl['level_number']} ({q_lvl['title']})",
            "reason": f"Your quiz best score was {low_quiz[0]['best_score']}%. Aim for 100% mastery!",
            "target_level": q_lvl["level_number"],
        })

    if len(completed_nums) == 10:
        recs.append({
            "type": "SANDBOX",
            "title": "Experiment in the Free C Coding Lab",
            "reason": "You conquered all 10 levels! Try combining structs, pointers, and recursion in the C Lab.",
            "target_level": 10,
        })

    return {
        "summary": f"Cyra-C telemetry for {user.get('username', 'Ranger')}: {len(completed_nums)}/10 C chapters mastered.",
        "recommendations": recs[:3],
    }

def get_local_rag_context(question: str) -> str:
    """Retrieve relevant C programming content from local RAG."""
    try:
        from rag_engine import search_curriculum

        results = search_curriculum(question, n_results=2)

        documents = results.get("documents", [[]])[0]

        if not documents:
            return ""

        return "\n\n".join(documents)

    except Exception as error:
        print(f"Local RAG error: {error}")
        return ""

def chat_with_bitspark(question: str, code: str = "") -> Dict[str, Any]:
    question = question.strip()
    code = code.strip()

    if not question:
        return {
            "source": "bitspark",
            "reply": "Please ask me a C programming question!"
        }
    rag_context = get_local_rag_context(question)
    prompt = f"""
    Use the following retrieved curriculum context when it is relevant.
Do not invent information beyond the context when answering curriculum-specific questions.

Retrieved curriculum context:
{rag_context}
You are Bit-Spark AI, an expert and friendly C programming tutor
inside CodeQuest Odyssey.

IMPORTANT RULES:
1. Answer questions ONLY about C programming.
2. Explain concepts in simple beginner-friendly English.
3. Explain C code line by line when requested.
4. Predict program output with explanation.
5. If code contains errors, identify the errors and explain why.
6. Provide a complete corrected C program when code is incorrect.
7. If code is correct, confirm it and explain its working.
8. Suggest improvements and safe code optimization.
9. Generate C programming quizzes when requested.
10. Never invent compiler results.
11. For unrelated topics, politely say you can only help with C programming.

Student question:
{question}

Student C code:
{code if code else "No code provided."}
RESPONSE FORMAT RULES:
1. Keep answers concise but complete.
2. For quiz requests, provide exactly the number of questions requested.
3. Include all options, correct answers, and short explanations.
4. Never stop in the middle of a question or explanation.
5. If the answer is too long, shorten explanations instead of omitting questions.
6. For continuation requests, continue from the requested question number.
7. Always finish the response properly.

Give a clear, helpful, complete answer.
"""

    reply = _call_gemini(prompt)

    if reply:
        return {
            "source": "gemini",
            "reply": reply
        }

    if rag_context:
        return {
            "source": "local_rag",
            "reply": (
                "I found relevant information in the CodeQuest C curriculum:\n\n"
                + rag_context
            )
        }

    return {
        "source": "bitspark",
        "reply": "I couldn't find relevant information in the local C curriculum. Please try another C programming question."
    }