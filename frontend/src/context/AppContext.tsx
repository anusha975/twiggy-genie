import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api } from '../api/client'
import type { Cart, SafetyAuditEvent, SafetyFailureRecord, User } from '../types'

interface AppContextValue {
  token: string | null
  user: User | null
  cart: Cart | null
  llmInfo: { provider: string; is_real_llm: boolean } | null
  safetyEvents: SafetyAuditEvent[]
  lastFailure: SafetyFailureRecord | null
  loading: boolean
  toast: { type: 'success' | 'error' | 'info'; message: string } | null
  notify: (type: 'success' | 'error' | 'info', message: string) => void
  clearToast: () => void
  setAuth: (token: string, user: User) => void
  logout: () => void
  refreshUser: () => Promise<void>
  refreshCart: () => Promise<void>
  refreshSafetyLog: () => Promise<void>
  recordValidationFailure: (failure: Omit<SafetyFailureRecord, 'timestamp'>) => void
  clearValidationFailure: () => void
  setCartDirect: (cart: Cart) => void
}

const AppContext = createContext<AppContextValue | null>(null)
const TOKEN_KEY = 'twiggy_genie_token'

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY))
  const [user, setUser] = useState<User | null>(null)
  const [cart, setCart] = useState<Cart | null>(null)
  const [llmInfo, setLlmInfo] = useState<{ provider: string; is_real_llm: boolean } | null>(null)
  const [safetyEvents, setSafetyEvents] = useState<SafetyAuditEvent[]>([])
  const [lastFailure, setLastFailure] = useState<SafetyFailureRecord | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [toast, setToast] = useState<{ type: 'success' | 'error' | 'info'; message: string } | null>(null)

  const notify = useCallback((type: 'success' | 'error' | 'info', message: string) => {
    setToast({ type, message })
    window.setTimeout(() => {
      setToast((cur) => (cur?.message === message ? null : cur))
    }, 4500)
  }, [])

  const clearToast = useCallback(() => setToast(null), [])

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY)
    setToken(null)
    setUser(null)
    setCart(null)
    setSafetyEvents([])
    setLastFailure(null)
  }, [])

  const recordValidationFailure = useCallback((failure: Omit<SafetyFailureRecord, 'timestamp'>) => {
    setLastFailure({ ...failure, timestamp: new Date().toISOString() })
  }, [])

  const clearValidationFailure = useCallback(() => setLastFailure(null), [])

  const refreshSafetyLog = useCallback(async () => {
    if (!token) return
    try {
      const res = await api.getSafetyLog(token, 20)
      setSafetyEvents(res.events)
    } catch {
      // Keep UI functional if audit log cannot be refreshed
    }
  }, [token])

  const setAuth = useCallback((newToken: string, newUser: User) => {
    localStorage.setItem(TOKEN_KEY, newToken)
    setToken(newToken)
    setUser(newUser)
  }, [])

  const refreshUser = useCallback(async () => {
    if (!token) return
    const u = await api.me(token)
    setUser(u)
  }, [token])

  const refreshCart = useCallback(async () => {
    if (!token) return
    const c = await api.getCart(token)
    setCart(c)
  }, [token])

  useEffect(() => {
    api.health().then((h) => setLlmInfo({ provider: h.llm_provider, is_real_llm: h.is_real_llm })).catch(() => {})
  }, [])

  useEffect(() => {
    let active = true
    async function hydrate() {
      if (!token) {
        if (active) setLoading(false)
        return
      }
      try {
        const [u, c, sl] = await Promise.all([
          api.me(token),
          api.getCart(token),
          api.getSafetyLog(token, 20).catch(() => ({ events: [] as SafetyAuditEvent[], count: 0 })),
        ])
        if (!active) return
        setUser(u)
        setCart(c)
        setSafetyEvents(sl.events)
      } catch {
        if (active) logout()
      } finally {
        if (active) setLoading(false)
      }
    }
    hydrate()
    return () => {
      active = false
    }
  }, [token, logout])

  return (
    <AppContext.Provider
      value={{
        token,
        user,
        cart,
        llmInfo,
        safetyEvents,
        lastFailure,
        loading,
        toast,
        notify,
        clearToast,
        setAuth,
        logout,
        refreshUser,
        refreshCart,
        refreshSafetyLog,
        recordValidationFailure,
        clearValidationFailure,
        setCartDirect: setCart,
      }}
    >
      {children}
    </AppContext.Provider>
  )
}

export function useApp() {
  const ctx = useContext(AppContext)
  if (!ctx) throw new Error('useApp must be used inside AppProvider')
  return ctx
}
