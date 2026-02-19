/* ═══════════════════════════════════════════════════════════════
   HealthBridge — app.js
   Complete frontend application logic
═══════════════════════════════════════════════════════════════ */

"use strict";

// ── Config ────────────────────────────────────────────────────────────────────
const API_BASE = "http://localhost:8000";

// ── App State ─────────────────────────────────────────────────────────────────
const state = {
  currentScreen: "screen-home",
  prevScreen:    "screen-home",
  language:      "english",
  langCode:      "EN",
  langFlag:      "🇳🇬",

  // Checker
  questions:       [],
  currentQ:        0,
  answers:         [],
  patientAge:      null,
  patientGender:   "unknown",
  patientPregnant: false,

  // Results
  triageResult:    null,
  nearbyHospitals: [],

  // Voice
  isRecording:     false,
  recognition:     null,
  voiceTranscript: "",

  // Location
  userLat: null,
  userLon: null,

  // Map
  map:             null,
  mapReady:        false,
  userMarker:      null,

  // Analysis lock
  analysisInProgress: false,
};

// ── Embedded questions (fallback if API unreachable) ──────────────────────────
const DEFAULT_QUESTIONS = [
  {
    id: "q_info",
    type: "patient_info",
    text: "First, tell us a little about yourself"
  },
  {
    id: "q_main",
    type: "text",
    text: "What is your main health problem today?",
    placeholder: "e.g. I have fever and headache since yesterday"
  },
  {
    id: "q_duration",
    type: "choice",
    text: "How long have you had this problem?",
    options: ["Less than 1 day", "1–3 days", "4–7 days", "More than 1 week"]
  },
  {
    id: "q_fever",
    type: "choice",
    text: "Do you have fever (body feels very hot)?",
    options: ["Yes — very high fever", "Yes — mild fever", "No fever", "I am not sure"]
  },
  {
    id: "q_extra",
    type: "multi",
    text: "Do you also have any of these? (select all that apply)",
    options: [
      "Headache",
      "Vomiting or nausea",
      "Diarrhoea (loose stool)",
      "Body weakness",
      "Difficulty breathing",
      "Chest pain",
      "Skin rash",
      "None of these"
    ]
  },
  {
    id: "q_eating",
    type: "choice",
    text: "Can you eat food and drink water?",
    options: ["Yes, normally", "A little bit", "No — I cannot eat or drink"]
  },
  {
    id: "q_confirm",
    type: "confirm",
    text: "Ready to get your health guidance?"
  }
];

// ── Diseases for health info screen ──────────────────────────────────────────
const DISEASES = [
  { id: "malaria",    icon: "🦟", name: "Malaria" },
  { id: "typhoid",    icon: "🤒", name: "Typhoid" },
  { id: "influenza",  icon: "🤧", name: "Influenza (Flu)" },
  { id: "pregnancy",  icon: "🤰", name: "Pregnancy" },
  { id: "infections", icon: "🦠", name: "Infections" },
];

/* ═══════════════════════════════════════════════════════════════
   NAVIGATION
═══════════════════════════════════════════════════════════════ */
function goTo(screenId) {
  const prev = document.getElementById(state.currentScreen);
  const next = document.getElementById(screenId);
  if (!next) return;

  if (prev) prev.classList.remove("active");
  next.classList.add("active");

  state.prevScreen    = state.currentScreen;
  state.currentScreen = screenId;

  // Header back button visibility
  const backBtn = document.getElementById("back-btn");
  if (screenId === "screen-home") {
    backBtn.classList.remove("visible");
  } else {
    backBtn.classList.add("visible");
  }

  // Update bottom nav
  updateNav(screenId);

  // Init map lazily
  if (screenId === "screen-map" && !state.mapReady) initMap();

  window.scrollTo(0, 0);
}

function goHome() { goTo("screen-home"); }

function navigateBack() {
  // Block back navigation while AI analysis is running
  if (state.analysisInProgress) return;
  goTo(state.prevScreen || "screen-home");
}

function updateNav(screenId) {
  const navMap = {
    "screen-home":    "nav-home",
    "screen-checker": "nav-check",
    "screen-voice":   "nav-check",
    "screen-map":     "nav-map",
    "screen-info":    "nav-info",
    "screen-results": "nav-check",
  };
  document.querySelectorAll(".nav-item").forEach(el => el.classList.remove("active"));
  const activeId = navMap[screenId];
  if (activeId) document.getElementById(activeId)?.classList.add("active");
}

/* ═══════════════════════════════════════════════════════════════
   SYMPTOM CHECKER
═══════════════════════════════════════════════════════════════ */
async function startChecker() {
  state.currentQ        = 0;
  state.answers         = [];
  state.patientAge      = null;
  state.patientGender   = "unknown";
  state.patientPregnant = false;

  // Always use embedded questions for consistency
  state.questions = DEFAULT_QUESTIONS;

  goTo("screen-checker");
  renderQuestion();
}

