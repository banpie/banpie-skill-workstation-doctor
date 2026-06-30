#!/usr/bin/env python3
"""Build a standalone read-only Banpie Workstation Doctor report."""

from __future__ import annotations

import argparse
import json
import os


HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "assets", "report_template.html")


def main() -> int:
    parser = argparse.ArgumentParser(description="Inject analysis JSON into a static HTML report.")
    parser.add_argument("analysis_json")
    parser.add_argument("output_html", nargs="?", default=os.path.expanduser("~/Desktop/banpie-workstation-report.html"))
    args = parser.parse_args()
    with open(args.analysis_json, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    with open(TEMPLATE, "r", encoding="utf-8") as handle:
        template = handle.read()
    html = template.replace("__REPORT_DATA__", json.dumps(data, ensure_ascii=False)).replace("__ACTION_CONFIG__", "null")
    with open(args.output_html, "w", encoding="utf-8") as handle:
        handle.write(html)
    print(f"报告已生成: {args.output_html}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
