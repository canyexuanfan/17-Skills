#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
robust_check.py —— 对已嵌入水印的真实交付文件做「三种常见攻击」快速自检。

用途：embed 产出交付物后，想确认这张具体图片（而非 skill 文档里的合成测试图）
      在真实盗图路径下是否仍可提取，就跑这条命令。

    python robust_check.py --input "带水印图.png" --password 17 --text "©十七°" --wm-bits 80

攻击场景：
  1. JPEG q85 重压缩        —— 模拟微信/微博/小红书等平台二压
  2. 缩小 50% 再回原尺寸    —— 模拟传图床再下载
  3. PNG -> WebP -> PNG     —— 模拟格式转换分发

stdout 输出一行 JSON：{"ok":true,"results":[{"attack":...,"verdict":...,"ratio":...},...]}
所有中间产物写在系统临时目录并在结束时清理，不污染原图文件夹。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "watermark_tool.py")


def run_verify(path, password, text, bits):
    cmd = [sys.executable, TOOL, "verify", "--input", path,
           "--password", str(password), "--text", text, "--wm-bits", str(bits)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    lines = [ln for ln in (r.stdout or "").strip().splitlines() if ln.strip().startswith("{")]
    if not lines:
        return {"verdict": "error", "wm_match_ratio": None, "wm_extracted": None,
                "stderr": (r.stderr or "").strip()[:300]}
    return json.loads(lines[-1])


def main():
    ap = argparse.ArgumentParser(description="对已加水印的真实图片做三攻击鲁棒性自检")
    ap.add_argument("--input", required=True, help="已嵌入水印的图片路径")
    ap.add_argument("--password", required=True, help="嵌入时使用的密码")
    ap.add_argument("--text", required=True, help="水印文本")
    ap.add_argument("--wm-bits", required=True, help="嵌入时输出的 wm_bits")
    ap.add_argument("--keep-dir", default=None, help="保留中间产物的目录（默认用临时目录并清理）")
    args = ap.parse_args()

    if not os.path.isfile(args.input):
        print(json.dumps({"ok": False, "error": "input not found"}, ensure_ascii=False))
        sys.exit(2)

    tmp = args.keep_dir or tempfile.mkdtemp(prefix="wm_robust_")
    cleanup = args.keep_dir is None
    if not cleanup:
        os.makedirs(tmp, exist_ok=True)
    results = []
    try:
        im = Image.open(args.input).convert("RGB")
        w, h = im.size

        # 1. JPEG q85 重压缩
        p = os.path.join(tmp, "attack_q85.jpg")
        im.save(p, "JPEG", quality=85, subsampling=0)
        d = run_verify(p, args.password, args.text, args.wm_bits)
        results.append({"attack": "JPEG q85 平台二压", "verdict": d.get("verdict"),
                        "ratio": d.get("wm_match_ratio"), "extracted": d.get("wm_extracted")})

        # 2. 缩小 50% 再放大回原尺寸
        p = os.path.join(tmp, "attack_downscale_up.png")
        half = im.resize((max(1, w // 2), max(1, h // 2)), Image.LANCZOS)
        half.resize((w, h), Image.LANCZOS).save(p, "PNG")
        d = run_verify(p, args.password, args.text, args.wm_bits)
        results.append({"attack": "缩小50%再回原尺寸", "verdict": d.get("verdict"),
                        "ratio": d.get("wm_match_ratio"), "extracted": d.get("wm_extracted")})

        # 3. 格式转换 PNG -> WebP -> PNG
        webp = os.path.join(tmp, "attack_conv.webp")
        im.save(webp, "WEBP", quality=90)
        p = os.path.join(tmp, "attack_conv.png")
        Image.open(webp).convert("RGB").save(p, "PNG")
        d = run_verify(p, args.password, args.text, args.wm_bits)
        results.append({"attack": "PNG->WebP->PNG 转格式", "verdict": d.get("verdict"),
                        "ratio": d.get("wm_match_ratio"), "extracted": d.get("wm_extracted")})

        # 4. 无损直读（基线，应当 100%）
        d = run_verify(args.input, args.password, args.text, args.wm_bits)
        results.append({"attack": "无损直读（基线）", "verdict": d.get("verdict"),
                        "ratio": d.get("wm_match_ratio"), "extracted": d.get("wm_extracted")})
    finally:
        if cleanup:
            shutil.rmtree(tmp, ignore_errors=True)

    passed = sum(1 for r in results if r["verdict"] == "match")
    print(json.dumps({"ok": True, "input": args.input, "passed": f"{passed}/{len(results)}",
                      "results": results,
                      "tmp_dir": None if cleanup else tmp}, ensure_ascii=False))


if __name__ == "__main__":
    main()
