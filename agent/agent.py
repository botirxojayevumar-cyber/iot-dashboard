"""RAG-enabled Python Coding Agent — adapted for the IoT monitoring dashboard.

Workflow (Task 3 / Task 8):
  1. retrieve relevant documentation from the RAG knowledge base,
  2. pass the task + retrieved docs to Aider (aider-chat), which edits the
     application source files with the local Ollama model,
  3. run syntax validation and automated tests,
  4. on failure send the errors back to the LLM (error correction loop),
  5. show the changes and ask a human for approval,
  6. commit and push to GitHub (only after approval).

Commands:
  python agent/agent.py build-kb [--download]       # (re)build the RAG index
  python agent/agent.py search "paho reconnect"      # demonstrate retrieval
  python agent/agent.py develop --prompt-file agent/prompts/01_develop_dashboard.md
  python agent/agent.py develop "Add a /api/history endpoint"
  python agent/agent.py test                         # run the configured test commands
  python agent/agent.py publish                      # approval + git commit/push

Code editing: AGENT_EDITOR = aider (default, needs `pip install -r requirements-agent.txt`)
              | builtin (the agent calls the LLM itself and writes whole files).
LLM provider is selected with AGENT_PROVIDER = ollama (default) | anthropic | openai.
"""
import argparse
import difflib
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from collections import Counter
from pathlib import Path

# ======================================================================
# CONFIGURATION (Task 3) — everything project-specific lives here.
# ======================================================================
AGENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = AGENT_DIR.parent