function renderQuestion() {
  const total = state.questions.length;
  const idx   = state.currentQ;

  // Guard: if index is out of bounds, submit what we have
  if (idx >= total) {
    console.warn("[HealthBridge] Question index out of bounds, submitting answers");
    submitSymptoms();
    return;
  }

  const q = state.questions[idx];
  if (!q) {
    console.warn("[HealthBridge] Question undefined at index", idx);
    submitSymptoms();
    return;
  }

  const pct = Math.round(((idx + 1) / total) * 100);
  document.getElementById("prog-label").textContent = `Step ${idx + 1} of ${total}`;
  document.getElementById("prog-pct").textContent   = `${pct}%`;
  document.getElementById("progress-bar").style.width = `${pct}%`;

  const body = document.getElementById("checker-body");

  if (q.type === "patient_info") {
    body.innerHTML = `
      <div class="q-card">
        <div class="q-step">Step ${idx + 1}</div>
        <div class="q-text">${q.text}</div>
        <div class="info-form">
          <div class="info-field">
            <label>Age (optional)</label>
            <input type="number" id="f-age" placeholder="e.g. 35" min="1" max="120">
          </div>
          <div class="info-field">
            <label>Gender (optional)</label>
            <select id="f-gender">
              <option value="">Prefer not to say</option>
              <option value="female">Female</option>
              <option value="male">Male</option>
              <option value="other">Other</option>
            </select>
          </div>
          <div class="info-checkbox">
            <input type="checkbox" id="f-pregnant">
            <label for="f-pregnant">I am currently pregnant</label>
          </div>
        </div>
      </div>
      <button class="btn-primary" onclick="savePatientInfo()">Continue →</button>
    `;
    return;
  }

  if (q.type === "confirm") {
    body.innerHTML = `
      <div class="q-card">
        <div class="q-step">Almost Done!</div>
        <div class="q-text">${q.text}</div>
        <div style="background:var(--g-light);border-radius:var(--r-s);padding:14px;font-size:14px;color:var(--text-m);line-height:1.65;margin-bottom:4px;">
          Your ${state.answers.length} answers are ready for AI analysis.
          Your data is kept private and never shared without your consent.
        </div>
      </div>
      <div class="disclaimer-box" style="margin-bottom:14px;">
        ⚠️ This is health guidance only — not a medical diagnosis.
        Always visit a qualified doctor or health worker for proper treatment.
      </div>
      <button class="btn-primary" onclick="submitSymptoms()">🔍 Analyze My Symptoms</button>
      <div style="height:10px;"></div>
      ${idx > 0 ? `<button class="btn-secondary" onclick="prevQ()">← Edit Answers</button>` : ""}
    `;
    return;
  }

  if (q.type === "text") {
    body.innerHTML = `
      <div class="q-card">
        <div class="q-step">Question ${idx + 1} of ${total}</div>
        <div class="q-text">${q.text}</div>
        <textarea class="q-text-input" id="q-input" placeholder="${q.placeholder || ""}"></textarea>
      </div>
      <button class="btn-primary" onclick="saveText()">Continue →</button>
      ${idx > 1 ? `<div style="height:10px;"></div><button class="btn-secondary" onclick="prevQ()">← Back</button>` : ""}
    `;
    setTimeout(() => document.getElementById("q-input")?.focus(), 100);
    return;
  }

  if (q.type === "choice") {
    body.innerHTML = `
      <div class="q-card">
        <div class="q-step">Question ${idx + 1} of ${total}</div>
        <div class="q-text">${q.text}</div>
        <div class="q-options">
          ${q.options.map(opt => `
            <button class="q-option" onclick="saveChoice(this, '${esc(opt)}')">${opt}</button>
          `).join("")}
        </div>
      </div>
      ${idx > 1 ? `<button class="btn-secondary mt-12" onclick="prevQ()">← Back</button>` : ""}
    `;
    return;
  }

  if (q.type === "multi") {
    body.innerHTML = `
      <div class="q-card">
        <div class="q-step">Question ${idx + 1} of ${total}</div>
        <div class="q-text">${q.text}</div>
        <div class="q-options">
          ${q.options.map(opt => `
            <button class="q-option" onclick="toggleMulti(this)">${opt}</button>
          `).join("")}
        </div>
      </div>
      <button class="btn-primary mt-12" onclick="saveMulti()">Continue →</button>
      ${idx > 1 ? `<div style="height:10px;"></div><button class="btn-secondary" onclick="prevQ()">← Back</button>` : ""}
    `;
    return;
  }
}

function savePatientInfo() {
  state.patientAge      = parseInt(document.getElementById("f-age")?.value) || null;
  state.patientGender   = document.getElementById("f-gender")?.value || "unknown";
  state.patientPregnant = document.getElementById("f-pregnant")?.checked || false;
  nextQ("Patient profile recorded");
}

