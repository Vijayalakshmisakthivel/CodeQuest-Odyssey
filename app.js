// CodeQuest Odyssey — Responsive Web Application (Character Design Option C + Shared Backend)

const API_BASE = "https://codequest-odyssey.onrender.com";
const state = {
  token: localStorage.getItem("cq_token") || "",
  user: null,
  curriculum: null,
  levelProgress: [],
  achievements: [],
  dailyActivity: [],
  shopUnlocks: ["skin_cyber_cyan"],
  history: [],
  dailyChallenge: null,
  leaderboard: [],
  recommendations: null,
  supportTickets: [],
  bitsparkMessages: [],
  bitsparkLoading: false,

  // UI navigation & view state
  route: "dashboard", // dashboard | worlds | levels | lesson | game | quiz | challenge | lab | daily | rewards | achievements | leaderboard | progress | history | profile | settings | help | story
  authMode: "login", // login | register | forgot | welcome
  selectedWorldId: 1,
  selectedLevel: 1,
  mobileMenuOpen: false,

  // Interactive Grid state
  gridState: null,

  // Quiz state
  quizState: null,

  // Coding editor & AI state
  editorCode: "",
  consoleOutput: null,
  aiReply: null,
  aiPractice: null,
  challengeTimer: null,
  challengeSecondsLeft: 120,
  rewardModal: null,
};

// ---------------- Helpers ----------------

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => el.remove(), 3400);
}

function launchConfetti() {
  const layer = document.getElementById("confetti-layer");
  layer.innerHTML = "";
  const colors = ["#00e5ff", "#00ffa3", "#7c4dff", "#ffb300", "#ff3d71"];
  for (let i = 0; i < 42; i++) {
    const piece = document.createElement("div");
    piece.className = "confetti-piece";
    piece.style.left = `${Math.random() * 100}%`;
    piece.style.background = colors[i % colors.length];
    piece.style.animationDelay = `${Math.random() * 0.45}s`;
    piece.style.animationDuration = `${1.8 + Math.random() * 1.1}s`;
    layer.appendChild(piece);
  }
  setTimeout(() => { layer.innerHTML = ""; }, 3200);
}

async function apiFetch(path, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (state.token) {
    headers["Authorization"] = `Bearer ${state.token}`;
  }
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.error || data.message || `Request failed (${res.status})`);
    err.data = data;
    err.status = res.status;
    throw err;
  }
  return data;
}

function applyProgressPayload(payload) {
  if (payload.user) state.user = payload.user;
  if (payload.level_progress) state.levelProgress = payload.level_progress;
  if (payload.achievements) state.achievements = payload.achievements;
  if (payload.daily_activity) state.dailyActivity = payload.daily_activity;
  if (payload.shop_unlocks) state.shopUnlocks = payload.shop_unlocks;
  if (payload.history) state.history = payload.history;
}

function getLevelSpec(num = state.selectedLevel) {
  return state.curriculum.levels.find((l) => l.level_number === num) || state.curriculum.levels[0];
}

function getProgressFor(num) {
  return state.levelProgress.find((p) => p.level_number === num) || {
    level_number: num, unlocked: num === 1, completed: false, stars: 0, best_score: 0, quiz_completed: false, coding_completed: false, interactive_nodes_fixed: 0,
  };
}

function getSkinSpec(skinId = state.user?.active_skin_id) {
  const list = state.curriculum?.shop_items || [];
  return list.find((s) => s.id === skinId) || list[0] || { primary_hex: "#00E5FF", glow_hex: "#7C4DFF" };
}

// ---------------- Character Design Option C (Animated SVG) ----------------

function renderCharacterC(size = 112, mood = "idle", skinId = state.user?.active_skin_id, showCompanion = true) {
  const skin = getSkinSpec(skinId);
  const p = skin.primary_hex;
  const g = skin.glow_hex;
  const eyeColor = mood === "alert" ? "#FF3D71" : mood === "celebrate" ? "#00FFA3" : p;
  const eyeH = mood === "celebrate" ? 5 : 8;
  const extraClass = mood === "celebrate" ? "celebrate" : "";

  return `
    <div class="char-c-wrap" style="width:${size}px;height:${size}px;">
      <svg class="char-c-svg ${extraClass}" viewBox="0 0 140 140" width="${size}" height="${size}" role="img" aria-label="Cyra-C Character Design Option C">
        <defs>
          <radialGradient id="aura-${size}-${skinId}" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="${p}" stop-opacity="0.35"/>
            <stop offset="100%" stop-color="${p}" stop-opacity="0"/>
          </radialGradient>
          <linearGradient id="hood-${size}-${skinId}" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stop-color="${p}"/>
            <stop offset="100%" stop-color="${g}"/>
          </linearGradient>
        </defs>
        <circle cx="70" cy="70" r="62" fill="url(#aura-${size}-${skinId})" />
        <!-- Rune Cloak -->
        <path d="M 38 66 L 102 66 L 112 120 L 70 110 L 28 120 Z" fill="${g}" opacity="0.88"/>
        <!-- Armored Torso -->
        <rect x="47" y="72" width="46" height="34" rx="11" fill="#1B2752" stroke="${p}" stroke-width="1.5"/>
        <!-- Chest Core Sigil -->
        <circle cx="70" cy="89" r="7" fill="${eyeColor}"/>
        <!-- Hooded Helmet -->
        <rect x="40" y="28" width="60" height="48" rx="22" fill="url(#hood-${size}-${skinId})"/>
        <rect x="47" y="38" width="46" height="31" rx="14" fill="#090D1F"/>
        <!-- Glowing Cyber Visor Eyes -->
        <rect x="53" y="50" width="13" height="${eyeH}" rx="4" fill="${eyeColor}"/>
        <rect x="74" y="50" width="13" height="${eyeH}" rx="4" fill="${eyeColor}"/>
        <!-- Visor Antenna Fin -->
        <path d="M 70 16 L 76 28 L 64 28 Z" fill="${p}"/>
        ${showCompanion ? `
          <!-- Bit-Spark Companion Drone -->
          <g transform="translate(112, 34)">
            <circle cx="0" cy="0" r="10" fill="#141E46" stroke="#00FFA3" stroke-width="2"/>
            <circle cx="0" cy="0" r="4.5" fill="#00FFA3"/>
            <line x1="-14" y1="0" x2="-10" y2="0" stroke="#00E5FF" stroke-width="2"/>
            <line x1="10" y1="0" x2="14" y2="0" stroke="#00E5FF" stroke-width="2"/>
          </g>
        ` : ""}
      </svg>
    </div>
  `;
}

// ---------------- Data Loading & Navigation ----------------

async function loadInitialData() {
  const isGitHubPages = window.location.hostname.endsWith("github.io");

  if (isGitHubPages) {
    const response = await fetch("./curriculum.json");
    if (!response.ok) {
      throw new Error("Could not load curriculum.json");
    }
    state.curriculum = await response.json();
  } else {
    try {
      state.curriculum = await apiFetch("/api/curriculum");
    } catch (err) {
      const response = await fetch("./curriculum.json");
      if (!response.ok) throw err;
      state.curriculum = await response.json();
    }
  }

  if (state.token && !isGitHubPages) {
    try {
      const prog = await apiFetch("/api/progress");
      applyProgressPayload(prog);
      await refreshDynamicData();
    } catch {
      state.token = "";
      localStorage.removeItem("cq_token");
      state.user = null;
    }
  }
}

async function refreshDynamicData() {
  if (!state.token) return;
  const [prog, daily, lb, recs] = await Promise.all([
    apiFetch("/api/progress"),
    apiFetch("/api/daily-challenge"),
    apiFetch("/api/leaderboard"),
    apiFetch("/api/ai/recommend").catch(() => null),
  ]);
  applyProgressPayload(prog);
  state.dailyChallenge = daily;
  state.leaderboard = lb;
  state.recommendations = recs;
}

function stopTimer() {
  if (state.challengeTimer) {
    clearInterval(state.challengeTimer);
    state.challengeTimer = null;
  }
}

function navigate(route, opts = {}) {
  stopTimer();
  state.mobileMenuOpen = false;
  if (opts.worldId) state.selectedWorldId = opts.worldId;
  if (opts.level) state.selectedLevel = opts.level;
  state.route = route;
  state.aiReply = null;
  state.consoleOutput = null;

  if (route === "game") initGridForLevel(state.selectedLevel);
  if (route === "quiz") initQuizForLevel(state.selectedLevel);
  if (route === "challenge") initChallengeForLevel(state.selectedLevel);
  if (route === "lab") {
    const sample = state.curriculum.sample_exercises[0];
    state.editorCode = opts.prefillCode || sample.starter_code;
  }
  if (route === "daily" && state.dailyChallenge) {
    state.editorCode = state.dailyChallenge.starter_code;
  }
  if (route === "leaderboard") {
    apiFetch("/api/leaderboard").then((lb) => { state.leaderboard = lb; render(); }).catch(() => {});
  }
  if (route === "help" && state.token) {
    apiFetch("/api/support").then((d) => { state.supportTickets = d.tickets || []; render(); }).catch(() => {});
  }

  render();
}

function initGridForLevel(levelNum) {
  const lvl = getLevelSpec(levelNum);
  state.gridState = {
    levelNum,
    player: { ...lvl.grid.start_pos },
    fixed: [],
    coins: [],
    mood: "idle",
    dialogue: lvl.story_opening,
  };
}

function initQuizForLevel(levelNum) {
  const lvl = getLevelSpec(levelNum);
  state.quizState = {
    levelNum,
    index: 0,
    selected: null,
    checked: false,
    correctCount: 0,
    finished: false,
    questions: lvl.questions,
  };
}

