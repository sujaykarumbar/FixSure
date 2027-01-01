export type Role = 'customer' | 'technician' | 'admin'
export type Row = { id: string; created_at: string }
export type Category = Row & { name: string; description: string; position: number; active: boolean }
export type Profile = {
  address: string
  pin: string
  categories: string[]
  pins: string[]
  documents: string[]
  status: string
  reason: string
  photo_id: string
  experience: number
  skills: string
  business: string
}
export type User = Row & {
  name: string
  role: Role
  phone: string
  email: string
  active: boolean
  verified: boolean
  profile: Profile
}
export type Device = Row & {
  category_id: string
  photo_id: string
  brand: string
  model: string
  serial: string
  purchased: string
  warranty: string
  archived: boolean
}
export type Tech = Row & {
  name: string
  status: string
  photo_id: string
  business: string
  skills: string
  experience: number
  pins: string[]
  categories: string[]
  completed: number
  rating: number
  reviews: { rating: number; body: string }[]
}
export type Item = Row & {
  name: string
  quantity: number
  price: number
  brand?: string
  identifier?: string
}
export type Quote = Row & {
  technician: string
  technician_id: string
  status: string
  labour: number
  inspection: number
  additional: number
  total: number
  minutes: number
  explanation: string
  items: Item[]
}
export type Repair = Row & {
  work: string
  diagnosis: string
  technician_name: string
  parts: Item[]
  photos: { file_id: string; stage: string }[]
  warranty: { terms: string; until: string }
  finished: string
}
export type Attachment = { id: string; mime: string }
export type Feedback = Row & {
  body: string
  rating: number
  reported: string
  removed: string
  booking_id: string
  evidence_id: string
  resolution: string
}
export type Payment = Row & {
  amount: number
  status: string
  refunded: number
  reference: string
  transaction: string
  booking_id: string
  commission?: { amount: number }
  payout?: { amount: number; reference: string }
  refunds: { reference: string; amount: number; status: string }[]
}
export type Job = Row & {
  contact?: { name: string; phone: string } | null
  appointment: string
  urgency: string
  problem: string
  address: string
  pin: string
  status: string
  device: { brand: string; model: string; category: string }
  appliance_id: string
  technician: string
  technician_id: string
  customer_confirmed: string
  media: Attachment[]
  offers: { status: string; technician_id: string; reason: string }[]
  history: { status: string; created_at: string; note: string }[]
  messages: { id: string; sender_id: string; body: string; created_at: string }[]
  quotes: Quote[]
  repair?: Repair
  review?: Feedback
  complaints: Feedback[]
  payment?: Payment
}
export type Notice = Row & {
  target?: string
  body: string
  seen: boolean
  booking_id: string
  email_state: string
  mobile_state: string
}
export type Dashboard = {
  invitations: number
  active: number
  unread: number
  total: number
  statuses: Record<string, number>
  appliances: number
  customers: number
  technicians: number
  pending: number
  verified: number
  income: number
  rating: number
  trends: { month: string; bookings: number; income: number; customers: number }[]
  performance: { name: string; completed: number }[]
}
export type Health = { ai: boolean; voice: boolean; payments: boolean; email: boolean }