function saveChoice(btn, value) {
  document.querySelectorAll(".q-option").forEach(b => b.classList.remove("selected"));
  btn.classList.add("selected");
  setTimeout(() => nextQ(value), 280);
}

function toggleMulti(btn) {
  const noneOpt = "None of these";
  if (btn.textContent.trim() === noneOpt) {
    document.querySelectorAll(".q-option").forEach(b => b.classList.remove("selected"));
    btn.classList.add("selected");
    return;
  }
  document.querySelectorAll(".q-option").forEach(b => {
    if (b.textContent.trim() === noneOpt) b.classList.remove("selected");
  });
  btn.classList.toggle("selected");
}

function saveMulti() {
  const selected = [...document.querySelectorAll(".q-option.selected")].map(b => b.textContent.trim());
  nextQ(selected.length ? selected.join(", ") : "None");
}

function saveText() {
  const val = document.getElementById("q-input")?.value?.trim();
  if (!val) {
    document.getElementById("q-input").style.borderColor = "var(--red)";
    return;
  }
  nextQ(val);
}

function nextQ(answer) {
  const q = state.questions[state.currentQ];
  if (q.type !== "patient_info") {
    state.answers.push({ question: q.text, answer });
  }
  state.currentQ++;
  renderQuestion();
}

function prevQ() {
  if (state.currentQ > 1) {
    state.answers.pop();
    state.currentQ--;
    renderQuestion();
  } else {
    goHome();
  }
}

