#!/usr/bin/env node
/**
 * Regenerate frontend/lib/api-types.gen.ts from the backend's OpenAPI schema.
 *
 * Flow:
 *   1. Make sure backend/openapi.json exists; print instructions if not.
 *   2. Run openapi-typescript (via npx) against it, writing TS types to
 *      frontend/lib/api-types.gen.ts.
 *
 * Usage:
 *   pnpm --dir frontend codegen
 */

import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { join, resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const SCRIPT_DIR = dirname(fileURLToPath(import.meta.url));
const FRONTEND_DIR = resolve(SCRIPT_DIR, "..");
const PROJECT_ROOT = resolve(FRONTEND_DIR, "..");
const SCHEMA = join(PROJECT_ROOT, "backend", "openapi.json");
const OUTPUT = join(FRONTEND_DIR, "lib", "api-types.gen.ts");

if (!existsSync(SCHEMA)) {
  console.error(`openapi schema not found at: ${SCHEMA}`);
  console.error("Export it first from the project root:");
  console.error("  python -m backend.scripts.export_openapi");
  process.exit(2);
}

console.log(`Reading : ${SCHEMA}`);
console.log(`Writing : ${OUTPUT}`);

try {
  execFileSync(
    "npx",
    ["--yes", "openapi-typescript", SCHEMA, "-o", OUTPUT],
    {
      stdio: "inherit",
      shell: process.platform === "win32",
    },
  );
  console.log("codegen ok");
} catch (e) {
  console.error("codegen failed:", e instanceof Error ? e.message : e);
  process.exit(1);
}