#!/usr/bin/env python3
"""Exit 0 when exported traces and error metrics match the release gate.

  python3 environments/tests/assert_telemetry.py /var/lib/otel
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REQUIRED_SERVICES = ("factory-api", "factory-web", "factory-worker")


def _walk(node, found: list) -> None:
    if isinstance(node, dict):
        found.append(node)
        for value in node.values():
            _walk(value, found)
    elif isinstance(node, list):
        for value in node:
            _walk(value, found)


def _load_documents(path: Path) -> list:
    documents = []
    files = [path] if path.is_file() else sorted(path.glob("*.json"))
    if not files:
        raise SystemExit(f"no telemetry export under {path}")
    for file in files:
        text = file.read_text(errors="replace").strip()
        if not text:
            continue
        decoder = json.JSONDecoder()
        index = 0
        while index < len(text):
            while index < len(text) and text[index].isspace():
                index += 1
            if index >= len(text):
                break
            try:
                value, end = decoder.raw_decode(text, index)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{file}: {exc}") from exc
            documents.append(value)
            index = end
    return documents


def _service_names(nodes: list) -> set[str]:
    names = set()
    for node in nodes:
        key = node.get("key")
        value = node.get("value")
        if key == "service.name" and isinstance(value, dict):
            if "stringValue" in value:
                names.add(value["stringValue"])
        if node.get("service.name"):
            names.add(str(node["service.name"]))
        resource = node.get("resource")
        if isinstance(resource, dict) and resource.get("service.name"):
            names.add(str(resource["service.name"]))
    return names


def _error_spans(nodes: list) -> int:
    errors = 0
    for node in nodes:
        status = node.get("status")
        if isinstance(status, dict) and str(status.get("code", "")).endswith("ERROR"):
            errors += 1
        if node.get("status") == "ERROR":
            errors += 1
    return errors


def _point_value(item: dict) -> int:
    for key in ("asInt", "asDouble", "value"):
        if key in item:
            return int(float(item[key]))
    return 0


def _error_metric(nodes: list) -> tuple[bool, int]:
    seen = False
    total = 0
    for node in nodes:
        name = str(node.get("name") or "")
        if name != "factory.errors" and not name.endswith(".errors"):
            continue
        seen = True
        points = []
        for key in ("dataPoints", "points"):
            if isinstance(node.get(key), list):
                points.extend(item for item in node[key] if isinstance(item, dict))
        total += _point_value(node) if not points else sum(_point_value(item) for item in points)
    return seen, total


def evaluate(path: Path) -> list[str]:
    documents = _load_documents(path)
    nodes: list = []
    for document in documents:
        _walk(document, nodes)
    problems = []
    names = _service_names(nodes)
    missing = [name for name in REQUIRED_SERVICES if name not in names]
    if missing:
        problems.append("missing traces for " + ", ".join(missing))
    errors = _error_spans(nodes)
    if errors:
        problems.append(f"{errors} span(s) with error status")
    seen, metric_errors = _error_metric(nodes)
    if not seen:
        problems.append("factory.errors metric was not exported")
    elif metric_errors != 0:
        problems.append(f"factory.errors is {metric_errors}, expected 0")
    return problems


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("Usage: assert_telemetry.py <export-dir-or-file>", file=sys.stderr)
        return 2
    problems = evaluate(Path(argv[0]))
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print("telemetry: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
