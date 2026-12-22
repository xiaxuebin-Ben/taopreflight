"""TaoPreflight: evidence-linked launch-readiness audit for Bittensor subnet repos.

Zero dependencies, no keys, no wallet, no network. Static checks only:
every finding cites file:line evidence or states what is missing.
It does not judge whether an incentive mechanism is good; it flags
launch risks a reviewer can verify in minutes.
"""
from __future__ import annotations

import ast
import html
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", "dist", "build"}
TEXT_SUFFIXES = {".py", ".md", ".toml", ".txt", ".yml", ".yaml", ".json", ".cfg", ".ini", ".sh", ".env.example"}
MAX_FILE_BYTES = 512_000

SECRET_PATTERNS = [
    ("private-key-block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("mnemonic-label", re.compile(r"(?i)\b(mnemonic|seed[_ ]?phrase)\s*[:=]\s*['\"][a-z ]{30,}['\"]")),
    ("hardcoded-api-key", re.compile(r"(?i)\b(api[_-]?key|secret|token)\s*=\s*['\"][A-Za-z0-9_\-]{24,}['\"]")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
]


@dataclass
class Check:
    id: str
    category: str
    title: str
    weight: int
    status: str  # pass | warn | fail
    evidence: str
    fix: str

    @property
    def earned(self) -> float:
        return {"pass": self.weight, "warn": self.weight / 2, "fail": 0}[self.status]


@dataclass
class Report:
    target: str
    score: float
    grade: str
    checks: list[Check] = field(default_factory=list)
    files_scanned: int = 0

    def to_dict(self) -> dict:
        cats: dict[str, dict] = {}
        for c in self.checks:
            b = cats.setdefault(c.category, {"earned": 0.0, "possible": 0})
            b["earned"] += c.earned
            b["possible"] += c.weight
        return {
            "tool": "taopreflight",
            "version": "1.7.0",
            "target": self.target,
            "score": round(self.score, 1),
            "grade": self.grade,
            "files_scanned": self.files_scanned,
            "categories": cats,
            "checks": [asdict(c) | {"earned": c.earned} for c in self.checks],
            "disclaimer": "Static launch-readiness audit. Not a security audit, not financial advice, does not rate incentive quality.",
        }


def _iter_files(root: Path):
    for p in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.is_file():
            yield p


def _read(p: Path) -> str:
    try:
        if p.stat().st_size > MAX_FILE_BYTES:
            return ""
        return p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


class Auditor:
    def __init__(self, root: Path):
        self.root = root
        self.files = list(_iter_files(root))
        self.rel = [str(p.relative_to(root)) for p in self.files]
        self.text: dict[str, str] = {}
        for p, r in zip(self.files, self.rel):
            if p.suffix.lower() in TEXT_SUFFIXES or p.name in {"README", "LICENSE", "Dockerfile", ".gitignore"}:
                self.text[r] = _read(p)
        self.all_text = "\n".join(self.text.values())
        self.py_files = [r for r in self.rel if r.endswith(".py")]
        self.checks: list[Check] = []

    # -- helpers ---------------------------------------------------------
    def add(self, cid, cat, title, weight, status, evidence, fix):
        self.checks.append(Check(cid, cat, title, weight, status, evidence, fix))

    def find(self, pattern: str, flags=re.IGNORECASE):
        """Return 'file:line' of first regex match, or None."""
        rx = re.compile(pattern, flags)
        for rel, text in self.text.items():
            for i, line in enumerate(text.splitlines(), 1):
                if rx.search(line):
                    return f"{rel}:{i}"
        return None

    def has_file(self, *names: str) -> str | None:
        lower = {r.lower(): r for r in self.rel}
        for n in names:
            if n.lower() in lower:
                return lower[n.lower()]
        for r in self.rel:
            if Path(r).name.lower() in {n.lower() for n in names}:
                return r
        return None

    def presence(self, cid, cat, title, weight, pattern, fix, warn_only=False):
        hit = self.find(pattern)
        if hit:
            self.add(cid, cat, title, weight, "pass", hit, fix)
        else:
            self.add(cid, cat, title, weight, "warn" if warn_only else "fail",
                     "not found in scanned text files", fix)

    @staticmethod
    def _is_fixture(rel: str) -> bool:
        parts = {x.lower() for x in Path(rel).parts}
        return bool(parts & {"examples", "fixtures", "fixture", "testdata", "test_data"})

    def _ast_trees(self):
        for rel in self.py_files:
            if self._is_fixture(rel):
                continue
            try:
                yield rel, ast.parse(self.text.get(rel, ""))
            except SyntaxError:
                continue

    # -- check groups ----------------------------------------------------
    def run(self) -> Report:
        self._docs()
        self._structure()
        self._incentive_safety()
        self._structural()
        self._security()
        self._reliability()
        self._dx()
        possible = sum(c.weight for c in self.checks)
        earned = sum(c.earned for c in self.checks)
        score = 100 * earned / possible if possible else 0
        grade = "A" if score >= 85 else "B" if score >= 70 else "C" if score >= 55 else "D" if score >= 40 else "F"
        return Report(str(self.root), score, grade, self.checks, len(self.files))

    def _docs(self):
        cat = "Documentation & onboarding"
        readme = self.has_file("README.md", "README.rst", "README")
        self.add("DOC-01", cat, "README exists", 4,
                 "pass" if readme else "fail", readme or "no README at repo root",
                 "Add README.md: what the subnet sells, who buys it, how to run miner/validator.")
        rtext = self.text.get(readme, "") if readme else ""
        for cid, title, pat, fix in [
            ("DOC-02", "README states the commodity / problem", r"(problem|commodity|market|why|overview)",
             "State the digital commodity and the buyer in the first screen."),
            ("DOC-03", "README has install / quickstart steps", r"(install|quickstart|getting started|pip install|docker)",
             "Add copy-paste quickstart; test it from a fresh clone."),
            ("DOC-04", "Miner run instructions documented", r"miner",
             "Document miner hardware, registration, and start command."),
            ("DOC-05", "Validator run instructions documented", r"validator",
             "Document validator stake, scoring cadence, and start command."),
            ("DOC-06", "Incentive mechanism explained in docs", r"(incentive|reward|scoring|weights)",
             "Explain exactly how miners earn and how gaming is punished."),
        ]:
            hit = bool(re.search(pat, rtext, re.IGNORECASE))
            self.add(cid, cat, title, 3, "pass" if hit else "fail",
                     f"{readme} contains /{pat}/" if hit else f"not in {readme or 'README'}", fix)
        lic = self.has_file("LICENSE", "LICENSE.md", "LICENSE.txt")
        self.add("DOC-07", cat, "Open-source license file", 3,
                 "pass" if lic else "fail", lic or "no LICENSE file",
                 "Add an OSI license (MIT/Apache-2.0). Hackathon requires open source.")

    def _structure(self):
        cat = "Subnet structure"
        self.presence("STR-01", cat, "Miner code present", 4, r"class\s+\w*Miner|def\s+forward|axon",
                      "Ship a runnable miner (axon + forward), not only docs.")
        self.presence("STR-02", cat, "Validator code present", 4, r"class\s+\w*Validator|set_weights|dendrite",
                      "Ship a runnable validator that scores miners and sets weights.")
        self.presence("STR-03", cat, "Protocol / synapse defined", 3, r"Synapse|BaseModel|dataclass",
                      "Define a typed protocol so miners/validators agree on I/O.")
        self.presence("STR-04", cat, "Bittensor SDK or chain client used", 3,
                      r"import bittensor|from bittensor|subtensor|metagraph",
                      "Connect to subtensor/metagraph; mock-only code cannot launch.")
        tests = [r for r in self.rel if "test" in Path(r).name.lower() and r.endswith(".py")]
        self.add("STR-05", cat, "Automated tests present", 4,
                 "pass" if tests else "fail",
                 ", ".join(tests[:3]) if tests else "no test_*.py files",
                 "Add tests for scoring and protocol; run them in CI.")
        ci = [r for r in self.rel if r.startswith(".github/workflows/")]
        self.add("STR-06", cat, "CI workflow present", 3,
                 "pass" if ci else "warn",
                 ", ".join(ci[:2]) if ci else "no .github/workflows/*",
                 "Add GitHub Actions running tests on every push.", )

    def _incentive_safety(self):
        cat = "Incentive & gaming safety"
        self.presence("INC-01", cat, "Scoring function is explicit", 4,
                      r"def\s+(score|reward|get_rewards|compute_score)",
                      "Name the scoring function; hidden scoring invites gaming claims.")
        self.presence("INC-02", cat, "Anti-gaming / Sybil / collusion addressed", 4,
                      r"(sybil|collusion|weight[- ]?copy|anti[- ]?gaming|adversarial|duplicate)",
                      "Document and code defences: duplicate detection, Sybil cost, copy penalties.")
        self.presence("INC-03", cat, "Timeouts on miner queries", 3, r"timeout",
                      "Set explicit query timeouts; slow miners must not stall epochs.")
        self.presence("INC-04", cat, "Score normalisation / clipping", 3,
                      r"(normalize|normalise|clip|softmax|sum\(.*scores)",
                      "Normalise/clip scores before set_weights; bound any single miner.")
        hard = self.find(r"set_weights\([^)]*\[[\d\.,\s]+\]")
        self.add("INC-05", cat, "No hardcoded weight vector", 4,
                 "fail" if hard else "pass",
                 hard or "no literal weight list passed to set_weights",
                 "Weights must come from measured scores, never a literal list.")
        self.presence("INC-06", cat, "Ground-truth / verification described", 3,
                      r"(ground[- ]?truth|verif|benchmark|held[- ]?out|challenge)",
                      "Say how validator knows an answer is good (benchmark, challenge, delayed truth).",
                      warn_only=True)


    def _structural(self):
        """AST checks: structure, not keywords. A README saying 'timeout'
        or 'scoring' earns nothing here; the call graph must show it.

        AST-01 tracks scoring provenance through the shapes real subnet
        code uses (calibrated on the 2026-12-18 real-repo benchmark):
        tuple unpacking, attribute access (plan.normalized_weights),
        weight-building calls (normalize / process_weights / standings),
        and one level of submit wrappers (_submit_weights, chain.set_weights).
        AST-02 accepts timeout evidence where modern validators put it:
        dendrite/query calls, HTTP client construction or verbs,
        ClientTimeout/Timeout objects, asyncio.wait_for, process/thread
        join/wait, and socket settimeout. Test files are excluded from
        both: a timeout in a test does not bound a miner query.
        """
        cat = "Incentive & gaming safety"
        score_re = re.compile(
            r"(score|reward|standing|ranking|rating|evaluat|assess|grade|"
            r"normalize|normalise|softmax|process_weights|weights?_to_|"
            r"build_weights|allocate\w*weights|weight_projection|projection)",
            re.IGNORECASE)
        sink_re = re.compile(
            r"^(set_weights|_?submit_weights|push_weights|send_weights|"
            r"commit_weights|reveal_weights)$")
        http_re = re.compile(
            r"^(AsyncClient|Client|ClientSession|Session|get|post|put|patch|"
            r"delete|head|request|urlopen|open)$")
        feeds = timeout_hit = const_weights = None
        saw_set_weights = False

        def names_in(node):
            return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}

        def attrs_in(node):
            return {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute)}

        def targets_of(t):
            if isinstance(t, ast.Name):
                return {t.id}
            if isinstance(t, (ast.Tuple, ast.List)):
                out = set()
                for e in t.elts:
                    out |= targets_of(e)
                return out
            return set()

        for rel, tree in self._ast_trees():
            base = Path(rel).name.lower()
            if (base.startswith("test_") or base.endswith("_test.py")
                    or "/tests/" in f"/{rel}" or rel.startswith(".github/")
                    or "/scripts/" in f"/{rel}"):
                continue
            # --- provenance: iterate to fixpoint over assignments ---
            derived = {"score", "scores", "reward", "rewards"}
            assigns = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign):
                    assigns.append((set().union(*(targets_of(t) for t in node.targets))
                                    if node.targets else set(), node.value))
                elif isinstance(node, (ast.AnnAssign, ast.AugAssign)) and node.value is not None:
                    assigns.append((targets_of(node.target), node.value))
                elif isinstance(node, ast.For):
                    assigns.append((targets_of(node.target), node.iter))
            for _ in range(6):
                grew = False
                for targets, value in assigns:
                    if not targets or targets <= derived:
                        continue
                    src_names = names_in(value)
                    src_attrs = attrs_in(value)
                    call_names = {
                        (n.func.attr if isinstance(n.func, ast.Attribute)
                         else getattr(n.func, "id", ""))
                        for n in ast.walk(value) if isinstance(n, ast.Call)}
                    if (src_names & derived
                            or any(score_re.search(n) for n in src_names | src_attrs | call_names)
                            or any(re.search(r"(score|reward|normalized_weights|weights_by_hotkey|standing)", a, re.I)
                                   for a in src_attrs)):
                        if not targets <= derived:
                            derived |= targets
                            grew = True
                if not grew:
                    break
            # --- sinks and timeouts ---
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                fname = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
                kw_names = {kw.arg for kw in node.keywords if kw.arg}
                if not timeout_hit and "timeout" in kw_names and (
                        fname in {"query", "forward", "dendrite"} or "query" in fname
                        or http_re.match(fname)
                        or fname in {"wait_for", "wait", "join", "communicate"}):
                    timeout_hit = f"{rel}:{node.lineno} timeout= passed to {fname}()"
                if not timeout_hit and fname in {"ClientTimeout", "Timeout"} and (
                        kw_names & {"total", "connect", "read", "write", "pool"}
                        or node.args):
                    timeout_hit = f"{rel}:{node.lineno} {fname}() timeout object constructed"
                if not timeout_hit and fname == "settimeout" and node.args:
                    timeout_hit = f"{rel}:{node.lineno} socket settimeout() called"
                if sink_re.match(fname):
                    saw_set_weights = True
                    arg_nodes = list(node.args) + [k.value for k in node.keywords]
                    arg_names = set().union(*(names_in(a) for a in arg_nodes)) if arg_nodes else set()
                    arg_attrs = set().union(*(attrs_in(a) for a in arg_nodes)) if arg_nodes else set()
                    if not feeds and (arg_names & derived
                                      or any(re.search(r"(score|reward|normalized_weights|weights_by_hotkey|standing)", a, re.I)
                                             for a in arg_attrs)):
                        feeds = f"{rel}:{node.lineno} {fname}() argument derives from scoring"
                    for a in arg_nodes:
                        if isinstance(a, (ast.List, ast.Tuple)) and a.elts and all(
                                isinstance(e, ast.Constant) for e in a.elts):
                            # single-UID burn (weights=[1.0] to a burn UID)
                            # is an ops mechanism, not hardcoded miner weights
                            if len(a.elts) == 1 and "burn" in self.text.get(rel, "").lower():
                                continue
                            const_weights = f"{rel}:{node.lineno} literal weight list in AST"
        self.add("AST-01", cat, "Scoring output actually feeds set_weights (AST)", 4,
                 "pass" if feeds else "fail",
                 feeds or ("set_weights found but its argument does not derive from scoring"
                           if saw_set_weights else "no set_weights call in parsed Python"),
                 "Compute weights from measured scores in code, not only in docs.")
        self.add("AST-02", cat, "Timeout actually bounds miner/HTTP work (AST)", 3,
                 "pass" if timeout_hit else "fail",
                 timeout_hit or "no timeout= on a query/HTTP/async/process call",
                 "Pass timeout= to the query or HTTP client; mentioning timeout in docs is not enough.")
        self.add("AST-03", cat, "No literal weight vector in AST", 3,
                 "fail" if const_weights else "pass",
                 const_weights or "no constant list passed to set_weights",
                 "Weights must be computed per epoch, never a constant list.")

    def _security(self):
        cat = "Security & keys"
        hits = []
        for rel, text in self.text.items():
            if rel.endswith(".md") or self._is_fixture(rel):
                continue
            for name, rx in SECRET_PATTERNS:
                for i, line in enumerate(text.splitlines(), 1):
                    if rx.search(line):
                        hits.append(f"{rel}:{i} ({name}, value redacted)")
        self.add("SEC-01", cat, "No committed secrets / keys", 6,
                 "fail" if hits else "pass",
                 "; ".join(hits[:3]) if hits else f"scanned {len(self.text)} text files, none matched",
                 "Remove secrets, rotate them, load from environment only.")
        gi = self.has_file(".gitignore")
        gi_text = self.text.get(gi, "") if gi else ""
        covers = bool(re.search(r"(\.env|wallet|key)", gi_text, re.IGNORECASE))
        self.add("SEC-02", cat, ".gitignore covers env/wallet files", 3,
                 "pass" if covers else "warn" if gi else "fail",
                 gi or "no .gitignore",
                 "Ignore .env, wallets, and key files before first push.")
        self.presence("SEC-03", cat, "Config via environment, not literals", 3,
                      r"(os\.environ|getenv|dotenv|BaseSettings)",
                      "Read keys/endpoints from environment variables.", warn_only=True)
        shell = None
        for rel, tree in self._ast_trees():
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                fname = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
                base = getattr(node.func.value, "id", "") if isinstance(node.func, ast.Attribute) else ""
                if fname in {"eval", "exec"} or (base == "os" and fname == "system") or any(
                        kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True
                        for kw in node.keywords):
                    shell = f"{rel}:{node.lineno}"; break
            if shell: break
        self.add("SEC-04", cat, "No shell=True / eval / exec in code", 3,
                 "warn" if shell else "pass",
                 shell or "none found",
                 "Avoid shell/eval on miner-supplied input; it is remote code execution.")

    def _reliability(self):
        cat = "Reliability & operations"
        self.presence("OPS-01", cat, "Logging present", 3, r"(import logging|loguru|bt\.logging|logger)",
                      "Log epoch, scores, and weight updates; silent validators cannot be debugged.")
        self.presence("OPS-02", cat, "Error handling around chain/miner calls", 3,
                      r"try:|except\s+\w|retry|backoff",
                      "Wrap RPC/miner calls with retry + backoff; chain calls fail routinely.")
        self.presence("OPS-03", cat, "Health / monitoring hook", 2,
                      r"(health|metrics|prometheus|heartbeat|wandb|uptime)",
                      "Expose health/metrics so operators see a dead miner before emissions stop.",
                      warn_only=True)
        docker = self.has_file("Dockerfile", "docker-compose.yml", "docker-compose.yaml")
        self.add("OPS-04", cat, "Container / deployment definition", 3,
                 "pass" if docker else "warn",
                 docker or "no Dockerfile/compose",
                 "Ship a Dockerfile so miners run the same environment you tested.")
        deps = self.has_file("requirements.txt", "pyproject.toml", "setup.py", "Pipfile")
        self.add("OPS-05", cat, "Dependencies declared", 3,
                 "pass" if deps else "fail",
                 deps or "no requirements.txt / pyproject.toml",
                 "Pin dependencies; unpinned SDK breaks launches.")

    def _dx(self):
        cat = "Developer experience"
        self.presence("DX-01", cat, "Testnet / localnet instructions", 3,
                      r"(testnet|localnet|finney|netuid)",
                      "Give testnet NetUID + faucet steps; judges must reproduce without mainnet TAO.")
        self.presence("DX-02", cat, "Example / demo entry point", 3,
                      r"(example|demo|quickstart)",
                      "One command demo beats ten pages of prose.", warn_only=True)
        contrib = self.has_file("CONTRIBUTING.md")
        self.add("DX-03", cat, "Contributing guide", 2,
                 "pass" if contrib else "warn",
                 contrib or "no CONTRIBUTING.md",
                 "Tell external miners how to propose changes.")
        changelog = self.has_file("CHANGELOG.md")
        self.add("DX-04", cat, "Changelog / version history", 2,
                 "pass" if changelog else "warn",
                 changelog or "no CHANGELOG.md",
                 "Version the mechanism; miners need notice before scoring changes.")


