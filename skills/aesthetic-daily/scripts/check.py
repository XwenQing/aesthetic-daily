#!/usr/bin/env python3
"""审美日更，只读核对本机清单或 Eagle 目录。"""
import argparse
import datetime
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler

VERSION = "0.4.0"
PHOTO = "Cosplay 摄影"
USES = ("审美主选", "技法参考", PHOTO)
PHOTO_TAGS = ("张力动作", "合成场景")
BOARDS = (
    "00 待分类", "01 场景环境", "02 角色与二次元", "03 道具与载具",
    "04 光影与色彩", "05 3D 材质与模型", "06 动效与分镜", "07 平面与运营",
)


class LocalOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def folders(tree, root_name="审美日更", require_uses=False):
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
    for name in BOARDS + USES:
        rows = [x for x in children if isinstance(x, dict) and x.get("name") == name]
        if name in USES and not require_uses and not rows:
            continue
        if len(rows) != 1:
            errors.append(("同名目录 " if rows else "缺少目录 ") + name)
            continue
        fid = rows[0].get("id")
        if not nonempty(fid) or fid in ids:
            errors.append("目录标识无效 " + name)
        else:
            ids.add(fid)
    return errors


def directory_map(tree, root_name="审美日更", require_uses=False):
    errors = folders(tree, root_name, require_uses)
    if errors:
        raise ValueError("，".join(errors))
    root = next(n for n in tree if isinstance(n, dict) and n.get("name") == root_name)
    return {x["name"]: x["id"] for x in root["children"]
            if isinstance(x, dict) and x.get("name") in BOARDS + USES}


def eagle_map(root_name, require_uses=False):
    session = build_opener(ProxyHandler({}), LocalOnly())
    with session.open("http://127.0.0.1:41595/api/folder/list", timeout=5) as res:
        reply = json.load(res)
    if not isinstance(reply, dict) or reply.get("status") != "success":
        raise ValueError("Eagle 未能返回目录")
    return directory_map(reply.get("data"), root_name, require_uses)


def valid_six(scores):
    return (isinstance(scores, list) and len(scores) == 6
            and all(type(x) is int and 0 <= x <= 5 for x in scores))