/* ═══════════════════════════════════════════════════════════════
   AI ANALYSIS — SUBMIT SYMPTOMS
═══════════════════════════════════════════════════════════════ */
async function submitSymptoms() {
  // Lock navigation so back button cannot interrupt analysis
  state.analysisInProgress = true;
  goTo("screen-loading");
  animateLoadingSteps();

  // Hide back button so user cannot accidentally navigate away
  document.getElementById("back-btn").classList.remove("visible");

  if (!state.userLat) await getUserLocation(false);

  const payload = {
    answers:      state.answers,
    age:          state.patientAge,
    gender:       state.patientGender,
    is_pregnant:  state.patientPregnant,
    language:     state.language,
    latitude:     state.userLat,
    longitude:    state.userLon,
  };

  // Run API call and animation delay IN PARALLEL — results show after BOTH finish
  const [apiResult] = await Promise.all([
    (async () => {
      try {
        const res = await fetch(`${API_BASE}/analyze-symptoms`, {
          method:  "POST",
          headers: { "Content-Type": "application/json" },
          body:    JSON.stringify(payload),
          signal:  AbortSignal.timeout(45000),
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        console.log("[HealthBridge] API response received:", data);
        return data;
      } catch (err) {
        console.warn("[HealthBridge] API error, using fallback:", err.message);
        return null;
      }
    })(),
    delay(2800),
  ]);

  // Apply results — never proceed with null triage data
  if (apiResult && apiResult.triage) {
    state.triageResult    = apiResult.triage;
    state.nearbyHospitals = apiResult.hospitals || [];
  } else {
    console.warn("[HealthBridge] No valid triage in response — using fallback");
    state.triageResult    = getDemoResult();
    state.nearbyHospitals = getDemoHospitals();
  }

  state.analysisInProgress = false;
  renderResults();
}

async function quickAnalyze() {
  const msg = document.getElementById("quick-input")?.value?.trim();
  if (!msg) return;

  state.answers         = [{ question: "Describe your symptoms", answer: msg }];
  state.patientAge      = null;
  state.patientGender   = "unknown";
  state.patientPregnant = false;

  goTo("screen-loading");
  animateLoadingSteps();
  if (!state.userLat) await getUserLocation(false);

  const [apiResult] = await Promise.all([
    (async () => {
      try {
        const res = await fetch(`${API_BASE}/analyze-symptoms/quick`, {
          method:  "POST",
          headers: { "Content-Type": "application/json" },
          body:    JSON.stringify({
            message:    msg,
            language:   state.language,
            latitude:   state.userLat,
            longitude:  state.userLon,
          }),
          signal:  AbortSignal.timeout(45000),
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        console.log("[HealthBridge] Quick API response:", data);
        return data;
      } catch (err) {
        console.warn("[HealthBridge] Quick API error:", err.message);
        return null;
      }
    })(),
    delay(2800),
  ]);

  if (apiResult && apiResult.triage) {
    state.triageResult    = apiResult.triage;
    state.nearbyHospitals = apiResult.hospitals || [];
  } else {
    state.triageResult    = getDemoResult();
    state.nearbyHospitals = getDemoHospitals();
  }

  renderResults();
}

function animateLoadingSteps() {
  ["ls1", "ls2", "ls3"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.classList.remove("done");
  });
  setTimeout(() => document.getElementById("ls1")?.classList.add("done"),  600);
  setTimeout(() => document.getElementById("ls2")?.classList.add("done"), 1400);
  setTimeout(() => document.getElementById("ls3")?.classList.add("done"), 2200);
}

/* ═══════════════════════════════════════════════════════════════
   RESULTS RENDERER
═══════════════════════════════════════════════════════════════ */
function renderResults() {
  const r   = state.triageResult || getDemoResult();
  const sev = (r.severity || "MODERATE").toLowerCase();

  const ICONS = { mild: "🟢", moderate: "🟡", urgent: "🔴" };
  const DESCS = {
    mild:     "Your symptoms appear minor. Rest and fluids may help. Visit a clinic if no improvement in 2–3 days.",
    moderate: "Your symptoms need medical attention. Please visit a health center within 24–48 hours.",
    urgent:   "⚠️ Your symptoms may be serious. Please seek medical care IMMEDIATELY — do not wait.",
  };

  document.getElementById("severity-banner").className = `severity-banner ${sev}`;
  document.getElementById("sev-icon").textContent  = ICONS[sev]  || "🟡";
  document.getElementById("sev-level").textContent = sev.toUpperCase();
  document.getElementById("sev-desc").textContent  = DESCS[sev]  || DESCS.moderate;

  document.getElementById("guidance-block").textContent =
    r.guidance_english || "Please visit a health center for proper guidance.";

  const conds = r.suspected_conditions || [];
  document.getElementById("conditions-wrap").innerHTML = conds.length
    ? conds.map(c => `<span class="condition-chip">${c}</span>`).join("")
    : `<span class="condition-chip">Unable to determine — please see a doctor</span>`;

  const actions = r.immediate_actions || [];
  document.getElementById("action-list").innerHTML = actions.length
    ? actions.map(a => `<li>${a}</li>`).join("")
    : `<li>Visit your nearest health center as soon as possible</li>`;

  const warnings = r.warning_signs || [];
  document.getElementById("warning-list").innerHTML = warnings.length
    ? warnings.map(w => `<li>${w}</li>`).join("")
    : `<li>If your symptoms become much worse, go to hospital immediately</li>`;

  renderHospitalCards(state.nearbyHospitals, "result-hospitals");

  document.getElementById("result-disclaimer").innerHTML =
    `<span>⚠️</span><span>${r.disclaimer || "This is health guidance only — not a diagnosis. Always see a qualified doctor."}</span>`;

  // Remove any previous urgent banner before adding a new one
  const existingUrgent = document.getElementById("urgent-banner");
  if (existingUrgent) existingUrgent.remove();

  if (sev === "urgent") {
    const urgentEl = document.createElement("div");
    urgentEl.id = "urgent-banner";
    urgentEl.style.cssText = "background:var(--red-l);border:2px solid var(--red);border-radius:var(--r);padding:20px;text-align:center;margin-bottom:14px;";
    urgentEl.innerHTML = `
      <div style="font-size:36px;margin-bottom:8px;">🚨</div>
      <h3 style="color:var(--red);font-family:var(--font-d);font-size:18px;margin-bottom:6px;">URGENT — Get Help Now</h3>
      <p style="font-size:14px;color:var(--text-m);margin-bottom:14px;">
        Call 112 or go to the nearest hospital immediately. Do not wait.
      </p>
      <a href="tel:112" class="btn-primary btn-urgent" style="text-decoration:none;display:flex;align-items:center;justify-content:center;gap:8px;padding:14px;">📞 Call Emergency: 112</a>
    `;
    const body = document.querySelector(".results-body");
    body.insertBefore(urgentEl, body.firstChild);
  }

  goTo("screen-results");
}

function renderHospitalCards(hospitals, containerId) {
  const container = document.getElementById(containerId);
  if (!container) return;

  if (!hospitals || hospitals.length === 0) {
    container.innerHTML = `
      <button class="btn-secondary full-width" onclick="locateHospitals()">
        📍 Find Hospitals Near Me
      </button>
    `;
    return;
  }

  container.innerHTML = hospitals.map(h => `
    <div class="hospital-card" onclick="openNavigation(${h.latitude},${h.longitude},'${esc(h.name)}')">
      <div class="hc-top">
        <div class="hc-name">${h.name}</div>
        <span class="hc-type">${facilityLabel(h.facility_type)}</span>
      </div>
      <div class="hc-addr">📍 ${h.address || ""}, ${h.lga || ""}, ${h.state || ""}</div>
      <div class="hc-tags">
        <span class="hc-tag dist">📏 ${h.distance_km} km</span>
        ${h.has_emergency ? `<span class="hc-tag emergency">🆘 Emergency</span>` : ""}
        ${h.has_maternity ? `<span class="hc-tag">🤰 Maternity</span>` : ""}
        ${h.operating_hours ? `<span class="hc-tag">🕐 ${h.operating_hours}</span>` : ""}
      </div>
      <div class="hc-actions">
        ${h.phone_number ? `<a href="tel:${h.phone_number}" class="btn-secondary btn-sm" onclick="event.stopPropagation()">📞 Call</a>` : ""}
        <button class="btn-primary btn-sm" onclick="event.stopPropagation();openNavigation(${h.latitude},${h.longitude},'${esc(h.name)}')">🗺️ Navigate</button>
      </div>
    </div>
  `).join("");
}

function openNavigation(lat, lon, name) {
  const url = `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`;
  window.open(url, "_blank");
}

function facilityLabel(type) {
  const m = {
    primary_health_center: "PHC",
    general_hospital: "General",
    specialist_hospital: "Specialist",
    private_clinic: "Clinic",
  };
  return m[type] || "Hospital";
}

async function locateHospitals() {
  await getUserLocation(false);
  if (!state.userLat) {
    alert("Could not get your location. Please allow location access.");
    return;
  }
  const sev = state.triageResult?.severity || "MODERATE";
  try {
    const res = await fetch(
      `${API_BASE}/nearby-hospitals?lat=${state.userLat}&lon=${state.userLon}&severity=${sev}&pregnant=${state.patientPregnant}`,
      { signal: AbortSignal.timeout(6000) }
    );
    if (res.ok) {
      const data = await res.json();
      state.nearbyHospitals = data.hospitals || [];
    }
  } catch {
    state.nearbyHospitals = getDemoHospitals();
  }
  renderHospitalCards(state.nearbyHospitals, "result-hospitals");
}

/* ═══════════════════════════════════════════════════════════════
   VOICE INPUT  ← FIXED
═══════════════════════════════════════════════════════════════ */
function toggleVoice() {
  if (state.isRecording) stopRecording();
  else startRecording();
}

function startRecording() {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) {
    alert("Voice input is not supported on this browser. Please use Chrome or Edge.");
    return;
  }

  // Reset transcript before each new recording session
  state.voiceTranscript = "";
  document.getElementById("transcript-text").textContent = "Your words will appear here...";
  document.getElementById("voice-analyze-btn").disabled = true;

  state.recognition = new SpeechRec();
  state.recognition.lang            = document.getElementById("voice-lang")?.value || "en-NG";
  state.recognition.continuous      = true;
  state.recognition.interimResults  = true;

  state.recognition.onstart = () => {
    state.isRecording = true;
    document.getElementById("voice-btn").classList.add("recording");
    document.getElementById("voice-btn").querySelector(".voice-icon").textContent = "⏹️";
    document.getElementById("voice-status").textContent = "🔴 Listening... speak clearly";
  };

  state.recognition.onresult = (ev) => {
    let finalText = "";
    let interimText = "";

    for (let i = 0; i < ev.results.length; i++) {
      if (ev.results[i].isFinal) {
        finalText += ev.results[i][0].transcript + " ";
      } else {
        interimText += ev.results[i][0].transcript;
      }
    }

    // Show final + interim text combined
    const displayText = (finalText + interimText).trim();
    document.getElementById("transcript-text").textContent = displayText || "Listening...";

    // Only save final text to state
    if (finalText.trim()) {
      state.voiceTranscript = finalText.trim();
      document.getElementById("voice-analyze-btn").disabled = false;
    }
  };

  state.recognition.onend = () => {
    // Auto-stopped (e.g. silence detected) — keep transcript, update UI
    if (state.isRecording) {
      stopRecording();
    }
  };

  state.recognition.onerror = (ev) => {
    console.warn("Speech recognition error:", ev.error);
    stopRecording();
  };

  state.recognition.start();
}

function stopRecording() {
  try { state.recognition?.stop(); } catch (e) { /* already stopped */ }
  state.isRecording = false;

  const btn = document.getElementById("voice-btn");
  if (btn) {
    btn.classList.remove("recording");
    btn.querySelector(".voice-icon").textContent = "🎙️";
  }

  document.getElementById("voice-status").textContent = "Recording stopped. Press Analyze to continue.";

  // Re-read transcript from DOM as backup in case state was cleared
  const domText = document.getElementById("transcript-text")?.textContent?.trim();
  if (!state.voiceTranscript && domText && domText !== "Your words will appear here..." && domText !== "Listening...") {
    state.voiceTranscript = domText;
  }

  // Enable button if we have any text
  const hasText = state.voiceTranscript.trim().length > 0;
  document.getElementById("voice-analyze-btn").disabled = !hasText;
}

async function submitVoice() {
  // Read transcript from state first, fall back to DOM text
  let transcript = state.voiceTranscript.trim();

  if (!transcript) {
    const domText = document.getElementById("transcript-text")?.textContent?.trim();
    if (domText && domText !== "Your words will appear here..." && domText !== "Listening...") {
      transcript = domText;
    }
  }

  if (!transcript) {
    alert("No symptoms recorded. Please tap the microphone and speak your symptoms first.");
    return;
  }

  // Stop recording if still active
  if (state.isRecording) stopRecording();

  // Build the analysis payload
  state.voiceTranscript = transcript;
  state.answers         = [{ question: "Describe your symptoms", answer: transcript }];
  state.patientAge      = null;
  state.patientGender   = "unknown";
  state.patientPregnant = false;

  await submitSymptoms();
}

/* Text-to-speech */
function speakGuidance() {
  const text = state.triageResult?.guidance_english;
  if (!text) return;

  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
    const utt = new SpeechSynthesisUtterance(text);
    utt.lang = "en-NG";
    utt.rate = 0.88;
    window.speechSynthesis.speak(utt);
  } else {
    fetch(`${API_BASE}/voice-input`, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ text, language: state.language }),
    }).catch(console.warn);
  }
}

