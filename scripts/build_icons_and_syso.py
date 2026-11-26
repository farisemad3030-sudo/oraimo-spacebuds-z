#!/usr/bin/env python3
"""Generate flagship multi-platform icons (Linux, Windows .ico + .syso, Web favicons, Android mipmaps)."""

from __future__ import annotations

from pathlib import Path
import struct
import sys
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SOURCE_IMG = Path(sys.argv[1]) if len(sys.argv) > 1 else (ROOT / "assets" / "icons" / "icon-1024-fullbleed.png")
BG_COLOR = (10, 12, 15, 255)  # #0A0C0F


def make_squircle(img: Image.Image, size: int, radius_ratio: float = 0.24) -> Image.Image:
    sq = img.resize((size, size), Image.Resampling.LANCZOS).convert("RGBA")
    # Supersampled circular-corner rounded-rectangle mask for razor-sharp anti-aliased edges
    scale = 4
    w = size * scale
    mask = Image.new("L", (w, w), 0)
    draw = ImageDraw.Draw(mask)
    r = int(w * radius_ratio)
    draw.rounded_rectangle([0, 0, w - 1, w - 1], radius=r, fill=255)
    mask = mask.resize((size, size), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(sq, (0, 0), mask)

    # Subtle modern specular rim on icons >= 48px so circular corners pop on dark & light surfaces
    if size >= 48:
        rim = Image.new("RGBA", (w, w), (0, 0, 0, 0))
        rdraw = ImageDraw.Draw(rim)
        stroke = max(4, int(w * 0.012))
        pad = stroke // 2
        rdraw.rounded_rectangle(
            [pad, pad, w - 1 - pad, w - 1 - pad],
            radius=max(1, r - pad),
            outline=(194, 255, 46, 52),
            width=stroke,
        )
        rim_small = rim.resize((size, size), Image.Resampling.LANCZOS)
        out = Image.alpha_composite(out, rim_small)
    return out


def make_circle(img: Image.Image, size: int) -> Image.Image:
    sq = img.resize((size, size), Image.Resampling.LANCZOS).convert("RGBA")
    scale = 4
    mask = Image.new("L", (size * scale, size * scale), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse([0, 0, size * scale - 1, size * scale - 1], fill=255)
    mask = mask.resize((size, size), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(sq, (0, 0), mask)
    return out


def make_adaptive_foreground(img: Image.Image, size: int = 432) -> Image.Image:
    """Scale artwork into Android's 72/108 adaptive safe zone on matching obsidian fill."""
    canvas = Image.new("RGBA", (size, size), BG_COLOR)
    inner = int(size * 0.80)
    resized = img.resize((inner, inner), Image.Resampling.LANCZOS).convert("RGBA")
    off = (size - inner) // 2
    canvas.paste(resized, (off, off))
    return canvas


def build_ico_bytes(img: Image.Image, sizes: list[int]) -> bytes:
    """Build a multi-resolution PNG-compressed ICO (supported by Windows Vista..11 & all browsers)."""
    import io

    entries: list[tuple[int, bytes]] = []
    for sz in sizes:
        buf = io.BytesIO()
        make_squircle(img, sz).save(buf, format="PNG", optimize=True)
        entries.append((sz, buf.getvalue()))

    header = struct.pack("<HHH", 0, 1, len(entries))
    offset = 6 + 16 * len(entries)
    dir_bytes = bytearray()
    payload = bytearray()
    for sz, png_data in entries:
        w = 0 if sz >= 256 else sz
        h = 0 if sz >= 256 else sz
        dir_bytes.extend(struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(png_data), offset))
        payload.extend(png_data)
        offset += len(png_data)
    return header + bytes(dir_bytes) + bytes(payload)


def parse_ico_for_rsrc(ico_bytes: bytes) -> tuple[bytes, list[tuple[int, bytes]]]:
    """Convert .ico file into RT_GROUP_ICON payload + list of (id, RT_ICON payload)."""
    _, rtype, count = struct.unpack_from("<HHH", ico_bytes, 0)
    assert rtype == 1 and count > 0
    grp = bytearray(struct.pack("<HHH", 0, 1, count))
    icons: list[tuple[int, bytes]] = []
    for i in range(count):
        w, h, color_cnt, res, planes, bpp, size, img_off = struct.unpack_from("<BBBBHHII", ico_bytes, 6 + i * 16)
        icon_id = i + 1
        grp.extend(struct.pack("<BBBBHHIH", w, h, color_cnt, res, planes, bpp, size, icon_id))
        icons.append((icon_id, ico_bytes[img_off : img_off + size]))
    return bytes(grp), icons


def build_amd64_rsrc_syso(ico_bytes: bytes, manifest_xml: bytes, out_path: Path) -> None:
    """Emit a valid PE/COFF amd64 .syso containing RT_ICON, RT_GROUP_ICON, and RT_MANIFEST."""
    grp_bytes, icons = parse_ico_for_rsrc(ico_bytes)

    # Resource tree: type_id -> [(res_id, lang_id, data_bytes)]
    tree: dict[int, list[tuple[int, int, bytes]]] = {
        3: [(icon_id, 0x0409, data) for icon_id, data in icons],  # RT_ICON
        14: [(1, 0x0409, grp_bytes)],                             # RT_GROUP_ICON
        24: [(1, 0x0409, manifest_xml)],                          # RT_MANIFEST
    }
    type_ids = sorted(tree.keys())

    # Calculate directory table sizes
    # Level 1 (types): 16 + 8*len(type_ids)
    # Level 2 (ids):   sum(16 + 8*len(items))
    # Level 3 (langs): sum(16 + 8*1) per item
    # Data entries:    16 per item
    l1_size = 16 + 8 * len(type_ids)
    l2_offsets: dict[int, int] = {}
    cur = l1_size
    for tid in type_ids:
        l2_offsets[tid] = cur
        cur += 16 + 8 * len(tree[tid])

    l3_offsets: dict[tuple[int, int], int] = {}
    for tid in type_ids:
        for rid, _, _ in tree[tid]:
            l3_offsets[(tid, rid)] = cur
            cur += 16 + 8

    data_entry_offsets: dict[tuple[int, int], int] = {}
    for tid in type_ids:
        for rid, _, _ in tree[tid]:
            data_entry_offsets[(tid, rid)] = cur
            cur += 16

    # Align raw resource payloads to 8 bytes
    while cur % 8 != 0:
        cur += 1
    data_blob_offsets: dict[tuple[int, int], int] = {}
    blobs = bytearray()
    for tid in type_ids:
        for rid, _, blob in tree[tid]:
            data_blob_offsets[(tid, rid)] = cur + len(blobs)
            blobs.extend(blob)
            while len(blobs) % 4 != 0:
                blobs.append(0)

    rsrc = bytearray()
    # Level 1 directory
    rsrc.extend(struct.pack("<IIHHHH", 0, 0, 0, 0, 0, len(type_ids)))
    for tid in type_ids:
        rsrc.extend(struct.pack("<II", tid, 0x80000000 | l2_offsets[tid]))

    # Level 2 directories
    for tid in type_ids:
        items = tree[tid]
        rsrc.extend(struct.pack("<IIHHHH", 0, 0, 0, 0, 0, len(items)))
        for rid, _, _ in items:
            rsrc.extend(struct.pack("<II", rid, 0x80000000 | l3_offsets[(tid, rid)]))

    # Level 3 directories
    for tid in type_ids:
        for rid, lang, _ in tree[tid]:
            rsrc.extend(struct.pack("<IIHHHH", 0, 0, 0, 0, 0, 1))
            rsrc.extend(struct.pack("<II", lang, data_entry_offsets[(tid, rid)]))

    # IMAGE_RESOURCE_DATA_ENTRY entries + COFF relocations (IMAGE_REL_AMD64_ADDR32NB = 3)
    relocs = bytearray()
    num_relocs = 0
    for tid in type_ids:
        for rid, _, blob in tree[tid]:
            entry_off = len(rsrc)
            blob_off = data_blob_offsets[(tid, rid)]
            rsrc.extend(struct.pack("<IIII", blob_off, len(blob), 0, 0))
            relocs.extend(struct.pack("<IIH", entry_off, 0, 3))
            num_relocs += 1

    while len(rsrc) % 8 != 0:
        rsrc.append(0)
    rsrc.extend(blobs)

    # Assemble COFF file: Header (20) + 1 Section Header (40) + .rsrc data + relocs + 1 Symbol (18) + String table (4)
    sec_data_off = 20 + 40
    reloc_off = sec_data_off + len(rsrc)
    symtab_off = reloc_off + len(relocs)

    coff_hdr = struct.pack(
        "<HHIIIHH",
        0x8664,      # Machine: AMD64
        1,           # NumberOfSections
        0,           # TimeDateStamp
        symtab_off,  # PointerToSymbolTable
        1,           # NumberOfSymbols
        0,           # SizeOfOptionalHeader
        0x0104,      # Characteristics: LINE_NUMS_STRIPPED | 32BIT_MACHINE/valid obj
    )
    sec_hdr = struct.pack(
        "<8sIIIIIIHHI",
        b".rsrc\x00\x00\x00",
        0,           # VirtualSize
        0,           # VirtualAddress
        len(rsrc),   # SizeOfRawData
        sec_data_off,# PointerToRawData
        reloc_off,   # PointerToRelocations
        0,           # PointerToLinenumbers
        num_relocs,  # NumberOfRelocations
        0,           # NumberOfLinenumbers
        0x40000040,  # IMAGE_SCN_CNT_INITIALIZED_DATA | IMAGE_SCN_MEM_READ
    )
    # 1 section symbol for ".rsrc" (section 1, storage class STATIC=3)
    sym = struct.pack("<8sIHHBB", b".rsrc\x00\x00\x00", 0, 1, 0, 3, 0)
    strtab = struct.pack("<I", 4)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(coff_hdr + sec_hdr + bytes(rsrc) + bytes(relocs) + sym + strtab)


def main() -> None:
    if not SOURCE_IMG.is_file():
        raise SystemExit(f"Source icon not found: {SOURCE_IMG}")
    img = Image.open(SOURCE_IMG).convert("RGBA")

    # 1. Master icons in assets/icons/
    icons_dir = ROOT / "assets" / "icons"
    icons_dir.mkdir(parents=True, exist_ok=True)
    img.resize((1024, 1024), Image.Resampling.LANCZOS).save(icons_dir / "icon-1024-fullbleed.png", optimize=True)
    make_squircle(img, 1024).save(icons_dir / "icon-1024.png", optimize=True)
    for sz in (512, 256, 128, 64, 48):
        make_squircle(img, sz).save(icons_dir / f"icon-{sz}.png", optimize=True)

    app_ico = build_ico_bytes(img, [16, 24, 32, 48, 64, 128, 256])
    (icons_dir / "app.ico").write_bytes(app_ico)

    # 2. Web / Desktop favicons in src/spacebuds_z/web/
    web_dir = ROOT / "src" / "spacebuds_z" / "web"
    (web_dir / "favicon.ico").write_bytes(build_ico_bytes(img, [16, 32, 48]))
    make_squircle(img, 96).save(web_dir / "favicon-96x96.png", optimize=True)
    make_squircle(img, 180).save(web_dir / "apple-touch-icon.png", optimize=True)
    make_squircle(img, 192).save(web_dir / "web-app-manifest-192x192.png", optimize=True)
    make_squircle(img, 512).save(web_dir / "web-app-manifest-512x512.png", optimize=True)
    make_squircle(img, 256).save(web_dir / "icon.png", optimize=True)

    # 3. Android launcher mipmaps & adaptive foreground
    android_res = ROOT / "android" / "res"
    fg_dir = android_res / "drawable-nodpi"
    fg_dir.mkdir(parents=True, exist_ok=True)
    make_adaptive_foreground(img, 432).save(fg_dir / "ic_launcher_foreground.png", optimize=True)

    densities = {
        "mipmap-mdpi": 48,
        "mipmap-hdpi": 72,
        "mipmap-xhdpi": 96,
        "mipmap-xxhdpi": 144,
        "mipmap-xxxhdpi": 192,
    }
    for folder, sz in densities.items():
        d = android_res / folder
        d.mkdir(parents=True, exist_ok=True)
        make_squircle(img, sz).save(d / "ic_launcher.png", optimize=True)
        make_circle(img, sz).save(d / "ic_launcher_round.png", optimize=True)

    # 4. Windows PE COFF .syso resource (icon + DPI-aware manifest)
    manifest = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
        '<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">\r\n'
        '  <assemblyIdentity version="1.1.0.0" processorArchitecture="amd64" '
        'name="Oraimo.SpaceBudsZ.Control" type="win32"/>\r\n'
        '  <description>oraimo SpaceBuds Z Control</description>\r\n'
        '  <application xmlns="urn:schemas-microsoft-com:asm.v3">\r\n'
        '    <windowsSettings>\r\n'
        '      <dpiAware xmlns="http://schemas.microsoft.com/SMI/2005/WindowsSettings">true/pm</dpiAware>\r\n'
        '      <dpiAwareness xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">PerMonitorV2</dpiAwareness>\r\n'
        '    </windowsSettings>\r\n'
        '  </application>\r\n'
        '</assembly>\r\n'
    ).encode("utf-8")
    build_amd64_rsrc_syso(app_ico, manifest, ROOT / "windows" / "rsrc_windows_amd64.syso")
    print("Generated all icons and Windows COFF resource successfully.")


if __name__ == "__main__":
    main()
