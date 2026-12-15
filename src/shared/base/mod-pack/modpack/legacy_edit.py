import struct
from pathlib import Path
from PIL import Image

# Minimal editor for retoc's legacy UE5.7 Texture2D package pairs (.uasset + .uexp).
# Works on the unversioned packages produced by `retoc to-legacy --version UE5_7`
# from V3 eFootball assets.

class R:
    def __init__(self, b): self.b=b; self.p=0
    def i32(self): v=struct.unpack_from('<i',self.b,self.p)[0]; self.p+=4; return v
    def u32(self): v=struct.unpack_from('<I',self.b,self.p)[0]; self.p+=4; return v
    def u16(self): v=struct.unpack_from('<H',self.b,self.p)[0]; self.p+=2; return v
    def i64(self): v=struct.unpack_from('<q',self.b,self.p)[0]; self.p+=8; return v
    def u8(self): v=self.b[self.p]; self.p+=1; return v
    def bytes(self,n): v=self.b[self.p:self.p+n]; self.p+=n; return v
    def fstring(self):
        n=self.i32()
        if n==0: return ''
        if n>0:
            raw=self.bytes(n); return raw[:-1].decode('utf-8','replace')
        raw=self.bytes(-n*2); return raw[:-2].decode('utf-16-le','replace')
    def pair(self): return (self.i32(), self.i32())
    def guid(self): return tuple(self.u32() for _ in range(4))
    def engine_version(self): return (self.u16(),self.u16(),self.u16(),self.u32(),self.fstring())

def parse_summary(b):
    r=R(b); s={}
    s['magic']=r.u32()
    lv=r.i32(); s['legacy_file_version']=lv
    s['legacy_ue3_version']=r.i32()
    s['file_version_ue4']=r.i32()
    s['file_version_ue5']=r.i32() if lv <= -8 else 0
    s['licensee_version']=r.i32()
    if lv <= -9:
        s['saved_hash']=r.bytes(20); s['total_header_size']=r.i32()
    s['custom_versions_count']=r.u32()
    s['custom_versions']=[(r.guid(), r.i32()) for _ in range(s['custom_versions_count'])]
    if lv > -9: s['total_header_size']=r.i32()
    s['package_name']=r.fstring()
    flags=r.u32(); s['package_flags']=flags
    s['filter_editor_only']=bool(flags & 0x80000000)
    if not s['filter_editor_only']:
        s['localization_id']=r.fstring()
    s['names']=r.pair(); s['soft_object_paths']=r.pair(); s['gatherable_text_data']=r.pair()
    s['exports']=r.pair(); s['imports']=r.pair(); s['cell_exports']=r.pair(); s['cell_imports']=r.pair()
    s['metadata_offset']=r.i32(); s['depends_offset']=r.i32(); s['soft_package_references']=r.pair()
    s['searchable_names_offset']=r.i32(); s['thumbnails_table_offset']=r.i32()
    if not s['filter_editor_only']:
        s['persistent_package_guid']=r.guid()
    gens=r.u32(); s['package_generations']=[(r.i32(),r.i32()) for _ in range(gens)]
    s['saved_by_engine_version']=r.engine_version()
    s['compatible_with_engine_version']=r.engine_version()
    s['compression_flags']=r.u32(); s['num_compressed_chunks']=r.i32(); s['package_source']=r.u32()
    n=r.u32(); s['additional_packages_to_cook']=[r.fstring() for _ in range(n)]
    s['asset_registry_data_offset']=r.i32(); s['bulk_data_start_offset']=r.i64()
    s['world_tile_info_data_offset']=r.i32()
    n=r.u32(); s['chunk_ids']=[r.i32() for _ in range(n)]
    s['preload_dependencies']=r.pair(); s['names_referenced_from_export_data_count']=r.i32()
    s['payload_toc_offset']=r.i64(); s['data_resource_offset']=r.i32()
    s['_summary_end']=r.p
    return s

def fs(s):
    raw=s.encode('utf-8')
    if any(ord(c)>127 for c in s):
        raw=s.encode('utf-16-le')
        return struct.pack('<i', -(len(s)+1))+raw+b'\0\0'
    return struct.pack('<i', len(raw)+1)+raw+b'\0'