def audit(root: str | Path, ignore: set[str] | None = None) -> Report:
    """Audit a repo. ``ignore`` lists check IDs to exclude from scoring
    (e.g. from taopreflight.toml); ignored checks are reported as warn
    with the reason recorded, never silently dropped."""
    root = Path(root)
    if not root.is_dir():
        raise NotADirectoryError(f"not a directory: {root}")
    rep = Auditor(root).run()
    if ignore:
        for c in rep.checks:
            if c.id in ignore and c.status != "pass":
                c.evidence = f"ignored via config (was {c.status}: {c.evidence})"
                c.status = "warn"
        possible = sum(c.weight for c in rep.checks)
        earned = sum(c.earned for c in rep.checks)
        rep.score = 100 * earned / possible if possible else 0
        rep.grade = ("A" if rep.score >= 85 else "B" if rep.score >= 70
                     else "C" if rep.score >= 55 else "D" if rep.score >= 40 else "F")
    return rep


def diff_reports(old: dict, new: Report) -> dict:
    """Compare a saved JSON report (baseline) with a fresh audit."""
    old_checks = {c["id"]: c for c in old.get("checks", [])}
    fixed, regressed, changed = [], [], []
    for c in new.checks:
        o = old_checks.get(c.id)
        if not o or o["status"] == c.status:
            continue
        entry = {"id": c.id, "title": c.title,
                 "from": o["status"], "to": c.status}
        changed.append(entry)
        if o["status"] in ("fail", "warn") and c.status == "pass":
            fixed.append(entry)
        elif o["status"] == "pass" and c.status in ("fail", "warn"):
            regressed.append(entry)
    return {
        "baseline_score": old.get("score"),
        "score": round(new.score, 1),
        "score_delta": round(new.score - old.get("score", 0), 1),
        "fixed": fixed, "regressed": regressed, "changed": changed,
    }


