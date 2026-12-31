#!/usr/bin/env python3
"""只读汇总日更与二筛。只向工作目录 weekly/ 写复盘资料，无第三方依赖。"""

import argparse
import collections
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler
from check import LocalOnly, BOARDS, USES, PHOTO_TAGS, directory_map, eligible, valid_six
from weekly_view import render

REF = Path(__file__).resolve().parents[1] / "references"
CN = dt.timezone(dt.timedelta(hours=8))
DAILY = Path.home() / "Downloads" / "aesthetic-daily"
EXT = {".jpg", ".jpeg", ".webp", ".png", ".avif", ".gif", ".tif", ".tiff", ".bmp", ".heic"}
DAY = dt.timedelta(days=1)
Counter = collections.Counter


def read(path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=path.parent, mode="w", encoding="utf-8", delete=False
    ) as fp:
        json.dump(obj, fp, ensure_ascii=False, indent=2)
        fp.write("\n")
    os.replace(fp.name, path)


def window(end):
    final = dt.date.fromisoformat(end) if end else dt.datetime.now(CN).date() - DAY
    return [(final - i * DAY).isoformat() for i in range(6, -1, -1)]


def tag(item, key):
    for t in item.get("tags") or []:
        m = re.fullmatch(re.escape(key) + r"[:：]\s*(.+)", t)
        if m:
            return m[1].strip()
    return ""


def field(item, key):
    m = re.search("^" + re.escape(key) + r"[:：][ \t]*([^\n]+)", item.get("annotation") or "", re.M)
    return tag(item, key) or (m[1].strip() if m else "")


def day(item):
    for raw in (
        field(item, "采集日期"),
        field(item, "批次"),
        field(item, "采集场次"),
        tag(item, "日期"),
    ):
        try:
            return dt.date.fromisoformat(raw[:10]).isoformat()
        except ValueError:
            pass
    return ""


def score(item):
    text = item.get("annotation") or ""
    m = re.search(r"(?:评分|六维)[:：]\s*([0-5](?:\s*/\s*[0-5]){5})(?!\d)", text)
    if not m:
        m = re.search(r"(主[0-5]\s*环[0-5]\s*光[0-5]\s*情[0-5]\s*构[0-5]\s*风[0-5])", text)
    if m:
        six = list(map(int, re.findall("[0-5]", m[1])))
        return dict(six=six, total=sum(six), kind="日更六维")
    m = re.search(
        r"(?:总分|评分)[:：]\s*(\d{1,2})(?=/30|\s|$)",
        text + "\n" + "\n".join(item.get("tags") or []),
    )
    if m and int(m[1]) <= 30:
        return dict(six=None, total=int(m[1]), kind="日更总分")
    return dict(six=None, total=None, kind="缺原分")


def library(root_name):
    op = build_opener(ProxyHandler({}), LocalOnly())
    with op.open("http://127.0.0.1:41595/api/library/info", timeout=6) as res:
        data = json.load(res)["data"]
    mapping = directory_map(data["folders"], root_name)
    root = next(r for r in data["folders"] if isinstance(r, dict) and r.get("name") == root_name)
    ids = {fid: name[:2] if name in BOARDS else name for name, fid in mapping.items()}
    lib = Path(data["library"]["path"])
    if not lib.is_absolute() or not (lib / "images").is_dir() or (lib / "images").is_symlink():
        raise ValueError("请打开本机目标 Eagle 素材库")
    return lib.resolve(), root["id"], ids


def source_url(value):
    try:
        u = urlsplit(value)
        if (
            u.scheme in ("http", "https")
            and u.hostname
            and u.username is None
            and u.password is None
        ):
            return value
    except ValueError:
        pass
    return ""


def safe_hash(path, cache):
    st = path.stat()
    key = str(path)
    stamp = [st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino]
    if cache.get(key, [])[:4] == stamp:
        return cache[key][4]
    if not st.st_size:
        raise ValueError("empty")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    cache[key] = stamp + [h.hexdigest()]
    return h.hexdigest()


def load_runs(work, days, errors):
    # Verified records can supply missing collection dates even on historical items.
    out = {}
    pending = []
    ambiguous = set()
    for p in sorted((work / "runs").glob("*/manifest.json")):
        if p.is_symlink() or p.parent.is_symlink():
            continue
        try:
            for it in read(p)["items"]:
                date = it.get("date")
                if dt.date.fromisoformat(date).isoformat() != date or date > days[-1]:
                    continue
                state = it.get("state")
                if state == "verified" and it.get("eagle_id"):
                    eid = it["eagle_id"]
                    if eid in out and out[eid] != it:
                        ambiguous.add(eid)
                    else:
                        out[eid] = it
                elif date in days and state in ("pending", "submitted"):
                    pending.append([p.parent.name, it.get("name"), state])
        except (AttributeError, KeyError, TypeError, ValueError, OSError):
            errors.append("场次异常 " + p.parent.name)
    if ambiguous:
        errors.append(f"{len(ambiguous)} 个回执有冲突，未引用其清单")
        for eid in ambiguous:
            out.pop(eid)
    return out, pending


