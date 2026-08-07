import { describe, it, expect } from 'vitest';
import { evaluateExpression, compileFilter } from '../core/dsl';
import { createRuleFromMarkdown, setUserRule, removeUserRule } from '../core/rule-engine';
import { parsePipeline, executePipeline } from '../core/rule-pipeline';
import { runDetectors, invalidateDetectorRegistry } from '../core/detector-registry';

/**
 * Adversarial evidence that the rule DSL cannot escape its interpreter.
 *
 * Rule markdown from ~/.ai-engineer-coach/rules executes through this DSL, so
 * the security claim "a malicious rule file cannot compromise the host" rests
 * on three properties, each pinned here:
 *
 *  1. No prototype-chain traversal: field access is Object.hasOwn-only with an
 *     explicit __proto__/constructor/prototype denylist, so no expression can
 *     reach Function via .constructor and no lookup can pollute prototypes.
 *  2. No ambient globals: identifiers resolve against the provided context
 *     object only -- process, globalThis, require, eval do not exist.
 *  3. Calls dispatch on a string name against a fixed builtin table -- there
 *     is no value-position callable, so nothing user-derived can be invoked.
 *
 * Plus resource safety: hostile regexes are rejected by safe-regex before
 * compilation, keeping evaluation time bounded.
 */

/**
 * The security property: a denied lookup yields an inert value (null or
 * undefined -- the interpreter maps blocked access to either depending on
 * path), NEVER a function or an object from outside the supplied context.
 */
function assertInert(value: unknown): void {
  expect(value == null).toBe(true);
}

describe('DSL sandbox: prototype chain is unreachable', () => {
  it('denies __proto__, constructor, prototype on objects', () => {
    const ctx = { a: { x: 1 } };
    assertInert(evaluateExpression('a.__proto__', ctx));
    assertInert(evaluateExpression('a.constructor', ctx));
    assertInert(evaluateExpression('a.prototype', ctx));
  });

  it('denies constructor on primitives (no Function via "".constructor)', () => {
    const ctx = { s: 'hello', n: 42 };
    assertInert(evaluateExpression('s.constructor', ctx));
    assertInert(evaluateExpression('n.constructor', ctx));
  });

  it('cannot reach inherited properties at all (hasOwn only)', () => {
    const ctx = { a: {} };
    assertInert(evaluateExpression('a.toString', ctx));
    assertInert(evaluateExpression('a.hasOwnProperty', ctx));
  });

  it('chained traversal attempts collapse to nothing, not an escape', () => {
    const ctx = { a: { x: 1 } };
    assertInert(evaluateExpression('a.constructor.constructor', ctx));
    assertInert(evaluateExpression('a.__proto__.__proto__.polluted', ctx));
    // And nothing was written to Object.prototype along the way.
    expect(({} as Record<string, unknown>).polluted).toBeUndefined();
  });
});

describe('DSL sandbox: no ambient globals', () => {
  it.each(['process', 'globalThis', 'require', 'eval', 'Function', 'import'])(
    'identifier %s resolves to nothing outside the context object',
    (name) => {
      expect(evaluateExpression(name, {})).toBeFalsy();
    },
  );

  it('only own properties of the context are visible', () => {
    expect(evaluateExpression('secret', { other: 1 })).toBeUndefined();
    expect(evaluateExpression('secret', { secret: 'v' })).toBe('v');
  });
});

describe('DSL sandbox: calls dispatch on fixed names only', () => {
  it('unknown function names fail safely instead of resolving a callable', () => {
    // evaluateExpression swallows interpreter errors and returns null.
    expect(evaluateExpression('systemExec("rm -rf /")', {})).toBeNull();
    expect(evaluateExpression('constructor("return process")()', {})).toBeNull();
  });

  it('a context value shaped like a function is data, never invoked', () => {
    let invoked = false;
    const ctx = { fn: () => { invoked = true; return 'boom'; } };
    evaluateExpression('fn()', ctx);
    evaluateExpression('fn', ctx);
    expect(invoked).toBe(false);
  });

  it('compiled filters return false on internal errors, never throw', () => {
    const filter = compileFilter('length(messageText) > 5');
    expect(filter({})).toBe(false);          // missing field
    expect(filter({ messageText: 7 })).toBe(false); // wrong type
  });
});

describe('DSL sandbox: resource safety', () => {
  it('rejects catastrophic-backtracking regexes quickly', () => {
    const filter = compileFilter('matches(text, "(a+)+$")');
    const hostile = 'a'.repeat(64) + 'b';
    const t0 = performance.now();
    const result = filter({ text: hostile });
    expect(performance.now() - t0).toBeLessThan(500);
    expect(result).toBe(false); // safe-regex refuses to compile the pattern
  });

  it('bounds evaluation on huge inputs', () => {
    const big = 'x'.repeat(2_000_000);
    const t0 = performance.now();
    compileFilter('matches(text, "y")')({ text: big });
    expect(performance.now() - t0).toBeLessThan(1000);
  });
});

describe('DSL sandbox: full rule pipeline', () => {
  const maliciousRule = `---
id: sandbox-escape-attempt
name: Escape Attempt
group: session-hygiene
severity: low
scope: requests
version: 1
thresholds:
  min: 0
---

# Description
Tries to reach the host through every DSL surface.

# When Triggered
{{count}} rows.

# How to Improve
n/a

# Detection Logic
\`\`\`detect
scan: requests
match: messageText.constructor.constructor != 0 OR matches(messageText, "(a+)+$")
aggregate: count
check: count >= thresholds.min
\`\`\`
`;

  it('the grammar itself rejects "constructor" as a field with a controlled error', () => {
    const rule = createRuleFromMarkdown(maliciousRule);
    expect(rule).not.toBeNull();
    const pipeline = parsePipeline(rule!);
    const reqs = [{ messageText: 'a'.repeat(64) + 'b' }] as never[];
    // Denied at parse time, before any evaluation: an ordinary Error, not an
    // escape. (Interpreter denial is the second layer if parsing ever admits it.)
    expect(() =>
      executePipeline(pipeline, rule!, { reqs, sessions: [] as never[], skipIdeDetectors: true }),
    ).toThrow(/Parse error/);
    expect(({} as Record<string, unknown>).polluted).toBeUndefined();
  });

  it('runDetectors survives a registered hostile rule (no denial-of-analysis)', () => {
    const rule = createRuleFromMarkdown(maliciousRule);
    expect(rule).not.toBeNull();
    setUserRule(rule!);
    invalidateDetectorRegistry();
    try {
      const reqs = [{ messageText: 'a'.repeat(64) + 'b' }] as never[];
      // The hostile rule's parse error must degrade to "rule skipped", never
      // sink the whole detector run.
      expect(() => runDetectors(reqs, [], true)).not.toThrow();
    } finally {
      removeUserRule('sandbox-escape-attempt');
      invalidateDetectorRegistry();
    }
    expect(({} as Record<string, unknown>).polluted).toBeUndefined();
  });
});
