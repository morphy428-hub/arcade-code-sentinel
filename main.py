import os
import time
from collections import deque
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from google import genai
from pydantic import BaseModel, Field

load_dotenv()

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-4-hydrogen")
MAX_INPUT_CHARS = 3500
RATE_LIMIT_WINDOW_SECONDS = 60
RATE_LIMIT_MAX_REQUESTS = 20

SYSTEM_INSTRUCTION = (
    "You are an elite Senior Security & Cloud Engineer. You audit code snippets, "
    "Dockerfiles, or API handlers submitted by users for security vulnerabilities, "
    "performance bottlenecks, and reliability issues. Score the code fairly from 0 to 100, "
    "list clear, actionable findings explaining why each issue matters, and rewrite the "
    "submission into clean, secure, production-ready code."
)
PAGE_TITLE = "Arcade Code Sentinel"
PAGE_SUBTITLE = "Paste any code or config snippet. Get an instant security score, findings, and production refactor."
INPUT_PLACEHOLDER = "Paste Python, JavaScript, SQL, or a Dockerfile here (up to 3,500 chars)..."
BUTTON_LABEL = "Run Security Audit"
SCORE_LABEL = "Security & Quality Score"
FINDINGS_LABEL = "Detected Issues & Risks"
OUTPUT_LABEL = "Refactored Production Code"

app = Flask(__name__)
_request_log: dict[str, deque[float]] = {}
_client: genai.Client | None = None


def get_client() -> genai.Client:
    """Lazily initialize the Google GenAI client using GEMINI_API_KEY."""
    global _client
    if _client is None:
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY environment variable is not set.")
        _client = genai.Client(api_key=api_key)
    return _client


def get_client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    return forwarded.split(",")[0].strip() if forwarded else (request.remote_addr or "unknown")


def is_rate_limited(client_ip: str) -> bool:
    now = time.time()
    window_start = now - RATE_LIMIT_WINDOW_SECONDS
    timestamps = _request_log.setdefault(client_ip, deque())
    while timestamps and timestamps[0] < window_start:
        timestamps.popleft()
    if len(timestamps) >= RATE_LIMIT_MAX_REQUESTS:
        return True
    timestamps.append(now)
    return False


class VerdictResponse(BaseModel):
    score: int = Field(description="0-100 score reflecting overall quality")
    summary: str = Field(description="1-2 sentence summary of the verdict")
    findings: list[str] = Field(description="Specific issues, risks, or notes found")
    output: str = Field(description="The improved, rewritten, or refactored result")


def generate_verdict(user_text: str) -> dict:
    """Send the submitted snippet to Gemini Interactions API and parse structured JSON."""
    interaction = get_client().interactions.create(
        model=GEMINI_MODEL,
        input=user_text,
        system_instruction=SYSTEM_INSTRUCTION,
        generation_config={
            "temperature": 0.4,
            "thinking_level": "low",
        },
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": VerdictResponse.model_json_schema(),
        },
        store=False,
    )
    verdict = VerdictResponse.model_validate_json(interaction.output_text)
    data = verdict.model_dump()
    data["reply"] = data["summary"]
    return data


@app.route("/", methods=["GET"])
def home():
    return HTML_PAGE


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "model": GEMINI_MODEL}), 200


@app.route("/chat", methods=["POST"])
def chat_endpoint():
    if is_rate_limited(get_client_ip()):
        return jsonify({"error": "Too many requests. Please wait a moment and try again."}), 429

    data = request.get_json(force=True, silent=True) or {}
    user_message = data.get("message", "")
    if not isinstance(user_message, str) or not user_message.strip():
        return jsonify({"error": "No 'message' field provided."}), 400
    if len(user_message) > MAX_INPUT_CHARS:
        return jsonify({"error": f"Input is too large. Please keep it under {MAX_INPUT_CHARS} characters."}), 400

    try:
        return jsonify(generate_verdict(user_message))
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        error_text = str(e)
        if "RESOURCE_EXHAUSTED" in error_text or "429" in error_text:
            return jsonify({"error": "The AI is briefly overloaded right now, please wait a few seconds and try again."}), 429
        return jsonify({"error": "Something went wrong generating a response. Please try again."}), 500


HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>__PAGE_TITLE__</title>
  <link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><text y=%22.9em%22 font-size=%2290%22>&#128737;</text></svg>">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Space+Grotesk:wght@400;500;700&display=swap" rel="stylesheet">
  <style>
    :root {
      --page-background: #0a0014;
      --chat-window-background: #160926;
      --title-and-button-color: #ff2fd0;
      --your-message-color: #00e5ff;
      --decorative-accent-blue: #00e5ff;
      --message-text-color: #f2e9ff;
      --subtitle-color: #a68fc9;
    }
    * { box-sizing: border-box; }
    body {
      background-color: var(--page-background);
      background-image:
        radial-gradient(circle at 50% -10%, rgba(255, 47, 208, 0.22), transparent 52%),
        radial-gradient(circle at 85% 90%, rgba(0, 229, 255, 0.14), transparent 45%),
        linear-gradient(rgba(255, 255, 255, 0.025) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255, 255, 255, 0.025) 1px, transparent 1px);
      background-size: 100% 100%, 100% 100%, 32px 32px, 32px 32px;
      color: var(--message-text-color);
      font-family: 'Space Grotesk', Arial, sans-serif;
      margin: 0;
      padding: 40px 16px 56px;
      min-height: 100vh;
      display: flex;
      flex-direction: column;
      align-items: center;
    }
    .wrap { width: 100%; max-width: 820px; position: relative; }
    .corner { position: absolute; width: 24px; height: 24px; border-color: var(--your-message-color); opacity: 0.7; }
    .corner-tl { top: -14px; left: -14px; border-top: 2px solid; border-left: 2px solid; }
    .corner-tr { top: -14px; right: -14px; border-top: 2px solid; border-right: 2px solid; }
    .corner-bl { bottom: -14px; left: -14px; border-bottom: 2px solid; border-left: 2px solid; }
    .corner-br { bottom: -14px; right: -14px; border-bottom: 2px solid; border-right: 2px solid; }
    @media (max-width: 640px) { .corner { display: none; } }

    .header { text-align: center; margin-bottom: 24px; }
    .eyebrow {
      display: inline-block;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.14em;
      text-transform: uppercase;
      padding: 6px 14px;
      border-radius: 999px;
      border: 1px solid rgba(0, 229, 255, 0.45);
      background: rgba(0, 229, 255, 0.1);
      color: var(--your-message-color);
      margin-bottom: 16px;
    }
    .badge {
      width: 68px;
      height: 68px;
      padding: 3px;
      margin: 0 auto 14px;
      background: linear-gradient(135deg, var(--title-and-button-color), var(--your-message-color));
      clip-path: polygon(30% 0%, 70% 0%, 100% 30%, 100% 70%, 70% 100%, 30% 100%, 0% 70%, 0% 30%);
      display: flex;
      align-items: center;
      justify-content: center;
      box-shadow: 0 0 28px rgba(255, 47, 208, 0.35);
    }
    .badge-inner {
      width: 100%;
      height: 100%;
      background: var(--chat-window-background);
      clip-path: polygon(30% 0%, 70% 0%, 100% 30%, 100% 70%, 70% 100%, 30% 100%, 0% 70%, 0% 30%);
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .header h1 {
      font-size: 30px;
      margin: 0 0 8px;
      font-weight: 700;
      background: linear-gradient(90deg, #ff5ee0, #00e5ff);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      letter-spacing: -0.02em;
    }
    .header p { font-size: 15px; color: var(--subtitle-color); margin: 0; }

    .card {
      background: rgba(22, 9, 38, 0.92);
      backdrop-filter: blur(8px);
      border-radius: 12px;
      padding: 24px;
      border: 1px solid rgba(255, 47, 208, 0.22);
      box-shadow: 0 18px 45px rgba(0, 0, 0, 0.45);
      margin-bottom: 20px;
    }
    .samples-bar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      margin-bottom: 12px;
    }
    .samples-label {
      font-size: 12px;
      color: var(--subtitle-color);
      text-transform: uppercase;
      letter-spacing: 0.08em;
      margin-right: 4px;
    }
    .sample-chip {
      width: auto;
      min-height: 0;
      margin: 0;
      padding: 6px 12px;
      border-radius: 999px;
      border: 1px solid rgba(0, 229, 255, 0.35);
      background: rgba(0, 229, 255, 0.08);
      color: var(--your-message-color);
      font-family: 'Space Grotesk', sans-serif;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .sample-chip:hover {
      background: rgba(0, 229, 255, 0.22);
      color: #ffffff;
      transform: translateY(-1px);
    }

    textarea {
      width: 100%;
      height: 220px;
      background: #0d031a;
      color: var(--your-message-color);
      border: 1px solid rgba(166, 143, 201, 0.25);
      border-radius: 8px;
      padding: 14px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 14px;
      line-height: 1.55;
      outline: none;
      resize: vertical;
      transition: border-color 0.15s, box-shadow 0.15s;
    }
    textarea:focus {
      border-color: var(--title-and-button-color);
      box-shadow: 0 0 0 3px rgba(255, 47, 208, 0.18);
    }
    .meta-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-top: 8px;
      font-size: 12px;
      color: var(--subtitle-color);
    }
    button.primary-btn {
      width: 100%;
      min-height: 48px;
      padding: 14px;
      border-radius: 8px;
      border: none;
      background: linear-gradient(90deg, var(--title-and-button-color), #a82fff);
      color: #ffffff;
      font-family: 'Space Grotesk', sans-serif;
      font-weight: 700;
      font-size: 15px;
      letter-spacing: 0.03em;
      cursor: pointer;
      margin-top: 12px;
      transition: transform 0.15s, box-shadow 0.15s, opacity 0.15s;
      display: flex;
      align-items: center;
      justify-content: center;
      box-shadow: 0 6px 22px rgba(255, 47, 208, 0.35);
    }
    button.primary-btn:hover {
      transform: translateY(-1px);
      box-shadow: 0 8px 28px rgba(0, 229, 255, 0.35);
    }
    button.primary-btn:disabled { opacity: 0.75; cursor: not-allowed; transform: none; }

    .spinner {
      display: inline-block;
      width: 16px;
      height: 16px;
      margin-right: 8px;
      border: 2px solid rgba(255, 255, 255, 0.35);
      border-top-color: #ffffff;
      border-radius: 50%;
      animation: spin 0.7s linear infinite;
    }
    @keyframes spin { to { transform: rotate(360deg); } }

    #resultCard { display: none; animation: fadeIn 0.25s ease; }
    @keyframes fadeIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }

    .score-header { display: flex; align-items: baseline; justify-content: space-between; flex-wrap: wrap; gap: 12px; }
    .score-badge { font-size: 44px; font-weight: 700; margin: 6px 0; line-height: 1; }
    .score-bar-track {
      width: 100%;
      height: 8px;
      background: rgba(255, 255, 255, 0.08);
      border-radius: 999px;
      overflow: hidden;
      margin: 10px 0 14px;
    }
    .score-bar-fill {
      height: 100%;
      width: 0%;
      border-radius: 999px;
      transition: width 0.5s ease, background-color 0.3s ease;
    }

    #findingsList { padding-left: 20px; color: var(--message-text-color); line-height: 1.6; }
    #findingsList li { margin-bottom: 8px; }

    .output-head { display: flex; justify-content: space-between; align-items: center; margin-top: 20px; }
    .copy-btn {
      width: auto;
      min-height: 0;
      margin: 0;
      padding: 6px 12px;
      border-radius: 6px;
      border: 1px solid rgba(255, 47, 208, 0.4);
      background: rgba(255, 47, 208, 0.12);
      color: var(--message-text-color);
      font-family: 'Space Grotesk', sans-serif;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }
    .copy-btn:hover { background: rgba(255, 47, 208, 0.28); }

    pre {
      background: #0d031a;
      padding: 16px;
      border-radius: 8px;
      overflow-x: auto;
      color: var(--your-message-color);
      border: 1px solid rgba(0, 229, 255, 0.2);
      white-space: pre-wrap;
      font-family: 'JetBrains Mono', monospace;
      font-size: 13px;
      line-height: 1.55;
    }
    h3 {
      color: var(--subtitle-color);
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.1em;
      margin: 14px 0 8px;
    }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="corner corner-tl"></div>
    <div class="corner corner-tr"></div>
    <div class="corner corner-bl"></div>
    <div class="corner corner-br"></div>

    <div class="header">
      <div class="eyebrow">AI Security &amp; Refactoring Agent</div>
      <div class="badge"><div class="badge-inner">
        <svg width="34" height="34" viewBox="0 0 16 16" shape-rendering="crispEdges" aria-hidden="true">
          <rect x="3" y="1" width="10" height="2" fill="#00e5ff"/>
          <rect x="2" y="3" width="12" height="5" fill="#ff2fd0"/>
          <rect x="4" y="4" width="8" height="3" fill="#0a0014"/>
          <rect x="5" y="5" width="2" height="1" fill="#00e5ff"/>
          <rect x="9" y="5" width="2" height="1" fill="#00e5ff"/>
          <rect x="3" y="8" width="10" height="3" fill="#ff2fd0"/>
          <rect x="5" y="11" width="6" height="2" fill="#00e5ff"/>
          <rect x="7" y="13" width="2" height="2" fill="#00e5ff"/>
        </svg>
      </div></div>
      <h1>__PAGE_TITLE__</h1>
      <p>__PAGE_SUBTITLE__</p>
    </div>

    <div class="card">
      <div class="samples-bar">
        <span class="samples-label">Try sample:</span>
        <button type="button" class="sample-chip" onclick="loadSample('sql')">Vulnerable Flask SQL</button>
        <button type="button" class="sample-chip" onclick="loadSample('docker')">Unsafe Dockerfile</button>
        <button type="button" class="sample-chip" onclick="loadSample('js')">Slow JS Fetch</button>
      </div>
      <textarea id="userInput" placeholder="__INPUT_PLACEHOLDER__" oninput="updateCount()"></textarea>
      <div class="meta-row">
        <span>Powered by Gemini API</span>
        <span id="charCount">0 / 3500</span>
      </div>
      <button id="submitBtn" class="primary-btn" onclick="runVerdict()">
        <span id="btnSpinner" class="spinner" style="display:none;"></span>
        <span id="btnLabel">__BUTTON_LABEL__</span>
      </button>
    </div>

    <div id="resultCard" class="card">
      <div class="score-header">
        <h3>__SCORE_LABEL__</h3>
        <div class="score-badge"><span id="scoreText">--</span>/100</div>
      </div>
      <div class="score-bar-track"><div id="scoreBar" class="score-bar-fill"></div></div>
      <p id="summaryText" style="color: var(--message-text-color); line-height: 1.5;"></p>

      <h3>__FINDINGS_LABEL__</h3>
      <ul id="findingsList"></ul>

      <div class="output-head">
        <h3>__OUTPUT_LABEL__</h3>
        <button type="button" id="copyBtn" class="copy-btn" onclick="copyOutput()">Copy Code</button>
      </div>
      <pre><code id="outputText"></code></pre>
    </div>
  </div>

  <script>
    const SAMPLES = {
      sql: [
        "import sqlite3",
        "from flask import Flask, request",
        "app = Flask(__name__)",
        "API_KEY = 'sk-prod-hardcoded-secret-123'",
        "@app.route('/user')",
        "def get_user():",
        "    name = request.args.get('name')",
        "    conn = sqlite3.connect('app.db')",
        '    q = f"SELECT * FROM users WHERE name = {name}"',
        "    return str(conn.execute(q).fetchall())"
      ].join(String.fromCharCode(10)),
      docker: [
        "FROM python:latest",
        "COPY . /app",
        "WORKDIR /app",
        "RUN pip install flask requests",
        "ENV SECRET_KEY=admin123",
        "USER root",
        "CMD python app.py"
      ].join(String.fromCharCode(10)),
      js: [
        "async function loadProfiles(ids) {",
        "  const results = [];",
        "  for (var i = 0; i < ids.length; i++) {",
        "    const res = await fetch('http://api.example.com/users/' + ids[i]);",
        "    results.push(await res.json());",
        "  }",
        "  return results;",
        "}"
      ].join(String.fromCharCode(10))
    };

    function updateCount() {
      const len = document.getElementById("userInput").value.length;
      document.getElementById("charCount").textContent = len + " / 3500";
    }

    function loadSample(key) {
      document.getElementById("userInput").value = SAMPLES[key] || "";
      updateCount();
    }

    async function copyOutput() {
      const text = document.getElementById("outputText").textContent;
      if (!text) return;
      await navigator.clipboard.writeText(text);
      const btn = document.getElementById("copyBtn");
      btn.textContent = "Copied!";
      setTimeout(() => { btn.textContent = "Copy Code"; }, 1500);
    }

    async function runVerdict() {
      const text = document.getElementById("userInput").value;
      const resultCard = document.getElementById("resultCard");
      if (!text.trim()) { alert("Please paste something first!"); return; }

      resultCard.style.display = "none";

      const btn = document.getElementById("submitBtn");
      const spinner = document.getElementById("btnSpinner");
      const label = document.getElementById("btnLabel");
      btn.disabled = true;
      spinner.style.display = "inline-block";
      label.textContent = "Auditing snippet...";

      try {
        const response = await fetch("/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message: text })
        });

        const data = await response.json();
        if (data.error) { alert(data.error); return; }

        const score = Math.max(0, Math.min(100, Number(data.score) || 0));
        document.getElementById("scoreText").innerText = score;
        const scoreColor = score >= 80 ? "#34A853" : score >= 50 ? "#00e5ff" : "#ff2fd0";
        document.querySelector(".score-badge").style.color = scoreColor;
        const bar = document.getElementById("scoreBar");
        bar.style.width = score + "%";
        bar.style.backgroundColor = scoreColor;

        document.getElementById("summaryText").innerText = data.summary;

        const findingsList = document.getElementById("findingsList");
        findingsList.innerHTML = "";
        (data.findings || []).forEach(f => {
          const li = document.createElement("li");
          li.textContent = f;
          findingsList.appendChild(li);
        });

        document.getElementById("outputText").textContent = data.output;
        resultCard.style.display = "block";
      } catch (err) {
        alert("Something went wrong. Please wait a moment and try again.");
      } finally {
        btn.disabled = false;
        spinner.style.display = "none";
        label.textContent = "__BUTTON_LABEL__";
      }
    }
  </script>
</body>
</html>
"""


HTML_PAGE = (
    HTML_TEMPLATE
    .replace("__PAGE_TITLE__", PAGE_TITLE)
    .replace("__PAGE_SUBTITLE__", PAGE_SUBTITLE)
    .replace("__INPUT_PLACEHOLDER__", INPUT_PLACEHOLDER)
    .replace("__BUTTON_LABEL__", BUTTON_LABEL)
    .replace("__SCORE_LABEL__", SCORE_LABEL)
    .replace("__FINDINGS_LABEL__", FINDINGS_LABEL)
    .replace("__OUTPUT_LABEL__", OUTPUT_LABEL)
)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
