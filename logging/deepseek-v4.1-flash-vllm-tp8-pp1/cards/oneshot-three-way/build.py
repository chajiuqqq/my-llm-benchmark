#!/usr/bin/env python3
"""Inject card-data JSON into card.html to produce three-way-comparison.html."""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=HERE / "data.json")
    parser.add_argument("--template", type=Path, default=HERE / "card.html")
    parser.add_argument("--output", type=Path, default=HERE / "three-way-comparison.html")
    args = parser.parse_args()

    data = json.loads(args.data.read_text())
    embedded = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    html = args.template.read_text().replace("__DATA_JSON__", embedded)
    args.output.write_text(html, encoding="utf-8")
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
