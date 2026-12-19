#!/usr/bin/env python3
"""列出并安装 Pi 自带的示例扩展。

用法:
  python install_pi_examples.py list [关键字]
  python install_pi_examples.py install <名称...> [--force]
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def find_examples_dir() -> Path:
    def first(*paths: Path) -> Path | None:
        return next((d.resolve() for d in paths if d.is_dir()), None)

    if pkg := os.environ.get("PI_PACKAGE_DIR"):
        p = Path(pkg).expanduser()
        if found := first(p / "examples/extensions", p / "extensions"):
            return found

    if pi := shutil.which("pi"):
        for parent in Path(pi).resolve().parents:
            if found := first(
                parent / "examples/extensions",
                parent
                / "node_modules/@earendil-works/pi-coding-agent/examples/extensions",
            ):
                return found

    # 兜底：从全局 npm 目录查找
    if npm := shutil.which("npm"):
        try:
            root = subprocess.check_output(
                [npm, "root", "-g"], text=True, stderr=subprocess.DEVNULL, timeout=5
            ).strip()
            if root and (
                found := first(
                    Path(root) / "@earendil-works/pi-coding-agent/examples/extensions"
                )
            ):
                return found
        except Exception:  # noqa: BLE001, S110
            pass

    sys.exit("找不到 Pi 示例扩展目录，请确认已安装 pi，或设置 PI_PACKAGE_DIR。")


def get_dest_dir(dest: str | None) -> Path:
    if dest:
        return Path(dest).expanduser().resolve()
    agent_dir = os.environ.get("PI_CODING_AGENT_DIR")
    base = Path(agent_dir).expanduser() if agent_dir else Path.home() / ".pi/agent"
    return (base / "extensions").resolve()


def load_examples(examples_dir: Path) -> dict[str, Path]:
    """返回 {名称: 源路径}。"""
    examples: dict[str, Path] = {}
    for entry in sorted(examples_dir.iterdir()):
        if entry.name.startswith((".", "_")):
            continue
        if entry.is_file() and entry.suffix in (".ts", ".tsx", ".js", ".mjs", ".cjs"):
            examples[entry.stem] = entry
        elif entry.is_dir() and any(
            (entry / f).is_file() for f in ("index.ts", "index.js", "index.mjs")
        ):
            examples[entry.name] = entry
    return examples


def main() -> None:
    parser = argparse.ArgumentParser(description="安装 Pi 自带示例扩展")
    parser.add_argument("command", choices=["list", "install"])
    parser.add_argument("names", nargs="*")
    parser.add_argument("--force", "-f", action="store_true", help="覆盖已存在的扩展")
    parser.add_argument("--dest", help="安装目录（默认 ~/.pi/agent/extensions）")
    args = parser.parse_args()

    examples_dir = find_examples_dir()
    examples = load_examples(examples_dir)
    dest_dir = get_dest_dir(args.dest)

    if args.command == "list":
        keyword = args.names[0].lower() if args.names else None
        shown = False
        for name, src in examples.items():
            if keyword and keyword not in name.lower():
                continue
            shown = True
            mark = "✓" if (dest_dir / src.name).exists() else " "
            print(f"[{mark}] {name}")
        if not shown:
            print("没有匹配的示例。")
        return

    if not args.names:
        parser.error("请指定要安装的示例名称")

    names: list[str] = []
    for raw in args.names:
        if raw not in examples:
            print(f"未知示例: {raw}")
            continue
        if raw not in names:
            names.append(raw)

    if not names:
        print("没有可安装的示例。")
        return

    dest_dir.mkdir(parents=True, exist_ok=True)
    installed = 0
    for name in names:
        src = examples[name]
        target = dest_dir / src.name
        if target.exists() and not args.force:
            print(f"- {name} 已存在，跳过")
            continue
        if target.exists():
            if target.is_dir() and not target.is_symlink():
                shutil.rmtree(target)
            else:
                target.unlink()
        if src.is_dir():
            shutil.copytree(src, target)
        else:
            shutil.copy2(src, target)
        installed += 1
        print(f"+ 已安装 {name} -> {target}")
        if src.is_dir() and (src / "package.json").is_file():
            print(
                f"  注意: 该示例带有 package.json，如需依赖请在 {target} 中执行 npm install"
            )
    if installed:
        print("重启 Pi 后生效。")


if __name__ == "__main__":
    main()