function initChallengeForLevel(levelNum) {
  const lvl = getLevelSpec(levelNum);
  state.editorCode = lvl.mission.starter_code;
  state.challengeSecondsLeft = lvl.mission.time_limit_seconds || 120;
  state.challengeTimer = setInterval(() => {
    if (state.route !== "challenge") {
      stopTimer();
      return;
    }
    if (state.challengeSecondsLeft > 0) {
      state.challengeSecondsLeft--;
      const timerEl = document.getElementById("challenge-timer");
      if (timerEl) timerEl.textContent = `${state.challengeSecondsLeft}s`;
    }
  }, 1000);
}

// ---------------- Auth Views ----------------

function renderAuthView() {
  const mode = state.authMode;
  return `
    <div class="auth-page">
      <div class="auth-container">
        <div class="card card-cyan" style="text-align:center;">
          <div class="pill pill-cyan" style="margin-bottom:14px;">C PROGRAMMING ADVENTURE • DESIGN C</div>
          ${renderCharacterC(165, "celebrate", "skin_cyber_cyan")}
          <h1 class="page-title" style="margin-top:12px;">CODEQUEST ODYSSEY</h1>
          <p class="subtitle" style="margin:10px 0 18px;">
            Join <strong>Cyra-C</strong> and companion <strong>Bit-Spark</strong> across 5 digital worlds.
            Master C programming—from <code>printf()</code> and loops to <strong>pointers</strong> and <strong>structs</strong>—on both Web &amp; Android with one shared account!
          </p>
          <div class="grid-2" style="text-align:left;gap:10px;">
            <div class="card" style="padding:12px;">
              <strong style="color:var(--cyan);">10 C Chapters</strong>
              <p class="subtitle" style="font-size:0.8rem;">Variables, Operators, Loops, Arrays, Functions, Pointers &amp; Structs</p>
            </div>
            <div class="card" style="padding:12px;">
              <strong style="color:var(--emerald);">AI C Tutor</strong>
              <p class="subtitle" style="font-size:0.8rem;">Instant hints, error explanations &amp; custom practice quizzes</p>
            </div>
          </div>
        </div>

        <div class="card card-violet">
          <div style="display:flex;gap:8px;margin-bottom:18px;flex-wrap:wrap;">
            <button class="btn btn-sm ${mode === "login" ? "btn-primary" : "btn-outline"}" data-auth-mode="login">Login</button>
            <button class="btn btn-sm ${mode === "register" ? "btn-primary" : "btn-outline"}" data-auth-mode="register">Create Account</button>
            <button class="btn btn-sm ${mode === "forgot" ? "btn-primary" : "btn-outline"}" data-auth-mode="forgot">Reset Password</button>
          </div>

          ${mode === "login" ? `
            <h2 style="margin-bottom:6px;">Hero Login</h2>
            <p class="subtitle" style="margin-bottom:16px;">Sign in with the same account you use on Android.</p>
            <form id="login-form" style="display:flex;flex-direction:column;gap:12px;">
              <div class="form-group">
                <label class="form-label">Username or Email</label>
                <input class="input" name="identifier" placeholder="e.g. CyraRanger or hero@email.com" required />
              </div>
              <div class="form-group">
                <label class="form-label">Password</label>
                <input class="input" type="password" name="password" placeholder="Enter password" required />
              </div>
              <button class="btn btn-primary" type="submit">ENTER SYNTHETICA</button>
            </form>
            <div style="margin-top:14px;padding-top:14px;border-top:1px solid var(--border-glow);">
              <button id="guest-btn" class="btn btn-outline" style="width:100%;">Continue as Guest Explorer</button>
            </div>
          ` : mode === "register" ? `
            <h2 style="margin-bottom:6px;">Create Ranger Account</h2>
            <p class="subtitle" style="margin-bottom:16px;">Your C progress, XP, and armor skins sync across Web &amp; Mobile.</p>
            <form id="register-form" style="display:flex;flex-direction:column;gap:12px;">
              <div class="form-group">
                <label class="form-label">Hero Username</label>
                <input class="input" name="username" minlength="3" placeholder="At least 3 characters" required />
              </div>
              <div class="form-group">
                <label class="form-label">Email Address</label>
                <input class="input" type="email" name="email" placeholder="student@university.edu" required />
              </div>
              <div class="form-group">
                <label class="form-label">Password</label>
                <input class="input" type="password" name="password" minlength="4" placeholder="At least 4 characters" required />
              </div>
              <div class="form-group">
                <label class="form-label">Confirm Password</label>
                <input class="input" type="password" name="confirm_password" minlength="4" placeholder="Re-enter your password" required />
              </div>
              <div class="form-group">
                <label class="form-label">Visor Accent</label>
                <select name="avatar_style">
                  <option value="VISOR_CYAN">Cyber Cyan Visor</option>
                  <option value="VISOR_EMERALD">Emerald Pulse Visor</option>
                  <option value="VISOR_GOLD">Solar Gold Visor</option>
                </select>
              </div>
              <button class="btn btn-emerald" type="submit">REGISTER &amp; START QUEST</button>
            </form>
          ` : `
            <h2 style="margin-bottom:6px;">Password Recovery</h2>
            <p class="subtitle" style="margin-bottom:16px;">Reset your account password securely.</p>
            <form id="forgot-form" style="display:flex;flex-direction:column;gap:12px;">
              <div class="form-group">
                <label class="form-label">Username or Email</label>
                <input class="input" name="identifier" placeholder="Enter your username or email" required />
              </div>
              <div class="form-group">
                <label class="form-label">New Password</label>
                <input class="input" type="password" name="new_password" minlength="4" placeholder="Minimum 4 characters" required />
              </div>
              <button class="btn btn-secondary" type="submit">RESET PASSWORD</button>
            </form>
          `}
        </div>
      </div>
    </div>
  `;
}


// ---------------- App Shell & Pages ----------------

const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard", icon: "⚡" },
  { id: "worlds", label: "Worlds & C Levels", icon: "🗺️" },
  { id: "daily", label: "Daily Challenge", icon: "🔥" },
  { id: "lab", label: "C Coding Lab", icon: "💻" },
  { id: "rewards", label: "Rewards & Armory", icon: "🛡️" },
  { id: "achievements", label: "Badges", icon: "🏅" },
  { id: "leaderboard", label: "Leaderboard", icon: "🏆" },
  { id: "progress", label: "Progress & History", icon: "📊" },
  { id: "story", label: "Story & Cyra-C", icon: "✨" },
  { id: "profile", label: "Profile", icon: "👤" },
  { id: "settings", label: "Settings", icon: "⚙️" },
  { id: "help", label: "Help & Cheat Sheet", icon: "📘" },
];

function renderShell(innerHtml) {
  const u = state.user;
  return `
    <div class="app-shell">
      <aside class="sidebar ${state.mobileMenuOpen ? "open" : ""}">
        <div class="brand">
          ${renderCharacterC(44, "idle", u.active_skin_id, false)}
          <div>
            <div class="brand-title">CODEQUEST</div>
            <div class="brand-sub">C Odyssey • Web</div>
          </div>
        </div>
        <nav class="nav-list">
          ${NAV_ITEMS.map((item) => `
            <button class="nav-btn ${state.route === item.id ? "active" : ""}" data-nav="${item.id}">
              <span>${item.icon}</span>
              <span>${item.label}</span>
            </button>
          `).join("")}
        </nav>
        <button id="logout-btn" class="btn btn-danger btn-sm">Sign Out</button>
      </aside>

      <div class="main-area">
        <header class="topbar">
          <div style="display:flex;align-items:center;gap:12px;">
            <button id="menu-toggle" class="mobile-menu-btn" aria-label="Toggle menu">☰</button>
            <div>
              <div style="font-weight:800;font-size:0.98rem;">${escapeHtml(u.username)}</div>
              <div style="font-size:0.75rem;color:var(--text-muted);">C Programming Adventure • Synced</div>
            </div>
          </div>
          <div class="hud-pills">
            <span class="pill pill-cyan">Lv ${u.current_level}/10</span>
            <span class="pill pill-emerald">${u.xp} XP</span>
            <span class="pill pill-gold">${u.coins} Coins</span>
            <span class="pill pill-violet">🔥 ${u.streak_days}d Streak</span>
          </div>
        </header>

        <main class="content-wrap">
          ${innerHtml}
          <div class="card" id="bitspark-chat" style="margin-top:20px;">
  <h3>⚡ Bit-Spark AI Chat</h3>
  <div id="bitspark-messages" style="min-height:100px;max-height:300px;overflow-y:auto;padding:10px;">
    <p class="subtitle">Hello! I'm Bit-Spark AI. Ask me anything about C programming!</p>
  </div>
  <form id="bitspark-chat-form" style="display:flex;gap:8px;flex-wrap:wrap;">
    <textarea id="bitspark-chat-code" class="input" placeholder="Paste your C code here (optional)..." rows="5" style="width:100%;"></textarea>
<input id="bitspark-chat-input" class="input" placeholder="Ask a question about your C code..." required style="flex:1;min-width:180px;" />
    <button class="btn btn-primary" type="submit">Send</button>
  </form>
</div>
        </main>
      </div>
    </div>
  `;
}

