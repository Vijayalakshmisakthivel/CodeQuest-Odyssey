# CodeQuest Odyssey — Gamified C Programming Learning Platform

**CodeQuest Odyssey** is a full-stack gamified coding learning platform featuring **Character Design Option C** (`Cyra-C` & companion drone `Bit-Spark`) across:
1. **Shared Python Backend & SQLite Database** (`backend/server.py`, `backend/db.py`, `backend/c_sandbox.py`, `backend/ai_assistant.py`, `backend/curriculum_c.py`)
2. **Responsive Web Application** (`web/index.html`, `web/styles.css`, `web/app.js`)
3. **Native Android Mobile Application** (`app/` — Kotlin + Jetpack Compose + Room SQLite + Shared REST API Client)

---

## C Programming Curriculum (5 Worlds, 10 Progressive Levels)

1. **Level 1**: Introduction to Programming (`#include <stdio.h>`, `int main()`, `printf()`)
2. **Level 2**: Variables and Data Types (`int`, `float`, `char`, `%d`, `%f`, `%c`)
3. **Level 3**: Operators (Arithmetic, Relational & Logical Operators)
4. **Level 4**: Conditional Statements (`if`, `else if`, `else`)
5. **Level 5**: Loops (`for`, `while`, `do...while`)
6. **Level 6**: Arrays (1D Arrays, Indexing & Traversal)
7. **Level 7**: Functions (Parameters, Return Types, Modularity)
8. **Level 8**: Pointers (`&` Address-of, `*` Dereference, Pass-by-Pointer)
9. **Level 9**: Structures (`struct` Definitions, `.` and `->` Member Access)
10. **Level 10**: Core Citadel Capstone (Uniting Arrays, Functions, Loops & Conditionals)

---

## Key Platform Features

- **Unified Authentication & Data Sharing**: Both Web and Android register/log in against the shared backend (`users`, `sessions`, `user_progress`, `progress_history`, `daily_activity`, `achievements`, `shop_unlocks`, `support_tickets`), so student XP, coins, level unlocks, badges, armor skins, daily streaks, and leaderboard rankings sync seamlessly.
- **Secure C Execution Sandbox**: Server-side pure-Python C subset interpreter + virtual memory (`backend/c_sandbox.py`) with 15,000-step infinite-loop protection and blocked system/file calls, paired with an on-device Android C interpreter (`CodeInterpreter.kt`) for offline fallback.
- **AI-Powered Learning Assistance**: Server-side AI tutor (`backend/ai_assistant.py`) supporting concept explanations, smart coding hints, beginner-friendly error explanations, dynamic practice question generation, and personalized activity recommendations. Uses `GEMINI_API_KEY` from server environment variables when set (never exposed to clients) with a built-in pedagogical C tutor fallback.
- **Gamification**: Character Design Option C (`Cyra-C` + `Bit-Spark`), 6x6 interactive adventure grid, reward confetti animations, armor skin shop, daily C challenges, badges, global leaderboard, and progress history charts.

---

## How to Run

### 1. Start the Shared Backend & Web Application
```powershell
cd C:\Users\ELCOT\.gemini\antigravity\scratch\CodeQuestOdyssey\backend
python server.py
```
- **Web Application**: Open `http://localhost:8000` in any desktop, tablet, or mobile browser.
- **Android Emulator Backend URL**: `http://10.0.2.2:8000` (configured by default in the Android app; editable in Settings).
- **Optional AI API Key**: Set `$env:GEMINI_API_KEY="your-key"` in the backend shell before starting `server.py`.

### 2. Run Backend & C Sandbox Tests
```powershell
python backend\test_backend.py
```

### 3. Build & Run the Android Application
Open `C:\Users\ELCOT\.gemini\antigravity\scratch\CodeQuestOdyssey` in **Android Studio** (with **Android SDK 35** and **JDK 17+**) and run on an emulator or device, or build with Gradle once Android SDK & Gradle wrapper are installed:
```powershell
gradle wrapper
.\gradlew testDebugUnitTest
.\gradlew assembleDebug
```