/* ═══════════════════════════════════════════════════════════════
   MAP
═══════════════════════════════════════════════════════════════ */
function initMap() {
  if (state.mapReady) return;

  state.map = L.map("map").setView([9.082, 8.6753], 6);

  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "© OpenStreetMap contributors",
    maxZoom: 18,
  }).addTo(state.map);

  state.mapReady = true;
  loadAllHospitalMarkers();
}

async function loadAllHospitalMarkers() {
  try {
    const res  = await fetch(`${API_BASE}/nearby-hospitals/all`, { signal: AbortSignal.timeout(4000) });
    if (!res.ok) throw new Error();
    const data = await res.json();
    data.hospitals.forEach(h => addHospitalMarker(h));
  } catch {
    getDemoHospitals().forEach(h => addHospitalMarker(h));
  }
}

function addHospitalMarker(h) {
  if (!state.map) return;
  const color = h.has_emergency ? "#c0392b" : "#1565c0";
  const icon = L.divIcon({
    className: "",
    html: `<div style="background:${color};color:white;width:30px;height:30px;border-radius:7px;display:flex;align-items:center;justify-content:center;font-size:14px;box-shadow:0 2px 8px rgba(0,0,0,.25);">🏥</div>`,
    iconSize: [30, 30], iconAnchor: [15, 15],
  });
  L.marker([h.latitude, h.longitude], { icon })
    .addTo(state.map)
    .bindPopup(
      `<strong>${h.name}</strong><br>${h.address || ""}<br>
      ${h.has_emergency ? "🆘 Emergency" : ""} ${h.has_maternity ? "🤰 Maternity" : ""}
      <br><a href="https://www.google.com/maps/dir/?api=1&destination=${h.latitude},${h.longitude}" target="_blank" style="color:#1565c0;font-weight:700;">Navigate →</a>`
    );
}