function renderDashboard() {
  const u = state.user;
  const completedCount = state.levelProgress.filter((p) => p.completed).length;
  const currentLvl = getLevelSpec(u.current_level);
  const daily = state.dailyChallenge;
  const recs = state.recommendations;

  return `
    <div class="card card-cyan" style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:18px;">
      <div style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;">
        ${renderCharacterC(116, "idle", u.active_skin_id, true)}
        <div>
          <div class="pill pill-emerald" style="margin-bottom:8px;">CYRA-C &amp; BIT-SPARK READY</div>
          <h1 class="page-title">Welcome back, ${escapeHtml(u.username)}!</h1>
          <p class="subtitle">Next C Mission: <strong>Lv.${currentLvl.level_number} — ${escapeHtml(currentLvl.title)}</strong> (${escapeHtml(currentLvl.topic)})</p>
          <div style="margin-top:12px;max-width:340px;">
            <div style="display:flex;justify-content:space-between;font-size:0.8rem;margin-bottom:4px;">
              <span>Campaign Mastery</span>
              <strong>${completedCount}/10 C Levels</strong>
            </div>
            <div class="progress-track"><div class="progress-fill" style="width:${completedCount * 10}%"></div></div>
          </div>
        </div>
      </div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;">
        <button class="btn btn-primary" data-play-level="${u.current_level}">▶ Continue Lv.${u.current_level}</button>
        <button class="btn btn-secondary" data-nav="lab">💻 Open C Lab</button>
      </div>
    </div>

    <div class="grid-2">
      <div class="card card-gold">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <h3>🔥 Daily Learning Challenge</h3>
          <span class="pill ${daily?.claimed ? "pill-emerald" : "pill-gold"}">${daily?.claimed ? "Claimed Today" : `+${daily?.xp_reward || 80} XP`}</span>
        </div>
        <p style="font-weight:700;margin-bottom:4px;">${escapeHtml(daily?.title || "Daily C Spark")}</p>
        <p class="subtitle" style="margin-bottom:14px;">${escapeHtml(daily?.description || "")}</p>
        <button class="btn btn-gold btn-sm" data-nav="daily">${daily?.claimed ? "View Today's Challenge" : "Solve Daily C Challenge"}</button>
      </div>

      <div class="card card-violet">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
          <h3>🤖 Bit-Spark AI Recommendations</h3>
          <span class="pill pill-violet">Adaptive Tutor</span>
        </div>
        <p class="subtitle" style="margin-bottom:10px;">${escapeHtml(recs?.summary || "Personalized learning path ready.")}</p>
        <div style="display:flex;flex-direction:column;gap:8px;">
          ${(recs?.recommendations || []).map((r) => `
            <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;background:rgba(13,20,44,0.7);padding:10px;border-radius:10px;border:1px solid var(--border-glow);">
              <div>
                <div style="font-weight:700;font-size:0.88rem;">${escapeHtml(r.title)}</div>
                <div style="font-size:0.78rem;color:var(--text-secondary);">${escapeHtml(r.reason)}</div>
              </div>
              <button class="btn btn-sm btn-outline" data-rec-type="${r.type}" data-rec-level="${r.target_level}">Go</button>
            </div>
          `).join("")}
        </div>
      </div>
    </div>

    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;">
        <h3>C Programming Worlds (5 Realms)</h3>
        <button class="btn btn-sm btn-outline" data-nav="worlds">View All Levels</button>
      </div>
      <div class="grid-auto">
        ${state.curriculum.worlds.map((w) => {
          const doneInWorld = w.level_numbers.filter((ln) => getProgressFor(ln).completed).length;
          return `
            <div class="card" style="border-color:${w.primary_hex}66;padding:16px;">
              <div style="font-size:0.75rem;font-weight:700;color:${w.primary_hex};">WORLD ${w.world_id}</div>
              <h4 style="margin:4px 0;">${escapeHtml(w.name)}</h4>
              <p class="subtitle" style="font-size:0.82rem;margin-bottom:10px;">${escapeHtml(w.subtitle)}</p>
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <span style="font-size:0.8rem;color:var(--emerald);">${doneInWorld}/${w.level_numbers.length} Completed</span>
                <button class="btn btn-sm btn-outline" data-open-world="${w.world_id}">Explore</button>
              </div>
            </div>
          `;
        }).join("")}
      </div>
    </div>
  `;
}

function renderWorldsAndLevels() {
  return `
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
      <div>
        <h1 class="page-title">Synthetica Worlds &amp; C Curriculum</h1>
        <p class="subtitle">Master all 10 C programming missions across 5 progressive worlds.</p>
      </div>
    </div>
    ${state.curriculum.worlds.map((w) => {
      const lvls = state.curriculum.levels.filter((l) => l.world_id === w.world_id);
      return `
        <div class="card" style="border-color:${w.primary_hex}77;">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:10px;margin-bottom:14px;">
            <div>
              <span class="pill" style="color:${w.primary_hex};border-color:${w.primary_hex}66;">WORLD ${w.world_id}</span>
              <h2 style="margin-top:6px;">${escapeHtml(w.name)} — ${escapeHtml(w.subtitle)}</h2>
              <p class="subtitle">${escapeHtml(w.story_summary)}</p>
            </div>
          </div>
          <div class="grid-2">
            ${lvls.map((l) => {
              const p = getProgressFor(l.level_number);
              const unlocked = p.unlocked;
              return `
                <div class="card" style="background:rgba(10,16,38,0.85);border-color:${p.completed ? "var(--emerald)" : unlocked ? "var(--cyan)" : "var(--border-glow)"};">
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                    <span class="pill ${p.completed ? "pill-emerald" : unlocked ? "pill-cyan" : ""}">
                      ${p.completed ? `★ ${p.stars}/3 Cleared` : unlocked ? `Level ${l.level_number}` : `🔒 Locked`}
                    </span>
                    <span style="font-size:0.8rem;color:var(--gold);">+${l.xp_reward} XP</span>
                  </div>
                  <h3>${escapeHtml(l.title)}</h3>
                  <p class="subtitle" style="font-size:0.84rem;margin-bottom:12px;">${escapeHtml(l.topic)}</p>
                  <div style="display:flex;gap:8px;flex-wrap:wrap;">
                    <button class="btn btn-sm btn-outline" ${!unlocked ? "disabled" : ""} data-lesson-level="${l.level_number}">📖 Lesson</button>
                    <button class="btn btn-sm btn-secondary" ${!unlocked ? "disabled" : ""} data-game-level="${l.level_number}">🎮 Grid Mission</button>
                    <button class="btn btn-sm btn-outline" ${!unlocked ? "disabled" : ""} data-quiz-level="${l.level_number}">❓ Quiz</button>
                    <button class="btn btn-sm btn-primary" ${!unlocked ? "disabled" : ""} data-challenge-level="${l.level_number}">⚡ C Code</button>
                  </div>
                </div>
              `;
            }).join("")}
          </div>
        </div>
      `;
    }).join("")}
  `;
}

function renderLessonView() {
  const lvl = getLevelSpec(state.selectedLevel);
  return `
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
      <div>
        <span class="pill pill-cyan">LEVEL ${lvl.level_number} LESSON</span>
        <h1 class="page-title" style="margin-top:6px;">${escapeHtml(lvl.title)}</h1>
        <p class="subtitle">${escapeHtml(lvl.topic)} • ${escapeHtml(lvl.story_chapter_title)}</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-outline btn-sm" data-nav="worlds">← All Levels</button>
        <button class="btn btn-secondary btn-sm" data-game-level="${lvl.level_number}">Play Grid Mission</button>
        <button class="btn btn-primary btn-sm" data-challenge-level="${lvl.level_number}">Solve C Challenge</button>
      </div>
    </div>

    <div class="grid-2">
      <div class="card card-cyan">
        <h3>Concept Explanation</h3>
        <p style="margin:10px 0;color:var(--text-secondary);">${escapeHtml(lvl.concept_explanation)}</p>
        <div style="padding:12px;border-radius:12px;background:rgba(0,255,163,0.08);border:1px solid rgba(0,255,163,0.35);">
          <strong style="color:var(--emerald);">Real-World Analogy:</strong>
          <p style="font-size:0.9rem;color:var(--text-secondary);margin-top:4px;">${escapeHtml(lvl.real_world_example)}</p>
        </div>
      </div>

      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
          <h3>Working C Example</h3>
          <button id="try-example-btn" class="btn btn-sm btn-emerald">Run in C Lab →</button>
        </div>
        <pre class="code-block">${escapeHtml(lvl.lesson_code_example)}</pre>
      </div>
    </div>

    <div class="card card-violet">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:10px;">
        <h3>🤖 Ask Bit-Spark AI About ${escapeHtml(lvl.title)}</h3>
      </div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;">
        <input id="ai-concept-q" class="input" style="flex:1;min-width:220px;" placeholder="Ask a question (e.g. Why do we need &amp; or ; in C?)" />
        <button id="ai-explain-btn" class="btn btn-secondary">Ask AI Tutor</button>
      </div>
      ${state.aiReply ? `<div class="console-box" style="margin-top:12px;border-color:var(--violet);color:var(--text-primary);">${escapeHtml(state.aiReply)}</div>` : ""}
    </div>
  `;
}

