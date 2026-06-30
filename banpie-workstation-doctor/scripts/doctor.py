#!/usr/bin/env python3
"""Cross-platform command wrapper for Banpie Workstation Doctor."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile


HERE = os.path.dirname(os.path.abspath(__file__))
SCAN_PATH = os.path.join(tempfile.gettempdir(), "banpie-workstation-scan.json")
ANALYSIS_PATH = os.path.join(tempfile.gettempdir(), "banpie-workstation-analysis.json")
REPORT_PATH = os.path.join(os.path.expanduser("~/Desktop"), "banpie-workstation-report.html")


def run(cmd: list[str]) -> None:
    print("+ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def prepare(args: argparse.Namespace) -> int:
    run([sys.executable, os.path.join(HERE, "preflight.py")])
    scan_cmd = [
        sys.executable,
        os.path.join(HERE, "scan.py"),
        "--out",
        args.scan_out,
        "--limit",
        str(args.limit),
        "--min-mb",
        str(args.min_mb),
    ]
    if not args.deep:
        scan_cmd.append("--quick")
    run(scan_cmd)
    run([sys.executable, os.path.join(HERE, "draft_analysis.py"), args.scan_out, "--out", args.analysis_out])
    if not args.no_performance:
        run([sys.executable, os.path.join(HERE, "performance_scan.py"), "--merge-analysis", args.analysis_out])
    print("准备完成：")
    print(f"- scan_json: {args.scan_out}")
    print(f"- analysis_json: {args.analysis_out}")
    return 0


def serve(args: argparse.Namespace) -> int:
    run([sys.executable, os.path.join(HERE, "serve_report.py"), args.analysis_json])
    return 0


def static(args: argparse.Namespace) -> int:
    run([sys.executable, os.path.join(HERE, "build_report.py"), args.analysis_json, args.output_html])
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Banpie Workstation Doctor steps with portable temp paths.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_prepare = sub.add_parser("prepare", help="Run preflight, scan, and draft analysis.")
    p_prepare.add_argument("--scan-out", default=SCAN_PATH)
    p_prepare.add_argument("--analysis-out", default=ANALYSIS_PATH)
    p_prepare.add_argument("--quick", action="store_true", help="Use fewer scan targets. Kept for compatibility; this is the default.")
    p_prepare.add_argument("--deep", action="store_true", help="Scan app data, user folders, and application roots too.")
    p_prepare.add_argument("--limit", type=int, default=40)
    p_prepare.add_argument("--min-mb", type=int, default=50)
    p_prepare.add_argument("--no-performance", action="store_true", help="Skip CPU/memory/process snapshot.")
    p_prepare.set_defaults(func=prepare)

    p_serve = sub.add_parser("serve", help="Open the local interactive report.")
    p_serve.add_argument("analysis_json", nargs="?", default=ANALYSIS_PATH)
    p_serve.set_defaults(func=serve)

    p_static = sub.add_parser("static", help="Build a static read-only report.")
    p_static.add_argument("analysis_json", nargs="?", default=ANALYSIS_PATH)
    p_static.add_argument("output_html", nargs="?", default=REPORT_PATH)
    p_static.set_defaults(func=static)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
