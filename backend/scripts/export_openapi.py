"""Export the backend's OpenAPI schema to a JSON file.

Writes to backend/openapi.json by default. This is the source of truth the
frontend regenerates its TypeScript types from (see frontend/scripts/codegen.mjs).

The script mocks `torch` and `tsfm_public` before importing the FastAPI app
so you do NOT need those heavy ML libraries installed to run it. FastAPI
builds the OpenAPI schema purely from route metadata and Pydantic models.

Usage:
    python -m backend.scripts.export_openapi
    python -m backend.scripts.export_openapi --output backend/openapi.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock


def _mock_ml_imports() -> None:
    """Stub out heavy ML libs so main.py imports without them installed."""
    for name in (
        "torch",
        "tsfm_public",
        "tsfm_public.models",
        "tsfm_public.models.tinytimemixer",
    ):
        sys.modules.setdefault(name, MagicMock())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export the backend FastAPI OpenAPI schema to JSON.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("backend") / "openapi.json",
        help="Where to write the OpenAPI JSON (default: backend/openapi.json).",
    )
    args = parser.parse_args(argv)

    _mock_ml_imports()

    try:
        from backend.app.main import app
    except ImportError as exc:
        print(
            f"ERROR: could not import backend.app.main: {exc}",
            file=sys.stderr,
        )
        print(
            "Install the lightweight backend deps first:\n"
            "  pip install fastapi pydantic pydantic-settings pyjwt "
            "argon2-cffi email-validator asyncpg pandera pandas numpy pyarrow",
            file=sys.stderr,
        )
        return 2

    schema = app.openapi()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(schema, f, indent=2, ensure_ascii=False, sort_keys=True)
        f.write("\n")

    print(f"Wrote OpenAPI schema -> {args.output}")
    # Small hint of what's inside, for sanity:
    paths = sorted((schema.get("paths") or {}).keys())
    print(f"  {len(paths)} paths Â· {len((schema.get('components', {}).get('schemas', {})))} schemas")
    return 0


if __name__ == "__main__":
    sys.exit(main())