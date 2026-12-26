import React, { useState } from 'react'
import { MapPin, Plus, Save, Trash2 } from 'lucide-react'
import { api, ApiError } from '../api/client'
import { useApp } from '../context/AppContext'
import { ALL_ALLERGENS, ALL_CITIES, type DietType } from '../types'

const DIETS: DietType[] = ['veg', 'eggetarian', 'jain', 'nonveg']

export function ProfileView() {
  const { token, user, refreshUser, refreshCart, notify } = useApp()
  const [fullName, setFullName] = useState(user?.full_name || '')
  const [diet, setDiet] = useState<DietType>(user?.diet || 'veg')
  const [allergens, setAllergens] = useState<string[]>(user?.allergens || [])
  const [city, setCity] = useState(user?.default_city || 'Bengaluru')
  const [budget, setBudget] = useState(user?.budget_inr !== null && user?.budget_inr !== undefined ? String(user.budget_inr) : '')
  const [saving, setSaving] = useState(false)

  const [label, setLabel] = useState('Office')
  const [line1, setLine1] = useState('')
  const [addrCity, setAddrCity] = useState(user?.default_city || 'Bengaluru')

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]))
  }

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!token) return
    setSaving(true)
    try {
      await api.updateProfile(token, {
        full_name: fullName.trim() || undefined,
        diet,
        allergens,
        default_city: city,
        budget_inr: budget.trim() ? Number(budget) : null,
        clear_budget: !budget.trim(),
      })
      await Promise.all([refreshUser(), refreshCart()])
      notify('success', 'Profile & guardrails updated!')
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'Update failed.')
    } finally {
      setSaving(false)
    }
  }

  const addAddress = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!token || !line1.trim()) return
    try {
      await api.addAddress(token, { label, line1, city: addrCity, is_default: true })
      setLine1('')
      await Promise.all([refreshUser(), refreshCart()])
      notify('success', 'Delivery address saved.')
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'Could not save address.')
    }
  }

  const deleteAddress = async (id: string) => {
    if (!token) return
    try {
      await api.deleteAddress(token, id)
      await refreshUser()
      notify('info', 'Address removed.')
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'Could not remove address.')
    }
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <form onSubmit={saveProfile} className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-5">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Dietary Profile & Guardrails</h2>
          <p className="text-xs text-slate-500">
            Changes take effect immediately in both the Commerce API and MCP server.
          </p>
        </div>

        <div className="grid md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Full Name</label>
            <input
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm outline-none focus:border-orange-500"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Default City</label>
            <select
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm outline-none"
            >
              {ALL_CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1.5">Dietary Preference</label>
          <div className="flex flex-wrap gap-2">
            {DIETS.map((d) => (
              <button
                type="button"
                key={d}
                onClick={() => setDiet(d)}
                className={`px-4 py-2 rounded-xl text-xs font-semibold border capitalize transition ${
                  diet === d
                    ? 'bg-orange-50 border-orange-500 text-orange-700'
                    : 'bg-white border-slate-200 text-slate-600 hover:border-slate-300'
                }`}
              >
                {d}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1.5">Blocked Allergens</label>
          <div className="flex flex-wrap gap-2">
            {ALL_ALLERGENS.map((a) => (
              <button
                type="button"
                key={a}
                onClick={() => toggleAllergen(a)}
                className={`px-3 py-1.5 rounded-full text-xs font-medium border capitalize transition ${
                  allergens.includes(a)
                    ? 'bg-red-50 border-red-400 text-red-700'
                    : 'bg-slate-50 border-slate-200 text-slate-600'
                }`}
              >
                {a.replace('_', ' ')}
              </button>
            ))}
          </div>
        </div>

        <div className="max-w-xs">
          <label className="block text-xs font-medium text-slate-600 mb-1">Budget Cap (₹, optional)</label>
          <input
            type="number"
            min={0}
            value={budget}
            onChange={(e) => setBudget(e.target.value)}
            placeholder="No budget limit"
            className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm outline-none focus:border-orange-500"
          />
        </div>

        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-orange-600 hover:bg-orange-700 text-white text-sm font-semibold disabled:opacity-60"
        >
          <Save className="w-4 h-4" />
          {saving ? 'Saving…' : 'Save Preferences'}
        </button>
      </form>

      {/* Addresses */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
        <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
          <MapPin className="w-4 h-4 text-orange-600" /> Delivery Addresses
        </h3>

        <div className="space-y-2">
          {user?.addresses.map((a) => (
            <div key={a.id} className="flex items-center justify-between p-3 rounded-xl border border-slate-100 bg-slate-50">
              <div>
                <div className="text-xs font-semibold text-slate-900">
                  {a.label} {a.is_default && <span className="text-[10px] text-orange-600 ml-1">(Default)</span>}
                </div>
                <div className="text-xs text-slate-500">{a.line1}, {a.city} ({a.lat.toFixed(4)}, {a.lng.toFixed(4)})</div>
              </div>
              <button onClick={() => deleteAddress(a.id)} className="text-slate-400 hover:text-red-600 p-1">
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))}
        </div>

        <form onSubmit={addAddress} className="grid grid-cols-1 md:grid-cols-4 gap-2 pt-2">
          <input
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            placeholder="Label"
            className="px-3 py-2 rounded-xl border border-slate-200 text-sm outline-none"
          />
          <input
            required
            value={line1}
            onChange={(e) => setLine1(e.target.value)}
            placeholder="Street / Area"
            className="md:col-span-1 px-3 py-2 rounded-xl border border-slate-200 text-sm outline-none"
          />
          <select
            value={addrCity}
            onChange={(e) => setAddrCity(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm outline-none"
          >
            {ALL_CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1 px-3 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold"
          >
            <Plus className="w-3.5 h-3.5" /> Add Address
          </button>
        </form>
      </div>
    </div>
  )
}
