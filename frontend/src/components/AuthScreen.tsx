import React, { useState } from 'react'
import { ShieldCheck, Sparkles, UtensilsCrossed } from 'lucide-react'
import { api, ApiError } from '../api/client'
import { useApp } from '../context/AppContext'
import { ALL_ALLERGENS, ALL_CITIES, type DietType } from '../types'

const DIET_OPTIONS: Array<{ value: DietType; label: string; desc: string }> = [
  { value: 'veg', label: 'Vegetarian', desc: 'Veg only' },
  { value: 'eggetarian', label: 'Eggetarian', desc: 'Veg + egg' },
  { value: 'jain', label: 'Jain', desc: 'Jain-friendly veg' },
  { value: 'nonveg', label: 'Non-Veg', desc: 'All dishes' },
]

export function AuthScreen() {
  const { setAuth, notify } = useApp()
  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [diet, setDiet] = useState<DietType>('veg')
  const [allergens, setAllergens] = useState<string[]>([])
  const [city, setCity] = useState<string>('Bengaluru')
  const [budget, setBudget] = useState<string>('600')

  const toggleAllergen = (item: string) => {
    setAllergens((prev) => (prev.includes(item) ? prev.filter((x) => x !== item) : [...prev, item]))
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setBusy(true)
    try {
      if (mode === 'login') {
        const res = await api.login(email, password)
        setAuth(res.token, res.user)
        notify('success', `Welcome back, ${res.user.full_name}!`)
      } else {
        const parsedBudget = budget.trim() ? Number(budget) : null
        const res = await api.register({
          email,
          password,
          full_name: fullName.trim() || 'Twiggy User',
          diet,
          allergens,
          default_city: city,
          budget_inr: parsedBudget !== null && !Number.isNaN(parsedBudget) ? parsedBudget : null,
        })
        setAuth(res.token, res.user)
        notify('success', 'Account created! Your dietary guardrails are active.')
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Authentication failed. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-orange-50 via-white to-amber-50 flex items-center justify-center p-4">
      <div className="w-full max-w-5xl grid md:grid-cols-2 bg-white rounded-3xl shadow-xl border border-slate-100 overflow-hidden">
        {/* Left Hero */}
        <div className="bg-gradient-to-br from-orange-500 to-orange-700 text-white p-8 md:p-10 flex flex-col justify-between">
          <div>
            <div className="inline-flex items-center gap-2 bg-white/15 backdrop-blur px-3 py-1.5 rounded-full text-xs font-medium">
              <Sparkles className="w-3.5 h-3.5" />
              Powered by MCP + LangGraph
            </div>
            <div className="mt-6 flex items-center gap-3">
              <div className="w-11 h-11 rounded-2xl bg-white text-orange-600 flex items-center justify-center shadow">
                <UtensilsCrossed className="w-6 h-6" />
              </div>
              <div>
                <h1 className="text-2xl font-bold tracking-tight">Twiggy Genie</h1>
                <p className="text-orange-100 text-sm">Order food safely from any AI assistant</p>
              </div>
            </div>
            <p className="mt-8 text-orange-50 leading-relaxed text-sm">
              Browse 120 real restaurants and 3,000 dishes across 6 Indian cities with live distance-based
              ETAs, visible MCP tool traces, single-use confirmation security, and hard backend guardrails.
            </p>
          </div>

          <div className="mt-8 space-y-3 text-sm text-orange-50">
            <div className="flex items-start gap-2.5">
              <ShieldCheck className="w-5 h-5 shrink-0 mt-0.5 text-amber-200" />
              <span>Strict allergen, diet (veg, eggetarian, jain, nonveg) & budget enforcement in code</span>
            </div>
            <div className="flex items-start gap-2.5">
              <ShieldCheck className="w-5 h-5 shrink-0 mt-0.5 text-amber-200" />
              <span>Single-use expiring confirmation tokens + extra confirmation above ₹2,000</span>
            </div>
            <div className="flex items-start gap-2.5">
              <ShieldCheck className="w-5 h-5 shrink-0 mt-0.5 text-amber-200" />
              <span>Prompt-injection resistant against untrusted restaurant descriptions</span>
            </div>
          </div>
        </div>

        {/* Right Form */}
        <div className="p-8 md:p-10">
          <div className="flex bg-slate-100 p-1 rounded-xl mb-6">
            <button
              type="button"
              onClick={() => { setMode('login'); setError(null) }}
              className={`flex-1 py-2 text-sm font-medium rounded-lg transition ${
                mode === 'login' ? 'bg-white shadow-sm text-slate-900' : 'text-slate-500 hover:text-slate-700'
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => { setMode('signup'); setError(null) }}
              className={`flex-1 py-2 text-sm font-medium rounded-lg transition ${
                mode === 'signup' ? 'bg-white shadow-sm text-slate-900' : 'text-slate-500 hover:text-slate-700'
              }`}
            >
              Create Account
            </button>
          </div>

          <form onSubmit={submit} className="space-y-4">
            {mode === 'signup' && (
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Full Name</label>
                <input
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Aarav Sharma"
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 focus:border-orange-500 focus:ring-2 focus:ring-orange-100 outline-none text-sm"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Email</label>
              <input
                required
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 focus:border-orange-500 focus:ring-2 focus:ring-orange-100 outline-none text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Password</label>
              <input
                required
                type="password"
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Min 6 characters"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 focus:border-orange-500 focus:ring-2 focus:ring-orange-100 outline-none text-sm"
              />
            </div>

            {mode === 'signup' && (
              <>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1.5">Dietary Preference</label>
                  <div className="grid grid-cols-2 gap-2">
                    {DIET_OPTIONS.map((opt) => (
                      <button
                        type="button"
                        key={opt.value}
                        onClick={() => setDiet(opt.value)}
                        className={`p-2 rounded-xl border text-left transition ${
                          diet === opt.value
                            ? 'border-orange-500 bg-orange-50 text-orange-800'
                            : 'border-slate-200 hover:border-slate-300 text-slate-700'
                        }`}
                      >
                        <div className="text-xs font-semibold">{opt.label}</div>
                        <div className="text-[11px] opacity-75">{opt.desc}</div>
                      </button>
                    ))}
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-slate-600 mb-1">City</label>
                    <select
                      value={city}
                      onChange={(e) => setCity(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm outline-none focus:border-orange-500"
                    >
                      {ALL_CITIES.map((c) => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-600 mb-1">Budget (₹ optional)</label>
                    <input
                      type="number"
                      min={0}
                      value={budget}
                      onChange={(e) => setBudget(e.target.value)}
                      placeholder="No limit"
                      className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm outline-none focus:border-orange-500"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1.5">Allergens to block</label>
                  <div className="flex flex-wrap gap-1.5">
                    {ALL_ALLERGENS.map((alg) => (
                      <button
                        type="button"
                        key={alg}
                        onClick={() => toggleAllergen(alg)}
                        className={`px-2.5 py-1 rounded-full text-xs font-medium border transition capitalize ${
                          allergens.includes(alg)
                            ? 'bg-red-50 border-red-400 text-red-700'
                            : 'bg-slate-50 border-slate-200 text-slate-600 hover:border-slate-300'
                        }`}
                      >
                        {alg.replace('_', ' ')}
                      </button>
                    ))}
                  </div>
                </div>
              </>
            )}

            {error && (
              <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={busy}
              className="w-full py-2.5 rounded-xl bg-orange-600 hover:bg-orange-700 text-white font-semibold text-sm transition disabled:opacity-60 shadow-sm"
            >
              {busy ? 'Please wait…' : mode === 'login' ? 'Sign In' : 'Create Account & Start Ordering'}
            </button>
          </form>
        </div>
      </div>
    </div>
  )
}
