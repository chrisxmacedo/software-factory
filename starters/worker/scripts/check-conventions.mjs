#!/usr/bin/env node
// Conventions that CLAUDE.md used to state in prose. No dependencies: run from the project root
// with `npm run check:conventions` (or `node scripts/check-conventions.mjs`). Exits 1 on any problem.
//
//   - no console.* in src/ (use the Pino logger in src/lib/logger.ts)
//   - no `any` in src/ (use `unknown` and narrow)
//   - tsconfig.json has "strict": true
//   - .gitignore ignores .env but not .env.example
//
// Output that must happen before the logger exists (for example a usage error) is allowed with a
// "check-conventions: allow" comment on the same line or the line above.
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join, relative, sep } from "node:path";

const root = process.cwd();
const problems = [];
const ALLOW = "check-conventions: allow";
const LOGGER = ["src", "lib", "logger.ts"].join(sep);
// A string literal (kept, so "/*" in a path alias is not a comment) or a comment.
const STRINGS_OR_LINE_COMMENT = /('(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`)|\/\/.*$/g;
const STRINGS_OR_COMMENTS = /("(?:\\.|[^"\\])*")|\/\*[\s\S]*?\*\/|\/\/[^\n]*/g;

function sources(dir) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return ["node_modules", "dist", ".next"].includes(entry.name) ? [] : sources(path);
    return /\.(ts|tsx)$/.test(entry.name) ? [path] : [];
  });
}

for (const file of sources(join(root, "src"))) {
  const rel = relative(root, file);
  const lines = readFileSync(file, "utf8").split("\n");
  lines.forEach((line, i) => {
    if (line.includes(ALLOW) || (lines[i - 1] ?? "").includes(ALLOW)) return;
    const code = line.replace(STRINGS_OR_LINE_COMMENT, (m, str) => (str ? '""' : "")); // ignore strings and comments
    if (rel !== LOGGER && /\bconsole\.(log|info|warn|error|debug)\b/.test(code)) {
      problems.push(`${rel}:${i + 1}: console.* is not allowed; use the Pino logger from src/lib/logger.ts`);
    }
    if (/(:\s*any\b|\bas any\b|<any>)/.test(code)) {
      problems.push(`${rel}:${i + 1}: \`any\` is not allowed; use \`unknown\` and narrow`);
    }
  });
}

const tsconfig = join(root, "tsconfig.json");
if (existsSync(tsconfig)) {
  const text = readFileSync(tsconfig, "utf8").replace(STRINGS_OR_COMMENTS, (m, str) => str ?? "");
  try {
    if (JSON.parse(text).compilerOptions?.strict !== true) problems.push('tsconfig.json: "strict" must be true');
  } catch (error) {
    problems.push(`tsconfig.json: cannot parse (${error.message})`);
  }
} else {
  problems.push("tsconfig.json is missing");
}

const gitignore = join(root, ".gitignore");
const ignored = existsSync(gitignore) ? readFileSync(gitignore, "utf8").split("\n").map((l) => l.trim()) : [];
if (!ignored.includes(".env")) problems.push(".gitignore must ignore .env (secrets stay out of git)");
if (ignored.includes(".env.example")) problems.push(".gitignore must not ignore .env.example (it is the reference)");

if (problems.length) {
  console.error(problems.join("\n"));
  console.error(`\n${problems.length} convention problem(s)`);
  process.exit(1);
}
console.log("conventions: ok");
