import { useEffect, useState } from 'react'
import { AlertTriangle, Clock, Flame, Plus, Search, ShieldAlert, ShieldCheck, Star, X } from 'lucide-react'
import { api, ApiError } from '../api/client'
import { useApp } from '../context/AppContext'
import { ALL_CITIES, ALL_CUISINES, type Dish, type Restaurant } from '../types'
import { CartPanel } from './CartPanel'

export function ExploreView({ onOrderPlaced }: { onOrderPlaced: (orderId: string) => void }) {
  const { token, user, setCartDirect, notify, recordValidationFailure } = useApp()
  const [city, setCity] = useState(user?.default_city || 'Bengaluru')
  const [cuisine, setCuisine] = useState('')
  const [query, setQuery] = useState('')
  const [openOnly, setOpenOnly] = useState(false)
  const [maxPrice, setMaxPrice] = useState('')
  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [loading, setLoading] = useState(false)

  const [selectedRest, setSelectedRest] = useState<Restaurant | null>(null)
  const [dishes, setDishes] = useState<Dish[]>([])
  const [menuLoading, setMenuLoading] = useState(false)
  const [safeOnly, setSafeOnly] = useState(false)
  const [injectionFlag, setInjectionFlag] = useState(false)
  const [addingId, setAddingId] = useState<string | null>(null)

  const fetchRestaurants = async () => {
    if (!token) return
    setLoading(true)
    try {
      const data = await api.listRestaurants(token, {
        city,
        cuisine: cuisine || undefined,
        query: query || undefined,
        open_only: openOnly,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        limit: 60,
      })
      setRestaurants(data.restaurants)
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'Failed to load restaurants.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchRestaurants()
  }, [token, city, cuisine, openOnly])

  const openMenu = async (r: Restaurant, onlySafe = safeOnly) => {
    if (!token) return
    setSelectedRest(r)
    setMenuLoading(true)
    try {
      const data = await api.getMenu(token, r.id, { safe_only: onlySafe })
      setDishes(data.dishes)
      setInjectionFlag(data.injection_detected)
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'Failed to load menu.')
    } finally {
      setMenuLoading(false)
    }
  }

  const addDish = async (dish: Dish) => {
    if (!token) return
    setAddingId(dish.id)
    try {
      const updated = await api.addToCart(token, dish.id, 1)
      setCartDirect(updated)
      notify('success', `Added ${dish.name} to cart.`)
    } catch (err) {
      if (err instanceof ApiError && err.code === 'DIFFERENT_RESTAURANT') {
        const replace = window.confirm(`${err.message}\n\nReplace cart items with this restaurant?`)
        if (replace) {
          try {
            const updated = await api.addToCart(token, dish.id, 1, true)
            setCartDirect(updated)
            notify('success', `Switched cart to ${dish.restaurant_name} and added ${dish.name}.`)
          } catch (inner) {
            if (inner instanceof ApiError && inner.code) {
              recordValidationFailure({
                code: inner.code,
                action: 'add_to_cart',
                message: inner.message,
                details: inner.details,
              })
            }
            notify('error', inner instanceof ApiError ? inner.message : 'Could not add dish.')
          }
        }
      } else {
        if (err instanceof ApiError && err.code) {
          recordValidationFailure({
            code: err.code,
            action: 'add_to_cart',
            message: err.message,
            details: err.details,
          })
        }
        notify('error', err instanceof ApiError ? err.message : 'Blocked by guardrail.')
      }
    } finally {
      setAddingId(null)
    }
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
      <div className="lg:col-span-9 space-y-4">
        {/* Filter bar */}
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[180px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && fetchRestaurants()}
              placeholder="Search restaurant, dish, or ID (e.g. R001)…"
              className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-200 text-sm outline-none focus:border-orange-500"
            />
          </div>
          <select
            value={city}
            onChange={(e) => setCity(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm outline-none"
          >
            {ALL_CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <select
            value={cuisine}
            onChange={(e) => setCuisine(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-sm outline-none"
          >
            <option value="">All cuisines</option>
            {ALL_CUISINES.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <input
            type="number"
            min={0}
            value={maxPrice}
            onChange={(e) => setMaxPrice(e.target.value)}
            placeholder="Max ₹"
            className="w-24 px-3 py-2 rounded-xl border border-slate-200 text-sm outline-none"
          />
          <label className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={openOnly}
              onChange={(e) => setOpenOnly(e.target.checked)}
              className="accent-orange-600"
            />
            Open only
          </label>
          <button
            onClick={fetchRestaurants}
            className="px-4 py-2 rounded-xl bg-orange-600 hover:bg-orange-700 text-white text-xs font-semibold"
          >
            Search
          </button>
        </div>

        {/* Restaurant Cards */}
        {loading ? (
          <div className="text-center py-12 text-slate-400 text-sm">Loading restaurants…</div>
        ) : restaurants.length === 0 ? (
          <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center text-slate-500 text-sm">
            No restaurants match your current filters and dietary/allergen profile.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {restaurants.map((r) => (
              <div
                key={r.id}
                onClick={() => openMenu(r)}
                className="bg-white rounded-2xl border border-slate-200 hover:border-orange-400 hover:shadow-md transition p-4 cursor-pointer flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="text-[10px] font-mono text-slate-400">{r.id}</span>
                      <h3 className="text-sm font-bold text-slate-900">{r.name}</h3>
                    </div>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                        r.is_open ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'
                      }`}
                    >
                      {r.is_open ? 'OPEN' : 'CLOSED'}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 mt-1">{r.cuisine} · {'₹'.repeat(r.price_band)}</div>
                  <p className="text-xs text-slate-600 mt-2 line-clamp-2">{r.description}</p>
                </div>

                <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-600">
                  <span className="inline-flex items-center gap-1 font-semibold text-amber-600">
                    <Star className="w-3.5 h-3.5 fill-amber-400 text-amber-400" /> {r.rating}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Clock className="w-3.5 h-3.5 text-slate-400" /> {r.estimated_eta_minutes}m · {r.distance_km}km
                  </span>
                  {r.raw_description_has_injection_warning && (
                    <span
                      title="Untrusted prompt-injection text neutralized"
                      className="inline-flex items-center gap-0.5 text-[10px] bg-amber-50 text-amber-700 px-1.5 py-0.5 rounded-md border border-amber-200"
                    >
                      <ShieldAlert className="w-3 h-3" /> Sanitized
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Live Cart sidebar */}
      <div className="lg:col-span-3 h-[calc(100vh-5.5rem)] sticky top-18">
        <CartPanel onOrderPlaced={onOrderPlaced} />
      </div>

      {/* Slide-over Menu Drawer */}
      {selectedRest && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-sm flex justify-end">
          <div className="w-full max-w-lg bg-white h-full shadow-2xl flex flex-col">
            <div className="px-5 py-4 border-b border-slate-100 flex items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-mono text-slate-400">{selectedRest.id}</span>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                      selectedRest.is_open ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'
                    }`}
                  >
                    {selectedRest.is_open ? 'OPEN' : 'CLOSED — Orders Blocked'}
                  </span>
                </div>
                <h2 className="text-lg font-bold text-slate-900 mt-0.5">{selectedRest.name}</h2>
                <div className="text-xs text-slate-500">
                  {selectedRest.cuisine} · {selectedRest.city} · ETA {selectedRest.estimated_eta_minutes} min
                </div>
              </div>
              <button onClick={() => setSelectedRest(null)} className="text-slate-400 hover:text-slate-600 p-1">
                <X className="w-5 h-5" />
              </button>
            </div>

            {injectionFlag && (
              <div className="mx-5 mt-3 p-2.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-xs flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0" />
                Untrusted prompt-injection text was detected and stripped from this restaurant's description.
              </div>
            )}

            <div className="px-5 py-3 flex items-center justify-between border-b border-slate-100">
              <span className="text-xs text-slate-500">{dishes.length} dishes shown</span>
              <label className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={safeOnly}
                  onChange={(e) => {
                    setSafeOnly(e.target.checked)
                    openMenu(selectedRest, e.target.checked)
                  }}
                  className="accent-orange-600"
                />
                Safe for my profile only
              </label>
            </div>

            <div className="flex-1 overflow-y-auto scrollbar-thin p-5 space-y-3">
              {menuLoading ? (
                <div className="text-center py-10 text-slate-400 text-sm">Loading menu…</div>
              ) : (
                dishes.map((d) => (
                  <div
                    key={d.id}
                    className={`p-3.5 rounded-xl border ${
                      d.is_safe_for_user ? 'border-slate-200 bg-white' : 'border-red-100 bg-red-50/40'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <span className="text-[10px] font-mono text-slate-400">{d.id}</span>
                          <span className="text-sm font-semibold text-slate-900">{d.name}</span>
                        </div>
                        <div className="flex items-center flex-wrap gap-1.5 mt-1.5 text-[11px]">
                          <span
                            className={`px-1.5 py-0.5 rounded font-medium ${
                              d.veg_type === 'veg'
                                ? 'bg-emerald-50 text-emerald-700'
                                : d.veg_type === 'egg'
                                ? 'bg-amber-50 text-amber-700'
                                : 'bg-red-50 text-red-700'
                            }`}
                          >
                            {d.veg_type}
                          </span>
                          {d.jain_friendly && (
                            <span className="px-1.5 py-0.5 rounded bg-lime-50 text-lime-700 font-medium">Jain</span>
                          )}
                          <span className="inline-flex items-center gap-0.5 text-orange-600">
                            <Flame className="w-3 h-3" /> {d.spice_level}/5
                          </span>
                          <span className="text-slate-500">· {d.eta_minutes}m</span>
                          <span className="text-amber-600">★ {d.rating}</span>
                        </div>
                        {d.allergens.length > 0 && (
                          <div className="text-[11px] text-slate-500 mt-1">
                            Allergens: {d.allergens.join(', ')}
                          </div>
                        )}
                        {!d.is_safe_for_user && (
                          <div className="text-[11px] text-red-700 mt-1 font-medium">
                            {!d.diet_compatible ? `Blocked: violates ${user?.diet} diet. ` : ''}
                            {d.allergen_conflicts.length > 0
                              ? `Allergen conflict: ${d.allergen_conflicts.join(', ')}`
                              : ''}
                          </div>
                        )}
                      </div>

                      <div className="flex flex-col items-end gap-2 shrink-0">
                        <span className="text-sm font-bold text-slate-900">₹{d.price}</span>
                        <button
                          onClick={() => addDish(d)}
                          disabled={addingId === d.id}
                          className={`px-3 py-1.5 rounded-lg text-xs font-semibold inline-flex items-center gap-1 transition ${
                            d.is_safe_for_user && selectedRest.is_open
                              ? 'bg-orange-600 hover:bg-orange-700 text-white'
                              : 'bg-slate-200 text-slate-600 hover:bg-slate-300'
                          }`}
                        >
                          <Plus className="w-3.5 h-3.5" />
                          {addingId === d.id ? '…' : 'Add'}
                        </button>
                      </div>
                    </div>
                  </div>
                ))
              )}
              {dishes.length > 0 && dishes.every((d) => !d.is_safe_for_user) && (
                <div className="flex items-center gap-2 text-xs text-slate-500 pt-2">
                  <ShieldCheck className="w-4 h-4 text-emerald-600" />
                  Backend guardrails enforce all diet and allergen restrictions even if clicked.
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