def canonical_key(h, aliases):
    seen = set()
    while h in aliases:
        if h in seen:
            raise ValueError("同图映射存在循环")
        seen.add(h)
        h = aliases[h]
    return h


def selected_files(drive, cache, aliases, errors):
    selected = collections.defaultdict(list)
    files = set()
    for f in sorted(drive.rglob("*")):
        if (
            f.is_symlink()
            or f.suffix.lower() not in EXT
            or not f.is_file()
            or drive not in f.resolve().parents
        ):
            continue
        try:
            h = safe_hash(f, cache)
        except (OSError, ValueError) as exc:
            errors.append(f"二筛不可读 {f.name} {exc}")
            continue
        files.add(h)
        selected[canonical_key(h, aliases)].append(str(f.relative_to(drive)))
    if not selected:
        raise ValueError("二筛为空或未同步，保留上次复盘")
    return selected, files


def original_path(folder, item):
    ext = item["ext"].lower()
    if "." + ext not in EXT:
        raise ValueError("暂不支持此格式")
    path = folder / (item["name"] + "." + item["ext"])
    if path.parent != folder or path.is_symlink():
        raise ValueError("图像路径无效")
    if path.is_file():
        return path
    choices = [
        x
        for x in folder.iterdir()
        if x.suffix.lower() == "." + ext
        and not x.stem.endswith("_thumbnail")
        and not x.is_symlink()
        and x.is_file()
    ]
    if len(choices) != 1:
        raise ValueError("原图缺失或多义")
    return choices[0]


def eagle_rows(context, days, manifests, aliases, reviews, cache, errors):
    lib, root_id, ids = context
    rows = []
    undated = []
    for folder in sorted((lib / "images").glob("*.info")):
        meta = folder / "metadata.json"
        if folder.is_symlink() or meta.is_symlink() or not meta.is_file():
            continue
        try:
            o = read(meta)
            membership = o.get("folders") or []
            labels = [ids[x] for x in membership if x in ids]
            boards = [label for label in labels if label not in USES]
            uses = [label for label in USES if label in labels]
            if not labels and root_id not in membership:
                continue
            if o.get("isDeleted"):
                continue
            ev = manifests.get(o["id"], {})
            date = min((d for d in (day(o), ev.get("date")) if d), default="")
            if not date:
                undated.append(o["id"])
                continue
            if date > days[-1]:
                continue
            path = original_path(folder, o)
            h = safe_hash(path, cache)
            key = canonical_key(h, aliases)
            source = (o.get("url") or field(o, "来源") or ev.get("source") or "").splitlines()
            url = source_url(source[0].strip()) if source else ""
            author = (field(o, "作者") or ev.get("author") or "").strip()
            sc = score(o)
            if ev.get("reviewed") is True and eligible(ev.get("scores")) and ev["date"] == date:
                sc = dict(six=ev["scores"], total=sum(ev["scores"]), kind="日更清单")
            review = reviews.get(key)
            if review is not None and not (
                isinstance(review, dict)
                and review.get("reason")
                and review.get("reviewed") is True
                and valid_six(review.get("six"))
            ):
                errors.append("复评分数或证据需核查 " + o["id"])
                review = None
            rows.append(
                dict(
                    id=o["id"],
                    key=key,
                    sha=h,
                    author=author,
                    posted_by=field(o, "发帖") or ev.get("posted_by") or "",
                    date=date,
                    board=boards[0] if len(boards) == 1 else "待核",
                    uses=uses,
                    photo_tags=[t for t in PHOTO_TAGS if t in (o.get("tags") or [])],
                    name=o["name"],
                    url=url,
                    platform=field(o, "平台") or ev.get("platform") or "",
                    path=str(path),
                    score=sc,
                    review=review,
                )
            )
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            errors.append(folder.name + " " + str(exc))
    return rows, undated


def summarize(rows, selected, days):
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r["key"]].append(r)
    bucket = []
    base = []
    for key, history in groups.items():
        history = sorted(history, key=lambda r: (r["date"], r["id"]))
        inweek = [r for r in history if r["date"] in days]
        # 合并已经判定为同一作品的用途，仍保留最早采集记录。
        labels = {field: sorted({v for r in history for v in r.get(field, [])})
                  for field in ("uses", "photo_tags")}
        first = dict(history[0], **labels)
        if key in selected:
            base.append(dict(first, files=selected[key], seen_ids=[h["id"] for h in history]))
        if inweek:
            item = dict(
                inweek[0],
                first=first["date"],
                picked=key in selected,
                ids=[r["id"] for r in inweek],
                **labels,
            )
            bucket.append(item)
    bucket.sort(key=lambda r: (r["date"], r["board"], r["id"]))
    return bucket, sorted(base, key=lambda r: (r["date"], r["id"]))


