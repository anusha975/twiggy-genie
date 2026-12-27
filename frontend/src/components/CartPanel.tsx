import { useState } from 'react'
import { AlertTriangle, CheckCircle2, Clock, Minus, Plus, ShieldCheck, ShoppingBag, Trash2, X } from 'lucide-react'
import { api, ApiError } from '../api/client'
import { useApp } from '../context/AppContext'
import type { OrderPreview } from '../types'

interface CartPanelProps {
  onOrderPlaced?: (orderId: string) => void
}

export function CartPanel({ onOrderPlaced }: CartPanelProps) {
  const { token, cart, setCartDirect, notify, recordValidationFailure, refreshSafetyLog } = useApp()
  const [busy, setBusy] = useState(false)
  const [preview, setPreview] = useState<OrderPreview | null>(null)
  const [hvApproved, setHvApproved] = useState(false)
  const [modalError, setModalError] = useState<string | null>(null)

  const updateQty = async (dishId: string, qty: number) => {
    if (!token) return
    setBusy(true)
    try {
      const updated = await api.updateCartItem(token, dishId, qty)
      setCartDirect(updated)
    } catch (err) {
      if (err instanceof ApiError && err.code) {
        recordValidationFailure({
          code: err.code,
          action: 'update_cart_item',
          message: err.message,
          details: err.details,
        })
      }
      notify('error', err instanceof ApiError ? err.message : 'Could not update cart item.')
    } finally {
      setBusy(false)
    }
  }

  const clear = async () => {
    if (!token) return
    setBusy(true)
    try {
      setCartDirect(await api.clearCart(token))
      notify('info', 'Cart cleared.')
    } finally {
      setBusy(false)
    }
  }

  const openPreview = async () => {
    if (!token) return
    setBusy(true)
    setModalError(null)
    setHvApproved(false)
    try {
      const p = await api.previewOrder(token)
      setPreview(p)
      refreshSafetyLog()
    } catch (err) {
      if (err instanceof ApiError && err.code) {
        recordValidationFailure({
          code: err.code,
          action: 'preview_order',
          message: err.message,
          details: err.details,
        })
      }
      notify('error', err instanceof ApiError ? err.message : 'Could not preview order.')
    } finally {
      setBusy(false)
    }
  }

  const confirmOrder = async () => {
    if (!token || !preview) return
    setBusy(true)
    setModalError(null)
    try {
      const order = await api.placeOrder(
        token,
        preview.confirmation_id,
        preview.requires_high_value_confirm ? hvApproved : false,
      )
      setPreview(null)
      setCartDirect(await api.getCart(token))
      notify('success', `Order ${order.order_id} placed!`)
      onOrderPlaced?.(order.order_id)
    } catch (err) {
      if (err instanceof ApiError && err.code) {
        recordValidationFailure({
          code: err.code,
          action: 'place_order',
          message: err.message,
          details: err.details,
        })
        refreshSafetyLog()
      }
      setModalError(err instanceof ApiError ? err.message : 'Order confirmation failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm flex flex-col h-full overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShoppingBag className="w-4 h-4 text-orange-600" />
            <h2 className="text-sm font-semibold text-slate-900">Live Cart</h2>
            {cart && cart.item_count > 0 && (
              <span className="text-[11px] font-semibold bg-orange-100 text-orange-700 px-2 py-0.5 rounded-full">
                {cart.item_count}
              </span>
            )}
          </div>
          {cart && cart.items.length > 0 && (
            <button
              onClick={clear}
              disabled={busy}
              className="text-xs text-slate-400 hover:text-red-600 flex items-center gap-1"
            >
              <Trash2 className="w-3.5 h-3.5" /> Clear
            </button>
          )}
        </div>

        <div className="flex-1 overflow-y-auto scrollbar-thin p-4 space-y-3">
          {!cart || cart.items.length === 0 ? (
            <div className="text-center py-10 text-slate-400 text-xs">
              <ShoppingBag className="w-8 h-8 mx-auto mb-2 opacity-30" />
              Your cart is empty.
              <br />
              Ask Genie or browse restaurants to add dishes.
            </div>
          ) : (
            <>
              {cart.restaurant && (
                <div className="bg-orange-50/70 border border-orange-100 rounded-xl px-3 py-2">
                  <div className="text-xs font-semibold text-slate-900">{cart.restaurant.name}</div>
                  <div className="flex items-center gap-2 text-[11px] text-slate-500 mt-0.5">
                    <span>{cart.restaurant.id}</span>
                    <span>•</span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="w-3 h-3" /> {cart.eta_minutes} min ({cart.distance_km} km)
                    </span>
                  </div>
                </div>
              )}

              <div className="space-y-2.5">
                {cart.items.map((item) => (
                  <div key={item.dish_id} className="flex items-start justify-between gap-2 pb-2.5 border-b border-slate-100">
                    <div className="min-w-0">
                      <div className="text-xs font-medium text-slate-800 truncate">{item.dish_name}</div>
                      <div className="text-[11px] text-slate-500">
                        {item.dish_id} · ₹{item.unit_price} ·{' '}
                        <span className={item.veg_type === 'veg' ? 'text-emerald-600' : item.veg_type === 'egg' ? 'text-amber-600' : 'text-red-600'}>
                          {item.jain_friendly ? 'Jain' : item.veg_type}
                        </span>
                      </div>
                    </div>
                    <div className="flex flex-col items-end gap-1 shrink-0">
                      <div className="flex items-center border border-slate-200 rounded-lg">
                        <button
                          disabled={busy}
                          onClick={() => updateQty(item.dish_id, item.quantity - 1)}
                          className="p-1 text-slate-500 hover:text-orange-600"
                        >
                          <Minus className="w-3 h-3" />
                        </button>
                        <span className="px-2 text-xs font-semibold">{item.quantity}</span>
                        <button
                          disabled={busy}
                          onClick={() => updateQty(item.dish_id, item.quantity + 1)}
                          className="p-1 text-slate-500 hover:text-orange-600"
                        >
                          <Plus className="w-3 h-3" />
                        </button>
                      </div>
                      <span className="text-[11px] font-semibold text-slate-700">₹{item.line_total}</span>
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>

        {cart && cart.items.length > 0 && (
          <div className="p-4 border-t border-slate-100 bg-slate-50/70 space-y-2">
            <div className="flex justify-between text-xs text-slate-600">
              <span>Subtotal</span><span>₹{cart.subtotal}</span>
            </div>
            <div className="flex justify-between text-xs text-slate-600">
              <span>Delivery fee</span><span>₹{cart.delivery_fee}</span>
            </div>
            <div className="flex justify-between text-xs text-slate-600">
              <span>Tax (5%)</span><span>₹{cart.tax}</span>
            </div>
            <div className="flex justify-between text-sm font-bold text-slate-900 pt-1 border-t border-slate-200">
              <span>Total</span><span>₹{cart.total}</span>
            </div>

            {cart.budget_inr !== null && (
              <div
                className={`text-[11px] px-2.5 py-1.5 rounded-lg flex items-center gap-1.5 ${
                  cart.within_budget ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'
                }`}
              >
                {cart.within_budget ? (
                  <>
                    <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                    Within your ₹{cart.budget_inr} budget
                  </>
                ) : (
                  <>
                    <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                    Exceeds your ₹{cart.budget_inr} budget
                  </>
                )}
              </div>
            )}

            {cart.requires_high_value_confirm && (
              <div className="text-[11px] px-2.5 py-1.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 flex items-center gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                Over ₹2,000: requires extra confirmation
              </div>
            )}

            <button
              onClick={openPreview}
              disabled={busy}
              className="w-full py-2.5 rounded-xl bg-orange-600 hover:bg-orange-700 text-white text-xs font-semibold transition flex items-center justify-center gap-1.5 disabled:opacity-60"
            >
              <ShieldCheck className="w-4 h-4" />
              Preview & Confirm Order
            </button>
            <div className="text-[10px] text-center text-slate-500">
              No order is placed until you explicitly confirm in the preview step.
            </div>
          </div>
        )}
      </div>

      {/* Single-use Confirmation Modal */}
      {preview && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-md w-full shadow-2xl border border-slate-200 overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-5 h-5 text-orange-600" />
                <h3 className="font-bold text-slate-900">Confirm Your Order</h3>
              </div>
              <button onClick={() => setPreview(null)} className="text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-5 space-y-3 text-sm">
              <div className="flex items-center gap-2 text-[11px] font-medium bg-emerald-50 text-emerald-800 border border-emerald-200 rounded-xl px-3 py-2">
                <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-600" />
                <span>
                  <strong>Step 1 of 2 — Preview only:</strong> No order has been placed yet. Review
                  the details below, then confirm explicitly.
                </span>
              </div>

              <div className="bg-slate-50 rounded-xl p-3 border border-slate-100">
                <div className="font-semibold text-slate-900">{preview.restaurant.name}</div>
                <div className="text-xs text-slate-500 mt-0.5">
                  Deliver to: {preview.address.line1}, {preview.address.city}
                </div>
                <div className="text-xs text-slate-500 mt-0.5">
                  ETA: {preview.eta_minutes} min ({preview.distance_km} km)
                </div>
              </div>

              <div className="space-y-1.5 max-h-40 overflow-y-auto">
                {preview.items.map((item) => (
                  <div key={item.dish_id} className="flex justify-between text-xs">
                    <span>{item.quantity}× {item.dish_name}</span>
                    <span className="font-medium">₹{item.line_total}</span>
                  </div>
                ))}
              </div>

              <div className="border-t border-slate-100 pt-2 space-y-1 text-xs text-slate-600">
                <div className="flex justify-between"><span>Subtotal</span><span>₹{preview.subtotal}</span></div>
                <div className="flex justify-between"><span>Delivery fee</span><span>₹{preview.delivery_fee}</span></div>
                <div className="flex justify-between"><span>Tax</span><span>₹{preview.tax}</span></div>
                <div className="flex justify-between text-sm font-bold text-slate-900 pt-1">
                  <span>Total</span><span>₹{preview.total}</span>
                </div>
              </div>

              <div className="text-[11px] bg-slate-100 text-slate-700 px-3 py-2 rounded-lg space-y-0.5">
                <div className="font-semibold text-slate-800">
                  Single-use confirmation token · expires in {Math.max(1, Math.round(preview.ttl_seconds / 60))} min
                </div>
                <div className="font-mono text-[10px] text-slate-600 break-all">
                  {preview.confirmation_id}
                </div>
                <div className="text-[10px] text-slate-500">
                  Bound to your account and this exact cart — invalidated if the cart changes or after use.
                </div>
              </div>

              {preview.requires_high_value_confirm && (
                <label className="flex items-start gap-2.5 p-3 rounded-xl bg-amber-50 border border-amber-300 text-xs text-amber-900 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={hvApproved}
                    onChange={(e) => setHvApproved(e.target.checked)}
                    className="mt-0.5 accent-orange-600"
                  />
                  <span>
                    <strong>High-value confirmation required:</strong> This order total (₹{preview.total}) is
                    greater than ₹{preview.high_value_threshold_inr}. I explicitly approve placing this order.
                  </span>
                </label>
              )}

              {modalError && (
                <div className="p-2.5 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
                  {modalError}
                </div>
              )}

              <div className="flex gap-2 pt-2">
                <button
                  onClick={() => setPreview(null)}
                  className="flex-1 py-2.5 rounded-xl border border-slate-200 text-slate-700 text-xs font-semibold hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  onClick={confirmOrder}
                  disabled={busy || (preview.requires_high_value_confirm && !hvApproved)}
                  className="flex-1 py-2.5 rounded-xl bg-orange-600 hover:bg-orange-700 text-white text-xs font-semibold disabled:opacity-50"
                >
                  {busy ? 'Placing…' : 'Confirm & Place Order'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