def pu(fmt,*vals): return struct.pack(fmt,*vals)
def w_pair(p): return pu('<2i',*p)
def w_guid(g): return pu('<4I',*g)
def w_engine(ev):
    major,minor,patch,cl,branch=ev
    return pu('<3HI',major,minor,patch,cl)+fs(branch)

def write_summary(s):
    if not s.get('filter_editor_only'):
        raise ValueError('only FilterEditorOnly assets supported')
    out=bytearray()
    out+=pu('<I',s['magic'])
    out+=pu('<i',s['legacy_file_version'])
    out+=pu('<i',s['legacy_ue3_version'])
    out+=pu('<i',s['file_version_ue4'])
    if s['legacy_file_version'] <= -8: out+=pu('<i',s['file_version_ue5'])
    out+=pu('<i',s['licensee_version'])
    if s['legacy_file_version'] <= -9:
        out+=s['saved_hash']; out+=pu('<i',s['total_header_size'])
    out+=pu('<I',len(s['custom_versions']))
    for g,v in s['custom_versions']: out+=w_guid(g)+pu('<i',v)
    if s['legacy_file_version'] > -9: out+=pu('<i',s['total_header_size'])
    out+=fs(s['package_name'])
    out+=pu('<I',s['package_flags'])
    out+=w_pair(s['names']); out+=w_pair(s['soft_object_paths']); out+=w_pair(s['gatherable_text_data'])
    out+=w_pair(s['exports']); out+=w_pair(s['imports']); out+=w_pair(s['cell_exports']); out+=w_pair(s['cell_imports'])
    out+=pu('<i',s['metadata_offset']); out+=pu('<i',s['depends_offset']); out+=w_pair(s['soft_package_references'])
    out+=pu('<i',s['searchable_names_offset']); out+=pu('<i',s['thumbnails_table_offset'])
    out+=pu('<I',len(s['package_generations']))
    for ec,nc in s['package_generations']: out+=pu('<2i',ec,nc)
    out+=w_engine(s['saved_by_engine_version']); out+=w_engine(s['compatible_with_engine_version'])
    out+=pu('<I',s['compression_flags']); out+=pu('<i',s['num_compressed_chunks']); out+=pu('<I',s['package_source'])
    out+=pu('<I',len(s['additional_packages_to_cook']))
    for x in s['additional_packages_to_cook']: out+=fs(x)
    out+=pu('<i',s['asset_registry_data_offset']); out+=pu('<q',s['bulk_data_start_offset'])
    out+=pu('<i',s['world_tile_info_data_offset'])
    out+=pu('<I',len(s['chunk_ids']))
    for x in s['chunk_ids']: out+=pu('<i',x)
    out+=w_pair(s['preload_dependencies']); out+=pu('<i',s['names_referenced_from_export_data_count'])
    out+=pu('<q',s['payload_toc_offset']); out+=pu('<i',s['data_resource_offset'])
    return bytes(out)

def read_names(b, s):
    r=R(b); r.p=s['names'][1]; names=[]
    for _ in range(s['names'][0]):
        names.append(r.fstring()); r.u16(); r.u16()
    return names, r.p

def write_names(names):
    out=bytearray()
    for n in names:
        out+=fs(n); out+=pu('<HH',0,0)
    return bytes(out)

def detect_bgra_uexp(b):
    for p in (8,10):
        if p+115>len(b) or len(b)<28: continue
        w=struct.unpack_from('<I',b,p)[0]; h=struct.unpack_from('<I',b,p+4)[0]
        if not (0<w<=4096 and 0<h<=4096): continue
        if struct.unpack_from('<q',b,p+51)[0] != w*h*4+80: continue
        if len(b) - (p+115) - w*h*4 != 28: continue
        # format string should be PF_B8G8R8A8 at p+? (not strictly)
        if b'PF_B8G8R8A8' not in b[:p+115]: continue
        return p,w,h
    raise ValueError('not a recognized BGRA legacy texture export')

