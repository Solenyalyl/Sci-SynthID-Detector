"""v12 本地像素筛查和 C2PA 内嵌凭证核验。仅供非商业研究。"""

import argparse
import hashlib
import io
import json
import sys
import warnings
from pathlib import Path

import numpy as np
from credentials import check_bytes
from PIL import Image
from screening import grid, score12

WEIGHTS = Path(__file__).resolve().with_name("weights.npz")
WEIGHT_HASH = "64a26c56652872c12d83aea380789a34d49de9e8d5258addbee6e478833eb6f2"
SPEC = {"mix": [0, 1, 2], "gamma": 0.3, "pool": "mean"}
LIMIT = 160 * 1024**2
MIMES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


def load_bundle(path=WEIGHTS):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != WEIGHT_HASH:
        raise ValueError("Expected the original v12 weights. SHA-256 mismatch.")
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        weights = {name: archive[name] for name in archive.files}
    return SPEC, weights


def screen(im, bundle):
    if min(im.size) < 128 or max(im.size) > 12 * min(im.size):
        raise ValueError("短边至少 128 像素，长宽比须在 12 倍以内")
    result = score12(bundle, grid(im.convert("RGB"))[None])[0]
    if not np.isfinite(result).all():
        raise ValueError("Invalid model output")
    score = float(result[0])
    high = score > 0.5
    regions, omit = result[1:16], result[16:]
    notes = []
    if abs(score - 0.5) <= 0.1:
        notes.append("接近阈值，建议复核。")
    if np.any((omit > 0.5) != high):
        notes.append("省略单个窗口后判定改变。")
    if np.any((regions > 0.5) != high):
        notes.append("各区域判断存在分歧。")
    if min(im.size) < 512:
        notes.append("图像偏小，窗口可能重叠。")
    if "A" in im.getbands() or "transparency" in im.info:
        notes.append("按 RGB 读取，未合成透明背景。")
    if im.format != "PNG":
        notes.append("压缩或转码可能改变分数。")
    return {
        "status": "scored",
        "score": score,
        "threshold": 0.5,
        "above_threshold": high,
        "columns": 5 if im.width >= im.height else 3,
        "regions": regions.tolist(),
        "leave_one_out": omit.tolist(),
        "review": notes,
    }


def analyze(raw, bundle=None, *, model_error=None, credentials=True):
    if len(raw) > LIMIT:
        raise ValueError("文件超过 160 MiB")
    report = {"model": "sci-v12-grid", "official_online_check": False}
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(raw), formats=list(MIMES)) as im:
            if getattr(im, "n_frames", 1) != 1:
                raise ValueError("仅支持单帧图片")
            report["size"] = list(im.size)
            if credentials:
                report["c2pa"] = check_bytes(raw, MIMES[im.format])
            if model_error:
                report["synthid_screen"] = {
                    "status": "unavailable",
                    "reason": model_error,
                }
            elif bundle is not None:
                try:
                    report["synthid_screen"] = screen(im, bundle)
                except Exception as exc:  # noqa: BLE001 - preserve credentials on decoder errors
                    report["synthid_screen"] = {
                        "status": "unavailable",
                        "reason": str(exc),
                    }
    return report


def pretty(report):
    lines = [json.dumps(report["file"], ensure_ascii=False)]
    if "error" in report:
        lines.append("读取失败  " + report["error"])
    if "synthid_screen" in report:
        s = report["synthid_screen"]
        if s["status"] == "scored":
            verdict = "超过阈值" if s["above_threshold"] else "未超过阈值"
            lines.append(f"本地 SynthID 筛查  {s['score']:.6f}  {verdict}（> 0.5）")
            omit = s["leave_one_out"]
            lines.append(f"逐一省略窗口后的范围  {min(omit):.4f} 至 {max(omit):.4f}")
            lines.extend(s["review"])
        else:
            lines.append("本地筛查不可用  " + s["reason"])
    if "c2pa" in report:
        c = report["c2pa"]
        lines.append(f"C2PA  [{c['state']}]  {c['summary']}")
        if c["issuer"]:
            lines.append("凭证主体字段  " + json.dumps(c["issuer"], ensure_ascii=False))
        if c["openai_ai_creation"]:
            lines.append("可信凭证的主体匹配 OpenAI，创建动作标注为 AI 生成。")
        lines.extend(c["details"])
        if c.get("reason"):
            lines.append(c["reason"])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path, nargs="+", help="PNG / JPEG / WebP")
    parser.add_argument("--json", action="store_true", help="每张图片输出一行 JSON")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--c2pa-only", action="store_true", help="仅核验 C2PA")
    modes.add_argument("--screen-only", action="store_true", help="仅运行像素筛查")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    if not args.json:
        print("v12 · 离线研究工具。分数不代表水印概率，未进行官方在线验证。")
    bundle = model_error = None
    if not args.c2pa_only:
        try:
            bundle = load_bundle()
        except (OSError, ValueError) as exc:
            model_error = str(exc)
    failed = False
    for path in args.images:
        report = {"file": path.name}
        try:
            if not path.is_file():
                raise ValueError("请选择本地图片文件")
            with path.open("rb") as f:
                raw = f.read(LIMIT + 1)
            report.update(
                analyze(
                    raw,
                    bundle,
                    model_error=model_error,
                    credentials=not args.screen_only,
                )
            )
        except Exception as exc:  # noqa: BLE001 - keep processing independent inputs
            report["error"] = str(exc)
        if (
            "error" in report
            or report.get("synthid_screen", {}).get("status") == "unavailable"
            or report.get("c2pa", {}).get("state") == "unavailable"
        ):
            failed = True
        print(
            (
                json.dumps(report, ensure_ascii=False, allow_nan=False)
                if args.json
                else pretty(report)
            ),
            flush=True,
        )
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