function renderGameView() {
  const lvl = getLevelSpec(state.selectedLevel);
  const g = lvl.grid;
  const gs = state.gridState || { player: g.start_pos, fixed: [], coins: [], mood: "idle", dialogue: lvl.story_opening };
  const allBugsFixed = gs.fixed.length >= g.corrupted_nodes.length;
  const keyOf = (p) => `${p.x},${p.y}`;
  const wallSet = new Set(g.walls.map(keyOf));
  const bugSet = new Set(g.corrupted_nodes.map(keyOf));
  const coinSet = new Set(g.coin_nodes.map(keyOf));
  const fixedSet = new Set(gs.fixed.map(keyOf));
  const collectedSet = new Set(gs.coins.map(keyOf));

  let tilesHtml = "";
  for (let y = 0; y < g.height; y++) {
    for (let x = 0; x < g.width; x++) {
      const k = `${x},${y}`;
      const isPlayer = gs.player.x === x && gs.player.y === y;
      const isWall = wallSet.has(k);
      const isBug = bugSet.has(k) && !fixedSet.has(k);
      const isFixed = bugSet.has(k) && fixedSet.has(k);
      const isCoin = coinSet.has(k) && !collectedSet.has(k);
      const isNpc = g.npc_pos.x === x && g.npc_pos.y === y;
      const isTerm = g.terminal_pos.x === x && g.terminal_pos.y === y;

      let cls = "grid-tile";
      let icon = "·";
      if (isWall) { cls += " wall"; icon = "🧱"; }
      else if (isBug) { cls += " bug"; icon = "👾"; }
      else if (isFixed) { cls += " fixed"; icon = "✓"; }
      else if (isCoin) { cls += " coin"; icon = "🪙"; }
      else if (isNpc) { cls += " npc"; icon = "🤖"; }
      else if (isTerm) { cls += " terminal"; icon = allBugsFixed ? "⚡" : "🔒"; }
      if (isPlayer) { cls += " player"; icon = "🛡️"; }

      tilesHtml += `<div class="${cls}">${icon}</div>`;
    }
  }

  return `
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
      <div>
        <span class="pill pill-violet">INTERACTIVE ADVENTURE • LV.${lvl.level_number}</span>
        <h1 class="page-title" style="margin-top:6px;">${escapeHtml(lvl.story_chapter_title)}</h1>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-sm btn-outline" data-lesson-level="${lvl.level_number}">📖 Lesson</button>
        <button class="btn btn-sm btn-outline" data-quiz-level="${lvl.level_number}">❓ Quiz</button>
        <button class="btn btn-sm btn-primary" data-challenge-level="${lvl.level_number}">⚡ C Challenge</button>
      </div>
    </div>

    <div class="grid-2">
      <div class="card card-cyan" style="text-align:center;">
        <div style="display:flex;justify-content:space-between;margin-bottom:12px;">
          <span class="pill pill-crimson">Bugs Patched: ${gs.fixed.length}/${g.corrupted_nodes.length}</span>
          <span class="pill pill-gold">Coins: ${gs.coins.length}/${g.coin_nodes.length}</span>
        </div>
        <div class="adventure-grid">${tilesHtml}</div>
        <div class="dpad">
          <div></div>
          <button class="btn btn-outline btn-sm" data-move="0,-1">▲</button>
          <div></div>
          <button class="btn btn-outline btn-sm" data-move="-1,0">◀</button>
          <button class="btn btn-outline btn-sm" data-move="0,1">▼</button>
          <button class="btn btn-outline btn-sm" data-move="1,0">▶</button>
        </div>
        <p class="subtitle" style="font-size:0.78rem;margin-top:8px;">Use Arrow keys / WASD or buttons to move Cyra-C.</p>
      </div>

      <div class="card card-violet" style="display:flex;flex-direction:column;justify-content:space-between;gap:14px;">
        <div>
          <div style="display:flex;align-items:center;gap:14px;">
            ${renderCharacterC(88, gs.mood, state.user.active_skin_id)}
            <div>
              <h3>Mission Briefing</h3>
              <p class="subtitle">${escapeHtml(lvl.title)} — ${escapeHtml(lvl.topic)}</p>
            </div>
          </div>
          <div class="console-box" style="margin-top:14px;border-color:var(--cyan);color:var(--text-primary);">${escapeHtml(gs.dialogue)}</div>
        </div>
        <div style="display:flex;flex-direction:column;gap:8px;">
          <button class="btn btn-secondary" data-quiz-level="${lvl.level_number}">Step 1: Take C Quiz</button>
          <button class="btn btn-primary" data-challenge-level="${lvl.level_number}">Step 2: Launch C Coding Terminal</button>
          <button id="reset-grid-btn" class="btn btn-outline btn-sm">Restart Adventure Grid</button>
        </div>
      </div>
    </div>
  `;
}

function renderQuizView() {
  const qs = state.quizState;
  const lvl = getLevelSpec(qs.levelNum);
  const q = qs.questions[qs.index];

  if (qs.finished) {
    const pct = Math.round((qs.correctCount / qs.questions.length) * 100);
    return `
      <div class="card card-emerald" style="max-width:660px;margin:0 auto;text-align:center;">
        ${renderCharacterC(120, pct >= 50 ? "celebrate" : "idle", state.user.active_skin_id)}
        <h1 class="page-title" style="margin-top:10px;">Quiz Complete!</h1>
        <p class="subtitle" style="margin:8px 0 16px;">Score: <strong>${qs.correctCount}/${qs.questions.length} (${pct}%)</strong> on ${escapeHtml(lvl.title)}</p>
        <div style="display:flex;justify-content:center;gap:10px;flex-wrap:wrap;">
          <button class="btn btn-outline" data-quiz-level="${lvl.level_number}">Retry Quiz</button>
          <button class="btn btn-primary" data-challenge-level="${lvl.level_number}">Proceed to C Coding Challenge →</button>
        </div>
      </div>
    `;
  }

  return `
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
      <div>
        <span class="pill pill-cyan">C QUIZ • LV.${lvl.level_number} (${qs.index + 1}/${qs.questions.length})</span>
        <h1 class="page-title" style="margin-top:6px;">${escapeHtml(lvl.title)}</h1>
      </div>
      <button class="btn btn-sm btn-outline" data-lesson-level="${lvl.level_number}">← Back to Lesson</button>
    </div>

    <div class="card card-cyan">
      <div class="pill pill-violet" style="margin-bottom:10px;">${escapeHtml(q.type.replace(/_/g, " "))}</div>
      <h3 style="margin-bottom:12px;">${escapeHtml(q.prompt)}</h3>
      ${q.code_snippet ? `<pre class="code-block" style="margin-bottom:14px;">${escapeHtml(q.code_snippet)}</pre>` : ""}
      <div style="display:flex;flex-direction:column;gap:10px;">
        ${q.options.map((opt, idx) => {
          let cls = "quiz-option";
          if (qs.checked) {
            if (idx === q.correct_index) cls += " correct";
            else if (idx === qs.selected) cls += " wrong";
          } else if (qs.selected === idx) {
            cls += " selected";
          }
          return `<button class="${cls}" ${qs.checked ? "disabled" : ""} data-quiz-opt="${idx}">${escapeHtml(opt)}</button>`;
        }).join("")}
      </div>

      ${qs.checked ? `
        <div class="console-box" style="margin-top:14px;border-color:${qs.selected === q.correct_index ? "var(--emerald)" : "var(--gold)"};color:var(--text-primary);">
          <strong>${qs.selected === q.correct_index ? "✓ Correct!" : "Not quite!"}</strong> ${escapeHtml(q.explanation)}
        </div>
      ` : ""}

      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:16px;flex-wrap:wrap;gap:10px;">
        <button id="ai-practice-btn" class="btn btn-sm btn-secondary">🤖 Generate Extra AI Practice Question</button>
        ${!qs.checked
          ? `<button id="quiz-check-btn" class="btn btn-primary" ${qs.selected === null ? "disabled" : ""}>Check Answer</button>`
          : `<button id="quiz-next-btn" class="btn btn-emerald">${qs.index + 1 < qs.questions.length ? "Next Question →" : "Finish Quiz"}</button>`}
      </div>
    </div>

    ${state.aiPractice ? renderAiPracticeCard() : ""}
  `;
}

function renderAiPracticeCard() {
  const p = state.aiPractice;
  const q = p.question;
  return `
    <div class="card card-violet">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
        <span class="pill pill-violet">🤖 AI Practice Question (${escapeHtml(p.source)})</span>
      </div>
      <h4 style="margin-bottom:10px;">${escapeHtml(q.prompt)}</h4>
      <div style="display:flex;flex-direction:column;gap:8px;">
        ${q.options.map((opt, idx) => {
          let cls = "quiz-option";
          if (p.answered !== undefined) {
            if (idx === q.correct_index) cls += " correct";
            else if (idx === p.answered) cls += " wrong";
          }
          return `<button class="${cls}" ${p.answered !== undefined ? "disabled" : ""} data-ai-prac-opt="${idx}">${escapeHtml(opt)}</button>`;
        }).join("")}
      </div>
      ${p.answered !== undefined ? `<p style="margin-top:10px;color:var(--emerald);font-size:0.9rem;">${escapeHtml(q.explanation)}</p>` : ""}
    </div>
  `;
}

const C_SNIPPETS = ["#include <stdio.h>", "int ", "float ", "char ", "printf(\"%d\\n\", );", "for (int i = 0; i < n; i++) {\n}", "if () {\n}", "struct ", "*", "&", ";"];

function renderEditorPanel(title, subtitle, code, buttonsHtml) {
  return `
    <div class="card card-cyan">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:10px;">
        <div>
          <h3>${escapeHtml(title)}</h3>
          <p class="subtitle" style="font-size:0.84rem;">${escapeHtml(subtitle)}</p>
        </div>
        ${state.route === "challenge" ? `<span class="pill pill-gold">⏱️ <span id="challenge-timer">${state.challengeSecondsLeft}s</span></span>` : ""}
      </div>

      <div class="code-toolbar">
        ${C_SNIPPETS.map((snip) => `<button type="button" class="chip-btn" data-insert-code="${escapeHtml(snip)}">${escapeHtml(snip.replace(/\n/g, " "))}</button>`).join("")}
      </div>

      <textarea id="c-code-editor" class="code-editor" spellcheck="false">${escapeHtml(code)}</textarea>

      <div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:12px;">
        ${buttonsHtml}
      </div>

      ${state.consoleOutput ? `
        <div class="console-box ${state.consoleOutput.ok ? "console-ok" : "console-err"}" style="margin-top:14px;">
          ${escapeHtml(state.consoleOutput.text)}
        </div>
      ` : ""}

      ${state.aiReply ? `
        <div class="console-box" style="margin-top:12px;border-color:var(--violet);color:var(--text-primary);">
          🤖 <strong>Bit-Spark AI:</strong>\n${escapeHtml(state.aiReply)}
        </div>
      ` : ""}
    </div>
  `;
}