# Author names provide leads only. Never promote a candidate solely from labels.
def category(row):
    who = row["author"]
    if row["platform"].casefold() == "github":
        return "渲染或素材署名"
    if re.search(
        r"工作室|studio|official|官方|团队|转载|games\b|[＆&；]|原场景|扫描模型", who, re.I
    ):
        return "团队或合作待核"
    return ""


def author_stats(rows, bucket, days, selected, known):
    prior = {r["author"].casefold() for r in rows if r["date"] < days[0] and r["author"]}
    people = collections.defaultdict(list)
    for r in bucket:
        if r["author"] and r["first"] >= days[0]:
            people[r["author"]].append(r)
    candidates = []
    # 只在作者与来源均可核回的独立画面上检查历史复评，数量达标仍需核对本人。
    history = collections.defaultdict(dict)
    first_seen = {}
    for row in sorted(rows, key=lambda x: (x["date"], x["id"])):
        original_date = first_seen.setdefault(row["key"], row["date"])
        if row["author"] and row["url"] and row["review"] and eligible(row["review"]["six"]):
            # 以后补齐来源时，只更新证据，不新增采集日。
            evidence = dict(row, date=original_date, source_date=row["date"])
            history[row["author"]].setdefault(row["key"], evidence)
    history_checks = []
    for who, works in history.items():
        if who.casefold() in known or any(category(w) for w in works.values()):
            continue
        stamps = {x["date"] for x in works.values()}
        mean = sum(sum(x["review"]["six"]) for x in works.values()) / len(works)
        if len(works) >= 3 and len(stamps) >= 2 and mean >= 20:
            history_checks.append(
                dict(
                    name=who,
                    dates=sorted(stamps),
                    mean=round(mean, 2),
                    hits=sum(key in selected for key in works),
                    evidence=[
                        dict(
                            id=x["id"],
                            date=x["date"],
                            source_date=x["source_date"],
                            key=x["key"],
                            source=x["url"],
                            six=x["review"]["six"],
                        )
                        for x in works.values()
                    ],
                )
            )
    history_checks.sort(key=lambda row: (-row["hits"], -row["mean"], row["name"]))
    for who, items in people.items():
        if who.casefold() in known:
            continue
        status = "过往有记录" if who.casefold() in prior else "首次见此署名"
        status = next((category(i) for i in items if category(i)), status)
        scores = [x["score"]["total"] for x in items if x["score"]["total"] is not None]
        checked = [x for x in items if x["review"]]
        passed = [x for x in checked if eligible(x["review"]["six"])]
        avg = sum(sum(x["review"]["six"]) for x in passed) / len(passed) if passed else None
        gate = len(passed) >= 3 and len(set(x["date"] for x in passed)) >= 2 and avg >= 20
        candidates.append(
            dict(
                name=who,
                kind=status,
                items=len(items),
                days=len(set(x["date"] for x in items)),
                picks=sum(x["picked"] for x in items),
                reviewed=len(checked),
                passed=len(passed),
                passed_mean=round(avg, 2) if avg is not None else None,
                check_identity=gate and status in ("首次见此署名", "过往有记录"),
                scored=len(scores),
                original_mean=round(sum(scores) / len(scores), 2) if scores else None,
                ids=[x["id"] for x in items],
            )
        )
    candidates.sort(key=lambda c: (-c["picks"], -c["items"], c["name"]))
    return candidates, history_checks


