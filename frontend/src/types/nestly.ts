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

export interface ApartmentSummary {
  id: string
  block: string
  unit_number: string
  status: string
  relationship: string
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
