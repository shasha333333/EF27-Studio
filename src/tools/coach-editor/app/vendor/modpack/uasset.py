"""UE4 (eFootball PC) Texture2D package cloning: rename a template package and put new uncompressed BGRA8 pixels in.

Ported from the growth workshop (native_iostore.rename_package / package_names / package_header, native_art.texture),
uncompressed single-mip path only - the format the workshop writes for player portraits."""
import struct

from .cityhash import CityHash64


def package_id(name):
    return CityHash64(name.lower().encode('utf-16-le'))


def package_names(raw):
    h = struct.unpack_from('<16I', raw)
    names = []
    offset = h[6]
    for _ in range(h[9] // 8 - 1):
        a, b = raw[offset:offset + 2]
        offset += 2
        count, wide = ((a & 127) << 8) | b, bool(a & 128)
        if wide:
            offset += offset % 2
        size = count * (2 if wide else 1)
        names.append(raw[offset:offset + size].decode('utf-16-le' if wide else 'utf8'))
        offset += size
    return names


def rename_package(raw, name, replacements=None):
    """Clone a UE4 IoStore package under a new path; name batch, header offsets and export hashes are rebuilt."""
    h = list(struct.unpack_from('<16I', raw))
    if h[6] != 64 or h[9] % 8 or h[9] < 16 or h[13] + h[14] > len(raw):
        raise ValueError('Unrecognized UE4 package summary')
    names = package_names(raw)
    old_name = names[h[0] & 0x3fffffff]
    changes = {old_name: name, old_name.rsplit('/', 1)[-1]: name.rsplit('/', 1)[-1], **(replacements or {})}
    names = [changes.get(n, n) for n in names]
    h[9] = (len(names) + 1) * 8
    batch = bytearray()
    for value in names:
        encoded = value.encode('utf8')
        if len(encoded) > 32767:
            raise ValueError('Package name is too long')
        batch.extend(len(encoded).to_bytes(2, 'big') + encoded)
    names_size = len(batch)
    batch.extend(b'\0' * ((-len(batch)) % 8))
    hashes = struct.pack('<Q', 0xc1640000) + b''.join(struct.pack('<Q', CityHash64(n.lower().encode('utf8'))) for n in names)
    new_names = bytes(batch) + hashes
    old_end = h[10]
    new_names += b'\0' * ((-(64 + len(new_names))) % 8)
    delta = 64 + len(new_names) - old_end
    result = bytearray(raw[:64] + new_names + raw[old_end:])
    h[5] += delta
    h[7] = names_size
    h[8] = 64 + len(batch)
    for index in (10, 11, 12, 13):
        h[index] += delta
    struct.pack_into('<16I', result, 0, *h)
    at = h[13]
    n = struct.unpack_from('<i', result, at)[0]
    at += 4
    for _ in range(n):
        _, arcs = struct.unpack_from('<Qi', result, at)
        at += 12 + arcs * 8
    if at != h[13] + h[14]:
        raise ValueError('Unrecognized original import graph')
    count = (h[12] - h[11]) // 72
    for i in range(count):
        at = h[11] + 72 * i
        struct.pack_into('<Q', result, at, struct.unpack_from('<Q', result, at)[0] + delta)
        object_name = names[struct.unpack_from('<I', result, at + 16)[0] & 0x3fffffff]
        if struct.unpack_from('<Q', result, at + 56)[0] != 0xffffffffffffffff:
            full_name = name.lower() + '/' + object_name.lower()
            struct.pack_into('<Q', result, at + 56, (CityHash64(full_name.encode('utf-16-le')) & ((1 << 62) - 1)) | (2 << 62))
    return bytes(result), {'id': package_id(name), 'exports': count, 'bundles': 1, 'imports': []}


def texture(raw, name, image):
    """Clone the template Texture2D `raw` as package `name` holding `image` as one uncompressed PF_B8G8R8A8 mip.

    The template's property block (sRGB, compression settings, LOD group) is kept; ImportedSize follows the image."""
    if image.mode != 'RGBA':
        image = image.convert('RGBA')
    w, h = image.size
    if not 1 <= w <= 4096 or not 1 <= h <= 4096:
        raise ValueError('Texture dimensions exceed the supported range')
    formats = [n for n in package_names(raw) if n.startswith('PF_')]
    if len(formats) != 1:
        raise ValueError('Expected one original cooked pixel format')
    raw, metadata = rename_package(raw, name, {formats[0]: 'PF_B8G8R8A8'})
    names = package_names(raw)
    summary = struct.unpack_from('<16I', raw)
    marker = formats[0].encode() + b'\0'
    at = raw.find(marker, summary[13] + summary[14])
    if at < 0 or raw.find(marker, at + 1) >= 0:
        raise ValueError('Could not locate unique native texture platform data')
    start = at - 16
    if 'ImportedSize' in names and 'IntPoint' in names:
        marker_size = struct.pack('<II', names.index('ImportedSize'), 0)
        prop = raw.find(marker_size, summary[13] + summary[14], start)
        if prop >= 0:
            if (struct.unpack_from('<I', raw, prop + 8)[0] != names.index('StructProperty') or
                    struct.unpack_from('<I', raw, prop + 16)[0] != 8 or
                    struct.unpack_from('<I', raw, prop + 24)[0] != names.index('IntPoint')):
                raise ValueError('Native imported texture size layout changed')
            payload = prop + 49
            if raw[prop + 48] == 1:
                payload += 16
            elif raw[prop + 48] != 0:
                raise ValueError('Native imported texture size GUID changed')
            updated = bytearray(raw)
            struct.pack_into('<II', updated, payload, w, h)
            raw = bytes(updated)
    if struct.unpack_from('<i', raw, at - 4)[0] != len(marker):
        raise ValueError('Invalid native pixel-format string')
    if (summary[12] - summary[11]) // 72 != 1:
        raise ValueError('Only single-export texture packages are supported')
    export_at = summary[11]
    absolute_delta = struct.unpack_from('<Q', raw, export_at)[0] - (summary[13] + summary[14])
    fmt = b'PF_B8G8R8A8\0'
    header = struct.pack('<iii', w, h, 1) + struct.pack('<i', len(fmt)) + fmt + struct.pack('<6Iq', 0, 1, 1, 0x48, w * h * 4, w * h * 4, 0)
    pixels_at = start + len(header)
    header = header[:-8] + struct.pack('<q', pixels_at + absolute_delta)
    pixels = image.tobytes('raw', 'BGRA')
    tail = struct.pack('<iiii', w, h, 1, 0) + struct.pack('<II', names.index('None'), 0)
    result = bytearray(start + len(header) + len(pixels) + len(tail))
    result[:start] = memoryview(raw)[:start]
    result[start:pixels_at] = header
    result[pixels_at:pixels_at + len(pixels)] = pixels
    result[-len(tail):] = tail
    struct.pack_into('<q', result, start - 8, len(result) - 8 + absolute_delta)
    struct.pack_into('<Q', result, export_at + 8, struct.unpack_from('<Q', raw, export_at + 8)[0] + len(result) - len(raw))
    return bytes(result), metadata


def package_header(container_id, packages):
    """eFootball UE4's container package store (16-byte FFilePackageStoreEntry per package)."""
    ids = [p['id'] for p in packages]
    entries = bytearray()
    imported = bytearray()
    for p in packages:
        imports = p.get('imports', [])
        at = len(entries)
        relative = len(packages) * 16 + len(imported) - (at + 8) if imports else 0
        entries.extend(struct.pack('<4I', p.get('exports', 1), p.get('bundles', 1), len(imports), relative))
        imported.extend(b''.join(struct.pack('<Q', i) for i in imports))
    store = bytes(entries + imported)
    return (struct.pack('<QIIIQ', container_id, len(ids), 0, 8, 0xc1640000)
            + struct.pack('<I', len(ids)) + b''.join(struct.pack('<Q', i) for i in ids)
            + struct.pack('<I', len(store)) + store + b'\0' * 8)