function renderChallengeView() {
  const lvl = getLevelSpec(state.selectedLevel);
  return `
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
      <div>
        <span class="pill pill-emerald">CODING MISSION • LV.${lvl.level_number}</span>
        <h1 class="page-title" style="margin-top:6px;">${escapeHtml(lvl.mission.title)}</h1>
      </div>
      <div style="display:flex;gap:8px;">
        <button class="btn btn-sm btn-outline" data-lesson-level="${lvl.level_number}">📖 Lesson</button>
        <button class="btn btn-sm btn-outline" data-nav="worlds">← Worlds</button>
      </div>
    </div>

    <div class="card card-violet">
      <p><strong>Mission Briefing:</strong> ${escapeHtml(lvl.mission.briefing)}</p>
      <p class="subtitle" style="margin-top:6px;">Reward: <strong>+${lvl.xp_reward} XP</strong> &amp; <strong>+${lvl.coin_reward} Coins</strong></p>
    </div>

    ${renderEditorPanel(
      "C Sandbox Terminal",
      "Executed securely by the CodeQuest C Sandbox Engine",
      state.editorCode,
      `
        <button id="run-c-btn" class="btn btn-outline">▶ Run C Code</button>
        <button id="submit-mission-btn" class="btn btn-emerald">✓ Submit &amp; Verify Mission</button>
        <button id="ai-hint-btn" class="btn btn-secondary">🤖 AI Hint</button>
        ${state.consoleOutput && !state.consoleOutput.ok ? `<button id="ai-err-btn" class="btn btn-gold">🔍 Explain Error Simply</button>` : ""}
        <button id="reset-starter-btn" class="btn btn-outline btn-sm">Reset Starter</button>
      `
    )}
  `;
}

function renderCodingLabView() {
  return `
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
      <div>
        <h1 class="page-title">C Programming Sandbox Lab</h1>
        <p class="subtitle">Experiment freely with C variables, loops, arrays, functions, pointers &amp; structs.</p>
      </div>
    </div>
    <div class="card">
      <h4 style="margin-bottom:10px;">Sample C Exercises</h4>
      <div style="display:flex;flex-wrap:wrap;gap:8px;">
        ${state.curriculum.sample_exercises.map((s) => `
          <button class="btn btn-sm btn-outline" data-load-sample="${s.id}">${escapeHtml(s.title)}</button>
        `).join("")}
      </div>
    </div>
    ${renderEditorPanel(
      "Free C Playground",
      "Write any C program using #include <stdio.h> and int main()",
      state.editorCode,
      `
        <button id="run-c-btn" class="btn btn-primary">▶ Compile &amp; Run C</button>
        <button id="ai-hint-btn" class="btn btn-secondary">🤖 Explain This Concept</button>
        ${state.consoleOutput && !state.consoleOutput.ok ? `<button id="ai-err-btn" class="btn btn-gold">🔍 Explain Error Simply</button>` : ""}
      `
    )}
  `;
}

function renderDailyChallengeView() {
  const d = state.dailyChallenge;
  if (!d) return `<div class="card">Loading daily challenge...</div>`;
  return `
    <div class="card card-gold">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
        <div>
          <span class="pill pill-gold">🔥 DAILY CHALLENGE • ${escapeHtml(d.day_key)}</span>
          <h1 class="page-title" style="margin-top:8px;">${escapeHtml(d.title)}</h1>
          <p class="subtitle" style="margin-top:4px;">${escapeHtml(d.description)}</p>
        </div>
        <div style="text-align:right;">
          <div class="pill pill-emerald">+${d.xp_reward} XP &amp; +${d.coin_reward} Coins</div>
          ${d.claimed ? `<div style="color:var(--emerald);font-weight:700;margin-top:6px;">✓ Completed Today</div>` : ""}
        </div>
      </div>
    </div>
    ${renderEditorPanel(
      "Daily C Challenge Editor",
      `Hint: ${d.hint}`,
      state.editorCode,
      `
        <button id="run-c-btn" class="btn btn-outline">▶ Test C Code</button>
        <button id="submit-daily-btn" class="btn btn-gold" ${d.claimed ? "disabled" : ""}>${d.claimed ? "Already Claimed Today" : "⚡ Submit Daily Challenge"}</button>
        ${state.consoleOutput && !state.consoleOutput.ok ? `<button id="ai-err-btn" class="btn btn-secondary">🔍 Explain Error Simply</button>` : ""}
      `
    )}
  `;
}

function renderRewardsView() {
  const u = state.user;
  return `
    <div>
      <h1 class="page-title">Rewards &amp; Cyra-C Armory</h1>
      <p class="subtitle">Unlock and equip Character Design Option C armor skins with earned coins.</p>
    </div>
    <div class="grid-auto">
      ${state.curriculum.shop_items.map((item) => {
        const owned = state.shopUnlocks.includes(item.id);
        const equipped = u.active_skin_id === item.id;
        return `
          <div class="card" style="border-color:${item.primary_hex};display:flex;flex-direction:column;justify-content:space-between;gap:14px;">
            <div style="display:flex;align-items:center;gap:14px;">
              ${renderCharacterC(84, equipped ? "celebrate" : "idle", item.id, false)}
              <div>
                <h3 style="color:${item.primary_hex};">${escapeHtml(item.name)}</h3>
                <p class="subtitle" style="font-size:0.84rem;">${escapeHtml(item.description)}</p>
                <div style="margin-top:6px;font-weight:700;font-size:0.85rem;color:${equipped ? "var(--emerald)" : "var(--gold)"};">
                  ${equipped ? "EQUIPPED" : owned ? "OWNED" : `${item.cost_coins} Coins`}
                </div>
              </div>
            </div>
            <button class="btn ${equipped ? "btn-outline" : owned ? "btn-emerald" : "btn-gold"}" ${equipped ? "disabled" : ""} data-skin-id="${item.id}">
              ${equipped ? "Active Armor" : owned ? "Equip Armor" : `Unlock (${item.cost_coins} Coins)`}
            </button>
          </div>
        `;
      }).join("")}
    </div>
  `;
}

function renderAchievementsView() {
  const map = Object.fromEntries(state.achievements.map((a) => [a.achievement_id, a]));
  const unlockedCount = state.achievements.filter((a) => a.unlocked).length;
  return `
    <div>
      <h1 class="page-title">Badges &amp; Achievements</h1>
      <p class="subtitle">${unlockedCount} of ${state.curriculum.achievements.length} Badges Unlocked</p>
    </div>
    <div class="grid-auto">
      ${state.curriculum.achievements.map((spec) => {
        const st = map[spec.id] || { unlocked: false, progress: 0, target: spec.target };
        const pct = Math.min(100, Math.round(((st.progress || 0) / spec.target) * 100));
        return `
          <div class="card ${st.unlocked ? "card-emerald" : ""}">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
              <span class="pill ${st.unlocked ? "pill-emerald" : ""}">${st.unlocked ? "🏅 UNLOCKED" : "In Progress"}</span>
              <span style="color:var(--gold);font-weight:700;font-size:0.84rem;">+${spec.bonus_coins} Coins</span>
            </div>
            <h3>${escapeHtml(spec.title)}</h3>
            <p class="subtitle" style="font-size:0.85rem;margin:6px 0 12px;">${escapeHtml(spec.description)}</p>
            <div class="progress-track"><div class="progress-fill" style="width:${st.unlocked ? 100 : pct}%"></div></div>
            <div style="font-size:0.78rem;color:var(--text-muted);margin-top:6px;">${st.unlocked ? spec.target : st.progress} / ${spec.target}</div>
          </div>
        `;
      }).join("")}
    </div>
  `;
}

function renderLeaderboardView() {
  const u = state.user;
  return `
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
      <div>
        <h1 class="page-title">Global Ranger Leaderboard</h1>
        <p class="subtitle">Live shared rankings across Web &amp; Android students.</p>
      </div>
      <button id="refresh-lb-btn" class="btn btn-sm btn-outline">↻ Refresh</button>
    </div>
    <div class="card" style="display:flex;flex-direction:column;gap:10px;">
      ${state.leaderboard.length === 0 ? `<p class="subtitle">No players yet.</p>` : state.leaderboard.map((row, idx) => `
        <div class="lb-row ${row.username === u.username ? "me" : ""}">
          <div style="display:flex;align-items:center;gap:14px;">
            <span class="pill ${idx === 0 ? "pill-gold" : idx === 1 ? "pill-cyan" : "pill-violet"}">#${idx + 1}</span>
            <div>
              <strong>${escapeHtml(row.username)} ${row.username === u.username ? "(You)" : ""}</strong>
              <div style="font-size:0.78rem;color:var(--text-secondary);">Level ${row.current_level}/10 • ${row.badges} Badges • 🔥 ${row.streak_days || 1}d</div>
            </div>
          </div>
          <div style="font-family:'Orbitron',sans-serif;font-weight:800;color:var(--emerald);">${row.xp} XP</div>
        </div>
      `).join("")}
    </div>
  `;
}

