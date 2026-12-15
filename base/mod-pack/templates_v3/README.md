# V3 legacy 写层模板

`bgra_240x340.uasset/.uexp` 来自 V3（eFootball 6.2 / UE5.7）官方 `pc1000`：

- 源资产：`PesConsole/Content/Assets/ui/Data/Thumbnail/Player/Variation2022/0501_289_b02`
- 格式：`PF_B8G8R8A8`，240×340
- 提取命令：`retoc to-legacy --version UE5_7 --no-shaders -f 0501_289_b02 <global+pc1000目录> <输出目录>`

`modpack/legacy_edit.py` 只把它当作 legacy 包骨架使用：写入时重新生成 summary/name map、目标包名、目标尺寸和 BGRA 像素，
再交给 `retoc to-zen --version UE5_7` 生成 V3 容器。模板文件里的原包名/像素不会进入最终 mod。

`stub.pak` 取自 V3 `~mods\PCWorkshop_Coaches_P.pak`（365 B，V3 工坊容器三者的 `.pak` 完全相同）。
`retoc to-zen` 自己生成的 `.pak` 与作者工具/实机容器的 stub 不同，因此写完后统一替换成这个已知可挂载的 stub；
容器本体（`.utoc/.ucas`）仍由 retoc 生成。
