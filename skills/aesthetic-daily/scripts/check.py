#!/usr/bin/env python3
"""审美日更，只读核对本机清单或 Eagle 目录。"""
import argparse
import datetime
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler

BOARDS = (
    "00 待分类", "01 场景环境", "02 角色与二次元", "03 道具与载具",
    "04 光影与色彩", "05 3D 材质与模型", "06 动效与分镜", "07 平面与运营",
)


class LocalOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def folders(tree, root_name="审美日更"):
    if not isinstance(tree, list) or not nonempty(root_name):
        return ["Eagle 目录列表或根名称无效"]
    roots = [n for n in tree if isinstance(n, dict) and n.get("name") == root_name]
    if not roots:
        return ["未找到顶层目录 " + root_name]
    if len(roots) != 1:
        return ["顶层目录重名，请先核对目标库"]
    root = roots[0]
    children = root.get("children") or []
    if not nonempty(root.get("id")) or not isinstance(children, list):
        return ["根目录数据不完整"]
    ids = {root["id"]}
    errors = []
    for name in BOARDS:
        rows = [x for x in children if isinstance(x, dict) and x.get("name") == name]
        if len(rows) != 1:
            errors.append(("同名目录 " if rows else "缺少目录 ") + name)
            continue
        fid = rows[0].get("id")
        if not nonempty(fid) or fid in ids:
            errors.append("目录标识无效 " + name)
        else:
            ids.add(fid)
    return errors


def audit_eagle(root_name):
    session = build_opener(ProxyHandler({}), LocalOnly())
    with session.open("http://127.0.0.1:41595/api/folder/list", timeout=5) as res:
        reply = json.load(res)
    if not isinstance(reply, dict) or reply.get("status") != "success":
        return ["Eagle 未能返回目录"]
    return folders(reply.get("data"), root_name)


def eligible(scores):
    return (isinstance(scores, list) and len(scores) == 6
            and all(type(x) is int and 0 <= x <= 5 for x in scores)
            and sum(scores) >= 18 and sum(x >= 3 for x in scores) >= 3
            and sum(scores[i] >= 3 for i in (2, 4, 5)) >= 2)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def nonempty(v):
    return isinstance(v, str) and bool(v.strip())


# 作品页归属与下载地址分开。辅助站的所有权仍需在实际看图时核实。
PLATFORM_DOMAINS = {
    'X': ('x.com', 'twitter.com'),
    '微博': ('weibo.com', 'weibo.cn'),
    '小红书': ('xiaohongshu.com',),
    'Pixiv': ('pixiv.net',),
    'ArtStation': ('artstation.com',),
}
PLATFORM_NAMES = {name.casefold(): name for name in PLATFORM_DOMAINS}
PLATFORM_NAMES.update({'twitter': 'X', 'x_twitter': 'X', 'weibo': '微博',
                       'xiaohongshu': '小红书', 'xhs': '小红书'})
AUXILIARY = ('画师个人网站', '游戏官方网站')
NON_PORTFOLIO = (
    'deviantart.com', 'behance.net', 'instagram.com', 'pinterest.com', 'pin.it',
    'xfolio.jp', 'github.com', 'githubusercontent.com', 'wikipedia.org',
    'wiki.gg', 'prts.wiki', 'fandom.com', 'portaly.cc', 'linktr.ee',
    't.co', 'xhslink.com', 'pixivision.net', 'pximg.net', 'twimg.com',
    'sinaimg.cn', 'xhscdn.com', 'google.com', 'bing.com', 'baidu.com',
)


def host_matches(host, domains):
    return any(host == d or host.endswith('.' + d) for d in domains)


def source_problem(row):
    label = row.get('platform')
    if not nonempty(label):
        return '缺少平台'
    label = label.strip()
    platform = PLATFORM_NAMES.get(label.casefold(), label)
    pending = row.get('state', 'pending') == 'pending'
    if pending and platform not in PLATFORM_DOMAINS and platform not in AUXILIARY:
        return '来源不在允许范围'
    source = row.get('source')
    if not nonempty(source):
        return '辅助网站缺少作品页' if pending and platform in AUXILIARY else None
    try:
        url = urlsplit(source.strip())
        host = (url.hostname or '').rstrip('.').lower()
        if (url.scheme not in ('https', 'http') or '.' not in host or
                url.username is not None or url.password is not None or
                any(c.isspace() for c in host) or '\\' in url.netloc):
            return '来源需为作品页网址'
        _ = url.port
    except ValueError:
        return '来源需为作品页网址'
    if not pending:
        return None  # 核对旧记录时仍检查网址格式，保留当时的来源。
    if platform in PLATFORM_DOMAINS:
        if not host_matches(host, PLATFORM_DOMAINS[platform]):
            return '作品页域名与平台不一致'
    elif (row.get('site_verified') is not True or host_matches(host, NON_PORTFOLIO)
          or any(host_matches(host, domains) for domains in PLATFORM_DOMAINS.values())):
        return '请核实画师个人网站或游戏官方网站'
    return None


