import type {
  Address,
  Cart,
  ChatMessage,
  ChatSessionSummary,
  DietType,
  Dish,
  Order,
  OrderPreview,
  Restaurant,
  ToolTraceItem,
  User,
} from '../types'
import { parseSseBlock, type SseErrorPayload } from '../utils/sse'

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')

export class ApiError extends Error {
  code?: string
  status: number
  details?: Record<string, unknown>

  constructor(message: string, status: number, code?: string, details?: Record<string, unknown>) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }
}

async function request<T>(
  path: string,
  token: string | null,
  init: RequestInit = {},
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((init.headers as Record<string, string>) || {}),
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new ApiError(
      data.message || data.detail || `Request failed (${res.status})`,
      res.status,
      data.code || data.error,
      data.details,
    )
  }
  return data as T
}

export const api = {
  health: () =>
    request<{ status: string; app: string; llm_provider: string; is_real_llm: boolean }>(
      '/health',
      null,
    ),

  register: (payload: {
    email: string
    password: string
    full_name: string
    diet: DietType
    allergens: string[]
    default_city: string
    budget_inr: number | null
  }) =>
    request<{ token: string; user: User }>('/api/auth/register', null, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  login: (email: string, password: string) =>
    request<{ token: string; user: User }>('/api/auth/login', null, {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  me: (token: string) => request<User>('/api/auth/me', token),

  updateProfile: (
    token: string,
    payload: {
      full_name?: string
      diet?: DietType
      allergens?: string[]
      default_city?: string
      budget_inr?: number | null
      clear_budget?: boolean
    },
  ) =>
    request<User>('/api/users/profile', token, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  getSafetyLog: (token: string, limit = 20) =>
    request<{ events: import('../types').SafetyAuditEvent[]; count: number }>(
      `/api/users/safety-log?limit=${limit}`,
      token,
    ),

  addAddress: (
    token: string,
    payload: { label: string; line1: string; city: string; lat?: number; lng?: number; is_default?: boolean },
  ) =>
    request<Address>('/api/users/addresses', token, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  deleteAddress: (token: string, id: string) =>
    request<{ deleted: boolean }>(`/api/users/addresses/${id}`, token, { method: 'DELETE' }),

  listRestaurants: (token: string, params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== null) qs.set(k, String(v))
    })
    return request<{ restaurants: Restaurant[]; count: number }>(`/api/restaurants?${qs.toString()}`, token)
  },

  getMenu: (token: string, restaurantId: string, params: Record<string, string | number | boolean | undefined> = {}) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== null) qs.set(k, String(v))
    })
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return request<{
      restaurant: Restaurant
      dishes: Dish[]
      total_dishes: number
      returned_dishes: number
      injection_detected: boolean
    }>(`/api/restaurants/${restaurantId}/menu${suffix}`, token)
  },

  getCart: (token: string) => request<Cart>('/api/cart', token),

  addToCart: (token: string, dish_id: string, quantity = 1, replace_restaurant = false) =>
    request<Cart>('/api/cart/items', token, {
      method: 'POST',
      body: JSON.stringify({ dish_id, quantity, replace_restaurant }),
    }),

  updateCartItem: (token: string, dish_id: string, quantity: number) =>
    request<Cart>(`/api/cart/items/${dish_id}`, token, {
      method: 'PATCH',
      body: JSON.stringify({ quantity }),
    }),

  removeCartItem: (token: string, dish_id: string) =>
    request<Cart>(`/api/cart/items/${dish_id}`, token, { method: 'DELETE' }),

  clearCart: (token: string) => request<Cart>('/api/cart', token, { method: 'DELETE' }),

  setCartAddress: (token: string, address_id: string) =>
    request<Cart>('/api/cart/address', token, {
      method: 'PUT',
      body: JSON.stringify({ address_id }),
    }),

  previewOrder: (token: string) =>
    request<OrderPreview>('/api/orders/preview', token, { method: 'POST' }),

  placeOrder: (token: string, confirmation_id: string, high_value_confirmed = false) =>
    request<Order>('/api/orders', token, {
      method: 'POST',
      body: JSON.stringify({ confirmation_id, high_value_confirmed }),
    }),

  listOrders: (token: string) =>
    request<{ orders: Order[]; count: number }>('/api/orders', token),

  advanceOrder: (token: string, orderId: string) =>
    request<Order>(`/api/orders/${orderId}/advance`, token, { method: 'POST' }),

  cancelOrder: (token: string, orderId: string, reason = 'Cancelled by user') =>
    request<Order>(`/api/orders/${orderId}/cancel`, token, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),

  listChatSessions: (token: string) =>
    request<{ sessions: ChatSessionSummary[] }>('/api/chat/sessions', token),

  getChatMessages: (token: string, sessionId: string) =>
    request<{ session_id: string; title: string; messages: ChatMessage[] }>(
      `/api/chat/sessions/${sessionId}/messages`,
      token,
    ),

  deleteChatSession: (token: string, sessionId: string) =>
    request<{ deleted: boolean }>(`/api/chat/sessions/${sessionId}`, token, { method: 'DELETE' }),

  streamChat: async (
    token: string,
    payload: { message: string; session_id?: string | null },
    handlers: {
      onSession?: (id: string) => void
      onToolCall?: (item: { tool: string; args: Record<string, unknown> }) => void
      onToolResult?: (item: ToolTraceItem) => void
      onToken?: (text: string) => void
      onCartUpdate?: (cart: Cart) => void
      onError?: (err: SseErrorPayload) => void
      onDone?: (data: {
        session_id: string
        reply: string
        tool_trace: ToolTraceItem[]
        llm_provider: string
        llm_model: string
        is_real_llm: boolean
        latency_ms: number
        llm_latency_ms?: number
        tool_latency_ms?: number
        input_tokens?: number
        output_tokens?: number
        estimated_cost_usd: number
      }) => void
    },
  ) => {
    const res = await fetch(`${API_BASE}/api/chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
    })
    if (!res.ok || !res.body) {
      const err = await res.json().catch(() => ({}))
      throw new ApiError(err.detail || err.message || 'Chat stream failed', res.status)
    }

    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let sawTerminalEvent = false

    const dispatchBlock = (block: string) => {
      const parsed = parseSseBlock(block)
      if (!parsed) return
      const { event, data } = parsed
      if (event === 'session') handlers.onSession?.(String(data.session_id || ''))
      else if (event === 'tool_call')
        handlers.onToolCall?.(data as { tool: string; args: Record<string, unknown> })
      else if (event === 'tool_result') handlers.onToolResult?.(data as unknown as ToolTraceItem)
      else if (event === 'token') handlers.onToken?.(String(data.text || ''))
      else if (event === 'cart_update') handlers.onCartUpdate?.(data.cart as Cart)
      else if (event === 'error') {
        sawTerminalEvent = true
        handlers.onError?.(data as SseErrorPayload)
      } else if (event === 'done') {
        sawTerminalEvent = true
        handlers.onDone?.(
          data as unknown as {
            session_id: string
            reply: string
            tool_trace: ToolTraceItem[]
            llm_provider: string
            llm_model: string
            is_real_llm: boolean
            latency_ms: number
            llm_latency_ms?: number
            tool_latency_ms?: number
            input_tokens?: number
            output_tokens?: number
            estimated_cost_usd: number
          },
        )
      }
    }

    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const blocks = buffer.split('\n\n')
      buffer = blocks.pop() || ''

      for (const block of blocks) {
        dispatchBlock(block)
      }
    }

    // Flush trailing block if stream ended without a final blank line
    if (buffer.trim()) {
      dispatchBlock(buffer)
    }

    if (!sawTerminalEvent) {
      handlers.onError?.({
        code: 'STREAM_INTERRUPTED',
        message: 'The response stream ended unexpectedly. No confirmation was sent.',
        retryable: true,
      })
    }
  },
}
