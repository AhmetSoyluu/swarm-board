"""Offline fixtures, visibly labelled DEMO. No model, account or host integration."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "runtime" / "scripts"))
from swarm_core import board, create


def example(name):
    return json.loads((HERE / (name + ".json")).read_text(encoding="utf-8"))


def seed(folder, team=False):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    title = "Kent ısısı araştırması" if team else "Kıyı belgeseli · 30 saniyelik tanıtım"
    scope = example("scope") if team else None
    if team:
        scope.update(
            objective="Mahalle toplantısı için kent ısısı verilerini incele.",
            purpose="İki pilot alanın seçimini desteklemek",
            audience="Mahalle sakinleri ve şehir plancıları",
            constraints="Açık veri kullan. Belirsizlikleri kaydet ve taslakları yerelde tut.",
            acceptance="Kaynakları kontrol et, sıralamayı tekrar hesapla ve çıktı sayfasını incele.",
        )
        scope["requirements"][0].update(
            text="İki bağımsız birincil veri seti kullan.",
            check="Her satırda kaynak bağlantısı, tarih, birim ve yöntem yer alıyor.",
        )
        scope["requirements"][1].update(
            text="Tek sayfalık erişilebilir bir karşılaştırma hazırla.",
            check="Okur sıralamayı yeniden hesaplayabiliyor ve sınırlamaları görebiliyor.",
        )
    run = create(folder, title, "demo", scope=scope)
    with board(folder, run, True) as h:

        def act(op, **values):
            h.now += 36
            return h.apply([dict(op=op, **values)])[0]

        if team:
            act(
                "approve",
                digest=h.team.status()["digest"],
                confirmation="Yalnızca örnek veriler için demo onayı",
            )
            act("roadmap", milestones=example("roadmap"))
            act("begin", milestone="collect", name="atlas", handle="demo-atlas")
            act("plan", plan=example("collect"))
            act("start", task="trace", name="scout", handle="demo-scout")
            act(
                "submit",
                task="trace",
                name="scout",
                result="Candidate sources and methods in the example notes",
            )
            act("start", task="trace", name="review", handle="demo-review")
            act(
                "post",
                name="review",
                to="atlas",
                text="İki veri setinin tarih aralıklarını karşılaştırıyorum.",
            )
            h.team.export()
        else:
            plan = example("swarm")
            for t, parts in zip(
                plan["tasks"],
                [
                    (
                        "Görüntü lisanslarını ve kaynak listesini kontrol et.",
                        "Kaynakları indirme veya değiştirme.",
                        "Her klip için yazar, lisans ve bağlantı mevcut.",
                    ),
                    (
                        "Renk paleti ve üç referans kare hazırla.",
                        "Ana kurgu dosyasına dokunma.",
                        "Üç kare de 1920 × 1080 ve aynı renk uzayında.",
                    ),
                    (
                        "Tanıtım kurgusunu birleştir.",
                        "Orijinal görüntüleri koru.",
                        "Çıktı tam 30 saniye. Jenerik kaynak listesiyle eşleşiyor.",
                    ),
                ],
            ):
                t["title"], t["avoid"], t["check"] = parts
            act("plan", plan=plan)
            act("start", task="sources", name="ash", handle="demo-ash")
            act("start", task="grade", name="iris", handle="demo-iris")
            act(
                "post",
                name="coordinator",
                to="visual",
                text="Açılışta gün doğumunu koruyalım. Son karede jenerik için üç saniye ayırın.",
            )
            act(
                "submit",
                name="ash",
                task="sources",
                result="Seçilen beş klibin lisanslarını kaynak tablosuna ekledim.",
            )
            act("start", name="reed", task="sources", handle="demo-reed")
            act(
                "review",
                name="reed",
                task="sources",
                verdict="pass",
                evidence="Beş kaynak ve beş kullanım izni eşleşti. Jenerikte iki isim yer alacak.",
            )
            act(
                "post",
                name="iris",
                to="visual",
                task="grade",
                text="Mavi tonlarını dengeledim. Sabah ve gün batımı karelerinde cilt tonlarını ayrı ayrı kontrol ediyorum.",
            )
            act(
                "post",
                name="coordinator",
                to="iris",
                task="grade",
                text="Referans kareleri aynı boyutta dışa aktar. Son kontrolü Reed yapacak.",
            )
        # Space the fictional events out, ending at the current clock time.
        import time

        delta = h.now - time.time()
        for table, col in [
            ("posts", "stamp"),
            ("members", "changed"),
            ("info", "created"),
            ("info", "last_progress"),
        ]:
            h.db.execute(f"UPDATE {table} SET {col}={col}-?", (delta,))
    return run


def main():
    from dashboard import launch

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--teamwork", action="store_true")
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--terminal", action="store_true")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        run = seed(temp, options.teamwork)
        try:
            launch(temp, run, terminal=options.terminal, open=options.open)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