function locateUser() {
  getUserLocation(true);
}

async function getUserLocation(updateMap = true) {
  return new Promise(resolve => {
    if (!navigator.geolocation) { resolve(); return; }
    navigator.geolocation.getCurrentPosition(
      pos => {
        state.userLat = pos.coords.latitude;
        state.userLon = pos.coords.longitude;

        if (updateMap && state.map) {
          state.map.setView([state.userLat, state.userLon], 13);

          if (state.userMarker) state.map.removeLayer(state.userMarker);
          state.userMarker = L.marker([state.userLat, state.userLon], {
            icon: L.divIcon({
              className: "",
              html: `<div style="background:#1565c0;color:white;width:36px;height:36px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:18px;border:3px solid white;box-shadow:0 2px 10px rgba(0,0,0,.3);">📍</div>`,
              iconSize: [36, 36], iconAnchor: [18, 18],
            }),
          }).addTo(state.map).bindPopup("You are here").openPopup();

          loadNearbyOnMap();
          renderMapList();
        }
        resolve();
      },
      () => resolve(),
      { timeout: 8000, enableHighAccuracy: false }
    );
  });
}

async function loadNearbyOnMap() {
  if (!state.userLat || !state.map) return;
  try {
    const res = await fetch(
      `${API_BASE}/nearby-hospitals?lat=${state.userLat}&lon=${state.userLon}&severity=MODERATE&limit=10`,
      { signal: AbortSignal.timeout(5000) }
    );
    if (res.ok) {
      const data = await res.json();
      data.hospitals.forEach(h => addHospitalMarker(h));
    }
  } catch {
    getDemoHospitals().forEach(h => addHospitalMarker(h));
  }
}

async function renderMapList() {
  if (!state.userLat) return;
  let hospitals = [];

  try {
    const res = await fetch(
      `${API_BASE}/nearby-hospitals?lat=${state.userLat}&lon=${state.userLon}&limit=8`,
      { signal: AbortSignal.timeout(5000) }
    );
    if (res.ok) {
      const data = await res.json();
      hospitals = data.hospitals;
    }
  } catch {
    hospitals = getDemoHospitals();
  }

  renderHospitalCards(hospitals, "map-hospital-list");
}

