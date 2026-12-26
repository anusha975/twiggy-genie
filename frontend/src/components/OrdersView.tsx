import { useEffect, useState } from 'react'
import { CheckCircle2, Clock, FastForward, Package, RefreshCw, XCircle } from 'lucide-react'
import { api, ApiError } from '../api/client'
import { useApp } from '../context/AppContext'
import type { Order, OrderStatus } from '../types'

const STEPS: OrderStatus[] = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED']

export function OrdersView() {
  const { token, notify } = useApp()
  const [orders, setOrders] = useState<Order[]>([])
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)

  const load = async () => {
    if (!token) return
    setLoading(true)
    try {
      const data = await api.listOrders(token)
      setOrders(data.orders)
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'Failed to load orders.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [token])

  const advance = async (orderId: string) => {
    if (!token) return
    setBusyId(orderId)
    try {
      const updated = await api.advanceOrder(token, orderId)
      setOrders((prev) => prev.map((o) => (o.order_id === orderId ? updated : o)))
      notify('success', `Order ${orderId} moved to ${updated.status}.`)
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'Could not advance order.')
    } finally {
      setBusyId(null)
    }
  }

  const cancel = async (orderId: string) => {
    if (!token) return
    setBusyId(orderId)
    try {
      const updated = await api.cancelOrder(token, orderId, 'Cancelled from Orders page')
      setOrders((prev) => prev.map((o) => (o.order_id === orderId ? updated : o)))
      notify('info', `Order ${orderId} cancelled.`)
    } catch (err) {
      notify('error', err instanceof ApiError ? err.message : 'Cannot cancel this order.')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="max-w-4xl mx-auto space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Your Orders & Live Tracking</h2>
          <p className="text-xs text-slate-500">
            Lifecycle: PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED
          </p>
        </div>
        <button
          onClick={load}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Refresh
        </button>
      </div>

      {loading ? (
        <div className="text-center py-12 text-slate-400 text-sm">Loading orders…</div>
      ) : orders.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center text-slate-500 text-sm">
          <Package className="w-10 h-10 mx-auto mb-2 opacity-25" />
          No orders yet. Place your first order via Genie AI or Explore!
        </div>
      ) : (
        orders.map((order) => {
          const isCancelled = order.status === 'CANCELLED'
          const isDelivered = order.status === 'DELIVERED'
          const canCancel = ['PLACED', 'ACCEPTED', 'PREPARING'].includes(order.status)
          const activeIdx = STEPS.indexOf(order.status)

          return (
            <div key={order.order_id} className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm font-bold text-slate-900">{order.order_id}</span>
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold ${
                        isCancelled
                          ? 'bg-red-50 text-red-700'
                          : isDelivered
                          ? 'bg-emerald-50 text-emerald-700'
                          : 'bg-orange-50 text-orange-700'
                      }`}
                    >
                      {order.status}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    {order.restaurant_name} ({order.restaurant_id}) · Deliver to {order.address.line1}, {order.address.city}
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-base font-bold text-slate-900">₹{order.total}</div>
                  <div className="text-xs text-slate-500 inline-flex items-center gap-1">
                    <Clock className="w-3 h-3" /> ETA {order.eta_minutes} min
                  </div>
                </div>
              </div>

              {/* 5-step lifecycle bar */}
              {!isCancelled ? (
                <div className="grid grid-cols-5 gap-2">
                  {STEPS.map((step, i) => {
                    const done = activeIdx >= i
                    return (
                      <div key={step} className="text-center">
                        <div className={`h-2 rounded-full ${done ? 'bg-orange-500' : 'bg-slate-200'}`} />
                        <div
                          className={`mt-1.5 text-[10px] font-semibold ${
                            done ? 'text-orange-700' : 'text-slate-400'
                          }`}
                        >
                          {step.replace(/_/g, ' ')}
                        </div>
                      </div>
                    )
                  })}
                </div>
              ) : (
                <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs flex items-center gap-2">
                  <XCircle className="w-4 h-4 shrink-0" />
                  Cancelled: {order.cancel_reason || 'Cancelled by user'}
                </div>
              )}

              <div className="grid md:grid-cols-2 gap-4 pt-2 border-t border-slate-100">
                <div className="space-y-1">
                  <div className="text-[11px] font-semibold text-slate-500 uppercase">Items</div>
                  {order.items.map((item, idx) => (
                    <div key={idx} className="flex justify-between text-xs text-slate-700">
                      <span>{item.quantity}× {item.dish_name}</span>
                      <span>₹{item.line_total}</span>
                    </div>
                  ))}
                </div>
                <div className="space-y-1.5">
                  <div className="text-[11px] font-semibold text-slate-500 uppercase">Timeline</div>
                  {order.timeline.map((ev, idx) => (
                    <div key={idx} className="flex items-start gap-2 text-xs text-slate-600">
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0 mt-0.5" />
                      <div>
                        <span className="font-semibold text-slate-800">{ev.status}</span> — {ev.note}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {!isCancelled && !isDelivered && (
                <div className="flex items-center gap-2 pt-2">
                  <button
                    disabled={busyId === order.order_id}
                    onClick={() => advance(order.order_id)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold disabled:opacity-50"
                  >
                    <FastForward className="w-3.5 h-3.5" /> Simulate Next Step
                  </button>
                  {canCancel && (
                    <button
                      disabled={busyId === order.order_id}
                      onClick={() => cancel(order.order_id)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-red-200 text-red-700 hover:bg-red-50 text-xs font-semibold disabled:opacity-50"
                    >
                      <XCircle className="w-3.5 h-3.5" /> Cancel Order
                    </button>
                  )}
                </div>
              )}
            </div>
          )
        })
      )}
    </div>
  )
}