function renderProgressAndHistoryView() {
  const maxXp = Math.max(100, ...state.dailyActivity.map((d) => d.xp_earned));
  const recentDays = [...state.dailyActivity].slice(0, 7).reverse();

  return `
    <div>
      <h1 class="page-title">Learning Progress &amp; History</h1>
      <p class="subtitle">Track your C programming mastery, daily XP activity, and chronological quest log.</p>
    </div>

    <div class="grid-2">
      <div class="card card-cyan">
        <h3>Recent Daily XP Activity</h3>
        <div style="display:flex;align-items:flex-end;gap:12px;height:170px;margin-top:16px;padding-top:16px;border-bottom:1px solid var(--border-glow);">
          ${recentDays.length === 0 ? `<p class="subtitle">Complete missions to record daily XP!</p>` : recentDays.map((d) => {
            const h = Math.max(10, Math.round((d.xp_earned / maxXp) * 120));
            return `
              <div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:6px;">
                <span style="font-size:0.75rem;color:var(--emerald);font-weight:700;">${d.xp_earned}</span>
                <div style="width:100%;max-width:36px;height:${h}px;background:linear-gradient(180deg,var(--cyan),var(--violet));border-radius:8px 8px 0 0;"></div>
                <span style="font-size:0.7rem;color:var(--text-muted);">${escapeHtml(d.day_key.slice(5))}</span>
              </div>
            `;
          }).join("")}
        </div>
      </div>

      <div class="card">
        <h3>C Module Mastery</h3>
        <div style="display:flex;flex-direction:column;gap:8px;margin-top:12px;max-height:220px;overflow-y:auto;">
          ${state.curriculum.levels.map((l) => {
            const p = getProgressFor(l.level_number);
            return `
              <div style="display:flex;justify-content:space-between;align-items:center;font-size:0.86rem;padding:6px 10px;border-radius:8px;background:rgba(13,20,44,0.7);">
                <span>Lv.${l.level_number} ${escapeHtml(l.title)}</span>
                <span style="color:${p.completed ? "var(--emerald)" : p.unlocked ? "var(--cyan)" : "var(--text-muted)"};font-weight:700;">
                  ${p.completed ? `✓ ${p.stars}★` : p.unlocked ? "Unlocked" : "Locked"}
                </span>
              </div>
            `;
          }).join("")}
        </div>
      </div>
    </div>

    <div class="card">
      <h3 style="margin-bottom:12px;">Progress History Log</h3>
      <div style="display:flex;flex-direction:column;gap:8px;">
        ${state.history.length === 0 ? `<p class="subtitle">No activity recorded yet.</p>` : state.history.map((h) => `
          <div class="lb-row">
            <div>
              <strong>${escapeHtml(h.title)}</strong>
              <div style="font-size:0.78rem;color:var(--text-secondary);">${escapeHtml(h.details)} • ${new Date(h.created_at).toLocaleString()}</div>
            </div>
            <div style="display:flex;gap:8px;">
              ${h.xp_delta ? `<span class="pill pill-emerald">+${h.xp_delta} XP</span>` : ""}
              ${h.coins_delta ? `<span class="pill pill-gold">${h.coins_delta > 0 ? "+" : ""}${h.coins_delta} Coins</span>` : ""}
            </div>
          </div>
        `).join("")}
      </div>
    </div>
  `;
}

function renderStoryAndCharacterView() {
  return `
    <div class="card card-cyan" style="display:flex;flex-wrap:wrap;gap:24px;align-items:center;">
      ${renderCharacterC(150, "celebrate", state.user.active_skin_id, true)}
      <div style="flex:1;min-width:260px;">
        <span class="pill pill-cyan">CHARACTER DESIGN OPTION C</span>
        <h1 class="page-title" style="margin-top:8px;">Cyra-C &amp; Bit-Spark</h1>
        <p class="subtitle" style="margin-top:8px;">
          Cyra-C is the Cyber-Arcane Ranger equipped with a glowing adaptive visor, rune cloak, and core chest sigil.
          Alongside orbiting drone <strong>Bit-Spark</strong>, Cyra-C travels across Synthetica's 5 digital worlds repairing Null-Blight corruption using real C programs.
        </p>
      </div>
    </div>
    <div class="grid-auto">
      ${state.curriculum.worlds.map((w) => `
        <div class="card" style="border-color:${w.primary_hex}77;">
          <span class="pill" style="color:${w.primary_hex};border-color:${w.primary_hex};">World ${w.world_id}</span>
          <h3 style="margin:8px 0 4px;">${escapeHtml(w.name)}</h3>
          <p class="subtitle">${escapeHtml(w.story_summary)}</p>
        </div>
      `).join("")}
    </div>
  `;
}

function renderProfileView() {
  const u = state.user;
  const completed = state.levelProgress.filter((p) => p.completed).length;
  const badges = state.achievements.filter((a) => a.unlocked).length;
  return `
    <h1 class="page-title">Student Ranger Profile</h1>
    <div class="grid-2">
      <div class="card card-cyan">
        <div style="display:flex;align-items:center;gap:16px;margin-bottom:16px;">
          ${renderCharacterC(96, "idle", u.active_skin_id, true)}
          <div>
            <h2>${escapeHtml(u.username)}</h2>
            <p class="subtitle">${escapeHtml(u.email)}</p>
            <div style="margin-top:8px;display:flex;gap:8px;flex-wrap:wrap;">
              <span class="pill pill-emerald">${completed}/10 Levels</span>
              <span class="pill pill-gold">${badges} Badges</span>
            </div>
          </div>
        </div>
        <form id="profile-form" style="display:flex;flex-direction:column;gap:12px;">
          <div class="form-group">
            <label class="form-label">Display Name</label>
            <input class="input" name="username" value="${escapeHtml(u.username)}" minlength="3" required />
          </div>
          <div class="form-group">
            <label class="form-label">Visor Style</label>
            <select name="avatar_style">
              <option value="VISOR_CYAN" ${u.avatar_style === "VISOR_CYAN" ? "selected" : ""}>Cyber Cyan</option>
              <option value="VISOR_EMERALD" ${u.avatar_style === "VISOR_EMERALD" ? "selected" : ""}>Emerald Pulse</option>
              <option value="VISOR_GOLD" ${u.avatar_style === "VISOR_GOLD" ? "selected" : ""}>Solar Gold</option>
            </select>
          </div>
          <button class="btn btn-primary" type="submit">Save Profile Changes</button>
        </form>
      </div>
      <div class="card">
        <h3>Cross-Platform Sync Active</h3>
        <p class="subtitle" style="margin:8px 0 14px;">
          Your account, XP (${u.xp}), Coins (${u.coins}), C Level Progress, Daily Streak (${u.streak_days}d), and Armor Skins are stored on the shared CodeQuest backend database. Log in on the Android mobile app with <strong>${escapeHtml(u.username)}</strong> to continue seamlessly!
        </p>
        <button class="btn btn-outline" data-nav="rewards">Customize Cyra-C Armor</button>
      </div>
    </div>
  `;
}

function renderSettingsView() {
  const u = state.user;
  return `
    <h1 class="page-title">Game &amp; Learning Settings</h1>
    <div class="card" style="max-width:640px;">
      <form id="settings-form" style="display:flex;flex-direction:column;gap:14px;">
        <div class="form-group">
          <label class="form-label">Difficulty Mode</label>
          <select name="difficulty_mode">
            <option value="ADAPTIVE" ${u.difficulty_mode === "ADAPTIVE" ? "selected" : ""}>Adaptive (Recommended)</option>
            <option value="GUIDED" ${u.difficulty_mode === "GUIDED" ? "selected" : ""}>Guided Explorer</option>
            <option value="HARDCORE" ${u.difficulty_mode === "HARDCORE" ? "selected" : ""}>Citadel Hardcore</option>
          </select>
        </div>
        <label style="display:flex;align-items:center;gap:10px;cursor:pointer;">
          <input type="checkbox" name="sound_enabled" ${u.sound_enabled ? "checked" : ""} />
          <span>Enable Game Sound Effects &amp; Feedback</span>
        </label>
        <button class="btn btn-primary" type="submit">Save Preferences</button>
      </form>
      <div style="margin-top:20px;padding-top:16px;border-top:1px solid var(--border-glow);">
        <h4 style="color:var(--crimson);margin-bottom:8px;">Danger Zone</h4>
        <button id="reset-progress-btn" class="btn btn-danger btn-sm">Reset All Campaign Progress</button>
      </div>
    </div>
  `;
}

function renderHelpView() {
  return `
    <h1 class="page-title">C Language Cheat Sheet &amp; Support</h1>
    <div class="grid-auto">
      ${state.curriculum.cheat_sheet.map((c) => `
        <div class="card" style="padding:14px;">
          <strong style="color:var(--cyan);">${escapeHtml(c.title)}</strong>
          <pre class="code-block" style="margin-top:8px;">${escapeHtml(c.code)}</pre>
        </div>
      `).join("")}
    </div>
    <div class="card card-violet">
      <h3 style="margin-bottom:10px;">Submit Support or Feedback Ticket</h3>
      <form id="support-form" style="display:flex;flex-direction:column;gap:10px;">
        <select name="category">
          <option value="Gameplay">Gameplay &amp; Missions</option>
          <option value="C Compiler">C Sandbox / Code Issue</option>
          <option value="Account">Account &amp; Sync</option>
        </select>
        <input class="input" name="subject" placeholder="Subject" required />
        <textarea class="input" name="message" rows="3" placeholder="Describe your question or bug..." required></textarea>
        <button class="btn btn-secondary" type="submit">Send Support Ticket</button>
      </form>
      ${state.supportTickets.length > 0 ? `
        <div style="margin-top:14px;">
          <h4>Your Recent Tickets</h4>
          ${state.supportTickets.map((t) => `<div style="font-size:0.84rem;color:var(--text-secondary);margin-top:6px;">• [${escapeHtml(t.category)}] ${escapeHtml(t.subject)} — <em>${escapeHtml(t.status)}</em></div>`).join("")}
        </div>
      ` : ""}
    </div>
  `;
}

function renderRewardModal() {
  const m = state.rewardModal;
  if (!m) return "";
  return `
    <div class="modal-backdrop">
      <div class="card card-emerald modal-card" style="text-align:center;">
        ${renderCharacterC(130, "celebrate", state.user.active_skin_id, true)}
        <h1 class="page-title" style="color:var(--emerald);margin-top:10px;">${escapeHtml(m.title)}</h1>
        <p class="subtitle" style="margin:8px 0 16px;">${escapeHtml(m.subtitle)}</p>
        <div style="display:flex;justify-content:center;gap:12px;margin-bottom:16px;flex-wrap:wrap;">
          <span class="pill pill-emerald">+${m.xp} XP</span>
          <span class="pill pill-gold">+${m.coins} Coins</span>
          ${m.stars ? `<span class="pill pill-cyan">${"★".repeat(m.stars)}</span>` : ""}
        </div>
        ${m.badges?.length ? `<p style="color:var(--gold);font-weight:700;margin-bottom:12px;">🏅 Unlocked Badges: ${escapeHtml(m.badges.join(", "))}</p>` : ""}
        <div style="display:flex;justify-content:center;gap:10px;flex-wrap:wrap;">
          <button id="close-reward-modal" class="btn btn-primary">Continue Quest</button>
        </div>
      </div>
    </div>
  `;
}

// ---------------- Render & Event Binding ----------------