def patch_data_resources(header, s, old_pix, new_pix):
    doff=s['data_resource_offset']
    if doff<=0: return
    ver=struct.unpack_from('<I',header,doff)[0]
    count=struct.unpack_from('<i',header,doff+4)[0]
    if count<=0: return
    at=doff+8
    for _ in range(count):
        flags=struct.unpack_from('<I',header,at)[0]; at+=4
        if ver>=2:
            at+=1  # cooked_index
        serial_off=struct.unpack_from('<q',header,at)[0]; at+=8
        dup=struct.unpack_from('<q',header,at)[0]; at+=8
        serial_size_off=at; size=struct.unpack_from('<q',header,at)[0]; at+=8
        raw_off=at; raw=struct.unpack_from('<q',header,at)[0]; at+=8
        at+=4+4
        if size==old_pix and raw==old_pix:
            struct.pack_into('<q',header,serial_size_off,new_pix)
            struct.pack_into('<q',header,raw_off,new_pix)

def patch_exports(header, s, new_serial_size, header_delta):
    # one export is expected for Texture2D packages
    start=s['exports'][1]; count=s['exports'][0]
    e=start
    for i in range(count):
        # retoc's legacy FObjectExport is 96 bytes on these UE5.7 cooked packages.
        old_size=struct.unpack_from('<q',header,e+28)[0]
        old_off=struct.unpack_from('<q',header,e+36)[0]
        if i==0 and new_serial_size is not None:
            struct.pack_into('<q',header,e+28,new_serial_size)
        struct.pack_into('<q',header,e+36,old_off+header_delta)
        e+=96

def rebuild_bgra_uexp(old_uexp, image, new_w, new_h):
    p,w,h=detect_bgra_uexp(old_uexp)
    header=bytearray(old_uexp[:p+115])
    size_off=p+51
    struct.pack_into('<II',header,p,new_w,new_h)
    struct.pack_into('<II',header,p+75,new_w,new_h)
    struct.pack_into('<q',header,size_off,new_w*new_h*4+80)
    # tail: last 28 bytes (w,h,1,0,0,0,magic)
    tail=bytearray(old_uexp[-28:])
    struct.pack_into('<II',tail,0,new_w,new_h)
    im=image.convert('RGBA')
    if im.size!=(new_w,new_h):
        im=im.resize((new_w,new_h), Image.LANCZOS)
    pixels=im.tobytes('raw','BGRA')
    return bytes(header)+pixels+bytes(tail), old_uexp[p+115:p+115+w*h*4], w*h*4

