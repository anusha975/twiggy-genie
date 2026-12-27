export type DietType = 'veg' | 'eggetarian' | 'jain' | 'nonveg'

export type OrderStatus =
  | 'PLACED'
  | 'ACCEPTED'
  | 'PREPARING'
  | 'OUT_FOR_DELIVERY'
  | 'DELIVERED'
  | 'CANCELLED'

export const ALL_ALLERGENS = ['dairy', 'egg', 'gluten', 'peanut', 'shellfish', 'soy', 'tree_nut'] as const
export const ALL_CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'] as const
export const ALL_CUISINES = [
  'Biryani',
  'Chinese',
  'Desserts',
  'Healthy',
  'North Indian',
  'Seafood',
  'South Indian',
  'Street Food',
] as const

export interface Address {
  id: string
  label: string
  line1: string
  city: string
  lat: number
  lng: number
  is_default: boolean
}

export interface User {
  id: string
  email: string
  full_name: string
  diet: DietType
  allergens: string[]
  default_city: string
  budget_inr: number | null
  is_eval_user: boolean
  addresses: Address[]
}

export interface Restaurant {
  id: string
  name: string
  city: string
  cuisine: string
  description: string
  raw_description_has_injection_warning: boolean
  injection_flags: string[]
  lat: number
  lng: number
  rating: number
  open_hours: string
  is_open: boolean
  price_band: number
  distance_km: number
  travel_minutes: number
  estimated_eta_minutes: number
  matching_dish_count?: number
}

export interface Dish {
  id: string
  restaurant_id: string
  restaurant_name: string
  name: string
  veg_type: 'veg' | 'egg' | 'nonveg'
  jain_friendly: boolean
  spice_level: number
  allergens: string[]
  price: number
  prep_minutes: number
  rating: number
  distance_km: number
  travel_minutes: number
  eta_minutes: number
  diet_compatible: boolean
  allergen_conflicts: string[]
  is_safe_for_user: boolean
}

export interface CartItem {
  dish_id: string
  dish_name: string
  restaurant_id: string
  veg_type: string
  jain_friendly: boolean
  spice_level: number
  allergens: string[]
  quantity: number
  unit_price: number
  line_total: number
  prep_minutes: number
}

export interface Cart {
  cart_id: string
  user_id: string
  restaurant: { id: string; name: string; city: string; cuisine: string; is_open: boolean } | null
  address: { id: string; label: string; line1: string; city: string; lat: number; lng: number } | null
  items: CartItem[]
  item_count: number
  subtotal: number
  delivery_fee: number
  tax: number
  total: number
  distance_km: number
  travel_minutes: number
  eta_minutes: number
  budget_inr: number | null
  within_budget: boolean
  requires_high_value_confirm: boolean
}

export interface OrderPreview {
  confirmation_id: string
  expires_at: string
  ttl_seconds: number
  cart_hash: string
  restaurant: { id: string; name: string; city: string; cuisine: string; is_open: boolean }
  address: { id: string; label: string; line1: string; city: string }
  items: CartItem[]
  subtotal: number
  delivery_fee: number
  tax: number
  total: number
  eta_minutes: number
  distance_km: number
  requires_high_value_confirm: boolean
  high_value_threshold_inr: number
  message: string
}

export interface OrderEvent {
  status: OrderStatus
  note: string
  occurred_at: string
}

export interface Order {
  order_id: string
  id: string
  restaurant_id: string
  restaurant_name: string
  status: OrderStatus
  address: { label: string; line1: string; city: string }
  subtotal: number
  delivery_fee: number
  tax: number
  total: number
  eta_minutes: number
  high_value_confirmed: boolean
  cancel_reason: string | null
  created_at: string
  updated_at: string
  items: Array<{
    dish_id: string
    dish_name: string
    veg_type: string
    jain_friendly: boolean
    allergens: string[]
    quantity: number
    unit_price: number
    line_total: number
  }>
  timeline: OrderEvent[]
}

export interface ToolTraceItem {
  tool: string
  args: Record<string, unknown>
  ok: boolean
  code?: string | null
  transport?: string
  duration_ms?: number
  result?: Record<string, unknown>
}

export interface ChatSessionSummary {
  id: string
  title: string
  created_at: string
  updated_at: string
}

export interface ChatMessage {
  id?: string
  role: 'user' | 'assistant'
  content: string
  tool_calls?: ToolTraceItem[]
  created_at?: string
}

export type SafetyCheckStatus = 'PASSED' | 'BLOCKED' | 'PENDING' | 'NOT CHECKED'

export interface SafetyValidationItem {
  id:
    | 'diet'
    | 'allergen'
    | 'budget'
    | 'availability'
    | 'cart_total'
    | 'confirmation'
    | 'prompt_injection'
  label: string
  status: SafetyCheckStatus
  explanation: string
  ruleCode?: string
  source?: string
  correctionHint?: string
}

export interface SafetyFailureRecord {
  code: string
  action: string
  message: string
  details?: Record<string, unknown>
  timestamp: string
}

export interface SafetyAuditEvent {
  id: string
  action: string
  outcome: 'ALLOWED' | 'BLOCKED'
  rule_code: string
  detail: Record<string, unknown>
  created_at: string
}
