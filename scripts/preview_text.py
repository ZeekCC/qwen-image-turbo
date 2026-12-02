#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""在终端里预览生成图，并把图片导出成可下载的 base64 文本。

用法：
    # 1) 终端里直接看（Xshell/SecureCRT 支持 24 位色时会有颜色）
    python scripts/preview_text.py /data_1/shixi/shixi_gaoang/outputs/smoke/verify_2400x1792.png

    # 2) 终端不支持颜色时用字符画
    python scripts/preview_text.py <图片> --mode ascii --cols 120

    # 3) 生成 base64 文本文件，用 sz 下载（文本比图片容易过堡垒机）
    python scripts/preview_text.py <图片> --b64 /data_1/shixi/shixi_gaoang/outputs/smoke/preview.b64 --max-side 1000

本地解码（Windows PowerShell）：
    $b=[Convert]::FromBase64String((Get-Content .\\preview.b64 -Raw)); [IO.File]::WriteAllBytes("$PWD\\preview.jpg",$b)
"""

import argparse
import base64
import io
import sys

import numpy as np
from PIL import Image

ASCII_CHARS = " .:-=+*#%@"


def stats(img):
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    flat = arr.reshape(-1, 3)
    uniq = len(np.unique(flat, axis=0))
    return arr.mean((0, 1)), float(arr.std()), uniq


def render_blocks(img, cols):
    w, h = img.size
    rows = max(1, round(h / w * cols / 2))  # 一个字符代表上下两个像素
    small = img.convert("RGB").resize((cols, rows * 2), Image.LANCZOS)
    a = np.asarray(small).astype(np.uint8)
    lines = []
    for r in range(rows):
        top = a[r * 2]
        bottom = a[r * 2 + 1] if r * 2 + 1 < a.shape[0] else top
        parts = []
        for c in range(cols):
            tr, tg, tb = top[c]
            br, bg, bb = bottom[c]
            parts.append(f"\x1b[38;2;{tr};{tg};{tb}m\x1b[48;2;{br};{bg};{bb}m▀")
        lines.append("".join(parts) + "\x1b[0m")
    return "\n".join(lines)


def render_ascii(img, cols):
    w, h = img.size
    rows = max(1, round(h / w * cols / 2))
    small = img.convert("L").resize((cols, rows * 2), Image.LANCZOS)
    a = np.asarray(small).astype(np.float32) / 255.0
    lines = []
    for r in range(rows):
        top = a[r * 2]
        bottom = a[r * 2 + 1] if r * 2 + 1 < a.shape[0] else top
        # 上下两行合并成一个字符，避免画面被纵向拉长
        merged = (top + bottom) / 2
        lines.append("".join(ASCII_CHARS[min(len(ASCII_CHARS) - 1, int(v * len(ASCII_CHARS)))] for v in merged))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--mode", choices=["block", "ascii"], default="block")
    ap.add_argument("--cols", type=int, default=100)
    ap.add_argument("--b64", help="把缩略图写成 base64 文本文件，供 sz 下载")
    ap.add_argument("--max-side", type=int, default=1000)
    args = ap.parse_args()

    img = Image.open(args.image)
    mean, std, uniq = stats(img)
    print(f"尺寸 {img.size}  模式 {img.mode}")
    print(f"RGB 均值 {tuple(round(float(v), 1) for v in mean)}  标准差 {std:.1f}  颜色数 {uniq}")

    if std < 5:
        print("⚠ 标准差过低，画面可能是全灰/全黑")
    if uniq < 500:
        print("⚠ 颜色数过少，画面可能是色块或噪点")

    print()
    print(render_blocks(img, args.cols) if args.mode == "block" else render_ascii(img, args.cols))

    if args.b64:
        thumb = img.convert("RGB")
        thumb.thumbnail((args.max_side, args.max_side))
        buf = io.BytesIO()
        thumb.save(buf, format="JPEG", quality=85)
        data = buf.getvalue()
        with open(args.b64, "w", encoding="utf-8") as f:
            f.write(base64.b64encode(data).decode("ascii"))
        print(f"\n已写出 {args.b64}（JPEG {len(data)/1024:.0f} KB，文本 {len(data)*4/3/1024:.0f} KB）")
        print(f"下载：sz -be {args.b64}")


if __name__ == "__main__":
    main()
