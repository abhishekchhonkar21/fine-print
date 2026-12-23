// Fine Print: checks an answer against a policy, claim by claim.
//
//   check(policy, answer) -> { claims, counts, headline }
//
// Four steps: split the answer into claims, find the closest policy line for each,
// compare the details that change meaning, then turn the findings into a verdict.

import {
  STOP, SAME, LIMITERS, CONDITION, HEDGES, PERMISSION, ABSOLUTES, NEGATIVES,
  OPPOSITES, NUMBER_WORDS, PLEASANTRIES,
} from './words.js';

export const VERDICTS = {
  supported: 'Supported',
  partial: 'Partly supported',
  unsupported: 'Not in policy',
  contradicted: 'Contradicts policy',
};

const MIN_MATCH = 0.5; // below this share of matching words, the policy isn't talking about it
const FULL_MATCH = 0.75; // below this, the claim says something extra

export function check(policy, answer) {
  const lines = splitSentences(policy).filter((s) => !isHeading(s)).map(describe);
  if (!lines.length) throw new Error('The policy is empty.');
  const claims = splitSentences(answer).flatMap(splitClaims).map(describe).filter(isClaim);
  if (!claims.length) throw new Error('The answer makes no claims to check.');

  const weigh = wordWeights(lines);
  let previous = null;
  const results = claims.map((claim, i) => {
    const match = closestLine(claim, lines, weigh, previous);
    previous = match.score >= MIN_MATCH ? match.line : null;
    // A condition stated in the sentence next door still counts as stated.
    const nearby = [claims[i - 1], claim, claims[i + 1]].filter(Boolean);
    return judge(claim, match, lines, nearby);
  });

  const counts = { supported: 0, partial: 0, unsupported: 0, contradicted: 0 };
  for (const r of results) counts[r.verdict]++;
  return { claims: results, counts, headline: headline(counts) };
}

// ---------------------------------------------------------------- 1. split

// Every piece keeps its position in the source text, so the page can mark it in place.
function splitSentences(text) {
  const out = [];
  const ends = /[.!?]+["')\]]*(?=\s|$)|\n+/g;
  let start = 0;
  const push = (end) => {
    const raw = text.slice(start, end);
    const lead = raw.match(/^[\s\-*•]*(?:\d+[.)]\s+)?/)[0].length;
    const body = raw.slice(lead).trimEnd();
    if (/\w/.test(body)) out.push({ text: body, start: start + lead, end: start + lead + body.length });
    start = end;
  };
  for (const m of text.matchAll(ends)) {
    if (/^\s*\d+\.$/.test(text.slice(start, m.index + 1))) continue; // "1." in a numbered list
    if (/\b(?:e\.g|i\.e|etc|vs|approx|no|U\.S|a\.m|p\.m)\.$/i.test(text.slice(start, m.index + 1)) &&
        !/^\s+[A-Z]|^\s*$/.test(text.slice(m.index + m[0].length))) continue;
    push(m.index + m[0].length);
  }
  push(text.length);
  return out;
}

const VERB = /\b(?:is|are|can|cannot|can't|will|won't|may|must|has|have|takes?|costs?|applies|apply|offer|ship|accept|provide|refund|receive)\b/i;

// "Returns are free and refunds take 5 days" is two claims. Split only where both halves
// read as sentences, so "email and phone support" stays whole.
function splitClaims(sentence) {
  const cuts = [];
  let from = 0;
  for (const m of sentence.text.matchAll(/,?\s+(?:and|but)\s+|;\s+/g)) {
    const left = sentence.text.slice(from, m.index);
    const right = sentence.text.slice(m.index + m[0].length);
    const opening = right.split(/\s+/).slice(0, 5).join(' ');
    const hasSubject = !/^(?:is|are|can|cannot|will|may|must|has|have|takes?|only|not)\b/i.test(right);
    if (VERB.test(left) && VERB.test(opening) && hasSubject) {
      cuts.push([from, m.index]);
      from = m.index + m[0].length;
    }
  }
  cuts.push([from, sentence.text.length]);
  return cuts.map(([a, b]) => ({
    text: sentence.text.slice(a, b), start: sentence.start + a, end: sentence.start + b,
  }));
}