CONFIG = {
    # --- application source files the agent may read and write ---------
    "app_files": [
        "app.py",
        "dashboard/__init__.py",
        "dashboard/config.py",
        "dashboard/processing.py",
        "dashboard/store.py",
        "dashboard/mqtt_client.py",
        "dashboard/web.py",
        "dashboard/templates/index.html",
        "dashboard/static/dashboard.js",
        "dashboard/static/style.css",
        "tests/conftest.py",
        "tests/test_processing.py",
        "tests/test_store.py",
        "tests/test_mqtt_client.py",
        "tests/test_web.py",
        "requirements.txt",
        "requirements-dev.txt",
        "Dockerfile",
        "Jenkinsfile",
    ],
    # Files sent to the LLM as context. Sending every file makes a local model
    # slow, so a prompt can name its own with a line "Context files: a.py, b.py".
    "context_files": [
        "dashboard/config.py",
        "dashboard/processing.py",
        "dashboard/store.py",
        "dashboard/web.py",
        "tests/conftest.py",
        "tests/test_web.py",
    ],
    "writable_dirs": ["dashboard", "tests", "tools"],
    "writable_root_files": ["app.py", "requirements.txt", "requirements-dev.txt",
                            "Dockerfile", "Jenkinsfile", "docker-compose.yml", "README.md"],

    # --- MQTT broker connection parameters (passed to the LLM and tests) --
    "mqtt": {
        "host": os.environ.get("MQTT_HOST", "192.168.232.253"),
        "port": int(os.environ.get("MQTT_PORT", "1883")),
        "topics": ["arduino/thermo", "arduino/distance", "arduino/knob",
                   "arduino/movement", "arduino/buttons"],
    },

    # --- development prompts ------------------------------------------
    "prompts_dir": AGENT_DIR / "prompts",
    "system_prompt": (
        "You are a senior Python developer building a real-time IoT monitoring web "
        "dashboard (Flask + paho-mqtt 2.x) for an Arduino UNO R4 WiFi.\n"
        "Rules:\n"
        "- Use ONLY the dependencies listed below.\n"
        "- Code must be thread-safe (MQTT thread + Flask request threads).\n"
        "- Malformed MQTT payloads must never crash the application.\n"
        "- Tests must not need the real broker or Arduino (MQTT_ENABLED=0, fakes).\n"
        "- Answer with COMPLETE files, each in a block of the form\n"
        "  ```file:relative/path.py\n  <full file content>\n  ```\n"
        "- Output ONLY the files you change or create, never unchanged files.\n"
        "- Keep the answer short. After the files, give a one-line summary."
    ),

    # --- application dependencies -------------------------------------
    "dependencies": ["flask>=3.0,<4", "paho-mqtt>=2.0,<3", "pytest>=8 (dev only)"],

    # --- automated testing commands -----------------------------------
    "test_commands": [
        [sys.executable, "-m", "compileall", "-q", "app.py", "dashboard", "tests", "tools"],
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
    ],
    "test_env": {"MQTT_ENABLED": "0"},
    "max_fix_iterations": 3,

    # --- Git publication procedure ------------------------------------
    "git": {
        "remote": os.environ.get("AGENT_GIT_REMOTE", "origin"),
        "branch": os.environ.get("AGENT_GIT_BRANCH", "main"),
        "commit_prefix": "agent: ",
        "require_approval": True,
    },

    # --- RAG knowledge base -------------------------------------------
    "kb_dir": AGENT_DIR / "knowledge_base",
    "kb_index": AGENT_DIR / "rag_index.json",
    "chunk_size": 900,
    "chunk_overlap": 150,
    "top_k": 5,
    # Official documentation downloaded with `build-kb --download`.
    "kb_sources": {
        "mqtt_paho_client": "https://eclipse.dev/paho/files/paho.mqtt.python/html/client.html",
        "mqtt_paho_migration": "https://eclipse.dev/paho/files/paho.mqtt.python/html/migrations.html",
        "flask_quickstart": "https://flask.palletsprojects.com/en/stable/quickstart/",
        "flask_testing": "https://flask.palletsprojects.com/en/stable/testing/",
        "flask_factory": "https://flask.palletsprojects.com/en/stable/patterns/appfactories/",
        "python_json": "https://docs.python.org/3/library/json.html",
        "python_threading": "https://docs.python.org/3/library/threading.html",
        "mdn_fetch": "https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch",
        "mdn_sse": "https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events",
        "pytest_getting_started": "https://docs.pytest.org/en/stable/getting-started.html",
        "pytest_fixtures": "https://docs.pytest.org/en/stable/how-to/fixtures.html",
    },

    # --- code editor: Aider (aider-chat) -------------------------------
    "editor": os.environ.get("AGENT_EDITOR", "aider"),
    "aider": {
        # litellm model name: Ollama chat API + the local coding model
        "model": os.environ.get("AIDER_MODEL", "ollama_chat/qwen2.5-coder:7b"),
        # "diff" = search/replace edits, so existing code is never truncated
        "edit_format": os.environ.get("AIDER_EDIT_FORMAT", "diff"),
        "args": ["--yes-always", "--no-auto-commits", "--no-dirty-commits",
                 "--no-gitignore", "--no-show-model-warnings", "--no-check-update",
                 "--analytics-disable", "--map-tokens", "0", "--no-pretty"],
    },

    # --- LLM ----------------------------------------------------------
    "provider": os.environ.get("AGENT_PROVIDER", "ollama"),
    "models": {
        "ollama": os.environ.get("AGENT_MODEL", "qwen2.5-coder:7b"),
        "anthropic": os.environ.get("AGENT_MODEL", "claude-sonnet-5-5"),
        "openai": os.environ.get("AGENT_MODEL", "gpt-4o-mini"),
    },
    "ollama_url": os.environ.get("OLLAMA_URL", "http://localhost:11434"),
    # Upper limit for one answer, so a local model cannot write forever.
    "max_output_tokens": int(os.environ.get("AGENT_MAX_TOKENS", "4000")),
}


# ======================================================================
# RAG: chunking + TF-IDF retrieval (no external dependencies)
# ======================================================================
TOKEN_RE = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]+|\d+")
STOPWORDS = set("the a an and or of to in on for is are be with as by it this that from at "
                "if not use can you your we our into than then else when which".split())


def tokenize(text):
    return [t for t in (m.lower() for m in TOKEN_RE.findall(text)) if t not in STOPWORDS]