def run(work, drive, context, days):
    lib, root_id, _ = context
    output = work / "weekly"
    report = output / (days[0] + "_" + days[-1])
    for path in (output, report):
        if path.is_symlink():
            raise ValueError("复盘目录不可使用符号链接")
        for root in (drive, lib, REF.parent):
            if root in (path, *path.parents) or path in root.parents:
                raise ValueError("复盘目录不可与二筛、图库或技能目录重叠")
    if lib in (drive, *drive.parents) or drive in lib.parents:
        raise ValueError("二筛文件夹不可与 Eagle 库重叠")
    scope = dict(library=str(lib), root=root_id, selected=str(drive))
    if read(output / "scope.json", scope) != scope:
        raise ValueError("复盘来源与上次不同，请通过 --work 指定独立工作目录")
    cache = read(output / "hash-cache.json", {})
    aliases = read(output / "confirmed-variants.json", {})
    for k, v in aliases.items():
        if not all(isinstance(x, str) and re.fullmatch("[0-9a-f]{64}", x) for x in (k, v)):
            raise ValueError("同图映射需要小写 SHA256")
        canonical_key(k, aliases)
    names = read(output / "known-artists.json", [])
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
        raise ValueError("known-artists.json 需要署名数组")
    known = {v.strip().casefold() for v in names if v.strip()}
    reviews = read(output / "reviews.json", {})
    if not isinstance(reviews, dict) or not isinstance(cache, dict):
        raise ValueError("请核对复评文件及缓存")
    errors = []
    selected, files = selected_files(drive, cache, aliases, errors)
    manifests, pending = load_runs(work, days, errors)
    rows, undated = eagle_rows(context, days, manifests, aliases, reviews, cache, errors)
    bucket, base = summarize(rows, selected, days)
    if not rows:
        raise ValueError("没有可核对的采集记录，保留上次复盘")
    if not base:
        errors.append("没有匹配的二筛图，请核对目录、原图版本和同步状态")
    if not bucket:
        errors.append("本期未找到带采集日期的图片，请检查场次和连接")
    if (not base or not bucket) and (report / "inventory.json").exists():
        raise ValueError("本期或二筛匹配为空，保留已有报告")
    raw = [r for r in rows if r["date"] in days]
    candidates, history_checks = author_stats(rows, bucket, days, selected, known)
    matched = {r["key"] for r in base}
    missing = {k: v for k, v in selected.items() if k not in matched}
    facts = dict(
        days=days,
        raw=len(raw),
        hashes=len(set(x["sha"] for x in raw)),
        works=len(bucket),
        first_seen=sum(x["first"] >= days[0] for x in bucket),
        picked=sum(x["picked"] for x in bucket),
        drive_files=sum(map(len, selected.values())),
        drive_hashes=len(files),
        drive_groups=len(selected),
        matched=len(base),
        undated=undated,
        unmatched=missing,
        errors=errors,
        platforms=Counter(x["platform"] for x in raw),
        daily=Counter(x["date"] for x in raw),
        pending=pending,
        original_scores=Counter(x["score"]["kind"] for x in bucket),
        uses={u: sum(u in x["uses"] for x in bucket) for u in USES},
        picked_uses={u: sum(x["picked"] and u in x["uses"] for x in bucket) for u in USES},
        unclassified_uses=sum(not x["uses"] for x in bucket),
    )
    old_reports = sorted(
        d
        for d in output.glob("????-??-??_????-??-??")
        if d.name < report.name and not d.is_symlink() and (d / "inventory.json").is_file()
    )
    if old_reports:
        before = read(old_reports[-1] / "inventory.json")
        previous_keys = {canonical_key(o["key"], aliases) for o in before["samples"]}
        facts["comparison"] = old_reports[-1].name
        facts["new_selections"] = [x["id"] for x in base if x["key"] not in previous_keys]
        facts["new_older_selections"] = [
            x["id"] for x in base if x["key"] not in previous_keys and x["date"] < days[0]
        ]
    else:
        facts["comparison"] = None
    write(output / "scope.json", scope)
    write(output / "hash-cache.json", cache)
    evidence_ids = {x["id"] for a in history_checks for x in a["evidence"]}
    evidence = [dict(r, picked=r["key"] in selected) for r in rows if r["id"] in evidence_ids]
    snapshot = dict(
        summary=facts,
        week=bucket,
        authors=candidates,
        observation_checks=history_checks,
        evidence=evidence,
        samples=base,
        verified_manifest_ids=sorted({r["id"] for r in raw if r["id"] in manifests}),
        entries=raw,
    )
    write(report / "inventory.json", snapshot)
    render(report, snapshot, read(report / "notes.json", {}))
    return report, facts


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--end", help="末日 YYYY-MM-DD，默认北京时间昨天")
    p.add_argument("--root", default="审美日更", help="Eagle 顶层目录名")
    p.add_argument("--selected", type=Path, required=True, help="手选图片文件夹，包含子目录")
    p.add_argument("--work", type=Path, default=DAILY, help="本机工作目录")
    args = p.parse_args()
    try:
        days = window(args.end)
        drive = args.selected.expanduser().resolve()
        if not drive.is_dir():
            raise ValueError("请确认二筛文件夹可读且已同步")
        report, facts = run(args.work.expanduser().resolve(), drive, library(args.root), days)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        p.exit(1, f"未完成复盘，请核对 Eagle 和本机文件。{exc}\n")
    print(
        json.dumps(
            {k: facts[k] for k in ("days", "raw", "works", "picked", "matched", "errors")},
            ensure_ascii=False,
        )
    )
    print(report / "周复盘.html")


if __name__ == "__main__":
    main()