def eligible(scores):
    return (valid_six(scores)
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


def check_uses(row, legacy):
    reasons = row.get('uses')
    tags = row.get('photo_tags', [])
    issues = []
    if legacy and 'uses' not in row and 'photo_tags' not in row:
        if not nonempty(row.get('reason')) or not eligible(row.get('scores')):
            issues.append('旧清单缺少理由或未过六维线')
        return issues
    if not isinstance(reasons, dict) or not reasons or set(reasons) - set(USES):
        return ['用途须为审美主选、技法参考、Cosplay 摄影中的一项或多项，各写理由']
    if any(not nonempty(reason) for reason in reasons.values()):
        issues.append('每个用途都要有具体的画面理由')
    if (not isinstance(tags, list) or any(t not in PHOTO_TAGS for t in tags)
            or len(tags) != len(set(tags)) or bool(tags) != (PHOTO in reasons)):
        issues.append('仅摄影用途需标张力动作、合成场景或两者')
    if set(reasons) - {PHOTO}:
        if not eligible(row.get('scores')):
            issues.append('主选或技法未过六维线，摄影可另判')
    elif row.get('scores') is not None and not valid_six(row['scores']):
        issues.append('摄影单选可以不打分，已给分须为六项 0–5 整数')
    if 'image_kind' not in row:
        issues.append('新清单缺少图片版本')
    return issues


def image_key(path):
    # 文件能解码才可以入选。对不同站点、不同日期的一模一样的文件只认一次。
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError('此 Python 缺少 Pillow，无法验证图片，请选用已有 Pillow 的环境') from exc
    try:
        with Image.open(path) as im:
            im.verify()
        with Image.open(path) as im:
            im.load()
    except (OSError, ValueError, SyntaxError, EOFError, Image.DecompressionBombError) as exc:
        raise ValueError('图片无法解码或损坏') from exc
    return digest(path)


def verify_memberships(rows, directories):
    boards = {name[:2]: directories[name] for name in BOARDS}
    purposes = {name: directories[name] for name in USES}
    session = build_opener(ProxyHandler({}), LocalOnly())
    verified = 0
    errors = []
    seen = set()
    if not isinstance(rows, list) or not rows:
        return {'verified': 0, 'errors': ['归档回查需提供非空数组']}
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            errors.append(f'第 {n} 项需要对象')
            continue
        eid, board = row.get('eagle_id'), row.get('board')
        uses, tags = row.get('uses'), row.get('photo_tags', [])
        if (not nonempty(eid) or eid in seen or not nonempty(board) or board not in boards
                or not isinstance(uses, (list, dict)) or any(u not in USES for u in uses)
                or len(set(uses)) != len(uses) or not isinstance(tags, list)
                or any(t not in PHOTO_TAGS for t in tags) or len(set(tags)) != len(tags)
                or (PHOTO in uses) != bool(tags)):
            errors.append(f'第 {n} 项 ID、分区、用途或摄影标签不合法或重复')
            continue
        seen.add(eid)
        url = 'http://127.0.0.1:41595/api/item/info?' + urlencode({'id': eid})
        try:
            with session.open(url, timeout=5) as response:
                obj = json.load(response)
            item = obj['data']
            if obj.get('status') != 'success' or item['id'] != eid or item.get('isDeleted'):
                raise ValueError('条目不可用')
            actual = set(item.get('folders', []))
            if (actual.intersection(boards.values()) != {boards[board]}
                    or actual.intersection(purposes.values()) != {purposes[u] for u in uses}
                    or set(item.get('tags', [])).intersection(PHOTO_TAGS) != set(tags)):
                errors.append(eid + ' 分区、用途或摄影标签不一致')
            else:
                verified += 1
        except (KeyError, OSError, ValueError, TypeError, AttributeError) as exc:
            errors.append(eid + ' 回查失败 ' + type(exc).__name__)
            if isinstance(exc, OSError):
                errors.append(f'连接中断，剩余 {len(rows) - n} 项待查')
                break
    return {'verified': verified, 'errors': errors}


def audit(doc, legacy=False):
    if not isinstance(doc, dict) or not nonempty(doc.get('session')) or not isinstance(doc.get('items'), list):
        return {'errors': ['需要 session 字符串及 items 数组']}
    errors, seen, counts, verified = [], {}, Counter(), set()
    purposes = Counter()
    photo_only = 0
    pass_count = 0
    for n, row in enumerate(doc['items'], 1):
        if not isinstance(row, dict):
            errors.append(f'第 {n} 项不是对象')
            continue
        problems = []
        for field in ('name', 'platform', 'file'):
            if not nonempty(row.get(field)):
                problems.append('缺少 ' + field)
        for field in ('source', 'author', 'posted_by', 'published'):
            if row.get(field) is not None and not isinstance(row[field], str):
                problems.append(field + ' 应为文字或空')
        if row.get('reviewed') is not True:
            problems.append('未确认实看图片')
        problems.extend(check_uses(row, legacy))
        if row.get('board') not in tuple(f'{i:02d}' for i in range(8)):
            problems.append('板块须为 00–07')
        try:
            date = row.get('date')
            if datetime.date.fromisoformat(date).isoformat() != date:
                raise ValueError()
        except (TypeError, ValueError):
            problems.append('缺少或无效的采集日期')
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
        if nonempty(row.get('file')):
            path = Path(row['file'])
            try:
                if not path.is_absolute() or not path.is_file() or not path.stat().st_size:
                    problems.append('文件不存在、为空或路径非绝对路径')
                else:
                    key = image_key(path)
                    if key in seen:
                        problems.append(f'与第 {seen[key]} 项同图，请合并用途与出处')
                    if not problems:
                        seen.setdefault(key, n)
            except ValueError as exc:
                problems.append(str(exc))
            except OSError:
                problems.append('无法读取本地文件')
        if problems:
            errors.append(f'第 {n} 项 ' + '，'.join(problems))
        else:
            if state == 'verified':
                verified.add(eid)
            chosen = row.get('uses', {})
            purposes.update(chosen.keys())
            photo_only += set(chosen) == {PHOTO}
            pass_count += eligible(row.get('scores'))
    return {'session': doc['session'], 'items': len(doc['items']),
            'valid_unique': len(doc['items']) - len(errors), 'uses': dict(purposes),
            'photo_only': photo_only, 'six_pass': pass_count,
            'declared_states': dict(counts), 'errors': errors}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--eagle', action='store_true', help='只读核对当前 Eagle 文件夹')
    p.add_argument('--manifest', type=Path, help='本机单场 manifest.json')
    p.add_argument('--root', default='审美日更', help='核对指定名称的顶层目录，用于 --eagle 或 --memberships')
    p.add_argument('--version', action='version', version='aesthetic-daily ' + VERSION)
    p.add_argument('--legacy', action='store_true', help='仅审计不含用途的历史清单')
    p.add_argument('--with-uses', action='store_true', help='同时要求三个用途目录')
    p.add_argument('--memberships', type=Path, help='核对已有 ID 的内容分区、用途和摄影标签')
    args = p.parse_args()
    if not (args.eagle or args.manifest or args.memberships):
        p.error('指定 --manifest、--eagle 或 --memberships')
    if args.with_uses and not (args.eagle or args.memberships):
        p.error('--with-uses 需要 --eagle 或 --memberships')
    result = {'read_only': True, 'validator': 'aesthetic-daily/' + VERSION}
    if args.manifest:
        try:
            result['manifest'] = audit(json.loads(args.manifest.read_text(encoding='utf-8')), args.legacy)
        except (OSError, ValueError) as e:
            result['manifest'] = {'errors': ['读取清单失败 ' + type(e).__name__]}
    if args.eagle or args.memberships:
        try:
            mapping = eagle_map(args.root, args.with_uses or bool(args.memberships))
            result['eagle'] = {'folders_match': True, 'errors': [],
                               'uses': [u for u in USES if u in mapping]}
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            result['eagle'] = {'folders_match': False, 'errors': ['无法核对目录 ' + str(exc)]}
        if args.memberships and result['eagle']['folders_match']:
            try:
                rows = json.loads(args.memberships.read_text(encoding='utf-8'))
                result['memberships'] = verify_memberships(rows, mapping)
            except (OSError, ValueError) as exc:
                result['memberships'] = {'errors': ['无法核对条目 ' + type(exc).__name__]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(any(v.get('errors') for v in result.values() if isinstance(v, dict)))


if __name__ == '__main__':
    sys.exit(main())