/* ═══════════════════════════════════════════════════════════════
   HEALTH INFO SCREEN
═══════════════════════════════════════════════════════════════ */
function initInfoScreen() {
  const grid = document.getElementById("disease-grid");
  if (!grid || grid.children.length > 0) return;

  grid.innerHTML = DISEASES.map(d => `
    <button class="disease-chip" onclick="loadDiseaseDetail('${d.id}')">
      <div class="dc-icon">${d.icon}</div>
      <div class="dc-name">${d.name}</div>
    </button>
  `).join("");
}

async function loadDiseaseDetail(diseaseId) {
  const box = document.getElementById("disease-detail");
  box.style.display = "block";
  box.innerHTML = `<p style="text-align:center;padding:20px;color:var(--text-l);">Loading...</p>`;
  box.scrollIntoView({ behavior: "smooth", block: "nearest" });

  try {
    const res = await fetch(`${API_BASE}/health-info/${diseaseId}`, { signal: AbortSignal.timeout(5000) });
    if (!res.ok) throw new Error();
    const d = await res.json();
    renderDiseaseDetail(d);
  } catch {
    renderDiseaseDetail(getFallbackDisease(diseaseId));
  }
}

function renderDiseaseDetail(d) {
  const box = document.getElementById("disease-detail");
  box.innerHTML = `
    <div class="dd-header">
      <div class="dd-icon">${d.icon || "🏥"}</div>
      <div class="dd-name">${d.name}</div>
    </div>
    <p class="dd-desc">${d.description || ""}</p>
    ${d.symptoms?.length ? `
      <div class="dd-section">
        <h4>Common Symptoms</h4>
        <ul class="dd-list">${d.symptoms.map(s => `<li>${s}</li>`).join("")}</ul>
      </div>` : ""}
    ${d.prevention?.length ? `
      <div class="dd-section">
        <h4>Prevention</h4>
        <ul class="dd-list">${d.prevention.map(p => `<li>${p}</li>`).join("")}</ul>
      </div>` : ""}
    ${d.when_to_worry?.length ? `
      <div class="dd-section">
        <h4>When To Worry</h4>
        <ul class="dd-list">${d.when_to_worry.map(w => `<li>${w}</li>`).join("")}</ul>
      </div>` : ""}
    ${d.treatment_note ? `<div class="dd-alert">⚕️ ${d.treatment_note}</div>` : ""}
  `;
}

function getFallbackDisease(id) {
  const fallbacks = {
    malaria: {
      icon: "🦟", name: "Malaria",
      description: "Malaria is spread by infected mosquito bites. It is very common in Nigeria.",
      symptoms: ["High fever with chills", "Severe headache", "Vomiting", "Body weakness"],
      prevention: ["Sleep under treated mosquito nets", "Use insecticide spray", "Remove stagnant water"],
      when_to_worry: ["Very high fever with confusion", "Unconsciousness", "Cannot drink any fluids"],
      treatment_note: "See a doctor — malaria requires proper anti-malarial treatment."
    },
    typhoid: {
      icon: "🤒", name: "Typhoid Fever",
      description: "Typhoid is caused by bacteria in contaminated food or water.",
      symptoms: ["Persistent fever", "Stomach pain", "Weakness", "Loss of appetite"],
      prevention: ["Drink only boiled or treated water", "Wash hands before eating"],
      when_to_worry: ["Fever lasting more than 5 days", "Severe stomach pain", "Confusion"],
      treatment_note: "Typhoid requires antibiotics prescribed by a doctor."
    },
    influenza: {
      icon: "🤧", name: "Influenza",
      description: "Flu is a viral infection spread through the air.",
      symptoms: ["Fever", "Cough", "Sore throat", "Body aches"],
      prevention: ["Cover mouth when coughing", "Wash hands frequently"],
      when_to_worry: ["Difficulty breathing", "Chest pain", "Confusion"],
      treatment_note: "Most flu cases improve with rest. See a doctor if symptoms are severe."
    },
    pregnancy: {
      icon: "🤰", name: "Pregnancy Warning Signs",
      description: "Knowing danger signs during pregnancy can save your life.",
      symptoms: ["Heavy bleeding", "Severe headache", "Blurred vision", "Baby not moving"],
      prevention: ["Attend all antenatal appointments", "Take prescribed supplements"],
      when_to_worry: ["ANY vaginal bleeding", "Severe headache", "Fits or convulsions"],
      treatment_note: "🚨 Any danger sign in pregnancy needs IMMEDIATE hospital care."
    },
    infections: {
      icon: "🦠", name: "General Infections",
      description: "Infections can be caused by bacteria, viruses, or parasites.",
      symptoms: ["Fever", "Swelling or pain", "Pus or discharge", "Feeling unwell"],
      prevention: ["Keep wounds clean", "Wash hands regularly"],
      when_to_worry: ["Rapid spread of redness", "High fever", "Red lines from a wound"],
      treatment_note: "Infections should be evaluated by a health worker."
    },
  };
  return fallbacks[id] || { name: id, description: "Information not available offline." };
}

