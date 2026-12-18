export type UserRole = 'resident' | 'admin' | 'security' | 'technician'

export type ComplaintCategory =
  | 'plumbing'
  | 'electrical'
  | 'hvac'
  | 'cleaning'
  | 'security'
  | 'elevator'
  | 'common_area'
  | 'other'

export type ComplaintPriority = 'low' | 'medium' | 'high' | 'urgent'

export type ComplaintStatus =
  | 'submitted'
  | 'triaged'
  | 'assigned'
  | 'in_progress'
  | 'resolved'
  | 'closed'
  | 'rejected'

export type WorkOrderStatus = 'assigned' | 'in_progress' | 'resolved' | 'closed' | 'cancelled'

export type VisitorStatus =
  | 'pending'
  | 'approved'
  | 'rejected'
  | 'expired'
  | 'cancelled'
  | 'checked_in'
  | 'checked_out'

export interface ApartmentSummary {
  id: string
  block: string
  unit_number: string
  status: string
  relationship: string
}

export interface ApartmentRecord {
  id: string
  block: string
  unit_number: string
  status: string
}

export interface CurrentUser {
  id: string
  email: string | null
  role: UserRole
  display_name: string
  phone: string | null
  created_at: string
  apartments: ApartmentSummary[]
}

export interface Complaint {
  id: string
  resident_id: string
  apartment_id: string
  apartment_label: string | null
  category: ComplaintCategory
  description: string
  priority: ComplaintPriority
  ai_suggested_priority: ComplaintPriority | null
  status: ComplaintStatus
  created_at: string
  updated_at: string
}

export interface ComplaintListResponse {
  items: Complaint[]
  total: number
  limit: number
  offset: number
}

export interface ComplaintCreateInput {
  category: ComplaintCategory
  description: string
  apartment_id?: string
  priority: ComplaintPriority
}

export interface Technician {
  id: string
  profile_id: string
  display_name: string
  skills: string[]
  availability_status: string
  active: boolean
}

export interface WorkOrder {
  id: string
  complaint_id: string
  technician_id: string
  technician_name: string | null
  assigned_by: string
  status: WorkOrderStatus
  assigned_at: string
  resolved_at: string | null
  resolution_note: string | null
  complaint_description: string | null
  complaint_category: ComplaintCategory | null
  apartment_label: string | null
}

export interface WorkOrderListResponse {
  items: WorkOrder[]
  total: number
  limit: number
  offset: number
}

export interface Visitor {
  id: string
  host_apartment_id: string
  apartment_label: string | null
  visitor_name: string
  purpose: string
  expected_at: string
  expiry_at: string
  status: VisitorStatus
  created_by: string
  created_at: string
  updated_at: string
}

export interface VisitorListResponse {
  items: Visitor[]
  total: number
  limit: number
  offset: number
}

export interface VisitorCreateInput {
  host_apartment_id: string
  visitor_name: string
  purpose: string
  expected_at: string
  expiry_at: string
}

export interface GroceryRequest {
  id: string
  resident_id: string
  apartment_id: string
  apartment_label: string | null
  product: string
  quantity: number
  unit: string
  requested_for: string
  status: 'open' | 'aggregated' | 'ordered' | 'cancelled'
  created_at: string
  updated_at: string
}

export interface GroceryListResponse {
  items: GroceryRequest[]
  total: number
  limit: number
  offset: number
}

export interface GroceryRequestCreateInput {
  product: string
  quantity: number
  unit: string
  requested_for: string
  apartment_id?: string
}

export interface Vendor {
  id: string
  name: string
  location_area: string
  contact: string
  source: string
  active: boolean
}

export interface VendorQuote {
  id: string
  vendor_id: string
  product: string
  unit: string
  price: number
  availability: boolean
  quote_time: string
  source_type: 'real' | 'demo'
}

export interface GroupOrderItem {
  id: string
  product: string
  quantity: number
  unit: string
  unit_price: number
  line_total: number
}

export interface OrderParticipant {
  id: string
  resident_id: string
  quantity_share: string
  amount_share: number
  approval_status: 'pending' | 'approved' | 'rejected'
  approved_at: string | null
}

export interface GroupOrder {
  id: string
  proposal_status: string
  vendor_id: string
  vendor_name: string | null
  total_estimate: number
  approval_status: string
  order_status: string
  source_type: 'real' | 'demo'
  expires_at: string
  created_at: string
  items: GroupOrderItem[]
  participants: OrderParticipant[]
}

export interface Facility {
  id: string
  name: string
  description: string
  capacity: number
  opening_hours: Record<string, string>
  booking_duration_minutes: number
  active: boolean
}

export interface Booking {
  id: string
  facility_id: string
  facility_name: string | null
  resident_id: string
  start_at: string
  end_at: string
  purpose: string | null
  status: 'confirmed' | 'cancelled'
  created_at: string
}

export interface BookingListResponse {
  items: Booking[]
  total: number
  limit: number
  offset: number
}

export interface FacilityAvailability {
  facility: Facility
  date: string
  confirmed_bookings: Booking[]
}
