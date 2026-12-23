// Every word list the checker relies on. If it misjudges a word, look here first.

const list = (text) => new Set(text.trim().split(/\s+/));

// Carry no meaning of their own when matching a claim to a policy line.
export const STOP = list(`
  a an the this that these those it its they them their there we us our ours i you your yours he she
  is are was were be been being am do does did done have has had having can could will would shall
  should may might must to of in on at by for from with within into onto as and or but if then than so
  up down out also too just please get got gets any all every each some more most very about after
  before over under until during while when where which who whom what how why only not no never
  without unless except here now yes well always say says cannot non need needs free
  cost costs fee fees price prices charge charges`);

// Different words, same meaning.
export const SAME = {
  purchase: 'buy', bought: 'buy', product: 'item', good: 'item', goods: 'item', merchandise: 'item',
  reimburse: 'refund', reimbursement: 'refund', delivered: 'delivery', deliver: 'delivery',
  shipment: 'ship', shipping: 'ship', shipped: 'ship', postage: 'ship',
  broken: 'damage', damaged: 'damage', sent: 'send', issued: 'send', issue: 'send',
  paid: 'pay', payment: 'pay', usa: 'stat', arrival: 'arrive',
};

// Words that narrow who or what a rule covers. Losing one widens the promise.
export const LIMITERS = list(`
  unopened unused unworn unwashed undamaged sealed original defective faulty damaged eligible
  annual monthly first new domestic international standard premium selected full-price`);

// Phrases that open a condition.
export const CONDITION =
  /\b(?:only if|only when|only|if|unless|except(?: for)?|excluding|provided(?: that)?|as long as|without|with proof|with a receipt|when|but not)\b/gi;

// The policy hedges; the answer should too.
export const HEDGES = list('may might usually typically normally generally sometimes often approximately');
// "You may return…" is permission, not a hedge.
export const PERMISSION = /\b(?:you|customers?|members?|buyers?|guests?|users?|subscribers?|items?) may\b/i;

// Big promises. Fine if the policy says them too.
export const ABSOLUTES = list(`
  always any every anytime anywhere guaranteed guarantee instantly immediately unlimited lifetime
  worldwide full`);

export const NEGATIVES = list('not no never cannot without neither nor unable');

// Pairs that cannot both be true of the same line.
export const OPPOSITES = [
  ['before', 'after'], ['within', 'after'], ['minimum', 'maximum'], ['under', 'over'],
  ['opened', 'unopened'], ['used', 'unused'], ['worn', 'unworn'], ['include', 'exclude'],
  ['accept', 'reject'], ['required', 'optional'], ['free', 'paid'],
];

export const NUMBER_WORDS = {
  one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10,
  twelve: 12, fourteen: 14, fifteen: 15, twenty: 20, thirty: 30, sixty: 60, ninety: 90,
};

// Greetings and sign-offs make no claim. They are cut before we decide if anything is left to check.
export const PLEASANTRIES =
  /\b(?:hi|hello|hey|dear|thanks|thank you|many thanks|good news|great question|sorry (?:to hear|about|for)|happy to help|glad to help|hope (?:this|that) helps|feel free to|let (?:me|us) know|reach(?:ing)? out|get(?:ting)? in touch|anything else|have a (?:great|good|nice) day|best regards|kind regards|best wishes)\b/gi;
