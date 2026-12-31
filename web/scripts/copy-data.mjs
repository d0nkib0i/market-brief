// Puts the locked files where the site can fetch them. Copies nothing else, so a
// stray readable file in data/ can't end up online.
import { cpSync, existsSync, mkdirSync, rmSync, statSync } from "node:fs";

const from = "../data";
const to = "public/data";
rmSync(to, { recursive: true, force: true });
mkdirSync(to, { recursive: true });
if (existsSync(from)) {
  cpSync(from, to, {
    recursive: true,
    filter: (path) => statSync(path).isDirectory() || path.endsWith(".enc") || path.endsWith("lock.json"),
  });
}
