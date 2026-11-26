"""生成 MediaEyeBrowser 应用图标（手写 ICO 格式：32x32 + 16x16，32bit BGRA）。
图案：深蓝底 + 青色雷达环 + 中心亮眼。"""
import struct
import zlib


def make_bmp_pixels(size: int) -> bytes:
    """生成 size x size 的 BGRA 像素（自底向上行序）。"""
    cx = cy = (size - 1) / 2.0
    rows = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            dx, dy = (x - cx) / cx, (y - cy) / cy
            dist = (dx * dx + dy * dy) ** 0.5
            # 深蓝底
            b, g, r, a = 18, 22, 40, 255
            # 青色外环 (0.62-0.85)
            if 0.62 <= dist <= 0.85:
                t = (dist - 0.62) / 0.23
                r, g, b = 34, 211, 238
                a = 255
            # 紫色内环 (0.32-0.42)
            if 0.32 <= dist <= 0.42:
                r, g, b = 139, 92, 246
                a = 255
            # 中心亮眼
            if dist <= 0.18:
                r, g, b = 255, 255, 255
            elif dist <= 0.22:
                r, g, b = 34, 211, 238
            # 抗锯齿边缘
            row += bytes((b, g, r, a))
        rows.append(bytes(row))
    return b"".join(reversed(rows))  # 自底向上


def make_ico(entries: list[tuple[int, bytes]]) -> bytes:
    out = bytearray()
    out += struct.pack("<HHH", 0, 1, len(entries))
    offset = 6 + 16 * len(entries)
    blobs = []
    for size, pixels in entries:
        hdr = struct.pack("<IiiHHIIIIII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
        blobs.append(hdr + pixels)
    for i, (size, pixels) in enumerate(entries):
        data = blobs[i]
        out += struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    for b in blobs:
        out += b
    return bytes(out)


ico = make_ico([(32, make_bmp_pixels(32)), (16, make_bmp_pixels(16))])
with open(r"D:\AIbrower\MediaEyeBrowser\app.ico", "wb") as f:
    f.write(ico)
print("ICO OK", len(ico), "bytes")

# 资源脚本
rc = """1 ICON "app.ico"
"""
with open(r"D:\AIbrower\MediaEyeBrowser\app.rc", "w") as f:
    f.write(rc)
print("RC OK")