def render_markdown(rep: Report) -> str:
    d = rep.to_dict()
    lines = [
        f"# TaoPreflight report — {rep.target}",
        "",
        f"**Score: {rep.score:.1f}/100 (grade {rep.grade})** · {rep.files_scanned} files scanned · "
        f"{sum(1 for c in rep.checks if c.status == 'pass')} pass / "
        f"{sum(1 for c in rep.checks if c.status == 'warn')} warn / "
        f"{sum(1 for c in rep.checks if c.status == 'fail')} fail",
        "",
        "| Category | Earned | Possible |",
        "|---|---|---|",
    ]
    for cat, b in d["categories"].items():
        lines.append(f"| {cat} | {b['earned']:.1f} | {b['possible']} |")
    lines += ["", "## Findings (failures first)", ""]
    order = {"fail": 0, "warn": 1, "pass": 2}
    for c in sorted(rep.checks, key=lambda c: (order[c.status], c.id)):
        mark = {"pass": "PASS", "warn": "WARN", "fail": "FAIL"}[c.status]
        lines.append(f"- **[{mark}] {c.id} {c.title}** ({c.earned:.1f}/{c.weight}) — evidence: `{c.evidence}`. Fix: {c.fix}")
    lines += ["", f"_{d['disclaimer']}_", ""]
    return "\n".join(lines)


