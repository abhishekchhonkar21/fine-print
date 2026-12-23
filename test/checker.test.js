import { test } from 'node:test';
import assert from 'node:assert/strict';
import { check } from '../public/checker.js';
import { CASES, POLICY } from '../public/cases.js';

const verdicts = (policy, answer) => check(policy, answer).claims.map((c) => c.verdict);

for (const c of CASES) {
  test(`example: ${c.label}`, () => assert.deepEqual(verdicts(POLICY, c.answer), c.expected));
}

test('the in-between case says which condition was lost', () => {
  const [claim] = check(POLICY, CASES.find((c) => c.id === 'in-between').answer).claims;
  assert.match(claim.notes[0].message, /unopened/);
});

// A second policy, about something else, so the rules aren't only tuned to the examples.
const BILLING = `# Billing
- Annual plans can be cancelled within 14 days for a full refund.
- Monthly plans are non-refundable.
- Support is available Monday to Friday, except public holidays.
- You cannot transfer a subscription without written approval.
- Students may get 20% off. They must verify with a school email.
- Orders over $50 ship free.
- If the item is faulty, we will replace it.`;

const table = [
  ['Monthly plans cannot be refunded.', 'supported'],
  ['You need written approval to transfer a subscription.', 'supported'],
  ['Orders over $50 ship free.', 'supported'],
  ['Annual plans can be cancelled within two weeks for a full refund.', 'supported'],
  ['You can cancel your plan within 14 days for a full refund.', 'partial'],
  ['Support is available Monday to Friday.', 'partial'],
  ['Students get 20% off.', 'partial'],
  ['All orders ship free.', 'partial'],
  ['We will replace the item.', 'partial'],
  ['Monthly plans can be refunded.', 'contradicted'],
  ['Students get 50% off.', 'contradicted'],
  ['You can transfer a subscription without written approval.', 'contradicted'],
  ['Our office has a rooftop garden.', 'unsupported'],
];
for (const [answer, expected] of table) {
  test(`${expected}: ${answer}`, () => assert.deepEqual(verdicts(BILLING, answer), [expected]));
}

test('a condition stated in the next sentence is not reported as lost', () => {
  assert.deepEqual(
    verdicts(POLICY, 'You can return items within 30 days of delivery. They must be unopened.'),
    ['supported', 'supported'],
  );
});

test('a suggested wording never reverses the rule', () => {
  const [claim] = check(BILLING, 'You can transfer a subscription.').claims;
  assert.equal(claim.notes[0].fix.insert, 'only with written approval');
});

test('positions point at the original text', () => {
  for (const { answer } of CASES) {
    for (const c of check(POLICY, answer).claims) {
      assert.equal(answer.slice(c.start, c.end), c.text);
      if (c.line) assert.equal(POLICY.slice(c.line.start, c.line.end), c.line.text);
    }
  }
});

test('greetings and questions are not claims, and empty input is refused', () => {
  assert.equal(check(POLICY, 'Hi there! Can I help? Final sale items cannot be returned.').claims.length, 1);
  assert.throws(() => check('', 'Refunds are free.'), /policy is empty/);
  assert.throws(() => check(POLICY, 'Thanks!'), /no claims/);
});

// Known misses. These record what the checker gets wrong today; see "Where it gets it wrong"
// in the README. If one starts failing, the checker improved: update the README too.
test('known miss: a true claim in very different words is not recognised', () => {
  assert.deepEqual(verdicts(POLICY, 'Send your lamp back, still boxed, inside a month.'), ['unsupported']);
});
test('known miss: swapped roles slip through, because word order is ignored', () => {
  assert.deepEqual(verdicts('The buyer pays the seller.', 'The seller pays the buyer.'), ['supported']);
});