def audit(doc):
    if not isinstance(doc, dict) or not nonempty(doc.get('session')) or not isinstance(doc.get('items'), list):
        return {'errors': ['需要 session 字符串及 items 数组']}
    errors, seen, counts, verified = [], {}, Counter(), set()
    for n, row in enumerate(doc['items'], 1):
        if not isinstance(row, dict):
            errors.append(f'第 {n} 项不是对象')
            continue
        problems = []
        for field in ('name', 'platform', 'reason', 'file'):
            if not nonempty(row.get(field)):
                problems.append('缺少 ' + field)
        for field in ('source', 'author', 'posted_by', 'published'):
            if row.get(field) is not None and not isinstance(row[field], str):
                problems.append(field + ' 应为文字或空')
        if row.get('reviewed') is not True:
            problems.append('未确认实看图片并能判断六项')
        if not eligible(row.get('scores')):
            problems.append('六维格式或通过线不满足')
        if row.get('board') not in tuple(f'{i:02d}' for i in range(8)):
            problems.append('板块须为 00–07')
        try:
            date = row.get('date')
            if datetime.date.fromisoformat(date).isoformat() != date:
                raise ValueError()
        except (TypeError, ValueError):
            problems.append('缺少或无效的采集日期')
        source = row.get('source') or ''
        state = row.get('state')
        issue = source_problem(row)
        if issue and nonempty(row.get('platform')):
            problems.append(issue)
        if 'image_kind' in row and row['image_kind'] not in ('original', 'preview', 'thumbnail'):
            problems.append('图片版本无效，纯链接不能入选')
        if state not in ('pending', 'submitted', 'verified'):
            problems.append('缺失或无效的提交状态')
        else:
            counts[state] += 1
        if state == 'verified':
            eid = row.get('eagle_id')
            if not nonempty(eid) or eid in verified:
                problems.append('缺少或重复使用 Eagle 条目 ID')
            else:
                verified.add(eid)
        if nonempty(row.get('file')):
            path = Path(row['file'])
            try:
                if not path.is_absolute() or not path.is_file() or not path.stat().st_size:
                    problems.append('文件不存在、为空或路径非绝对路径')
                elif isinstance(source, str):
                    key = (str(date), source.strip(), digest(path))
                    if key in seen:
                        problems.append(f'与第 {seen[key]} 项同日同源同文件')
                    seen.setdefault(key, n)
            except (ValueError, OSError):
                problems.append('无法读取本地文件')
        if problems:
            errors.append(f'第 {n} 项 ' + '，'.join(problems))
    return {'session': doc['session'], 'items': len(doc['items']),
            'declared_states': dict(counts), 'errors': errors}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--eagle', action='store_true', help='只读核对当前 Eagle 文件夹')
    p.add_argument('--manifest', type=Path, help='本机单场 manifest.json')
    p.add_argument('--root', default='审美日更', help='核对指定名称的顶层目录，仅用于 --eagle')
    args = p.parse_args()
    if not (args.eagle or args.manifest):
        p.error('指定 --manifest 或 --eagle')
    result = {'read_only': True}
    if args.manifest:
        try:
            result['manifest'] = audit(json.loads(args.manifest.read_text(encoding='utf-8')))
        except (OSError, ValueError) as e:
            result['manifest'] = {'errors': ['读取清单失败 ' + type(e).__name__]}
    if args.eagle:
        try:
            errors = audit_eagle(args.root)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            errors = ['无法核对本机 Eagle 目录 ' + type(e).__name__]
        result['eagle'] = {'errors': errors, 'folders_match': not errors}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(any(v.get('errors') for v in result.values() if isinstance(v, dict)))


if __name__ == '__main__':
    sys.exit(main())