def render_sarif(rep: Report) -> str:
    results = []
    for c in rep.checks:
        if c.status == "pass":
            continue
        results.append({
            "ruleId": c.id,
            "level": "error" if c.status == "fail" else "warning",
            "message": {"text": f"{c.title}. Evidence: {c.evidence}. Fix: {c.fix}"},
        })
    rules = [{"id": cid, "name": cid.replace("-", ""),
              "shortDescription": {"text": title},
              "fullDescription": {"text": f"{category} check, {weight} points. "
                                          "Evidence-linked; see TaoPreflight README."},
              "defaultConfiguration": {"level": "warning"}}
             for cid, category, title, weight in CHECK_CATALOG]
    return json.dumps({
        "version": "2.1.0",
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "runs": [{"tool": {"driver": {"name": "TaoPreflight", "version": "1.7.0",
                                      "informationUri": "https://github.com/xiaxuebin-Ben/taopreflight",
                                      "rules": rules}},
                  "results": results}],
    }, indent=2)


def render_html(rep: Report) -> str:
    """Self-contained HTML report: no scripts, no external assets.

    All repo-derived strings are escaped, so a hostile README or file
    name cannot inject markup into a shared report.
    """
    d = rep.to_dict()
    esc = html.escape
    counts = {k: sum(1 for c in rep.checks if c.status == k)
              for k in ("pass", "warn", "fail")}
    cat_rows = "".join(
        f"<tr><td>{esc(cat)}</td><td>{b['earned']:.1f}</td>"
        f"<td>{b['possible']}</td></tr>"
        for cat, b in d["categories"].items())
    order = {"fail": 0, "warn": 1, "pass": 2}
    rows = "".join(
        f'<tr class="{c.status}"><td>{c.status.upper()}</td>'
        f"<td>{esc(c.id)}</td><td>{esc(c.title)}</td>"
        f"<td>{c.earned:.1f}/{c.weight}</td>"
        f"<td><code>{esc(c.evidence)}</code></td><td>{esc(c.fix)}</td></tr>"
        for c in sorted(rep.checks, key=lambda c: (order[c.status], c.id)))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TaoPreflight report — {esc(rep.target)}</title>
