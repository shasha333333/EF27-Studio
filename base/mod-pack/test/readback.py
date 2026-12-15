"""把容器里的贴图抽回来，和源图逐像素比（验证尺寸/BGRA 顺序/内容没错）。"""
import sys
import struct
from pathlib import Path

sys.path.insert(0, 'work/ef27-mod-pack')
from PIL import Image, ImageChops
from modpack import Container
from modpack.uasset import package_names

utoc, source_dir = Path(sys.argv[1]), Path(sys.argv[2])
container = Container(utoc)
for path in sorted(container.paths):
    raw = container.read_chunk(container.paths[path])
    names = package_names(raw)
    fmt = next(n for n in names if n.startswith('PF_'))
    header = struct.unpack_from('<16I', raw)
    at = raw.find(fmt.encode() + b'\0', header[13] + header[14])
    w, h, _ = struct.unpack_from('<iii', raw, at - 16)
    need = w * h * 4
    pixels = raw[len(raw) - 24 - need:len(raw) - 24]
    img = Image.frombytes('RGBA', (w, h), pixels, 'raw', 'BGRA')
    tag = Path(path).parts[-2]
    out = Path('.tmp') / ('readback_%s_%s.png' % (tag, Path(path).stem))
    img.save(out)
    src_path = source_dir / ('skill%s.png' % tag.replace('Tex', ''))
    if src_path.is_file():
        source = Image.open(src_path).convert('RGBA')
        diff = ImageChops.difference(img, source)
        equal = img.size == source.size and diff.getbbox() is None
        print('%-6s %dx%d %-11s 源图=%s 一致=%s' % (tag, w, h, fmt, src_path.name, equal))
    else:
        print('%-6s %dx%d %-11s 没找到源图 %s' % (tag, w, h, fmt, src_path.name))
