"""4×4 全透明贴图（工坊 pcw_design_empty_v1 的同款做法）。"""
from PIL import Image

Image.new('RGBA', (4, 4), (0, 0, 0, 0)).save('work/ef27-mod-pack/test/empty4.png')
print('ok')