def make_legacy_texture(template_uasset, template_uexp, target_package_name, image, width, height):
    ub=Path(template_uasset).read_bytes(); ue=Path(template_uexp).read_bytes()
    s=parse_summary(ub)
    names,end=read_names(ub,s)
    old_pkg=s['package_name']; old_base=old_pkg.rsplit('/',1)[-1]; new_base=target_package_name.rsplit('/',1)[-1]
    if 'PF_B8G8R8A8' not in names:
        raise ValueError('template is not PF_B8G8R8A8: %r' % names)
    new_names=[target_package_name if n==old_pkg else (new_base if n==old_base else n) for n in names]
    new_uexp, old_pixels, old_pix=rebuild_bgra_uexp(ue, image, width, height)
    old_serial_size=len(ue)-4
    new_serial_size=len(new_uexp)-4
    # compute new summary/name map sizes
    tmp=dict(s); tmp['package_name']=target_package_name
    tmp['names']=(s['names'][0], 0)
    # conservatively compute summary len by setting names offset to old one; length unaffected
    tmp['names']=(s['names'][0], s['names'][1])
    new_summary_len=len(write_summary(tmp))
    new_name_map=write_names(new_names)
    old_summary_len=s['names'][1]
    old_name_map_end=end
    total_delta=(new_summary_len+len(new_name_map))-(old_summary_len+(old_name_map_end-old_summary_len))
    # adjust summary offsets
    new_s=dict(s)
    new_s['package_name']=target_package_name
    new_s['names']=(s['names'][0], new_summary_len)
    def shift(v):
        return v+total_delta if v>old_summary_len else v
    new_s['soft_object_paths']=(s['soft_object_paths'][0], shift(s['soft_object_paths'][1]))
    new_s['exports']=(s['exports'][0], shift(s['exports'][1]))
    new_s['imports']=(s['imports'][0], shift(s['imports'][1]))
    new_s['cell_exports']=(s['cell_exports'][0], shift(s['cell_exports'][1]))
    new_s['cell_imports']=(s['cell_imports'][0], shift(s['cell_imports'][1]))
    new_s['depends_offset']=shift(s['depends_offset'])
    new_s['asset_registry_data_offset']=shift(s['asset_registry_data_offset'])
    new_s['preload_dependencies']=(s['preload_dependencies'][0], shift(s['preload_dependencies'][1]))
    new_s['data_resource_offset']=shift(s['data_resource_offset'])
    new_s['total_header_size']=s['total_header_size']+total_delta
    new_s['bulk_data_start_offset']=s['bulk_data_start_offset']+total_delta+(new_serial_size-old_serial_size)
    old_header=bytearray(ub[:s['total_header_size']])
    patch_exports(old_header, s, new_serial_size, total_delta)
    if old_pix!=width*height*4:
        patch_data_resources(old_header, s, old_pix, width*height*4)
    new_summary=write_summary(new_s)
    assert len(new_summary)==new_summary_len
    head=old_header[old_name_map_end:]
    new_header=new_summary+new_name_map+head
    assert len(new_header)==new_s['total_header_size'], (len(new_header),new_s['total_header_size'])
    return bytes(new_header), new_uexp, new_s


def rename_legacy_package(uasset_bytes, target_package_name):
    """Rename a legacy package (summary + name map) without touching .uexp.

    Used for non-texture assets (e.g. face model packages) before retoc to-zen.
    Export serial offsets are adjusted by the header-size delta.
    """
    ub=bytes(uasset_bytes)
    s=parse_summary(ub)
    names,end=read_names(ub,s)
    old_pkg=s['package_name']; old_base=old_pkg.rsplit('/',1)[-1]; new_base=target_package_name.rsplit('/',1)[-1]
    new_names=[target_package_name if n==old_pkg else (new_base if n==old_base else n) for n in names]
    new_name_map=write_names(new_names)
    old_summary_len=s['names'][1]
    tmp=dict(s); tmp['package_name']=target_package_name
    new_summary_len=len(write_summary(tmp))
    total_delta=(new_summary_len+len(new_name_map))-end
    new_s=dict(s); new_s['package_name']=target_package_name
    new_s['names']=(s['names'][0], new_summary_len)
    def shift(v): return v+total_delta if v>old_summary_len else v
    new_s['soft_object_paths']=(s['soft_object_paths'][0], shift(s['soft_object_paths'][1]))
    new_s['exports']=(s['exports'][0], shift(s['exports'][1]))
    new_s['imports']=(s['imports'][0], shift(s['imports'][1]))
    new_s['cell_exports']=(s['cell_exports'][0], shift(s['cell_exports'][1]))
    new_s['cell_imports']=(s['cell_imports'][0], shift(s['cell_imports'][1]))
    new_s['depends_offset']=shift(s['depends_offset'])
    new_s['asset_registry_data_offset']=shift(s['asset_registry_data_offset'])
    new_s['preload_dependencies']=(s['preload_dependencies'][0], shift(s['preload_dependencies'][1]))
    new_s['data_resource_offset']=shift(s['data_resource_offset'])
    new_s['total_header_size']=s['total_header_size']+total_delta
    new_s['bulk_data_start_offset']=s['bulk_data_start_offset']+total_delta
    old_header=bytearray(ub[:s['total_header_size']])
    patch_exports(old_header, s, None, total_delta)
    new_summary=write_summary(new_s)
    assert len(new_summary)==new_summary_len
    new_header=new_summary+new_name_map+old_header[end:]
    assert len(new_header)==new_s['total_header_size'], (len(new_header),new_s['total_header_size'])
    return bytes(new_header), new_s
