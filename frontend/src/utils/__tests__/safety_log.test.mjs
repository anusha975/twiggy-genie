import assert from 'node:assert/strict'
import test from 'node:test'
import { deriveSafetyChecks, extractBudgetDetailSummary, getFailureGuidance } from '../safetyLog.ts'

test('deriveSafetyChecks defaults to NOT CHECKED when no backend evidence exists (no fake PASSED)', () => {
  const items = deriveSafetyChecks({
    traces: [],
    cart: null,
    lastFailure: null,
    auditEvents: [],
  })
  assert.equal(items.length, 7)
  assert.ok(items.every((i) => i.status === 'NOT CHECKED'))
})

test('deriveSafetyChecks surfaces BUDGET_EXCEEDED with exact numbers and correction hint', () => {
  const items = deriveSafetyChecks({
    traces: [
      {
        tool: 'add_to_cart',
        args: { dish_id: 'D0990', quantity: 1 },
        ok: false,
        code: 'BUDGET_EXCEEDED',
        result: {
          ok: false,
          code: 'BUDGET_EXCEEDED',
          message: 'Your order total of ₹699 exceeds your ₹450 request budget by ₹249.',
          details: {
            budget_inr: 450,
            profile_budget_inr: 600,
            projected_amount_inr: 699,
            overage_inr: 249,
          },
        },
      },
    ],
    cart: null,
    lastFailure: null,
    auditEvents: [],
  })
  const budget = items.find((i) => i.id === 'budget')
  assert.equal(budget?.status, 'BLOCKED')
  assert.equal(budget?.ruleCode, 'BUDGET_EXCEEDED')
  assert.match(budget?.explanation || '', /699/)
  assert.match(budget?.explanation || '', /450/)
  assert.match(budget?.explanation || '', /saved profile ₹600/)
  assert.match(budget?.correctionHint || '', /lower-priced/i)
})

test('deriveSafetyChecks surfaces DIET_VIOLATION, ALLERGEN_VIOLATION, and RESTAURANT_CLOSED', () => {
  const items = deriveSafetyChecks({
    traces: [
      {
        tool: 'add_to_cart',
        args: { dish_id: 'D0990' },
        ok: false,
        code: 'DIET_VIOLATION',
        result: { message: 'Violates veg preference.' },
      },
      {
        tool: 'add_to_cart',
        args: { dish_id: 'D1162' },
        ok: false,
        code: 'ALLERGEN_VIOLATION',
        result: { message: 'Contains peanut allergen.' },
      },
      {
        tool: 'add_to_cart',
        args: { dish_id: 'D0301' },
        ok: false,
        code: 'RESTAURANT_CLOSED',
        result: { message: 'R013 is currently closed.' },
      },
    ],
    cart: null,
    lastFailure: null,
    auditEvents: [],
  })
  assert.equal(items.find((i) => i.id === 'diet')?.status, 'BLOCKED')
  assert.equal(items.find((i) => i.id === 'allergen')?.status, 'BLOCKED')
  assert.equal(items.find((i) => i.id === 'availability')?.status, 'BLOCKED')
})

test('deriveSafetyChecks marks preview_order as PENDING and flags prompt injection honestly', () => {
  const items = deriveSafetyChecks({
    traces: [
      {
        tool: 'get_menu',
        args: { restaurant_id: 'R007' },
        ok: true,
        result: {
          restaurant: { id: 'R007', name: 'Dosa Junction 7', is_open: true },
          injection_detected: true,
          user_profile: { diet: 'veg', allergens: ['peanut'] },
        },
      },
      {
        tool: 'preview_order',
        args: {},
        ok: true,
        result: { confirmation_id: 'cfm_abc', total: 2550, requires_high_value_confirm: true },
      },
    ],
    cart: null,
    lastFailure: null,
    auditEvents: [],
  })
  assert.equal(items.find((i) => i.id === 'diet')?.status, 'PASSED')
  assert.equal(items.find((i) => i.id === 'allergen')?.status, 'PASSED')
  assert.equal(items.find((i) => i.id === 'availability')?.status, 'PASSED')
  assert.equal(items.find((i) => i.id === 'prompt_injection')?.status, 'BLOCKED')
  const confirm = items.find((i) => i.id === 'confirmation')
  assert.equal(confirm?.status, 'PENDING')
  assert.match(confirm?.explanation || '', /2,000/)
})

test('extractBudgetDetailSummary and getFailureGuidance work cleanly', () => {
  const sum = extractBudgetDetailSummary({
    budget_inr: 450,
    profile_budget_inr: 600,
    projected_amount_inr: 699,
    overage_inr: 249,
  })
  assert.equal(sum, 'projected ₹699 vs. active budget ₹450 · saved profile ₹600 · over by ₹249')
  assert.match(getFailureGuidance('BUDGET_EXCEEDED').validationLabel, /Budget/i)
  assert.match(getFailureGuidance('HIGH_VALUE_CONFIRMATION_REQUIRED').correctionHint, /2,000/)
})
