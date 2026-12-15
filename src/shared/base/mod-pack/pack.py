"""~mods 打包命令行。

  python pack.py 配置.json                     生成 <name>.pak/.utoc/.ucas
  python pack.py 配置.json --dry               只校验条目，不写盘
  python pack.py 配置.json --out 目录 --name X_P
  python pack.py --verify 某个.utoc            列出容器里的资源路径与大小
  python pack.py --scan-templates              重建 templates/templates.json

配置（相对配置文件所在目录）：
{
  "name": "MyMod_P",
  "out": "output",
  "items": [
    {"path": "/Game/Assets/ui/Data/Thumbnail/Skill/Tex2160/Skill_OneTouchPass",
     "image": "icon.png", "template": "skill2160", "fit": "cover"}
  ]
}
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from modpack import Container, image_item, scan_templates, write_mod  # noqa: E402


def build(config_path, out=None, name=None, dry=False):
    config_path = Path(config_path).resolve()
    config = json.loads(config_path.read_text('utf-8-sig'))
    base = config_path.parent
    folder = Path(out).resolve() if out else (base / (config.get('out') or 'output'))
    container = name or config.get('name') or 'MyMod_P'
    items = {}
    for row in config.get('items') or []:
        if 'path' not in row or 'template' not in row:
            raise SystemExit('每个条目都要有 path 和 template：%r' % row)
        size = tuple(row['size']) if row.get('size') else None
        if 'image' in row:
            items[row['path']] = image_item(base / row['image'], row['template'], size, row.get('fit', 'cover'))
        elif 'package' in row:
            from modpack import package_item
            items[row['path']] = package_item((base / row['package']).read_bytes(), row['template'])
        else:
            raise SystemExit('条目要么给 image，要么给 package：%r' % row)
    print('目标：%s  %d 个资源  →  %s' % (container, len(items), folder))
    if dry:
        from modpack import load_templates
        tmpl = load_templates(names={it['template'] for it in items.values()})
        from modpack.build import encode_item
        for path, item in sorted(items.items()):
            resource, package, record = encode_item(path, item, tmpl)
            print('  %-80s %9d B' % (resource, len(package)))
        print('只校验，没有写盘')
        return 0
    files = write_mod(folder, container, items)
    for f in files:
        print('  %s  (%d bytes)' % (f, f.stat().st_size))
    print('把这 3 个文件放进游戏的 PesConsole\\Content\\Paks\\~mods\\ 即可')
    return 0


def verify(utoc):
    container = Container(utoc)
    print('%s：%d 个资源' % (utoc, len(container.paths)))
    for path in sorted(container.paths):
        print('  %-90s %9d B' % (path, len(container.read_chunk(container.paths[path]))))
    return 0


def main():
    parser = argparse.ArgumentParser(description='ef27 ~mods 打包')
    parser.add_argument('config', nargs='?', help='配置文件')
    parser.add_argument('--out')
    parser.add_argument('--name')
    parser.add_argument('--dry', action='store_true')
    parser.add_argument('--verify', metavar='UTOC')
    parser.add_argument('--scan-templates', action='store_true')
    args = parser.parse_args()
    if args.scan_templates:
        table = scan_templates()
        for key, row in sorted(table.items()):
            info = row['info']
            print('  %-16s %-8s %dx%d  mips=%d  %d B' % (key, info['format'], info['width'],
                                                         info['height'], info['mips'], row['bytes']))
        return 0
    if args.verify:
        return verify(args.verify)
    if not args.config:
        parser.print_help()
        return 1
    return build(args.config, args.out, args.name, args.dry)


if __name__ == '__main__':
    sys.exit(main())