/* ═══════════════════════════════════════════════════════════════
   LANGUAGE
═══════════════════════════════════════════════════════════════ */
function openLangModal() {
  document.getElementById("lang-modal").classList.add("open");
}

function closeLangModal(e) {
  if (e.target === document.getElementById("lang-modal")) {
    document.getElementById("lang-modal").classList.remove("open");
  }
}

function setLang(lang, code, flag, btn) {
  state.language = lang;
  state.langCode  = code;
  state.langFlag  = flag;
  document.getElementById("lang-code").textContent = code;
  document.getElementById("lang-flag").textContent = flag;
  document.querySelectorAll(".lang-item").forEach(b => b.classList.remove("selected"));
  btn.classList.add("selected");
  document.getElementById("lang-modal").classList.remove("open");
}

/* ═══════════════════════════════════════════════════════════════
   DEMO / FALLBACK DATA
═══════════════════════════════════════════════════════════════ */
function getDemoResult() {
  return {
    severity: "MODERATE",
    needs_emergency: false,
    suspected_conditions: ["Malaria", "Typhoid Fever"],
    confidence_note: "Demo mode — configure GROQ_API_KEY for real AI analysis",
    immediate_actions: [
      "Visit a health center or clinic within the next 24 hours",
      "Drink plenty of clean, boiled water to stay hydrated",
      "Rest and avoid heavy work or physical exertion",
      "Do not take any medication without a doctor's advice",
    ],
    warning_signs: [
      "Fever becomes very high and you start shaking or convulsing",
      "You become confused or cannot speak clearly",
      "You cannot drink any fluids at all",
      "Difficulty breathing or severe chest pain",
    ],
    guidance_english:
      "Your symptoms suggest you may have malaria or typhoid — two very common illnesses in Nigeria. " +
      "Both can be treated effectively if you see a doctor early. " +
      "Please visit a health center today so they can do a blood test to confirm. " +
      "While you wait, drink clean water, rest, and avoid self-medicating.",
    guidance_local: "Ku je asibiti yanzu don gwajin jini.",
    disclaimer:
      "⚠️ This is health guidance only — NOT a medical diagnosis. " +
      "Always visit a qualified doctor or health worker for proper treatment.",
  };
}

function getDemoHospitals() {
  return [
    {
      name: "Federal Medical Centre Owerri",
      facility_type: "specialist_hospital",
      address: "Owerri-Onitsha Road",
      lga: "Owerri Municipal",
      state: "Imo",
      phone_number: "+2348033001234",
      latitude: 5.4966,
      longitude: 7.026,
      has_emergency: true,
      has_maternity: true,
      operating_hours: "24/7",
      distance_km: 2.4,
    },
    {
      name: "Obiaja Primary Health Centre",
      facility_type: "primary_health_center",
      address: "Obiaja Village, Oru East",
      lga: "Oru East",
      state: "Imo",
      phone_number: "+2348022001111",
      latitude: 5.64,
      longitude: 7.18,
      has_emergency: false,
      has_maternity: true,
      operating_hours: "Mon–Sat 8am–5pm",
      distance_km: 6.1,
    },
  ];
}

/* ═══════════════════════════════════════════════════════════════
   UTILITIES
═══════════════════════════════════════════════════════════════ */
function delay(ms) { return new Promise(r => setTimeout(r, ms)); }
function esc(s)    { return String(s).replace(/'/g, "\\'").replace(/"/g, "&quot;"); }

function startOver() {
  state.triageResult    = null;
  state.nearbyHospitals = [];
  state.answers         = [];
  state.currentQ        = 0;
  state.voiceTranscript = "";
  const existingUrgent = document.getElementById("urgent-banner");
  if (existingUrgent) existingUrgent.remove();
  goHome();
}

function setGreeting() {
  const h = new Date().getHours();
  const greetings = {
    english: h < 12 ? "Good morning 👋" : h < 17 ? "Good afternoon 👋" : "Good evening 👋",
    yoruba: "Ẹ káàbọ̀ 👋",
    hausa: "Sannu da zuwa 👋",
    igbo: "Nnọọ 👋",
    pidgin: "How you dey? 👋",
  };
  const el = document.getElementById("hero-badge");
  if (el) el.textContent = greetings[state.language] || greetings.english;
}

/* ═══════════════════════════════════════════════════════════════
   INITIALISE
═══════════════════════════════════════════════════════════════ */
document.addEventListener("DOMContentLoaded", () => {
  setGreeting();
  initInfoScreen();
  // Questions are embedded — no API pre-fetch needed
  document.querySelectorAll("[data-screen]").forEach(btn => {
    btn.addEventListener("click", () => goTo(btn.dataset.screen));
  });
});