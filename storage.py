"""Atomic local JSON files. No credentials or network access belong here."""
import json
import os
from pathlib import Path
import tempfile
import html
from evidence import resolve_evidence
import math
import re
from datetime import datetime, timezone


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def application_dir():
    return Path.home() / "Library" / "Application Support" / "LeadPilot"


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def read_json(path):
    path = Path(path)
    if path.stat().st_size > 5_000_000:
        raise ValueError("This file exceeds the 5 MB report limit.")
    return json.loads(path.read_text(encoding="utf-8"))


def validate_report(report):
    # Imports are local to keep the collector/storage dependency one-way at startup.
    from agents import ROLES, validate_output
    from research import normalize_url
    fields = {"schema_version", "started_at", "completed_at", "model", "sources", "agents", "timings", "report", "warnings", "user_supplied_selling_context"}
    if not isinstance(report, dict) or set(report) != fields or report["schema_version"] not in (1, 2):
        raise ValueError("This is not a complete LeadPilot report (schema version 1).")
    for field in ("started_at", "completed_at"):
        datetime.fromisoformat(report[field])
    roles = tuple(r for r in ROLES if r != "auditor") if report["schema_version"] == 1 else ROLES
    if set(report["agents"]) != set(roles) or set(report["timings"]) != set(roles):
        raise ValueError("A saved run must contain all required actual agent outputs and timings.")
    if not isinstance(report["sources"], list) or not report["sources"]:
        raise ValueError("Source snapshots are missing.")
    ids = set()
    for source in report["sources"]:
        if not isinstance(source, dict) or not all(isinstance(source.get(field), str) and source[field] for field in ("id", "url", "title", "text", "origin")):
            raise ValueError("Malformed source snapshot.")
        if not re.fullmatch(r"[SP][1-9]\d*", source["id"]) or source["id"] in ids:
            raise ValueError("Source IDs must be valid and unique.")
        ids.add(source["id"])
        normalize_url(source["url"])  # Syntactic validation only: offline replay never resolves DNS.
        if source["origin"] == "fetched":
            datetime.fromisoformat(source["fetched_at"])
        elif source["origin"] != "user-provided, not fetched":
            raise ValueError("Unknown source provenance.")
    for role in roles:
        subset = [s for s in report["sources"] if s["id"].startswith("S" if role == "seller" else "P")] if role in ("seller", "prospect") else report["sources"]
        validate_output(role, report["agents"][role], subset)
        timing = report["timings"][role]
        if type(timing) not in (int, float) or not math.isfinite(timing) or timing < 0:
            raise ValueError("Invalid recorded agent duration.")
    if report["report"] != report["agents"]["reviewer"]["revised_report"]:
        raise ValueError("The displayed report differs from the recorded reviewer output.")
    if not isinstance(report["warnings"], list) or any(not isinstance(w, str) for w in report["warnings"]):
        raise ValueError("Invalid report warnings.")
    reject_secrets(report)
    return report


def reject_secrets(value):
    if isinstance(value, dict):
        for field, child in value.items():
            if field.lower() in ("key", "api_key", "openrouter_api_key", "authorization", "password", "token"):
                raise ValueError("Credentials cannot be stored in reports.")
            reject_secrets(child)
    elif isinstance(value, list):
        for child in value:
            reject_secrets(child)
    elif isinstance(value, str) and re.search(r"sk-or-[A-Za-z0-9_-]{16,}", value):
        raise ValueError("An API credential was found in report data; saving was blocked.")


def save_report(report, path=None):
    validate_report(report)
    path = Path(path) if path else application_dir() / "reports" / (report["completed_at"].replace(":", "-") + ".json")
    write_json(path, report)
    return path


def load_report(path):
    try:
        return validate_report(read_json(path))
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError("Malformed or incomplete LeadPilot report.") from error


