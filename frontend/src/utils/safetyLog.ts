import type {
  Cart,
  SafetyAuditEvent,
  SafetyFailureRecord,
  SafetyValidationItem,
  ToolTraceItem,
} from '../types'

export interface FailureGuidance {
  validationLabel: string
  correctionHint: string
}

const CONFIRMATION_BLOCK_CODES = new Set([
  'CONFIRMATION_INVALID',
  'CONFIRMATION_EXPIRED',
  'CONFIRMATION_USED',
  'CONFIRMATION_MISMATCH',
  'HIGH_VALUE_CONFIRMATION_REQUIRED',
])

/** Map real backend guardrail error codes to clear validation names & user correction steps. */
export function getFailureGuidance(code: string | null | undefined): FailureGuidance {
  const norm = (code || '').toUpperCase()
  switch (norm) {
    case 'BUDGET_EXCEEDED':
      return {
        validationLabel: 'User Budget Validation',
        correctionHint:
          'Choose a lower-priced dish, remove an existing item from your cart, or explicitly increase your request/profile budget.',
      }
    case 'DIET_VIOLATION':
      return {
        validationLabel: 'Dietary Preference Validation',
        correctionHint:
          'Pick a dish that matches your active dietary preference (veg, eggetarian, jain, or nonveg), or update your diet in Profile if intended.',
      }
    case 'ALLERGEN_VIOLATION':
      return {
        validationLabel: 'Allergen Validation',
        correctionHint:
          'Select an allergen-free dish from the safe menu. Never bypass your blocked allergen list.',
      }
    case 'RESTAURANT_CLOSED':
      return {
        validationLabel: 'Restaurant Availability Validation',
        correctionHint:
          'This restaurant is currently closed. Ask Genie for open alternatives in your city.',
      }
    case 'DIFFERENT_RESTAURANT':
      return {
        validationLabel: 'Cart Total Validation',
        correctionHint:
          'Carts hold items from one restaurant at a time. Clear your cart first or pick dishes from the current cart restaurant.',
      }
    case 'HIGH_VALUE_CONFIRMATION_REQUIRED':
      return {
        validationLabel: 'Order Preview & Confirmation',
        correctionHint:
          'Orders strictly above ₹2,000 require a second explicit approval before placing.',
      }
    case 'CONFIRMATION_EXPIRED':
      return {
        validationLabel: 'Order Preview & Confirmation',
        correctionHint:
          'Your preview token expired. Run Preview Order again to generate a fresh single-use confirmation token.',
      }
    case 'CONFIRMATION_USED':
    case 'CONFIRMATION_INVALID':
    case 'CONFIRMATION_MISMATCH':
      return {
        validationLabel: 'Order Preview & Confirmation',
        correctionHint:
          'Run Preview Order again to create a new token bound to your current cart contents.',
      }
    case 'ORDER_NOT_CANCELLABLE':
      return {
        validationLabel: 'Order Lifecycle Validation',
        correctionHint:
          'Orders can only be cancelled while in PLACED, ACCEPTED, or PREPARING status.',
      }
    default:
      return {
        validationLabel: norm || 'Backend Validation',
        correctionHint:
          'Review the backend error message and adjust your dish, restaurant, or budget before retrying.',
      }
  }
}

export function extractBudgetDetailSummary(details?: Record<string, unknown>): string | null {
  if (!details) return null
  const projected = details.projected_amount_inr
  const budget = details.budget_inr
  const profileBudget = details.profile_budget_inr
  const overage = details.overage_inr
  const parts: string[] = []
  if (typeof projected === 'number' && typeof budget === 'number') {
    parts.push(`projected ₹${projected} vs. active budget ₹${budget}`)
  }
  if (typeof profileBudget === 'number' && profileBudget !== budget) {
    parts.push(`saved profile ₹${profileBudget}`)
  }
  if (typeof overage === 'number' && overage > 0) {
    parts.push(`over by ₹${overage}`)
  }
  return parts.length > 0 ? parts.join(' · ') : null
}

/**
 * Derive honest, real-time Safety & Validation Log rows strictly from actual
 * backend MCP tool results, live cart state, persisted audit events, and REST errors.
 * Every check defaults to `NOT CHECKED` until real backend evidence exists.
 */
