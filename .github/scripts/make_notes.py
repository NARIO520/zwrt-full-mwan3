#!/usr/bin/env python3
"""生成 ZWRT full 系列（full + mwan3 / full + MaoFan）共用 Release 的说明。

由构建 workflow 的 publish 步骤调用：
- --meta    本次构建写出的 meta JSON（版本信息）
- --dist    本次固件目录（out/，现算 sha256）
- --other   Release 上已有资产目录（reltmp/，补缺失文件名）
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

DEVICE_ORDER = [
    ("star_sg350h", "SG350H"),
    ("zte_f7005mv3", "F7005MV3"),
]

BASE_GROUPS = [
    "`luci-app-zte-iptv` + `zte-iptv-omcproxy` + `zte-iptv-msd` — ZTE IPTV（二层桥 / fw4 组播代理 / MSD Hub）",
    "`luci-app-prism` — 轻量透明代理路由 + NPU TUN 直通",
    "`luci-app-flowproxy` — FlowProxy 流量分流",
    "`dae` — eBPF 透明代理（内核已启用 BTF）",
    "`mcfast` — 组播入口 eBPF 快转",
    "`luci-app-lumen` — 轻量纯 C 边缘网关（DNS/DDNS/ACME/TLS 反代/中继）",
    "`luci-app-zte-mesh` + `zte-meshd` — 统一 Wi-Fi Mesh / 多 OEM 直接入网 / FTTR 控制器",
    "`luci-app-zte-audit` + `zte-audit` — NPU 协调 L7 行为审计（QUICv2 数据面 / SQM mark / 流式快照）",
]

MWAN3_GROUP = "`luci-app-mwan3` + `mwan3` — MWAN3 多拨 / 负载均衡与故障切换（纯 nftables 重构版 3.6.x）"

MAOFAN_GROUP = "`luci-theme-maofan` + `luci-app-maofan` + `maofan-data` + `maofan-stun` — MaoFan（猫鼬 / 猫点饭）主题与家庭网络仪表盘（固定提交 `fbabd51`，默认启用主题，Apache-2.0）"

# 变体 → 显示名 / 在 full 基础 8 组 12 个包之外追加的插件组 / 总包数
VARIANTS = {
    "full-mwan3": {"label": "full + mwan3", "extra": [MWAN3_GROUP], "extra_packages": 2, "packages": 14},
    "full-maofan": {"label": "full + MaoFan", "extra": [MAOFAN_GROUP], "extra_packages": 4, "packages": 16},
}


def human_size(num: int) -> str:
    units = ["B", "KiB", "MiB", "GiB"]
    value = float(num)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.2f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{num} B"


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scan_dir(directory: Path) -> list[dict]:
    """扫描目录下的产物并现算大小与 sha256。

    优先识别压缩包（每个变体一个 zip）；目录里没有 zip 时退回散装固件（兼容旧 Release）。
    """
    images: list[dict] = []
    if not directory.is_dir():
        return images
    zips = sorted(p for p in directory.iterdir() if p.is_file() and p.suffix == ".zip")
    if zips:
        for p in zips:
            contents: list[str] = []
            try:
                with zipfile.ZipFile(p) as zf:
                    contents = sorted(zf.namelist())
            except zipfile.BadZipFile:
                pass
            images.append({
                "name": p.name,
                "size": p.stat().st_size,
                "sha256": sha256_of(p),
                "contents": contents,
            })
        return images
    for p in sorted(directory.iterdir()):
        if p.is_file() and p.suffix in (".bin", ".itb"):
            images.append({
                "name": p.name,
                "size": p.stat().st_size,
                "sha256": sha256_of(p),
            })
    return images


def collect_images(dist: Path, other: Path | None, meta: dict) -> list[dict]:
    images: dict[str, dict] = {}
    local = scan_dir(dist)
    if not local:
        local = list(meta.get("images", []))
    for img in local:
        images[img["name"]] = img
    if other is not None:
        for img in scan_dir(other):
            images.setdefault(img["name"], img)
    return [images[k] for k in sorted(images)]


def main() -> int:
    ap = argparse.ArgumentParser(description="生成 ZWRT full 系列 Release 说明")
    ap.add_argument("--meta", required=True)
    ap.add_argument("--dist", required=True)
    ap.add_argument("--other", default="")
    ap.add_argument("--device-label", required=True)
    ap.add_argument("--device", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--upstream", default="fxfall/ZWRT")
    ap.add_argument("--upstream-ref", default="next")
    ap.add_argument("--upstream-sha", default="")
    ap.add_argument("--run-url", default="")
    ap.add_argument("--run-number", default="")
    ap.add_argument("--output", default="notes.md")
    args = ap.parse_args()

    dist = Path(args.dist)
    if not dist.is_dir():
        print(f"[error] 目录不存在: {dist}", file=sys.stderr)
        return 1

    # --meta 可以是单个 meta 文件，也可以是包含多个 meta-*.json 的目录（聚合构建）
    meta: dict = {}
    meta_path = Path(args.meta)
    meta_files = sorted(meta_path.glob("meta-*.json")) if meta_path.is_dir() else [meta_path]
    for mf in meta_files:
        if not mf.is_file():
            continue
        try:
            loaded = json.loads(mf.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(f"[warn] 无法解析 {mf}: {exc}", file=sys.stderr)
            continue
        if not meta:
            meta = loaded

    other = Path(args.other) if args.other else None
    images = collect_images(dist, other, meta)
    if not images:
        print("[error] 没有找到任何固件", file=sys.stderr)
        return 1

    assets = "\n".join(
        f"- `{i['name']}` ({human_size(i['size'])})"
        + ("\n  - 内含：" + "、".join(f"`{c}`" for c in i["contents"]) if i.get("contents") else "")
        for i in images
    )
    sha_lines = "\n".join(f"{i['sha256']}  {i['name']}" for i in images)
    meta_sha = meta.get("upstream_sha") or args.upstream_sha

    # 两个机型共用同一个 Release：按资产文件名识别当前已发布的机型
    present = [(dev, label) for dev, label in DEVICE_ORDER if any(dev in i["name"] for i in images)]
    if not present:
        present = [(args.device, args.device_label)]
    model_labels = " / ".join(label for _, label in present)
    device_pairs = " / ".join(f"`{label}`（`{dev}`）" for dev, label in present)

    # 共用 Release：按资产文件名判断本次发布里有哪些变体（必要时补上本次构建的 meta 变体）
    found = [v for v in VARIANTS if any(f"-{v}" in i["name"] for i in images)]
    meta_variant = meta.get("variant", "")
    if meta_variant in VARIANTS and meta_variant not in found:
        found.append(meta_variant)
    if not found:
        found = ["full-mwan3"]
    variant_labels = " / ".join(VARIANTS[v]["label"] for v in found)

    lines: list[str] = []
    lines.append(f"ZWRT {model_labels} {variant_labels} 版固件（上游 `{args.upstream}@{args.upstream_ref}`，`{meta_sha}`）")
    lines.append("")
    lines.append(
        f"- 机型：{device_pairs}"
        f" · ZWRT {meta.get('zwrt_version', '')} / ImmortalWrt {meta.get('base_version', '')} / Linux {meta.get('kernel_version', '')}"
    )
    lines.append(f"- Release tag：`{args.tag}`")
    if args.run_number:
        run_label = f"[run #{args.run_number}]({args.run_url})" if args.run_url else f"run #{args.run_number}"
        lines.append(f"- 构建：{run_label}")
    lines.append("")
    if len(found) == 1:
        info = VARIANTS[found[0]]
        groups = len(BASE_GROUPS) + len(info["extra"])
        lines.append(f"### 插件（{groups} 组 {info['packages']} 个包）")
        lines.append("")
        lines.extend(f"- {g}" for g in BASE_GROUPS)
        lines.extend(f"- {g}" for g in info["extra"])
        lines.append("")
    else:
        lines.append("### 插件")
        lines.append("")
        lines.append("**共用 full 基础（8 组 12 个包）**")
        lines.append("")
        lines.extend(f"- {g}" for g in BASE_GROUPS)
        lines.append("")
        for v in found:
            info = VARIANTS[v]
            lines.append(f"**{info['label']} 追加（{info['extra_packages']} 个包，共 {info['packages']} 个包）**")
            lines.append("")
            lines.extend(f"- {g}" for g in info["extra"])
            lines.append("")
    pkg_desc = " / ".join(f"{VARIANTS[v]['packages']} 个包（{VARIANTS[v]['label']}）" for v in found)
    lines.append(f"> 编译后已校验 manifest 包含全部：{pkg_desc}，内核 `CONFIG_KERNEL_DEBUG_INFO_BTF=y`（dae 所需）。")
    lines.append("")
    lines.append("### 产物")
    lines.append("")
    lines.append(assets)
    lines.append("")
    lines.append('每个机型每个变体各打成一个压缩包，内含固件、`manifest`、`profiles.json` 与 `sha256sums`；解压后可在该目录执行 `sha256sum -c sha256sums` 校验。')
    bin_hint = " / ".join(f"`*squashfs-sysupgrade-{v}.bin`" for v in found)
    lines.append(f"{bin_hint} 用于网页升级（保留配置刷写）；本版本不生成 `initramfs.itb`。")
    lines.append("")
    lines.append("### 压缩包校验（sha256）")
    lines.append("")
    lines.append("```bash")
    lines.append(sha_lines)
    lines.append("```")
    lines.append("")
    lines.append(
        f"刷机前请阅读上游 [docs/README.md](https://github.com/{args.upstream}"
        f"/blob/{args.upstream_ref}/docs/README.md) 的分区红线。"
    )
    lines.append("")
    lines.append(
        "> 注：feeds pin 完全沿用上游 feeds.conf.default，不做任何改写；"
        "构建前会预检所有 feed pin 提交的可达性，不可达则提前失败（保持纯上游编译）。"
    )
    lines.append("")

    Path(args.output).write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote notes: {len(images)} asset(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