def html_to_text(raw):
    raw = re.sub(r"(?is)<(script|style|nav|header|footer)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?i)<br\s*/?>|</p>|</h\d>|</li>|</pre>", "\n", raw)
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", text)).strip()


def download_sources():
    out_dir = CONFIG["kb_dir"] / "downloaded"
    out_dir.mkdir(exist_ok=True)
    for name, url in CONFIG["kb_sources"].items():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "rag-agent/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                text = html_to_text(resp.read().decode("utf-8", "replace"))
            (out_dir / f"{name}.md").write_text(f"# Source: {url}\n\n{text}", encoding="utf-8")
            print(f"  downloaded {name:28s} {len(text):7d} chars")
        except Exception as exc:  # network problems must not stop the build
            print(f"  FAILED     {name:28s} {exc}")


def chunk_text(text, size, overlap):
    chunks, start = [], 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):  # try to cut at a paragraph / line boundary
            cut = max(text.rfind("\n\n", start + size // 2, end), text.rfind("\n", start + size // 2, end))
            end = cut if cut > 0 else end
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        # overlap with the previous chunk, but start at the beginning of a line
        next_start = max(end - overlap, start + 1)
        line_start = text.find("\n", next_start, end)
        start = line_start + 1 if line_start != -1 else next_start
    return [c for c in chunks if c]


def build_kb(download=False):
    if download:
        print("Downloading documentation sources...")
        download_sources()
    docs = sorted(CONFIG["kb_dir"].rglob("*.md")) + sorted(CONFIG["kb_dir"].rglob("*.txt"))
    chunks = []
    for path in docs:
        text = path.read_text(encoding="utf-8", errors="replace")
        for i, chunk in enumerate(chunk_text(text, CONFIG["chunk_size"], CONFIG["chunk_overlap"])):
            chunks.append({"source": str(path.relative_to(AGENT_DIR)), "part": i, "text": chunk})
    df = Counter()
    for c in chunks:
        c["tf"] = Counter(tokenize(c["text"]))
        df.update(set(c["tf"]))
    n = len(chunks)
    idf = {t: math.log((1 + n) / (1 + d)) + 1 for t, d in df.items()}
    for c in chunks:
        vec = {t: (1 + math.log(f)) * idf[t] for t, f in c["tf"].items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        c["vec"] = {t: v / norm for t, v in vec.items()}
        del c["tf"]
    CONFIG["kb_index"].write_text(json.dumps({"idf": idf, "chunks": chunks}), encoding="utf-8")
    print(f"RAG index built: {len(docs)} documents, {n} chunks, {len(idf)} terms -> {CONFIG['kb_index'].name}")


def load_index():
    if not CONFIG["kb_index"].exists():
        build_kb()
    return json.loads(CONFIG["kb_index"].read_text(encoding="utf-8"))


def retrieve(query, k=None):
    index = load_index()
    idf = index["idf"]
    tf = Counter(tokenize(query))
    qvec = {t: (1 + math.log(f)) * idf[t] for t, f in tf.items() if t in idf}
    norm = math.sqrt(sum(v * v for v in qvec.values())) or 1.0
    scored = []
    for c in index["chunks"]:
        score = sum(w / norm * c["vec"].get(t, 0.0) for t, w in qvec.items())
        if score > 0:
            scored.append((score, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [{"score": round(s, 3), "source": c["source"], "text": c["text"]}
            for s, c in scored[:k or CONFIG["top_k"]]]


# ======================================================================
# LLM providers
# ======================================================================
def _post_json(url, payload, headers):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=600) as resp:
        return json.loads(resp.read())


def _ollama_stream(model, messages):
    """Stream the answer and print it as it is generated, so a demo shows progress."""
    payload = {"model": model, "messages": messages, "stream": True,
               "options": {"temperature": 0.2, "num_ctx": 16384,
                           "num_predict": CONFIG["max_output_tokens"]}}
    req = urllib.request.Request(f"{CONFIG['ollama_url']}/api/chat",
                                 data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    parts = []
    with urllib.request.urlopen(req, timeout=900) as resp:
        for line in resp:
            if not line.strip():
                continue
            chunk = json.loads(line)
            text = chunk.get("message", {}).get("content", "")
            parts.append(text)
            print(text, end="", flush=True)
            if chunk.get("done"):
                break
    print()
    return "".join(parts)


def call_llm(messages):
    provider = CONFIG["provider"]
    model = CONFIG["models"][provider]
    system = messages[0]["content"]
    if provider == "ollama":
        return _ollama_stream(model, messages)
    if provider == "anthropic":
        data = _post_json("https://api.anthropic.com/v1/messages",
                          {"model": model, "max_tokens": 16000, "system": system,
                           "messages": messages[1:]},
                          {"x-api-key": os.environ["ANTHROPIC_API_KEY"],
                           "anthropic-version": "2023-06-01"})
        return "".join(b.get("text", "") for b in data["content"])
    if provider == "openai":
        data = _post_json("https://api.openai.com/v1/chat/completions",
                          {"model": model, "messages": messages, "temperature": 0.2},
                          {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"})
        return data["choices"][0]["message"]["content"]
    raise SystemExit(f"Unknown AGENT_PROVIDER: {provider}")


# ======================================================================
# Code generation, file writing, testing
# ======================================================================
FILE_BLOCK_RE = re.compile(r"```file:([^\n`]+)\n(.*?)\n```", re.S)


def is_writable(rel):
    path = (PROJECT_ROOT / rel).resolve()
    if PROJECT_ROOT not in path.parents:
        return False
    rel = path.relative_to(PROJECT_ROOT).as_posix()
    return rel in CONFIG["writable_root_files"] or rel.split("/")[0] in CONFIG["writable_dirs"]


def context_files_for(task):
    match = re.search(r"^Context files:\s*(.+)$", task, re.M)
    if match:
        return [f.strip() for f in match.group(1).split(",") if f.strip()]
    return CONFIG["context_files"]


def project_context(files):
    parts = []
    for rel in files:
        path = PROJECT_ROOT / rel
        if path.exists():
            parts.append(f"```file:{rel}\n{path.read_text(encoding='utf-8')}\n```")
        else:
            parts.append(f"(file {rel} does not exist yet)")
    return "\n\n".join(parts)


def build_messages(task):
    files = context_files_for(task)
    docs = retrieve(task + " " + " ".join(CONFIG["mqtt"]["topics"]))
    doc_text = "\n\n---\n\n".join(f"[{d['source']}]\n{d['text']}" for d in docs)
    system = (CONFIG["system_prompt"]
              + f"\n\nMQTT broker: {CONFIG['mqtt']['host']}:{CONFIG['mqtt']['port']}"
              + f"\nTopics: {', '.join(CONFIG['mqtt']['topics'])}"
              + f"\nDependencies: {', '.join(CONFIG['dependencies'])}")
    user = (f"## Relevant documentation (retrieved by RAG)\n\n{doc_text}\n\n"
            f"## Current project files\n\n{project_context(files)}\n\n## Task\n\n{task}")
    print("Context files:", ", ".join(files))
    print("RAG retrieved:", ", ".join(f"{d['source']} ({d['score']})" for d in docs))
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def apply_files(answer):
    written = []
    for rel, content in FILE_BLOCK_RE.findall(answer):
        rel = rel.strip()
        if not is_writable(rel):
            print(f"  REFUSED write outside allowed paths: {rel}")
            continue
        path = PROJECT_ROOT / rel
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        new = content.rstrip("\n") + "\n"
        if old == new:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(new, encoding="utf-8")
        diff = difflib.unified_diff(old.splitlines(), new.splitlines(), lineterm="", n=0)
        changed = sum(1 for line in diff if line[:1] in "+-") - 2
        print(f"  wrote {rel} (~{max(changed, 0)} changed lines)")
        written.append(rel)
    return written


def run_tests():
    env = {**os.environ, **CONFIG["test_env"]}
    output = []
    for cmd in CONFIG["test_commands"]:
        print("  $", " ".join(Path(c).name if c == sys.executable else c for c in cmd))
        proc = subprocess.run(cmd, cwd=PROJECT_ROOT, env=env, capture_output=True, text=True)
        tail = (proc.stdout + proc.stderr).strip()[-6000:]
        print("   ", tail.splitlines()[-1] if tail else "ok")
        output.append(f"$ {' '.join(cmd[1:])}\n{tail}")
        if proc.returncode != 0:
            return False, "\n\n".join(output)
    return True, "\n\n".join(output)


def aider_binary():
    local = Path(sys.executable).parent / "aider"
    return str(local) if local.exists() else shutil.which("aider")


def aider_message(task, test_output=None):
    """Task text for Aider: rules + broker settings + RAG documentation + task."""
    docs = retrieve(task + " " + " ".join(CONFIG["mqtt"]["topics"]))
    print("RAG retrieved:", ", ".join(f"{d['source']} ({d['score']})" for d in docs))
    doc_text = "\n\n---\n\n".join(f"[{d['source']}]\n{d['text']}" for d in docs)
    rules = CONFIG["system_prompt"].split("- Answer with COMPLETE files")[0]
    text = (rules
            + f"\nMQTT broker: {CONFIG['mqtt']['host']}:{CONFIG['mqtt']['port']}"
            + f"\nTopics: {', '.join(CONFIG['mqtt']['topics'])}"
            + f"\nDependencies: {', '.join(CONFIG['dependencies'])}"
            + "\nEdit the existing files in place. Keep all existing code and tests.\n\n"
            + f"## Relevant documentation (retrieved by RAG)\n\n{doc_text}\n\n## Task\n\n{task}\n")
    if test_output:
        text += ("\n## The automated tests failed\n\nFix the code so that all tests pass.\n\n"
                 f"```\n{test_output[-4000:]}\n```\n")
    return text


def run_aider(task, files, test_output=None):
    binary = aider_binary()
    log_dir = AGENT_DIR / "runs"
    log_dir.mkdir(exist_ok=True)
    msg_file = log_dir / "aider_message.md"
    msg_file.write_text(aider_message(task, test_output), encoding="utf-8")
    cfg = CONFIG["aider"]
    cmd = [binary, "--model", cfg["model"], "--edit-format", cfg["edit_format"], *cfg["args"],
           "--message-file", str(msg_file), *files]
    env = {**os.environ, "OLLAMA_API_BASE": CONFIG["ollama_url"]}
    print("  $ aider --model", cfg["model"], "--message-file", msg_file.relative_to(PROJECT_ROOT),
          " ".join(files))
    return subprocess.run(cmd, cwd=PROJECT_ROOT, env=env).returncode == 0


def develop_with_aider(task):
    files = [f for f in context_files_for(task) if is_writable(f)]
    print("Editor: Aider", "| files:", ", ".join(files))
    # Snapshot, so a failed attempt never leaves the project broken.
    backup = {f: (PROJECT_ROOT / f).read_text(encoding="utf-8")
              for f in files if (PROJECT_ROOT / f).exists()}
    test_output = None
    for iteration in range(1, CONFIG["max_fix_iterations"] + 2):
        print(f"\n=== Iteration {iteration}: Aider + {CONFIG['aider']['model']} ===")
        if not run_aider(task, files, test_output):
            print("  Aider exited with an error.")
        print("Running automated tests...")
        ok, test_output = run_tests()
        if ok:
            print("\nAll tests passed.")
            return publish()
        if iteration > CONFIG["max_fix_iterations"]:
            break
        print("Tests failed -> sending the errors back to Aider for correction.")
    for rel, content in backup.items():
        (PROJECT_ROOT / rel).write_text(content, encoding="utf-8")
    print("\nGiving up after the maximum number of fix iterations; nothing was published.")
    print("Rolled back:", ", ".join(backup))
    return False


def develop(task):
    if CONFIG["editor"] == "aider":
        if aider_binary():
            return develop_with_aider(task)
        print("Aider is not installed (pip install -r requirements-agent.txt); "
              "using the built-in editor.")
    return develop_builtin(task)


def develop_builtin(task):
    messages = build_messages(task)
    for iteration in range(1, CONFIG["max_fix_iterations"] + 2):
        print(f"\n=== Iteration {iteration}: asking {CONFIG['provider']} / "
              f"{CONFIG['models'][CONFIG['provider']]} ===")
        answer = call_llm(messages)
        log_dir = AGENT_DIR / "runs"
        log_dir.mkdir(exist_ok=True)
        (log_dir / f"answer_{iteration}.md").write_text(answer, encoding="utf-8")
        written = apply_files(answer)
        if not written:
            print("  LLM returned no file changes.")
        print("Running automated tests...")
        ok, output = run_tests()
        if ok:
            print("\nAll tests passed.")
            return publish()
        if iteration > CONFIG["max_fix_iterations"]:
            break
        print("Tests failed -> sending errors back to the LLM for correction.")
        messages += [{"role": "assistant", "content": answer},
                     {"role": "user", "content": "The tests failed. Fix the code and return the "
                      f"corrected complete files.\n\n```\n{output}\n```"}]
    print("\nGiving up after the maximum number of fix iterations; nothing was published.")
    return False


# ======================================================================
# Human approval + Git publication
# ======================================================================
def git(*args, check=True):
    return subprocess.run(["git", *args], cwd=PROJECT_ROOT, check=check, text=True, capture_output=True)


def publish(message=None):
    ok, _ = run_tests()
    if not ok:
        print("Tests are failing — publication blocked.")
        return False
    status = git("status", "--porcelain", "--", ".").stdout
    if not status.strip():
        print("Nothing to publish.")
        return True
    print("\nChanges to publish:\n" + git("diff", "--stat", "--", ".").stdout + status)
    if CONFIG["git"]["require_approval"]:
        answer = input("Approve publication to GitHub? [y/N] ").strip().lower()
        if answer not in ("y", "yes"):
            print("Publication cancelled by the user. Changes are kept locally.")
            return False
    message = message or input("Commit message: ").strip() or "update IoT dashboard"
    git("add", "--", ".")
    git("commit", "-m", CONFIG["git"]["commit_prefix"] + message)
    result = git("push", CONFIG["git"]["remote"], f"HEAD:{CONFIG['git']['branch']}", check=False)
    print(result.stdout + result.stderr)
    print("Published." if result.returncode == 0 else "Push failed (see above).")
    return result.returncode == 0


# ======================================================================
def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("build-kb")
    p.add_argument("--download", action="store_true", help="also download official docs")
    p = sub.add_parser("search")
    p.add_argument("query")
    p.add_argument("-k", type=int, default=None)
    p = sub.add_parser("develop")
    p.add_argument("task", nargs="?")
    p.add_argument("--prompt-file")
    sub.add_parser("test")
    p = sub.add_parser("publish")
    p.add_argument("-m", "--message")
    args = parser.parse_args()

    if args.cmd == "build-kb":
        build_kb(args.download)
    elif args.cmd == "search":
        docs = retrieve(args.query, args.k)
        print(f"\nRAG query: \"{args.query}\"   ({len(docs)} fragments found)\n")
        print(f"{'#':<3} {'score':>7}  source")
        print("-" * 70)
        for i, d in enumerate(docs, 1):
            print(f"{i:<3} {d['score']:>7.3f}  {d['source']}")
        if docs:
            print("\nBest fragment (#1, full text):\n" + "=" * 70)
            print(docs[0]["text"].strip())
            print("=" * 70)
    elif args.cmd == "develop":
        task = Path(args.prompt_file).read_text(encoding="utf-8") if args.prompt_file else args.task
        if not task:
            parser.error("give a task or --prompt-file")
        sys.exit(0 if develop(task) else 1)
    elif args.cmd == "test":
        ok, _ = run_tests()
        sys.exit(0 if ok else 1)
    elif args.cmd == "publish":
        sys.exit(0 if publish(args.message) else 1)


if __name__ == "__main__":
    main()