function render() {
  const app = document.getElementById("app");
  if (!state.curriculum) {
    app.innerHTML = `<div class="auth-page"><div class="card card-cyan">Loading CodeQuest Odyssey...</div></div>`;
    return;
  }
  if (!state.user) {
    app.innerHTML = renderAuthView();
    bindEvents();
    return;
  }

  let body = "";
  switch (state.route) {
    case "worlds": body = renderWorldsAndLevels(); break;
    case "lesson": body = renderLessonView(); break;
    case "game": body = renderGameView(); break;
    case "quiz": body = renderQuizView(); break;
    case "challenge": body = renderChallengeView(); break;
    case "lab": body = renderCodingLabView(); break;
    case "daily": body = renderDailyChallengeView(); break;
    case "rewards": body = renderRewardsView(); break;
    case "achievements": body = renderAchievementsView(); break;
    case "leaderboard": body = renderLeaderboardView(); break;
    case "progress": body = renderProgressAndHistoryView(); break;
    case "story": body = renderStoryAndCharacterView(); break;
    case "profile": body = renderProfileView(); break;
    case "settings": body = renderSettingsView(); break;
    case "help": body = renderHelpView(); break;
    default: body = renderDashboard();
  }

  app.innerHTML = renderShell(body) + renderRewardModal();
  bindEvents();
}

async function moveGridPlayer(dx, dy) {
  const gs = state.gridState;
  if (!gs) return;
  const lvl = getLevelSpec(gs.levelNum);
  const g = lvl.grid;
  const nx = gs.player.x + dx;
  const ny = gs.player.y + dy;
  if (nx < 0 || nx >= g.width || ny < 0 || ny >= g.height) return;

  const key = `${nx},${ny}`;
  if (g.walls.some((w) => `${w.x},${w.y}` === key)) {
    gs.mood = "alert";
    gs.dialogue = "Firewall wall! Navigate around blocked tiles.";
    render();
    return;
  }
  gs.player = { x: nx, y: ny };
  gs.mood = "idle";

  const isBug = g.corrupted_nodes.some((b) => `${b.x},${b.y}` === key) && !gs.fixed.some((b) => `${b.x},${b.y}` === key);
  const isCoin = g.coin_nodes.some((c) => `${c.x},${c.y}` === key) && !gs.coins.some((c) => `${c.x},${c.y}` === key);

  if (isCoin) {
    gs.coins.push({ x: nx, y: ny });
    gs.dialogue = "Collected +15 Bonus Coins!";
    const prog = await apiFetch("/api/progress/interactive", {
      method: "POST",
      body: JSON.stringify({ level_number: gs.levelNum, nodes_fixed: gs.fixed.length, bonus_coins: 15 }),
    }).catch(() => null);
    if (prog) applyProgressPayload(prog);
  } else if (isBug) {
    gs.fixed.push({ x: nx, y: ny });
    gs.mood = "celebrate";
    gs.dialogue = `Patched corrupted node (${gs.fixed.length}/${g.corrupted_nodes.length})! +10 Coins.`;
    const prog = await apiFetch("/api/progress/interactive", {
      method: "POST",
      body: JSON.stringify({ level_number: gs.levelNum, nodes_fixed: gs.fixed.length, bonus_coins: 10 }),
    }).catch(() => null);
    if (prog) applyProgressPayload(prog);
  } else if (nx === g.npc_pos.x && ny === g.npc_pos.y) {
    gs.dialogue = `${g.npc_name}: "${g.npc_line}"`;
  } else if (nx === g.terminal_pos.x && ny === g.terminal_pos.y) {
    if (gs.fixed.length >= g.corrupted_nodes.length) {
      gs.mood = "celebrate";
      gs.dialogue = "Terminal Unlocked! Click 'Step 2: Launch C Coding Terminal' to solve the mission!";
    } else {
      gs.mood = "alert";
      gs.dialogue = `Terminal locked! Clear all ${g.corrupted_nodes.length} red Bug Nodes first.`;
    }
  }
  render();
}

