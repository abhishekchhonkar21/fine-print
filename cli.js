// node cli.js policy.txt answer.txt [--json]
// node cli.js --demo
// Exit code: 0 everything supported, 1 something to fix, 2 could not run.

import { readFileSync } from 'node:fs';
import { check, VERDICTS } from './public/checker.js';
import { CASES, POLICY } from './public/cases.js';

const args = process.argv.slice(2);
const json = args.includes('--json');
const files = args.filter((a) => !a.startsWith('--'));

function print({ claims, headline }) {
  console.log(`${headline.title} ${headline.detail}\n`);
  for (const c of claims) {
    console.log(`[${VERDICTS[c.verdict]}] ${c.text}`);
    for (const n of c.notes) console.log(`    ${n.message}`);
    if (c.line) console.log(`    Policy: ${c.line.text}`);
    console.log();
  }
}

try {
  if (args.includes('--demo')) {
    for (const c of CASES) {
      console.log(`=== ${c.label} ===`);
      print(check(POLICY, c.answer));
    }
  } else if (files.length === 2) {
    const [policy, answer] = files.map((f) => readFileSync(f, 'utf8'));
    const result = check(policy, answer);
    if (json) console.log(JSON.stringify(result, null, 2));
    else print(result);
    process.exitCode = result.headline.ok ? 0 : 1;
  } else {
    console.error('Usage: node cli.js policy.txt answer.txt [--json]\n       node cli.js --demo');
    process.exitCode = 2;
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 2;
}