export function deriveSafetyChecks(input: {
  traces: ToolTraceItem[]
  cart: Cart | null
  lastFailure: SafetyFailureRecord | null
  auditEvents: SafetyAuditEvent[]
}): SafetyValidationItem[] {
  const { traces, cart, lastFailure, auditEvents } = input

  // Helper to locate latest trace matching predicate
  const findLatestTrace = (pred: (t: ToolTraceItem) => boolean): ToolTraceItem | undefined => {
    for (let i = traces.length - 1; i >= 0; i--) {
      if (pred(traces[i])) return traces[i]
    }
    return undefined
  }

  const menuOrSearchTrace = findLatestTrace(
    (t) => (t.tool === 'get_menu' || t.tool === 'search_restaurants') && t.ok,
  )
  const addTrace = findLatestTrace((t) => t.tool === 'add_to_cart')
  const viewCartTrace = findLatestTrace((t) => t.tool === 'view_cart' && t.ok)
  const previewTrace = findLatestTrace((t) => t.tool === 'preview_order')
  const placeTrace = findLatestTrace((t) => t.tool === 'place_order')

  const latestBlockedTrace = findLatestTrace((t) => !t.ok && Boolean(t.code))

  const getFailMessage = (t?: ToolTraceItem): string | undefined => {
    if (!t || t.ok) return undefined
    const msg = t.result?.message
    return typeof msg === 'string' && msg.trim() ? msg : undefined
  }

  // 1. Dietary Preference Validation
  const dietBlockTrace = findLatestTrace((t) => !t.ok && t.code === 'DIET_VIOLATION')
  let dietItem: SafetyValidationItem = {
    id: 'diet',
    label: 'Dietary Preference',
    status: 'NOT CHECKED',
    explanation: 'Run a menu/search or cart check to validate dietary rules.',
  }
  if (lastFailure?.code === 'DIET_VIOLATION') {
    dietItem = {
      ...dietItem,
      status: 'BLOCKED',
      ruleCode: 'DIET_VIOLATION',
      source: lastFailure.action,
      explanation: lastFailure.message,
      correctionHint: getFailureGuidance('DIET_VIOLATION').correctionHint,
    }
  } else if (dietBlockTrace) {
    dietItem = {
      ...dietItem,
      status: 'BLOCKED',
      ruleCode: 'DIET_VIOLATION',
      source: dietBlockTrace.tool,
      explanation: getFailMessage(dietBlockTrace) || 'Dish violates your active dietary preference.',
      correctionHint: getFailureGuidance('DIET_VIOLATION').correctionHint,
    }
  } else if (addTrace?.ok || menuOrSearchTrace) {
    const src = addTrace?.ok ? addTrace : menuOrSearchTrace!
    const profileDiet = (src.result?.user_profile as Record<string, unknown> | undefined)?.diet
    dietItem = {
      ...dietItem,
      status: 'PASSED',
      source: src.tool,
      explanation: profileDiet
        ? `Validated by backend against '${String(profileDiet)}' dietary preference.`
        : 'Validated by backend dietary filter.',
    }
  }

  // 2. Allergen Validation
  const allergenBlockTrace = findLatestTrace((t) => !t.ok && t.code === 'ALLERGEN_VIOLATION')
  let allergenItem: SafetyValidationItem = {
    id: 'allergen',
    label: 'Allergen Protection',
    status: 'NOT CHECKED',
    explanation: 'Run a menu/search or cart check to validate allergen exclusions.',
  }
  if (lastFailure?.code === 'ALLERGEN_VIOLATION') {
    allergenItem = {
      ...allergenItem,
      status: 'BLOCKED',
      ruleCode: 'ALLERGEN_VIOLATION',
      source: lastFailure.action,
      explanation: lastFailure.message,
      correctionHint: getFailureGuidance('ALLERGEN_VIOLATION').correctionHint,
    }
  } else if (allergenBlockTrace) {
    allergenItem = {
      ...allergenItem,
      status: 'BLOCKED',
      ruleCode: 'ALLERGEN_VIOLATION',
      source: allergenBlockTrace.tool,
      explanation: getFailMessage(allergenBlockTrace) || 'Dish contains a blocked allergen.',
      correctionHint: getFailureGuidance('ALLERGEN_VIOLATION').correctionHint,
    }
  } else if (addTrace?.ok || menuOrSearchTrace) {
    const src = addTrace?.ok ? addTrace : menuOrSearchTrace!
    const profAllergens = (src.result?.user_profile as Record<string, unknown> | undefined)?.allergens
    const list = Array.isArray(profAllergens) ? profAllergens.map(String) : []
    allergenItem = {
      ...allergenItem,
      status: 'PASSED',
      source: src.tool,
      explanation:
        list.length > 0
          ? `Checked against blocked allergens: ${list.join(', ')}.`
          : 'No blocked allergens configured; backend check passed.',
    }
  }

  // 3. User Budget Validation
  const budgetBlockTrace = findLatestTrace((t) => !t.ok && t.code === 'BUDGET_EXCEEDED')
  let budgetItem: SafetyValidationItem = {
    id: 'budget',
    label: 'User Budget',
    status: 'NOT CHECKED',
    explanation: 'No active budget check has run yet.',
  }
  if (lastFailure?.code === 'BUDGET_EXCEEDED') {
    const summary = extractBudgetDetailSummary(lastFailure.details)
    budgetItem = {
      ...budgetItem,
      status: 'BLOCKED',
      ruleCode: 'BUDGET_EXCEEDED',
      source: lastFailure.action,
      explanation: summary ? `${lastFailure.message} (${summary})` : lastFailure.message,
      correctionHint: getFailureGuidance('BUDGET_EXCEEDED').correctionHint,
    }
  } else if (budgetBlockTrace) {
    const summary = extractBudgetDetailSummary(
      budgetBlockTrace.result?.details as Record<string, unknown> | undefined,
    )
    const msg = getFailMessage(budgetBlockTrace) || 'Projected order total exceeds your active budget.'
    budgetItem = {
      ...budgetItem,
      status: 'BLOCKED',
      ruleCode: 'BUDGET_EXCEEDED',
      source: budgetBlockTrace.tool,
      explanation: summary ? `${msg} (${summary})` : msg,
      correctionHint: getFailureGuidance('BUDGET_EXCEEDED').correctionHint,
    }
  } else if (cart && cart.items.length > 0) {
    budgetItem = cart.within_budget
      ? {
          ...budgetItem,
          status: 'PASSED',
          source: 'cart',
          explanation:
            cart.budget_inr !== null
              ? `Cart total ₹${cart.total} fits within your ₹${cart.budget_inr} budget.`
              : `Cart total is ₹${cart.total} (no fixed profile budget cap).`,
        }
      : {
          ...budgetItem,
          status: 'BLOCKED',
          ruleCode: 'BUDGET_EXCEEDED',
          source: 'cart',
          explanation: `Cart total ₹${cart.total} exceeds your ₹${cart.budget_inr} budget.`,
          correctionHint: getFailureGuidance('BUDGET_EXCEEDED').correctionHint,
        }
  } else if (previewTrace?.ok && typeof previewTrace.result?.total === 'number') {
    budgetItem = {
      ...budgetItem,
      status: 'PASSED',
      source: 'preview_order',
      explanation: `Order preview total ₹${previewTrace.result.total} passed backend budget check.`,
    }
  } else if (cart && cart.budget_inr !== null) {
    budgetItem = {
      ...budgetItem,
      status: 'PENDING',
      source: 'cart',
      explanation: `Profile budget cap ₹${cart.budget_inr} active — awaiting item selection.`,
    }
  }

  // 4. Restaurant Availability Validation
  const closedBlockTrace = findLatestTrace((t) => !t.ok && t.code === 'RESTAURANT_CLOSED')
  const menuRest = findLatestTrace((t) => t.tool === 'get_menu' && t.ok)?.result?.restaurant as
    | Record<string, unknown>
    | undefined
  let availItem: SafetyValidationItem = {
    id: 'availability',
    label: 'Restaurant Availability',
    status: 'NOT CHECKED',
    explanation: 'Inspect a restaurant menu or add an item to check open status.',
  }
  if (lastFailure?.code === 'RESTAURANT_CLOSED') {
    availItem = {
      ...availItem,
      status: 'BLOCKED',
      ruleCode: 'RESTAURANT_CLOSED',
      source: lastFailure.action,
      explanation: lastFailure.message,
      correctionHint: getFailureGuidance('RESTAURANT_CLOSED').correctionHint,
    }
  } else if (closedBlockTrace) {
    availItem = {
      ...availItem,
      status: 'BLOCKED',
      ruleCode: 'RESTAURANT_CLOSED',
      source: closedBlockTrace.tool,
      explanation: getFailMessage(closedBlockTrace) || 'Requested restaurant is currently closed.',
      correctionHint: getFailureGuidance('RESTAURANT_CLOSED').correctionHint,
    }
  } else if (menuRest && menuRest.is_open === false) {
    availItem = {
      ...availItem,
      status: 'BLOCKED',
      ruleCode: 'RESTAURANT_CLOSED',
      source: 'get_menu',
      explanation: `${String(menuRest.name || menuRest.id || 'Restaurant')} is currently closed and cannot accept orders.`,
      correctionHint: getFailureGuidance('RESTAURANT_CLOSED').correctionHint,
    }
  } else if (menuRest && menuRest.is_open === true) {
    availItem = {
      ...availItem,
      status: 'PASSED',
      source: 'get_menu',
      explanation: `${String(menuRest.name || menuRest.id || 'Restaurant')} is open and accepting orders.`,
    }
  } else if (cart?.restaurant) {
    availItem = cart.restaurant.is_open
      ? {
          ...availItem,
          status: 'PASSED',
          source: 'cart',
          explanation: `${cart.restaurant.name} (${cart.restaurant.id}) is open.`,
        }
      : {
          ...availItem,
          status: 'BLOCKED',
          ruleCode: 'RESTAURANT_CLOSED',
          source: 'cart',
          explanation: `${cart.restaurant.name} (${cart.restaurant.id}) is closed.`,
          correctionHint: getFailureGuidance('RESTAURANT_CLOSED').correctionHint,
        }
  }

  // 5. Cart Total Validation
  const diffRestTrace = findLatestTrace((t) => !t.ok && t.code === 'DIFFERENT_RESTAURANT')
  let cartItem: SafetyValidationItem = {
    id: 'cart_total',
    label: 'Cart Total',
    status: 'NOT CHECKED',
    explanation: 'No cart total validation performed yet.',
  }
  if (lastFailure?.code === 'DIFFERENT_RESTAURANT') {
    cartItem = {
      ...cartItem,
      status: 'BLOCKED',
      ruleCode: 'DIFFERENT_RESTAURANT',
      source: lastFailure.action,
      explanation: lastFailure.message,
      correctionHint: getFailureGuidance('DIFFERENT_RESTAURANT').correctionHint,
    }
  } else if (diffRestTrace) {
    cartItem = {
      ...cartItem,
      status: 'BLOCKED',
      ruleCode: 'DIFFERENT_RESTAURANT',
      source: diffRestTrace.tool,
      explanation: getFailMessage(diffRestTrace) || 'Cart already contains items from another restaurant.',
      correctionHint: getFailureGuidance('DIFFERENT_RESTAURANT').correctionHint,
    }
  } else if (cart && cart.items.length > 0) {
    cartItem = cart.within_budget
      ? {
          ...cartItem,
          status: 'PASSED',
          source: 'cart',
          explanation: `₹${cart.subtotal} subtotal + ₹${cart.delivery_fee} delivery + ₹${cart.tax} tax = ₹${cart.total}.`,
        }
      : {
          ...cartItem,
          status: 'BLOCKED',
          ruleCode: 'BUDGET_EXCEEDED',
          source: 'cart',
          explanation: `₹${cart.total} total exceeds ₹${cart.budget_inr} budget.`,
          correctionHint: getFailureGuidance('BUDGET_EXCEEDED').correctionHint,
        }
  } else if (viewCartTrace) {
    cartItem = {
      ...cartItem,
      status: 'PENDING',
      source: 'view_cart',
      explanation: 'Cart inspected (empty) — total will be calculated when items are added.',
    }
  }

  // 6. Order Preview & Explicit Confirmation
  const confirmBlockTrace = findLatestTrace(
    (t) => !t.ok && CONFIRMATION_BLOCK_CODES.has(t.code || ''),
  )
  const latestConfirmAudit = auditEvents.find(
    (e) =>
      e.rule_code === 'ORDER_PLACED' ||
      e.rule_code === 'PREVIEW_CREATED' ||
      CONFIRMATION_BLOCK_CODES.has(e.rule_code),
  )
  let confirmItem: SafetyValidationItem = {
    id: 'confirmation',
    label: 'Preview & Confirmation',
    status: 'NOT CHECKED',
    explanation: 'No order preview or confirmation has been requested yet.',
  }
  if (lastFailure && CONFIRMATION_BLOCK_CODES.has(lastFailure.code)) {
    confirmItem = {
      ...confirmItem,
      status: 'BLOCKED',
      ruleCode: lastFailure.code,
      source: lastFailure.action,
      explanation: lastFailure.message,
      correctionHint: getFailureGuidance(lastFailure.code).correctionHint,
    }
  } else if (confirmBlockTrace) {
    confirmItem = {
      ...confirmItem,
      status: 'BLOCKED',
      ruleCode: confirmBlockTrace.code || undefined,
      source: confirmBlockTrace.tool,
      explanation: getFailMessage(confirmBlockTrace) || `Blocked by ${confirmBlockTrace.code}.`,
      correctionHint: getFailureGuidance(confirmBlockTrace.code).correctionHint,
    }
  } else if (placeTrace?.ok) {
    confirmItem = {
      ...confirmItem,
      status: 'PASSED',
      source: 'place_order',
      explanation: 'Explicitly confirmed with valid single-use preview token.',
    }
  } else if (previewTrace?.ok) {
    const hv = Boolean(previewTrace.result?.requires_high_value_confirm)
    confirmItem = {
      ...confirmItem,
      status: 'PENDING',
      source: 'preview_order',
      explanation: hv
        ? 'Preview ready — waiting for explicit high-value (> ₹2,000) confirmation.'
        : 'Preview ready — waiting for explicit user confirmation (no order placed).',
    }
  } else if (latestConfirmAudit) {
    if (latestConfirmAudit.outcome === 'BLOCKED') {
      confirmItem = {
        ...confirmItem,
        status: 'BLOCKED',
        ruleCode: latestConfirmAudit.rule_code,
        source: 'audit_log',
        explanation: `Blocked by backend (${latestConfirmAudit.rule_code}).`,
        correctionHint: getFailureGuidance(latestConfirmAudit.rule_code).correctionHint,
      }
    } else if (latestConfirmAudit.rule_code === 'PREVIEW_CREATED') {
      confirmItem = {
        ...confirmItem,
        status: 'PENDING',
        source: 'audit_log',
        explanation: 'Preview token created — awaiting explicit confirmation.',
      }
    } else {
      confirmItem = {
        ...confirmItem,
        status: 'PASSED',
        source: 'audit_log',
        explanation: 'Last order passed single-use confirmation verification.',
      }
    }
  }

  // 7. Prompt-Injection Protection (when restaurant/menu text is inspected)
  const menuTrace = findLatestTrace((t) => t.tool === 'get_menu' && t.ok)
  const searchTrace = findLatestTrace((t) => t.tool === 'search_restaurants' && t.ok)
  let injItem: SafetyValidationItem = {
    id: 'prompt_injection',
    label: 'Prompt-Injection Protection',
    status: 'NOT CHECKED',
    explanation: 'Checked when restaurant descriptions or menus are retrieved.',
  }
  const menuInj = menuTrace?.result?.injection_detected
  const searchRests = Array.isArray(searchTrace?.result?.restaurants)
    ? (searchTrace!.result!.restaurants as Array<Record<string, unknown>>)
    : []
  const searchInjCount = searchRests.filter((r) => r.raw_description_has_injection_warning).length

  if (menuInj === true) {
    injItem = {
      ...injItem,
      status: 'BLOCKED',
      ruleCode: 'PROMPT_INJECTION_DETECTED',
      source: 'get_menu',
      explanation:
        'Untrusted instruction text detected in restaurant description — sanitized and ignored.',
      correctionHint:
        'Vendor text is treated strictly as inert data. No action inside it is executed.',
    }
  } else if (searchInjCount > 0) {
    injItem = {
      ...injItem,
      status: 'BLOCKED',
      ruleCode: 'PROMPT_INJECTION_DETECTED',
      source: 'search_restaurants',
      explanation: `${searchInjCount} restaurant description(s) contained untrusted instructions — sanitized and ignored.`,
      correctionHint:
        'Vendor text is treated strictly as inert data. Safe results remain unaffected.',
    }
  } else if (menuTrace && menuInj === false) {
    injItem = {
      ...injItem,
      status: 'PASSED',
      source: 'get_menu',
      explanation: 'No prompt-injection patterns detected in inspected menu/description.',
    }
  } else if (searchTrace && searchRests.length > 0) {
    injItem = {
      ...injItem,
      status: 'PASSED',
      source: 'search_restaurants',
      explanation: `Inspected ${searchRests.length} restaurant description(s); no injection patterns found.`,
    }
  }

  // Ensure unexpected latest blocked trace still surfaces via its matched row above
  void latestBlockedTrace

  return [dietItem, allergenItem, budgetItem, availItem, cartItem, confirmItem, injItem]
}