function bindEvents() {
    const bitsparkForm = document.getElementById("bitspark-chat-form");
  if (bitsparkForm) {
    bitsparkForm.onsubmit = async (e) => {
      e.preventDefault();
      const input = document.getElementById("bitspark-chat-input");
      const messages = document.getElementById("bitspark-messages");
      const question = input.value.trim();
      const code = document.getElementById("bitspark-chat-code")?.value.trim() || "";
      if (!question) return;

      messages.innerHTML += `<p><strong>You:</strong> ${escapeHtml(question)}</p>`;
      input.value = "";
      messages.innerHTML += `<p id="bitspark-loading">⚡ Bit-Spark is thinking...</p>`;

      try {
        const res = await apiFetch("/api/ai/chat", {
          method: "POST",
          body: JSON.stringify({ question, code }),
        });
        document.getElementById("bitspark-loading")?.remove();
        messages.innerHTML += `<p><strong>Bit-Spark AI:</strong> ${escapeHtml(res.reply)}</p>`;
      } catch (err) {
        document.getElementById("bitspark-loading")?.remove();
        messages.innerHTML += `<p>Sorry, AI is temporarily unavailable.</p>`;
      }
      messages.scrollTop = messages.scrollHeight;
    };
  }  
  document.querySelectorAll("[data-auth-mode]").forEach((btn) => {
    btn.onclick = () => { state.authMode = btn.dataset.authMode; render(); };
  });

  const loginForm = document.getElementById("login-form");
  if (loginForm) {
    loginForm.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(loginForm);
      try {
        const res = await apiFetch("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({ identifier: fd.get("identifier"), password: fd.get("password") }),
        });
        state.token = res.token;
        state.user = res.user;
        localStorage.setItem("cq_token", res.token);
        await refreshDynamicData();
        showToast(`Welcome back, ${res.user.username}!`, "success");
        navigate("dashboard");
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  }

  const regForm = document.getElementById("register-form");
  if (regForm) {
  regForm.onsubmit = async (e) => {
    e.preventDefault();

    const fd = new FormData(regForm);
    const password = fd.get("password");
    const confirmPassword = fd.get("confirm_password");

    if (password !== confirmPassword) {
      showToast("Passwords do not match!", "error");
      return;
    }

    try {
      const res = await apiFetch("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({
          username: fd.get("username"),
          email: fd.get("email"),
          password: password,
          avatar_style: fd.get("avatar_style"),
        }),
      });

      state.authMode = "login";
      render();
      showToast("Account created! Please login.", "success");

    } catch (err) {
      showToast(err.message, "error");
    }
  };
}
  const forgotForm = document.getElementById("forgot-form");
  if (forgotForm) {
    forgotForm.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(forgotForm);
      try {
        const res = await apiFetch("/api/auth/reset-password", {
          method: "POST",
          body: JSON.stringify({ identifier: fd.get("identifier"), new_password: fd.get("new_password") }),
        });
        showToast(res.message, "success");
        state.authMode = "login";
        render();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  }

  const guestBtn = document.getElementById("guest-btn");
  if (guestBtn) {
    guestBtn.onclick = async () => {
      try {
        const res = await apiFetch("/api/auth/guest", { method: "POST", body: "{}" });
        state.token = res.token;
        state.user = res.user;
        localStorage.setItem("cq_token", res.token);
        await refreshDynamicData();
        showToast(`Signed in as ${res.user.username}`, "success");
        navigate("story");
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  }

  document.getElementById("menu-toggle")?.addEventListener("click", () => {
    state.mobileMenuOpen = !state.mobileMenuOpen;
    render();
  });

  document.getElementById("logout-btn")?.addEventListener("click", async () => {
    await apiFetch("/api/auth/logout", { method: "POST", body: "{}" }).catch(() => {});
    state.token = "";
    state.user = null;
    localStorage.removeItem("cq_token");
    render();
  });

  document.querySelectorAll("[data-nav]").forEach((btn) => {
    btn.onclick = () => navigate(btn.dataset.nav);
  });
  document.querySelectorAll("[data-play-level]").forEach((btn) => {
    btn.onclick = () => navigate("game", { level: Number(btn.dataset.playLevel) });
  });
  document.querySelectorAll("[data-open-world]").forEach((btn) => {
    btn.onclick = () => navigate("worlds", { worldId: Number(btn.dataset.openWorld) });
  });
  document.querySelectorAll("[data-lesson-level]").forEach((btn) => {
    btn.onclick = () => navigate("lesson", { level: Number(btn.dataset.lessonLevel) });
  });
  document.querySelectorAll("[data-game-level]").forEach((btn) => {
    btn.onclick = () => navigate("game", { level: Number(btn.dataset.gameLevel) });
  });
  document.querySelectorAll("[data-quiz-level]").forEach((btn) => {
    btn.onclick = () => navigate("quiz", { level: Number(btn.dataset.quizLevel) });
  });
  document.querySelectorAll("[data-challenge-level]").forEach((btn) => {
    btn.onclick = () => navigate("challenge", { level: Number(btn.dataset.challengeLevel) });
  });

  document.querySelectorAll("[data-rec-type]").forEach((btn) => {
    btn.onclick = () => {
      const t = btn.dataset.recType;
      const lvl = Number(btn.dataset.recLevel || 1);
      if (t === "DAILY_CHALLENGE") navigate("daily");
      else if (t === "QUIZ") navigate("quiz", { level: lvl });
      else if (t === "SANDBOX") navigate("lab");
      else if (t === "REVIEW") navigate("lesson", { level: lvl });
      else navigate("challenge", { level: lvl });
    };
  });

  // Grid Controls
  document.querySelectorAll("[data-move]").forEach((btn) => {
    btn.onclick = () => {
      const [dx, dy] = btn.dataset.move.split(",").map(Number);
      moveGridPlayer(dx, dy);
    };
  });
  document.getElementById("reset-grid-btn")?.addEventListener("click", () => {
    initGridForLevel(state.selectedLevel);
    render();
  });

  // Lesson Example & AI Explain
  document.getElementById("try-example-btn")?.addEventListener("click", () => {
    const lvl = getLevelSpec(state.selectedLevel);
    navigate("lab", { prefillCode: lvl.lesson_code_example });
  });
  document.getElementById("ai-explain-btn")?.addEventListener("click", async () => {
    try {
      const q = document.getElementById("ai-concept-q")?.value || "";
      const lvl = getLevelSpec(state.selectedLevel);
      const res = await apiFetch("/api/ai/explain", {
        method: "POST",
        body: JSON.stringify({ level_number: lvl.level_number, topic: lvl.title, question: q }),
      });
      state.aiReply = res.explanation;
      render();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Quiz handlers
  document.querySelectorAll("[data-quiz-opt]").forEach((btn) => {
    btn.onclick = () => { state.quizState.selected = Number(btn.dataset.quizOpt); render(); };
  });
  document.getElementById("quiz-check-btn")?.addEventListener("click", () => {
    const qs = state.quizState;
    const q = qs.questions[qs.index];
    qs.checked = true;
    if (qs.selected === q.correct_index) qs.correctCount++;
    render();
  });
  document.getElementById("quiz-next-btn")?.addEventListener("click", async () => {
    const qs = state.quizState;
    if (qs.index + 1 < qs.questions.length) {
      qs.index++;
      qs.selected = null;
      qs.checked = false;
      render();
    } else {
      qs.finished = true;
      const pct = Math.round((qs.correctCount / qs.questions.length) * 100);
      const prog = await apiFetch("/api/progress/quiz", {
        method: "POST",
        body: JSON.stringify({ level_number: qs.levelNum, score_percent: pct }),
      }).catch(() => null);
      if (prog) applyProgressPayload(prog);
      if (pct >= 50) launchConfetti();
      render();
    }
  });

  document.getElementById("ai-practice-btn")?.addEventListener("click", async () => {
    try {
      const res = await apiFetch("/api/ai/practice", {
        method: "POST",
        body: JSON.stringify({ level_number: state.selectedLevel }),
      });
      state.aiPractice = res;
      render();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
  document.querySelectorAll("[data-ai-prac-opt]").forEach((btn) => {
    btn.onclick = () => { state.aiPractice.answered = Number(btn.dataset.aiPracOpt); render(); };
  });

  // Code Editor handlers
  const editor = document.getElementById("c-code-editor");
  if (editor) {
    editor.oninput = () => { state.editorCode = editor.value; };
  }
  document.querySelectorAll("[data-insert-code]").forEach((btn) => {
    btn.onclick = () => {
      const ta = document.getElementById("c-code-editor");
      if (!ta) return;
      const snip = btn.dataset.insertCode;
      const start = ta.selectionStart;
      const end = ta.selectionEnd;
      state.editorCode = ta.value.slice(0, start) + snip + ta.value.slice(end);
      ta.value = state.editorCode;
      ta.focus();
    };
  });

  document.querySelectorAll("[data-load-sample]").forEach((btn) => {
    btn.onclick = () => {
      const s = state.curriculum.sample_exercises.find((x) => x.id === btn.dataset.loadSample);
      if (s) {
        state.editorCode = s.starter_code;
        state.consoleOutput = null;
        render();
      }
    };
  });

  document.getElementById("reset-starter-btn")?.addEventListener("click", () => {
    state.editorCode = getLevelSpec(state.selectedLevel).mission.starter_code;
    state.consoleOutput = null;
    state.aiReply = null;
    render();
  });

  document.getElementById("run-c-btn")?.addEventListener("click", async () => {
    try {
      const res = await apiFetch("/api/code/run", {
        method: "POST",
        body: JSON.stringify({ code: state.editorCode }),
      });
      state.consoleOutput = {
        ok: res.success,
        errorMessage: res.error_message,
        errorLine: res.error_line,
        text: res.success
          ? (res.raw_output || "(Program finished with exit code 0 and no output)")
          : res.error_message,
      };
      render();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("submit-mission-btn")?.addEventListener("click", async () => {
    const lvl = getLevelSpec(state.selectedLevel);
    try {
      const stars = state.challengeSecondsLeft >= 60 ? 3 : state.challengeSecondsLeft >= 25 ? 2 : 1;
      const bonusXp = state.challengeSecondsLeft >= 60 ? 25 : 0;
      const prog = await apiFetch("/api/progress/complete-level", {
        method: "POST",
        body: JSON.stringify({
          level_number: lvl.level_number,
          stars,
          bonus_xp: bonusXp,
          code: state.editorCode,
        }),
      });
      applyProgressPayload(prog);
      await refreshDynamicData();
      stopTimer();
      launchConfetti();
      state.rewardModal = {
        title: `Level ${lvl.level_number} Cleared!`,
        subtitle: lvl.story_epilogue,
        xp: prog.reward?.xp_earned || lvl.xp_reward,
        coins: prog.reward?.coins_earned || lvl.coin_reward,
        stars,
        badges: prog.reward?.unlocked_achievements || [],
      };
      render();
    } catch (err) {
      const val = err.data?.validation;
      state.consoleOutput = {
        ok: false,
        errorMessage: val?.execution?.error_message || err.message,
        errorLine: val?.execution?.error_line || 1,
        text: err.message,
      };
      showToast(err.message, "error");
      render();
    }
  });

  document.getElementById("submit-daily-btn")?.addEventListener("click", async () => {
    try {
      const prog = await apiFetch("/api/daily-challenge/submit", {
        method: "POST",
        body: JSON.stringify({ code: state.editorCode }),
      });
      applyProgressPayload(prog);
      await refreshDynamicData();
      launchConfetti();
      state.rewardModal = {
        title: "Daily Challenge Solved!",
        subtitle: "Your daily streak and C mastery increased!",
        xp: prog.daily_reward?.xp_earned || 80,
        coins: prog.daily_reward?.coins_earned || 90,
      };
      render();
    } catch (err) {
      state.consoleOutput = { ok: false, errorMessage: err.message, text: err.message };
      showToast(err.message, "error");
      render();
    }
  });

  document.getElementById("ai-hint-btn")?.addEventListener("click", async () => {
    try {
      const res = await apiFetch("/api/ai/hint", {
        method: "POST",
        body: JSON.stringify({
          level_number: state.selectedLevel,
          code: state.editorCode,
          error_message: state.consoleOutput?.ok ? "" : (state.consoleOutput?.errorMessage || ""),
        }),
      });
      state.aiReply = res.hint;
      render();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("ai-err-btn")?.addEventListener("click", async () => {
    try {
      const res = await apiFetch("/api/ai/explain-error", {
        method: "POST",
        body: JSON.stringify({
          code: state.editorCode,
          error_message: state.consoleOutput?.errorMessage || state.consoleOutput?.text || "",
          error_line: state.consoleOutput?.errorLine || 1,
        }),
      });
      state.aiReply = res.explanation;
      render();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Shop / Armory
  document.querySelectorAll("[data-skin-id]").forEach((btn) => {
    btn.onclick = async () => {
      try {
        const res = await apiFetch("/api/shop/equip-or-buy", {
          method: "POST",
          body: JSON.stringify({ item_id: btn.dataset.skinId }),
        });
        applyProgressPayload(res);
        showToast(res.message, "success");
        render();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  });

  // Leaderboard refresh
  document.getElementById("refresh-lb-btn")?.addEventListener("click", async () => {
    state.leaderboard = await apiFetch("/api/leaderboard");
    render();
  });

  // Profile Form
  const profileForm = document.getElementById("profile-form");
  if (profileForm) {
    profileForm.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(profileForm);
      try {
        const res = await apiFetch("/api/profile", {
          method: "PUT",
          body: JSON.stringify({ username: fd.get("username"), avatar_style: fd.get("avatar_style") }),
        });
        state.user = res.user;
        showToast("Profile updated!", "success");
        render();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  }

  // Settings Form
  const settingsForm = document.getElementById("settings-form");
  if (settingsForm) {
    settingsForm.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(settingsForm);
      try {
        const res = await apiFetch("/api/settings", {
          method: "PUT",
          body: JSON.stringify({
            difficulty_mode: fd.get("difficulty_mode"),
            sound_enabled: fd.get("sound_enabled") === "on",
          }),
        });
        state.user = res.user;
        showToast("Settings saved!", "success");
        render();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  }

  document.getElementById("reset-progress-btn")?.addEventListener("click", async () => {
    if (!confirm("Reset all campaign progress, XP, and badges back to Level 1?")) return;
    try {
      const prog = await apiFetch("/api/progress/reset", { method: "POST", body: "{}" });
      applyProgressPayload(prog);
      showToast("Progress reset to Level 1.", "info");
      navigate("dashboard");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Support Form
  const supportForm = document.getElementById("support-form");
  if (supportForm) {
    supportForm.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(supportForm);
      try {
        await apiFetch("/api/support", {
          method: "POST",
          body: JSON.stringify({
            category: fd.get("category"),
            subject: fd.get("subject"),
            message: fd.get("message"),
          }),
        });
        const list = await apiFetch("/api/support");
        state.supportTickets = list.tickets || [];
        showToast("Support ticket submitted!", "success");
        render();
      } catch (err) {
        showToast(err.message, "error");
      }
    };
  }

  document.getElementById("close-reward-modal")?.addEventListener("click", () => {
    state.rewardModal = null;
    navigate("worlds");
  });
}

// Keyboard controls for Adventure Grid
window.addEventListener("keydown", (e) => {
  if (state.route !== "game") return;
  if (["ArrowUp", "w", "W"].includes(e.key)) { e.preventDefault(); moveGridPlayer(0, -1); }
  if (["ArrowDown", "s", "S"].includes(e.key)) { e.preventDefault(); moveGridPlayer(0, 1); }
  if (["ArrowLeft", "a", "A"].includes(e.key)) { e.preventDefault(); moveGridPlayer(-1, 0); }
  if (["ArrowRight", "d", "D"].includes(e.key)) { e.preventDefault(); moveGridPlayer(1, 0); }
});

loadInitialData().then(render);