def report_sections(report):
    agents, draft = report["agents"], report["report"]
    sections = []
    for role, label in (("seller", "Seller"), ("prospect", "Prospect")):
        profile = agents[role]
        claim_field = "capabilities" if role == "seller" else "business_signals"
        claims = [item["claim"] + " " + " ".join("[" + s + "]" for s in item["source_ids"]) for item in profile[claim_field]]
        sections.append((label + ": " + profile["company"], [profile["summary"]] + claims + ["Unknowns: " + "; ".join(profile["unknowns"])]))
    opportunities = agents["opportunities"]["opportunities"]
    for index, opportunity in enumerate(opportunities, 1):
        sections.append((f"Opportunity {index}: " + opportunity["title"], [opportunity["status"],
                         "Seller capability: " + opportunity["seller_capability"],
                         "Prospect signal: " + opportunity["prospect_signal"], opportunity["rationale"],
                         "Evidence: " + " ".join("[" + s + "]" for s in opportunity["source_ids"])]))
    if not opportunities:
        sections.append(("Opportunities", ["No sufficiently useful match was identified in the collected evidence."]))
    sections.extend([("Meeting brief", [draft["meeting_brief"]]), ("Discovery questions", draft["discovery_questions"]),
                     ("30-second pitch", [draft["pitch"]]), ("Email draft", ["Subject: " + draft["email_subject"], draft["email_body"]])])
    if "auditor" in agents:
        audit_checks = [c["verdict"] + ": " + c["claim"] + " — " + c["reason"] + " " + " ".join(resolve_evidence(e, report["sources"]) + " [" + e["source_id"] + "]" for e in c["evidence"]) for c in agents["auditor"]["checks"]]
        sections.append(("Evidence audit", audit_checks))
    checks = []
    for check in agents["reviewer"]["checks"]:
        checks.append(("Supported: " if check["supported"] else "Flagged: ") + check["claim"] + " — " + check["reason"] + " " + " ".join("[" + s + "]" for s in check["source_ids"]))
    sections.append(("Claims reviewed", checks + ["The model reviewer is not a guarantee of truth. Check the source snapshots and validate hypotheses in discovery."]))
    sections.append(("Limitations & warnings", report["warnings"] or ["Research covers only the supplied sites and a few linked pages; it is not comprehensive Internet research."]))
    if report["user_supplied_selling_context"]:
        sections.append(("User-supplied selling context", [report["user_supplied_selling_context"]]))
    return sections


def report_html(report):
    ids = {s["id"] for s in report["sources"]}
    def text(value):
        safe = html.escape(value).replace("\n", "<br>")
        return re.sub(r"\[([SP]\d+)\]", lambda m: '<a href="source:' + m[1] + '">[' + m[1] + ']</a>' if m[1] in ids else m[0], safe)
    parts = ['<html><head><style>body{color:#243444;font-size:14px}h1{font-size:24px}h2{font-size:18px;margin-top:24px}p{line-height:145%}a{color:#087568}</style></head><body>', "<h1>Sales briefing</h1>"]
    for heading, paragraphs in report_sections(report):
        parts.append("<h2>" + text(heading) + "</h2>")
        parts.extend("<p>" + text(p) + "</p>" for p in paragraphs)
    parts.append("<h2>Source snapshots</h2>")
    for source in report["sources"]:
        date = source.get("fetched_at") or source.get("provided_at", "unknown date")
        parts.append('<p><a href="source:' + source["id"] + '">[' + source["id"] + "] " + text(source["title"]) + "</a><br>" + text(source["url"]) + "<br>" + text(source["origin"] + " · " + date) + "</p>")
    return "".join(parts) + "</body></html>"


def report_markdown(report):
    parts = ["# LeadPilot sales briefing", "Recorded on " + report["completed_at"] + "; model: " + report["model"]]
    for heading, paragraphs in report_sections(report):
        parts.extend(["## " + heading, "\n\n".join(paragraphs)])
    parts.append("## Sources")
    for source in report["sources"]:
        parts.append(f"[{source['id']}] {source['title']} — {source['url']}\n\n{source['origin']}; {source.get('fetched_at') or source.get('provided_at')}")
    return "\n\n".join(parts) + "\n"
