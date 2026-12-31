"""本地浏览报告。仅引用本机只读原图，不上传或改变 Eagle。"""

import json
import os
import tempfile
from pathlib import Path


def render(report, snapshot, notes):
    def pack(r):
        img = Path(r["path"])
        thumb = next(
            (
                p
                for p in img.parent.glob("*_thumbnail.*")
                if p.suffix.lower() in {".png", ".webp", ".jpg", ".jpeg"} and p.is_file()
            ),
            None,
        )
        if thumb and thumb.is_symlink():
            thumb = None
        url = r["url"]
        return dict(
            id=r["id"],
            author=r["author"],
            by=r["posted_by"],
            name=r["name"],
            date=r["date"],
            platform=r["platform"],
            url=url,
            board=r["board"],
            first=r.get("first", r["date"]),
            picked=r.get("picked", True),
            uses=r.get("uses", []),
            photo_tags=r.get("photo_tags", []),
            score=r["score"],
            review=r["review"],
            src=img.as_uri(),
            thumb=(thumb or img).as_uri(),
        )

    payload = dict(
        summary=snapshot["summary"],
        artists=snapshot["authors"],
        week=list(map(pack, snapshot["week"])),
        samples=list(map(pack, snapshot["samples"])),
        notes=notes,
        checks=snapshot["observation_checks"],
        evidence=list(map(pack, snapshot["evidence"])),
    )
    doc = (Path(__file__).resolve().parents[1] / "references/weekly-view.html").read_text(
        encoding="utf-8"
    )
    data = json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c")
    with tempfile.NamedTemporaryFile(dir=report, mode="w", encoding="utf-8", delete=False) as f:
        f.write(doc.replace("/*REPORT_DATA*/", data))
    os.replace(f.name, report / "周复盘.html")
