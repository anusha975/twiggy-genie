export interface SseErrorPayload {
  session_id?: string
  code?: string
  message?: string
  provider?: string
  retryable?: boolean
  retry_after_seconds?: number | null
}

export interface ParsedSseEvent {
  event: string
  data: Record<string, unknown>
}

/**
 * Parse one SSE event block (separated by `\n\n`).
 * Returns null for empty blocks or comment/heartbeat lines (e.g. `: keep-alive`).
 */
export function parseSseBlock(block: string): ParsedSseEvent | null {
  const lines = block.split('\n')
  let event = 'message'
  let rawData = ''

  for (const rawLine of lines) {
    const line = rawLine.trimEnd()
    if (!line || line.startsWith(':')) continue
    if (line.startsWith('event:')) {
      event = line.slice(6).trim()
    } else if (line.startsWith('data:')) {
      const piece = line.slice(5).trimStart()
      rawData = rawData ? `${rawData}\n${piece}` : piece
    }
  }

  if (!rawData) return null

  try {
    const data = JSON.parse(rawData) as Record<string, unknown>
    return { event, data }
  } catch {
    return {
      event: 'error',
      data: {
        code: 'SSE_PARSE_ERROR',
        message: 'Received a malformed response chunk from the server.',
        retryable: false,
      },
    }
  }
}

/** Convert backend SSE error payloads into clear, user-facing messages. */
export function formatChatError(err: SseErrorPayload): {
  title: string
  message: string
  retryable: boolean
} {
  const code = (err.code || 'LLM_ERROR').toUpperCase()
  const retrySec =
    typeof err.retry_after_seconds === 'number' && err.retry_after_seconds > 0
      ? Math.round(err.retry_after_seconds)
      : null

  switch (code) {
    case 'LLM_QUOTA_EXHAUSTED': {
      const hours = retrySec ? ` (reset in ~${(retrySec / 3600).toFixed(1)}h)` : ''
      return {
        title: 'Provider daily quota exhausted',
        message: `The configured AI model has reached its daily request limit${hours}. Please try again after the quota resets or browse restaurants manually in Explore.`,
        retryable: false,
      }
    }
    case 'LLM_RATE_LIMIT': {
      const wait = retrySec ? ` Please wait ~${retrySec}s before retrying.` : ' Please wait a moment before retrying.'
      return {
        title: 'AI service rate limit reached',
        message: `Too many requests were sent in a short window.${wait}`,
        retryable: true,
      }
    }
    case 'LLM_TIMEOUT':
      return {
        title: 'AI request timed out',
        message: 'The AI assistant took too long to respond. No order was placed.',
        retryable: true,
      }
    case 'LLM_UNAVAILABLE':
      return {
        title: 'AI service temporarily unavailable',
        message: 'The AI provider is experiencing high demand right now. Please try again shortly.',
        retryable: true,
      }
    case 'LLM_NETWORK_ERROR':
      return {
        title: 'Network error reaching AI service',
        message: 'A temporary connection error occurred while contacting the AI provider.',
        retryable: true,
      }
    case 'LLM_AUTH_ERROR':
      return {
        title: 'AI authentication error',
        message: 'The backend could not authenticate with the configured AI provider. Check server credentials.',
        retryable: false,
      }
    case 'LLM_MODEL_NOT_FOUND':
      return {
        title: 'Configured AI model unavailable',
        message: err.message || 'The configured AI model name was not found.',
        retryable: false,
      }
    default:
      return {
        title: 'Unable to complete request',
        message: err.message || 'An unexpected error occurred while processing your message.',
        retryable: Boolean(err.retryable),
      }
  }
}

/**
 * Guard against offering a retry button on prompts that could duplicate an order
 * or mutate cart/order state unexpectedly.
 */
export function isSafeToRetryMessage(message: string): boolean {
  const low = message.trim().toLowerCase()
  if (!low) return false
  const unsafeOrderPatterns = [
    /\bplace\s+(the\s+|my\s+)?order\b/,
    /\bconfirm\b/,
    /\bapprove\b/,
    /\bgo\s+ahead\b/,
    /\bcheck\s*out\b/,
    /\bpay\b/,
    /\bcancel\s+ord-/,
    /\badd\b/,
    /\border\s+\d+/,
    /\byes\b/,
  ]
  return !unsafeOrderPatterns.some((re) => re.test(low))
}
