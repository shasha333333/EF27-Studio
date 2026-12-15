# -*- coding: utf-8 -*-
"""包内校验（由 release 在最终 ZIP 解压出的 package_root 里以 cwd 运行）。

退出码：0 通过；1 校验失败；2 命令/输入错误。
检查：当前目录是 package_root、entry 存在、无 forbidden 文件。
"""
import argparse
import fnmatch
import json
import os
import sys
from pathlib import Path


def _render(text, version):
    return text.replace('{version}', version)


def _forbidden_hit(rel, patterns):
    rel = rel.replace('\\', '/')
    parts = [p for p in rel.split('/') if p]
    for pat in patterns:
        if pat.endswith('/'):
            name = pat.rstrip('/')
            if any(fnmatch.fnmatchcase(part.casefold(), name.casefold()) for part in parts):
                return pat
        else:
            if fnmatch.fnmatchcase(os.path.basename(rel).casefold(), pat.casefold()):
                return pat
            if fnmatch.fnmatchcase(rel.casefold(), pat.casefold()):
                return pat
    return None


def verify(release_json, version):
    with open(release_json, encoding='utf-8') as fh:
        spec = json.load(fh)
    package_root = _render(str(spec.get('package_root', '')), version).replace('\\', '/').rstrip('/')
    entry = _render(str(spec.get('entry', '')), version).replace('\\', '/')
    if not package_root or not entry:
        raise ValueError('release.json 缺少 package_root 或 entry')
    cwd = Path.cwd().resolve()
    base = Path(package_root).name
    errors = []
    if base and base != '.' and cwd.name.casefold() != base.casefold():
        errors.append('当前目录不是 package_root：期望 %s，实际 %s' % (base, cwd.name))
    if not (cwd / entry).is_file():
        errors.append('入口文件不存在：%s' % entry)
    patterns = spec.get('forbidden', []) or []
    for dirpath, dirnames, filenames in os.walk(cwd):
        for name in list(dirnames) + list(filenames):
            full = Path(dirpath) / name
            rel = full.relative_to(cwd).as_posix()
            hit = _forbidden_hit(rel, patterns)
            if hit:
                errors.append('命中禁用项 %s：%s' % (hit, rel))
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--release-json', required=True)
    ap.add_argument('--version', required=True)
    args = ap.parse_args(argv)
    try:
        errors = verify(args.release_json, args.version)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({'ok': False, 'errors': [str(exc)]}, ensure_ascii=False))
        return 2
    print(json.dumps({'ok': not errors, 'errors': errors}, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == '__main__':
    raise SystemExit(main())