function isHeading({ text }) {
  return text.startsWith('#') || text.endsWith(':') ||
    (!/[.!?]$/.test(text) && text.split(/\s+/).length <= 4 && !/\d/.test(text) && !VERB.test(text));
}

function isClaim(claim) {
  if (claim.text.endsWith('?')) return false;
  const left = claim.text.replace(PLEASANTRIES, ' ');
  if (readAmounts(left).length) return true;
  const greeted = left !== claim.text;
  const words = readWords(left).filter((w) => w.content);
  return words.length > (greeted ? 1 : 0);
}

// ---------------------------------------------------------------- 2. read and match

function describe(piece) {
  const words = readWords(piece.text);
  return {
    ...piece,
    words,
    content: new Set(words.filter((w) => w.content).map((w) => w.root)),
    amounts: readAmounts(piece.text),
  };
}

function readWords(text) {
  const words = [];
  for (const m of text.matchAll(/[\p{L}\p{N}]+(?:['’][\p{L}]+)?/gu)) {
    const word = m[0].toLowerCase().replace('’', "'");
    const isNumber = /^\d/.test(word) || word in NUMBER_WORDS;
    // "US" is the country, "us" is the shop. It shares a root with the "States" in "United States".
    const isCountry = m[0] === 'US';
    const root = isCountry ? stem('states') : (SAME[word] ?? SAME[stem(word)] ?? stem(word));
    words.push({
      word, root, start: m.index, end: m.index + m[0].length,
      content: !isNumber && (isCountry || !STOP.has(word)) && !word.endsWith("n't") &&
        !HEDGES.has(word) && word.length > 1,
    });
  }
  return words;
}

function stem(word) {
  let w = word.replace(/'s$/, '');
  if (w.length > 4) w = w.replace(/ies$/, 'y').replace(/(?:able|ing|ed|es|s)$/, '');
  else w = w.replace(/([^s])s$/, '$1');
  return w.length > 3 ? w.replace(/e$/, '').replace(/([^aeious])\1$/, '$1') : w;
}

// Rare words say more about the topic than common ones, so they weigh more.
function wordWeights(lines) {
  return (root) => {
    const seen = lines.filter((l) => l.content.has(root)).length;
    return Math.log(1 + (lines.length + 1) / (seen + 0.5));
  };
}

function closestLine(claim, lines, weigh, previous) {
  const total = (set) => [...set].reduce((sum, w) => sum + weigh(w), 0);
  const isFollowUp = /^(?:it|they|this|these|that)\b/i.test(claim.text);
  let best = { line: lines[0], score: 0, rank: -1 };
  for (const line of lines) {
    const shared = [...claim.content].filter((w) => line.content.has(w));
    const score = total(shared) / (total(claim.content) || 1);
    // Ties go to the shorter line, to matching amounts, and for "They must…" to the line already in play.
    const rank = score + 0.1 * total(shared) / (total(line.content) || 1) +
      (claim.amounts.some((a) => line.amounts.some((b) => sameAmount(a, b))) ? 0.05 : 0) +
      (claim.amounts.some((a) => line.amounts.some((b) => a.kind === b.kind)) ? 0.1 : 0) +
      (isFollowUp && line === previous ? 0.2 : 0);
    if (rank > best.rank) best = { line, score, rank };
  }
  return best;
}

// ---------------------------------------------------------------- 3. compare details

function judge(claim, { line, score }, lines, nearby) {
  const result = {
    text: claim.text, start: claim.start, end: claim.end,
    line: null, notes: [], verdict: 'unsupported',
  };
  if (score < MIN_MATCH) {
    result.notes = [{ kind: 'missing', message: 'No line in the policy backs this up.' }];
    return result;
  }
  result.line = { text: line.text, start: line.start, end: line.end };

  const conflicts = [...compareAmounts(claim, line), ...comparePolarity(claim, line), ...compareOpposites(claim, line)];
  const clashes = conflicts.filter((n) => n.clash);
  if (clashes.length) {
    result.verdict = 'contradicted';
    result.notes = clashes;
  } else {
    result.notes = [
      ...conflicts, ...lostConditions(claim, line, lines, nearby),
      ...strongerPromises(claim, line), ...extras(claim, line, score),
    ];
    result.verdict = result.notes.length ? 'partial' : 'supported';
  }
  // Positions so far are relative to the claim or line. Make them absolute.
  for (const n of result.notes) {
    if (n.fix) n.fix = { ...n.fix, start: n.fix.start + claim.start, end: n.fix.end + claim.start };
    if (n.at) n.at = n.at.map((p) => p + (n.base ?? line.start));
    delete n.base;
    delete n.clash;
  }
  return result;
}

const UNITS = { hour: 1 / 24, day: 1, week: 7, month: 30, year: 365 };
const NUM = `\\d[\\d,]*(?:\\.\\d+)?|${Object.keys(NUMBER_WORDS).join('|')}`;
const AMOUNT = new RegExp(
  `([$£€])?\\b(${NUM})\\b(?:\\s*(?:to|-|–)\\s*[$£€]?(${NUM})\\b)?` +
  `(\\s*%|\\s+percent\\b)?(?:[\\s-]+(business|working)?[\\s-]*(hour|day|week|month|year)s?\\b)?|\\bfree\\b`, 'gi');

function readAmounts(text) {
  const value = (s) => NUMBER_WORDS[s.toLowerCase()] ?? Number(s.replaceAll(',', ''));
  return [...text.matchAll(AMOUNT)].flatMap((m) => {
    const at = { text: m[0], start: m.index, end: m.index + m[0].length };
    if (/^free$/i.test(m[0])) return [{ ...at, kind: 'money', low: 0, high: 0 }];
    const [, currency, low, high, percent, business, unit] = m;
    const scale = unit ? UNITS[unit.toLowerCase()] : 1;
    const kind = currency ? 'money' : percent ? 'percent' : unit ? 'time' : 'count';
    // "one" and "two" on their own are usually prose, not a quantity.
    if (kind === 'count' && !/^\d/.test(low)) return [];
    return [{ ...at, kind, business: Boolean(business), low: value(low) * scale, high: value(high ?? low) * scale }];
  });
}

const sameAmount = (a, b) => a.kind === b.kind && a.low === b.low && a.high === b.high;

function compareAmounts(claim, line) {
  return claim.amounts.flatMap((mine) => {
    const same = line.amounts.find((a) => sameAmount(a, mine));
    // An amount the claim already gets right can't also be the one it gets wrong.
    const rivals = line.amounts.filter((a) => a.kind === mine.kind && !claim.amounts.some((b) => sameAmount(a, b)));
    if (same && same.business === mine.business) return [];
    const fix = (a) => ({ start: mine.start, end: mine.end, insert: a.text });
    if (same) {
      return [{ kind: 'amount', message: `Policy says “${same.text}”, not “${mine.text}”.`, fix: fix(same), at: [same.start, same.end] }];
    }
    if (rivals.length) {
      const rival = rivals[0];
      const inside = mine.low >= rival.low && mine.high <= rival.high;
      return [{
        kind: 'amount', clash: !inside, fix: fix(rival), at: [rival.start, rival.end],
        message: `Policy says “${rival.text}”, not “${mine.text}”.`,
      }];
    }
    return [{ kind: 'extra', message: `The policy line doesn’t mention “${mine.text}”.` }];
  });
}

// Two negatives cancel: "cannot return without a receipt" agrees with "need a receipt to return".
const negatives = (words) => words.filter((w) => NEGATIVES.has(w.word) || w.word.endsWith("n't") || w.word === 'non');

function comparePolarity(claim, line) {
  const theirs = mainNegatives(line);
  const mine = mainNegatives(claim);
  if (saysNo(line) === saysNo(claim)) return [];
  const at = theirs[0] ? [theirs[0].start, theirs[0].end] : undefined;
  return [{
    kind: 'opposite', clash: true, at,
    message: theirs.length && mine.length ? 'The answer says the opposite of the policy.'
      : theirs.length ? 'The policy says no; the answer says yes.' : 'The policy says yes; the answer says no.',
  }];
}

// The main statement only: "…except" and "…but not" parts are conditions, handled separately.
const mainNegatives = (d) => negatives(d.words.filter((w) => w.start < mainEnd(d.text)));

// "Cannot… unless" is a yes with a condition.
const saysNo = (d) => mainNegatives(d).length % 2 === 1 && !/\bunless\b/i.test(d.text);

function mainEnd(text) {
  const m = /\b(?:unless|except|excluding|but not|if)\b/i.exec(text);
  return m && m.index > 0 ? m.index : text.length;
}

function compareOpposites(claim, line) {
  const find = (d, w) => d.words.find((x) => x.word === w || x.word === `${w}s` || x.word === `${w}d` || x.word === `${w}ed`);
  return OPPOSITES.flatMap((pair) => [pair, [pair[1], pair[0]]]).flatMap(([a, b]) => {
    const mine = find(claim, a);
    const theirs = find(line, b);
    if (!mine || !theirs || find(claim, b) || find(line, a)) return [];
    return [{
      kind: 'opposite', clash: true, at: [theirs.start, theirs.end],
      message: `Policy says “${theirs.word}”, not “${mine.word}”.`,
      fix: { start: mine.start, end: mine.end, insert: theirs.word },
    }];
  });
}

function lostConditions(claim, line, lines, nearby) {
  const notes = [];
  const said = new Set(nearby.flatMap((c) => c.words.map((w) => w.root)));
  const endOfClaim = claim.text.replace(/[.!?]+$/, '').length;
  const covered = (words) => words.filter((w) => said.has(w.root)).length > words.length / 2;

  // Whole conditions: "if…", "unless…", "only…", up to the next comma or the end.
  const spans = [];
  for (const m of line.text.matchAll(CONDITION)) {
    if (spans.some(([, end]) => m.index < end)) continue;
    const stop = line.text.slice(m.index + m[0].length).search(/[,;.!?](?:\s|$)|\sand\s\w+\s(?:can|will|may|must)\b/);
    const end = stop < 0 ? line.text.length : m.index + m[0].length + stop;
    spans.push([m.index, end]);
    const inside = line.words.filter((w) => w.start >= m.index && w.end <= end);
    // "…in the US and Canada only": the limit is the word itself, and it points backwards.
    const isLost = inside.some((w) => w.content) ? !covered(inside.filter((w) => w.content))
      : !claim.words.some((w) => w.word === 'only');
    if (!isLost) continue;
    // "Cannot X without Y" lets you X only with Y. Adding "without Y" to a yes would reverse the rule.
    const text = mainNegatives(line).length
      ? line.text.slice(m.index, end).trim().replace(/^without\b/i, 'only with').replace(/^unless\b/i, 'only if')
      : line.text.slice(m.index, end).trim();
    notes.push(m.index === 0
      ? lost(text, [0, end], { start: 0, end: 0, insert: `${text},` })
      : lost(text, [m.index, end], { start: endOfClaim, end: endOfClaim, insert: text }));
  }

  // Single words that narrow the rule: "unopened items".
  line.words.forEach((w, i) => {
    if (!LIMITERS.has(w.word) || said.has(w.root) || spans.some(([a, b]) => w.start >= a && w.end <= b)) return;
    const noun = line.words[i + 1];
    const target = noun && claim.words.find((c) => c.root === noun.root);
    if (target) notes.push(lost(w.word, [w.start, w.end], { start: target.start, end: target.start, insert: w.word }));
  });

  // Thresholds ("over $50") always matter. Deadlines ("within 30 days") matter when the line
  // allows something; elsewhere they are just timing.
  const allows = /\b(?:can|may|eligible|accept(?:ed)?|entitled|qualify)\b/i.test(line.text) &&
    !/\b(?:must|need|required)\b/i.test(claim.text);
  for (const a of line.amounts) {
    const lead = /\b(within|up to|at least|under|over|minimum|maximum)\s+$/i.exec(line.text.slice(0, a.start));
    if (!lead || (/within|up to/i.test(lead[1]) && !allows)) continue;
    if (nearby.some((c) => c.amounts.some((b) => sameAmount(a, b)))) continue;
    const text = line.text.slice(lead.index, a.end);
    notes.push(lost(text, [lead.index, a.end], { start: endOfClaim, end: endOfClaim, insert: text }));
  }

  // A rule can continue on the next line: "They must be unopened."
  const next = lines[lines.indexOf(line) + 1];
  if (next && /^(?:it|they|this|these|however)\b/i.test(next.text) && /\b(?:must|only|not|cannot|unless)\b/i.test(next.text) &&
      !covered(next.words.filter((w) => w.content))) {
    notes.push({ ...lost(next.text, [0, next.text.length]), base: next.start });
  }
  return notes;
}

const lost = (text, at, fix) => ({ kind: 'condition', message: `Leaves out “${text}”.`, at, fix });

function strongerPromises(claim, line) {
  if (claim.words.some((w) => HEDGES.has(w.word)) || /\bup to\b/i.test(claim.text)) return [];
  const hedge = line.words.find((w) => HEDGES.has(w.word));
  if (!hedge || PERMISSION.test(line.text)) return [];
  const promise = claim.words.find((w) => ['will', 'shall', "we'll", 'always'].includes(w.word));
  if (/^(?:may|might)$/.test(hedge.word)) {
    if (!promise) return [];
    return [{
      kind: 'promise', at: [hedge.start, hedge.end],
      message: `Policy says “${hedge.word}”; the answer promises “${promise.word}”.`,
      fix: { start: promise.start, end: promise.end, insert: promise.word === "we'll" ? `we ${hedge.word}` : hedge.word },
    }];
  }
  const after = line.words[line.words.indexOf(hedge) + 1];
  const target = after && claim.words.find((w) => w.root === after.root);
  return [{
    kind: 'promise', at: [hedge.start, hedge.end],
    message: `Policy says “${hedge.word}”; the answer sounds certain.`,
    fix: target && { start: target.start, end: target.start, insert: hedge.word },
  }];
}

function extras(claim, line, score) {
  const theirs = new Set(line.words.map((w) => w.root));
  const extra = claim.words.filter((w) => !theirs.has(w.root) &&
    (ABSOLUTES.has(w.word) || (score < FULL_MATCH && w.content)));
  if (!extra.length) return [];
  const words = [...new Set(extra.map((w) => `“${w.word}”`))].join(', ');
  return [{ kind: 'extra', message: `The policy line doesn’t mention ${words}.` }];
}

// ---------------------------------------------------------------- 4. sum up

function headline({ supported, partial, unsupported, contradicted }) {
  const n = (count, one, many) => `${count} ${count === 1 ? one : many}`;
  const parts = [];
  if (contradicted) parts.push(n(contradicted, 'claim contradicts the policy', 'claims contradict the policy'));
  if (unsupported) parts.push(n(unsupported, 'claim isn’t in the policy', 'claims aren’t in the policy'));
  if (partial) parts.push(n(partial, 'claim only partly matches the policy', 'claims only partly match the policy'));
  if (!parts.length) {
    return { ok: true, title: 'This matches the policy.', detail: `${n(supported, 'claim', 'claims')} checked, nothing to fix.` };
  }
  const text = parts.join(', ');
  return { ok: false, title: 'Don’t send this yet.', detail: `${text}.` };
}
