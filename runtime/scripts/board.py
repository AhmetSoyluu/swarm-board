"""Read a Claude Code session's Swarm task labels without changing team state."""

import argparse
import json
import os
import re
import sys
import time
import unicodedata
import uuid
from collections import Counter
from datetime import datetime
from pathlib import Path

LABEL = re.compile(r"^\[(sw-[a-z0-9-]+)\]\s*", re.ASCII | re.I)
STATES = {"completed": "tamamlandı", "in_progress": "sürüyor", "pending": "sırada"}


def clean(value):
    return " ".join(
        "".join(
            " " if unicodedata.category(ch).startswith("C") else ch for ch in str(value)
        ).split()
    )


def read_record(path, root):
    if not path.resolve().is_relative_to(root) or path.is_symlink():
        raise ValueError("Unsafe path")
    obj = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(obj, dict):
        raise ValueError("Expected object")
    return obj


def snapshot(config, session_id, details_requested=False):
    session = str(uuid.UUID(session_id))
    root = Path(config).expanduser().resolve()
    team = "session-" + session[:8]
    team_file = root / "teams" / team / "config.json"
    if not team_file.is_file():
        return "Bu oturumun canlı ekip kaydı yok. Ajan panelini ve görev geçmişini kontrol et."
    try:
        info = read_record(team_file, root)
        if str(info.get("leadSessionId", "")).lower() != session:
            return "Ekip kimliği eşleşmedi. Başka oturumun kayıtları gösterilmedi."
        members = {
            clean(m["name"])
            for m in info.get("members", [])
            if isinstance(m, dict) and m.get("name") and m.get("agentType") != "team-lead"
        }
    except (OSError, ValueError, TypeError):
        return "Ekip kaydı okunamadı. Claude Code ajan panelini kontrol et."
    # Future CLI versions can move or omit Task files. Do not infer execution from membership.
    folder = root / "tasks" / team
    if not folder.resolve().is_relative_to(root):
        return "Görev klasörü yapılandırma dizininin dışında."
    records, groups, issues = {}, {}, 0
    for path in folder.glob("*.json"):
        try:
            obj = read_record(path, root)
            key = str(obj["id"])
            if not key.isascii() or not key.isdigit() or key in records:
                raise ValueError
            links = obj.get("blockedBy") or []
            if not isinstance(links, list):
                raise ValueError
            records[key] = obj
            subject = clean(obj.get("subject", ""))
            match = LABEL.match(subject)
            if match:
                groups.setdefault(match.group(1).lower(), []).append(key)
        except (KeyError, OSError, TypeError, ValueError):
            issues += 1
    lines = []
    for label, ids in sorted(groups.items()):
        counts = Counter()
        details = []
        for key in sorted(ids, key=int):
            task = records[key]
            state = STATES.get(str(task.get("status")), "bilinmiyor")
            waiting = [
                clean(dep)
                for dep in task.get("blockedBy") or []
                if records.get(str(dep), {}).get("status") != "completed"
            ]
            if state == "sırada" and waiting:
                state = "bağımlılık bekliyor"
            counts[state] += 1
            if not details_requested:
                continue
            owner = clean(task.get("owner") or "atanmadı")
            subject = LABEL.sub("", clean(task.get("subject", "")), count=1)
            note = " | beklenen " + ", ".join(waiting) if waiting and state != "tamamlandı" else ""
            details.append(f"  #{key} | {state} | {owner} | {subject}{note}")
        roster = sorted(n for n in members if n.lower().startswith(label + "-"))
        lines.append(
            f"{label} · {len(ids)} görev · " + ", ".join(f"{v} {k}" for k, v in counts.items())
        )
        if roster:
            lines.append(
                f"Kayıtlı ekip üyeleri {len(roster)}"
                + (" · " + ", ".join(roster) if details_requested else "")
            )
        lines.extend(details)
    if not groups:
        lines.append(
            "Etiketli görev kaydı görünmüyor. Ajan panelini veya konuşmadaki görev listesini kontrol et."
        )
    if issues:
        lines.append(f"Okunamayan kayıt sayısı {issues}. Bu görünüm eksik olabilir.")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Oturuma ait Swarm işlerinin salt okunur görünümü")
    parser.add_argument("session", type=uuid.UUID)
    parser.add_argument(
        "--details", action="store_true", help="Görev satırlarını ve üyeleri göster."
    )
    parser.add_argument(
        "--watch", action="store_true", help="Terminalde güncelle. Çıkmak için Ctrl+C."
    )
    args = parser.parse_args()
    root = os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude"
    last = None
    if args.watch and not sys.stdout.isatty():
        parser.error("--watch yalnız etkileşimli terminalde kullanılabilir")
    while True:
        result = snapshot(root, str(args.session), args.details)
        if last != result:
            print(datetime.now().strftime("%H:%M:%S"), result, sep="\n", flush=True)
            last = result
        if not args.watch:
            break
        time.sleep(2)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