<style>
body{{font-family:system-ui,sans-serif;margin:2rem auto;max-width:64rem;padding:0 1rem;line-height:1.45}}
.score{{font-size:2.2rem;font-weight:700}} table{{border-collapse:collapse;width:100%;margin:1rem 0}}
th,td{{border:1px solid #ccc;padding:.4rem .5rem;text-align:left;vertical-align:top}}
tr.fail td:first-child{{color:#b00020;font-weight:700}}
tr.warn td:first-child{{color:#9a6a00;font-weight:700}}
tr.pass td:first-child{{color:#137333;font-weight:700}}
code{{word-break:break-all}} footer{{color:#555;font-size:.9rem}}
@media (prefers-color-scheme:dark){{body{{background:#111;color:#eee}}th,td{{border-color:#444}}}}
</style></head><body>
<h1>TaoPreflight report — {esc(rep.target)}</h1>
<p class="score">{rep.score:.1f}/100 · grade {esc(rep.grade)}</p>
<p>{rep.files_scanned} files scanned · {counts['pass']} pass / {counts['warn']} warn / {counts['fail']} fail</p>
<table><tr><th>Category</th><th>Earned</th><th>Possible</th></tr>{cat_rows}</table>
<h2>Findings (failures first)</h2>
<table><tr><th>Status</th><th>ID</th><th>Check</th><th>Points</th><th>Evidence</th><th>Fix</th></tr>{rows}</table>
<footer>{esc(d['disclaimer'])} Generated offline by TaoPreflight 1.7.0; no keys, no network.</footer>
</body></html>
"""

# Check catalog: (id, category, title, weight). Kept in sync with the
# auditor output by tests/test_audit.py::test_catalog_matches_auditor.
CHECK_CATALOG = [
    ('DOC-01', 'Documentation & onboarding', 'README exists', 4),
    ('DOC-02', 'Documentation & onboarding', 'README states the commodity / problem', 3),
    ('DOC-03', 'Documentation & onboarding', 'README has install / quickstart steps', 3),
    ('DOC-04', 'Documentation & onboarding', 'Miner run instructions documented', 3),
    ('DOC-05', 'Documentation & onboarding', 'Validator run instructions documented', 3),
    ('DOC-06', 'Documentation & onboarding', 'Incentive mechanism explained in docs', 3),
    ('DOC-07', 'Documentation & onboarding', 'Open-source license file', 3),
    ('STR-01', 'Subnet structure', 'Miner code present', 4),
    ('STR-02', 'Subnet structure', 'Validator code present', 4),
    ('STR-03', 'Subnet structure', 'Protocol / synapse defined', 3),
    ('STR-04', 'Subnet structure', 'Bittensor SDK or chain client used', 3),
    ('STR-05', 'Subnet structure', 'Automated tests present', 4),
    ('STR-06', 'Subnet structure', 'CI workflow present', 3),
    ('INC-01', 'Incentive & gaming safety', 'Scoring function is explicit', 4),
    ('INC-02', 'Incentive & gaming safety', 'Anti-gaming / Sybil / collusion addressed', 4),
    ('INC-03', 'Incentive & gaming safety', 'Timeouts on miner queries', 3),
    ('INC-04', 'Incentive & gaming safety', 'Score normalisation / clipping', 3),
    ('INC-05', 'Incentive & gaming safety', 'No hardcoded weight vector', 4),
    ('INC-06', 'Incentive & gaming safety', 'Ground-truth / verification described', 3),
    ('AST-01', 'Incentive & gaming safety', 'Scoring output actually feeds set_weights (AST)', 4),
    ('AST-02', 'Incentive & gaming safety', 'Timeout actually bounds miner/HTTP work (AST)', 3),
    ('AST-03', 'Incentive & gaming safety', 'No literal weight vector in AST', 3),
    ('SEC-01', 'Security & keys', 'No committed secrets / keys', 6),
    ('SEC-02', 'Security & keys', '.gitignore covers env/wallet files', 3),
    ('SEC-03', 'Security & keys', 'Config via environment, not literals', 3),
    ('SEC-04', 'Security & keys', 'No shell=True / eval / exec in code', 3),
    ('OPS-01', 'Reliability & operations', 'Logging present', 3),
    ('OPS-02', 'Reliability & operations', 'Error handling around chain/miner calls', 3),
    ('OPS-03', 'Reliability & operations', 'Health / monitoring hook', 2),
    ('OPS-04', 'Reliability & operations', 'Container / deployment definition', 3),
    ('OPS-05', 'Reliability & operations', 'Dependencies declared', 3),
    ('DX-01', 'Developer experience', 'Testnet / localnet instructions', 3),
    ('DX-02', 'Developer experience', 'Example / demo entry point', 3),
    ('DX-03', 'Developer experience', 'Contributing guide', 2),
    ('DX-04', 'Developer experience', 'Changelog / version history', 2),
]
