import { useState } from 'react'
import { LogOut, Package, Sparkles, Store, User as UserIcon, UtensilsCrossed, X } from 'lucide-react'
import { AuthScreen } from './components/AuthScreen'
import { ChatView } from './components/ChatView'
import { ExploreView } from './components/ExploreView'
import { OrdersView } from './components/OrdersView'
import { ProfileView } from './components/ProfileView'
import { useApp } from './context/AppContext'

type Tab = 'chat' | 'explore' | 'orders' | 'profile'

export default function App() {
  const { user, loading, logout, toast, clearToast, cart, llmInfo } = useApp()
  const [tab, setTab] = useState<Tab>('chat')

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 text-slate-500 text-sm">
        Loading Twiggy Genie…
      </div>
    )
  }

  if (!user) {
    return <AuthScreen />
  }

  const navItems: Array<{ id: Tab; label: string; icon: React.ReactNode }> = [
    { id: 'chat', label: 'Genie AI', icon: <Sparkles className="w-4 h-4" /> },
    { id: 'explore', label: 'Explore', icon: <Store className="w-4 h-4" /> },
    { id: 'orders', label: 'Orders', icon: <Package className="w-4 h-4" /> },
    { id: 'profile', label: 'Profile', icon: <UserIcon className="w-4 h-4" /> },
  ]

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Top Navbar */}
      <header className="sticky top-0 z-40 bg-white/95 backdrop-blur border-b border-slate-200">
        <div className="max-w-[1600px] mx-auto px-4 h-14 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5 shrink-0">
            <div className="w-8 h-8 rounded-xl bg-orange-600 text-white flex items-center justify-center shadow-sm">
              <UtensilsCrossed className="w-4 h-4" />
            </div>
            <span className="font-bold text-slate-900 tracking-tight">Twiggy Genie</span>
            {llmInfo && (
              <span
                title={
                  llmInfo.is_real_llm
                    ? `Active live LLM provider: ${llmInfo.provider}`
                    : 'Running deterministic mock planner (no real LLM API key active)'
                }
                className={`hidden sm:inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold border ${
                  llmInfo.is_real_llm
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : 'bg-amber-50 text-amber-800 border-amber-300'
                }`}
              >
                <span
                  className={`w-1.5 h-1.5 rounded-full ${
                    llmInfo.is_real_llm ? 'bg-emerald-500' : 'bg-amber-500'
                  }`}
                />
                {llmInfo.is_real_llm ? `Live LLM: ${llmInfo.provider}` : 'Mock Mode'}
              </span>
            )}
          </div>

          <nav className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl">
            {navItems.map((n) => (
              <button
                key={n.id}
                onClick={() => setTab(n.id)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                  tab === n.id
                    ? 'bg-white text-orange-600 shadow-sm'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {n.icon}
                <span className="hidden sm:inline">{n.label}</span>
              </button>
            ))}
          </nav>

          <div className="flex items-center gap-2 shrink-0">
            <div className="hidden md:flex items-center gap-1.5 text-[11px] font-medium">
              <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 capitalize border border-emerald-200">
                {user.diet}
              </span>
              {user.allergens.length > 0 && (
                <span className="px-2 py-0.5 rounded-full bg-red-50 text-red-700 border border-red-200">
                  No {user.allergens.join(', ')}
                </span>
              )}
              {user.budget_inr !== null && (
                <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 border border-slate-200">
                  ≤ ₹{user.budget_inr}
                </span>
              )}
              {cart && cart.item_count > 0 && (
                <span className="px-2 py-0.5 rounded-full bg-orange-100 text-orange-700 font-semibold">
                  Cart: {cart.item_count}
                </span>
              )}
            </div>
            <button
              onClick={logout}
              title="Sign out"
              className="p-2 rounded-xl text-slate-500 hover:text-red-600 hover:bg-red-50 transition"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-[1600px] w-full mx-auto p-4">
        {tab === 'chat' && <ChatView onOrderPlaced={() => setTab('orders')} />}
        {tab === 'explore' && <ExploreView onOrderPlaced={() => setTab('orders')} />}
        {tab === 'orders' && <OrdersView />}
        {tab === 'profile' && <ProfileView />}
      </main>

      {/* Toast */}
      {toast && (
        <div
          className={`fixed bottom-5 right-5 z-50 max-w-sm px-4 py-3 rounded-xl shadow-lg border text-xs font-medium flex items-center gap-2.5 ${
            toast.type === 'success'
              ? 'bg-emerald-900 text-white border-emerald-700'
              : toast.type === 'error'
              ? 'bg-red-900 text-white border-red-700'
              : 'bg-slate-900 text-white border-slate-700'
          }`}
        >
          <span className="flex-1">{toast.message}</span>
          <button onClick={clearToast} className="opacity-70 hover:opacity-100">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}
    </div>
  )
}
