export type UserRole = 'resident' | 'admin' | 'security' | 'maintenance'

export type AccountStatus = 'pending' | 'active' | 'rejected' | 'suspended' | 'deactivated'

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
  floor_number: number | null
  status: string
  relationship: string
}

export interface ApartmentRecord {
  id: string
  block: string
  unit_number: string
  floor_number: number | null
  status: string
}

export interface CurrentUser {
  id: string
  email: string | null
  role: UserRole
  status: AccountStatus
  email_verified: boolean
  profile_completed: boolean
  invited_role: UserRole | null
  status_reason: string | null
  skills: string[]
  display_name: string
  phone: string | null
  avatar_url: string | null
  created_at: string
  apartments: ApartmentSummary[]
}

export interface StaffInvitation {
  id: string
  email: string
  invited_role: UserRole
  display_name: string | null
  skills: string[]
  invited_by: string | null
  status: 'invited' | 'registered' | 'revoked'
  email_sent: boolean
  note: string | null
  expires_at: string
  created_at: string
}

export interface AdminUserDirectory {
  users: CurrentUser[]
  invitations: StaffInvitation[]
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
  ai_suggested_category: ComplaintCategory | null
  ai_confidence: number | null
  ai_reason: string | null
  status: ComplaintStatus
  image_urls: string[]
  resolution_confirmed_by: string | null
  resolution_confirmed_at: string | null
  created_at: string
  updated_at: string
}

export interface ComplaintClassification {
  complaint_id: string
  suggested_category: ComplaintCategory
  suggested_priority: ComplaintPriority
  confidence: number
  reason: string
  requires_human_review: boolean
  source: string
}

export interface EligibleTechnician {
  technician: Technician
  skill_match: boolean
  active_workload: number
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
  image_urls?: string[]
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

export type VisitorCategory =
  | 'guest'
  | 'delivery'
  | 'cab'
  | 'service_provider'
  | 'other'

export interface Visitor {
  id: string
  host_apartment_id: string
  apartment_label: string | null
  visitor_name: string
  mobile_number: string | null
  visitor_category: VisitorCategory
  resident_name: string | null
  purpose: string
  vehicle_number: string | null
  photo_url: string | null
  entry_reference: string | null
  expected_at: string
  expiry_at: string
  status: VisitorStatus
  checked_in_at: string | null
  checked_out_at: string | null
  created_by: string
  created_at: string
  updated_at: string
}

export interface VisitorEntryLog {
  id: string
  visitor_id: string
  visitor_name: string | null
  apartment_label: string | null
  entry_reference: string | null
  guard_profile_id: string
  event_type: string
  event_at: string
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
  mobile_number?: string
  visitor_category: VisitorCategory
  resident_name?: string
  purpose: string
  vehicle_number?: string
  photo_url?: string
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

export type BookingStatus =
  | 'pending_approval'
  | 'confirmed'
  | 'rejected'
  | 'cancelled'
  | 'completed'

export interface Facility {
  id: string
  name: string
  category: string
  description: string
  location: string
  image_urls: string[]
  capacity: number
  opening_hours: Record<string, string>
  booking_duration_minutes: number
  booking_charge: number
  booking_rules: string
  requires_approval: boolean
  max_advance_days: number
  min_cancel_hours: number
  blocked_dates: string[]
  active: boolean
}

export interface Booking {
  id: string
  facility_id: string
  facility_name: string | null
  resident_id: string
  start_at: string
  end_at: string
  participants_count: number
  purpose: string | null
  booking_reference: string | null
  approval_note: string | null
  status: BookingStatus
  created_at: string
}

export interface BookingListResponse {
  items: Booking[]
  total: number
  limit: number
  offset: number
}

export interface TimeSlotSummary {
  start_at: string
  end_at: string
  label: string
  available: boolean
  status_reason: string | null
}

export interface FacilityAvailability {
  facility: Facility
  date: string
  is_blocked_date: boolean
  confirmed_bookings: Booking[]
  time_slots: TimeSlotSummary[]
}

export interface WeeklyAvailabilityDay {
  date: string
  is_blocked_date: boolean
  available_slots: number
  total_slots: number
  booked_count: number
}

export interface FacilityWeeklyAvailability {
  facility: Facility
  start_date: string
  days: WeeklyAvailabilityDay[]
}

export interface AggregatedDemandItem {
  product: string
  normalized_unit: string
  total_quantity: number
  requested_for: string
  request_count: number
  resident_ids: string[]
  request_ids: string[]
}

export interface DemandAggregation {
  items: AggregatedDemandItem[]
  unit_mismatches: string[]
}

export interface VendorComparisonOption {
  vendor_id: string
  vendor_name: string
  location_area: string
  product: string
  unit: string
  unit_price: number
  available: boolean
  quote_time: string
  source_type: 'real' | 'demo'
}

export interface NotificationItem {
  id: string
  recipient_id: string
  channel: string
  event_type: string
  category?: string
  priority?: 'low' | 'normal' | 'high' | 'urgent' | string
  deep_link?: string | null
  dedupe_key?: string | null
  title: string
  body: string
  delivery_status: string
  safe_error_details: string | null
  sent_at: string
  read_at: string | null
}

export interface NotificationPreference {
  user_id: string
  in_app_enabled: boolean
  realtime_enabled: boolean
  email_enabled: boolean
  push_enabled: boolean
  quiet_hours_start: string | null
  quiet_hours_end: string | null
  updated_at: string | null
}

export interface NotificationListResponse {
  items: NotificationItem[]
  unread_count: number
}

export interface AuditLogEntry {
  id: string
  actor_id: string
  action: string
  entity_type: string
  entity_id: string
  timestamp: string
  metadata: Record<string, unknown>
}

export type AgentExecutionStatus =
  | 'running'
  | 'completed'
  | 'pending_approval'
  | 'failed'
  | 'blocked'

export interface AgentToolTrace {
  step: number
  agent: string
  tool: string
  status: string
  input_summary: Record<string, unknown>
  safe_result_summary: Record<string, unknown>
  error_code: string | null
  timestamp: string
}

export interface AgentExecuteResponse {
  execution_id: string
  actor_id: string
  actor_role: string
  domain: string
  specialist_agent: string
  intent: string
  llm_mode: string
  approval_state: string
  final_status: AgentExecutionStatus
  final_response: string
  tool_traces: AgentToolTrace[]
  started_at: string
  finished_at: string
}

export interface AgentExecutionSummary {
  id: string
  execution_id: string
  actor_id: string
  agent: string
  tool: string
  status: string
  input_summary: Record<string, unknown>
  safe_result_summary: Record<string, unknown>
  error_code: string | null
  started_at: string
  finished_at: string | null
}

export interface AgentMetrics {
  total_executions: number
  completed_count: number
  pending_approval_count: number
  blocked_count: number
  failed_count: number
  workflow_completion_rate: number
  tool_execution_success_rate: number
  approval_enforcement_blocks: number
  median_latency_ms: number
}

export type FamilyRelationship = 'spouse' | 'child' | 'parent' | 'sibling' | 'other'

export interface FamilyMember {
  id: string
  resident_id: string
  apartment_id: string | null
  full_name: string
  relationship: FamilyRelationship
  age: number | null
  phone: string | null
  created_at: string
}

export interface FamilyMemberCreateInput {
  full_name: string
  relationship: FamilyRelationship
  age?: number
  phone?: string
  apartment_id?: string
}

export type NoticeCategory = 'general' | 'maintenance' | 'security' | 'billing' | 'urgent'

export interface CommunityNotice {
  id: string
  title: string
  content: string
  category: NoticeCategory
  pinned: boolean
  published_by: string | null
  created_at: string
}

export interface CommunityEvent {
  id: string
  title: string
  description: string
  location: string
  event_date: string
  organizer: string
  created_at: string
}

export interface CommunityContact {
  id: string
  name: string
  role_title: string
  department: string
  phone: string
  email: string | null
  availability: string
  is_emergency: boolean
  created_at: string
}

export interface CommunityInfoResponse {
  notices: CommunityNotice[]
  events: CommunityEvent[]
  contacts: CommunityContact[]
}

export interface ResidentActivityItem {
  id: string
  activity_type: string
  title: string
  description: string
  status: string
  timestamp: string
  metadata: Record<string, unknown>
}

export interface StatusBreakdownItem {
  label: string
  count: number
}

export interface ResidentDashboardSummary {
  total_family_members: number
  active_service_requests: number
  pending_maintenance_complaints: number
  upcoming_bookings: number
  unread_notifications: number
  complaint_status_breakdown: StatusBreakdownItem[]
  complaint_category_breakdown: StatusBreakdownItem[]
  recent_announcements: CommunityNotice[]
  next_booking: Booking | null
}

export type DeliveryType = 'food' | 'grocery' | 'courier' | 'medicine' | 'other'
export type DeliveryStatus = 'at_gate' | 'notified' | 'collected' | 'returned'

export interface DeliveryRecord {
  id: string
  apartment_id: string
  apartment_label: string | null
  resident_name: string | null
  delivery_type: DeliveryType
  vendor_or_carrier: string
  courier_name: string
  courier_mobile: string | null
  tracking_reference: string | null
  notes: string | null
  status: DeliveryStatus
  recorded_by: string
  received_at: string
  collected_at: string | null
}

export type AlertType =
  | 'suspicious_activity'
  | 'emergency'
  | 'unauthorized_entry'
  | 'fire_safety'
  | 'other'
export type AlertSeverity = 'low' | 'medium' | 'high' | 'critical'
export type AlertStatus = 'open' | 'acknowledged' | 'resolved'

export interface SecurityAlert {
  id: string
  title: string
  description: string
  alert_type: AlertType
  severity: AlertSeverity
  location: string
  status: AlertStatus
  reported_by: string
  resolved_by: string | null
  created_at: string
  resolved_at: string | null
}

export interface SecurityDashboardSummary {
  total_visitors_today: number
  currently_inside_visitors: number
  expected_visitors: number
  pending_visitor_approvals: number
  delivery_entries_today: number
  active_deliveries_at_gate: number
  open_security_alerts: number
  recent_gate_activities: VisitorEntryLog[]
}

export interface DailyVisitorReport {
  report_date: string
  total_visitors: number
  checked_in_count: number
  checked_out_count: number
  pending_count: number
  approved_count: number
  rejected_count: number
  by_category: Record<string, number>
  visitors: Visitor[]
}

export type FulfillmentType = 'delivery' | 'collection'
export type MarketplaceOrderStatus =
  | 'order_placed'
  | 'confirmed'
  | 'processing'
  | 'ready_for_delivery'
  | 'delivered'
  | 'cancelled'

export type CampaignStatus =
  | 'open'
  | 'target_reached'
  | 'admin_approved'
  | 'ordered'
  | 'delivered'
  | 'cancelled'

export interface GroceryCategory {
  id: string
  slug: string
  name: string
  description: string
  sort_order: number
}

export interface GroceryProduct {
  id: string
  category_id: string
  category_slug: string | null
  category_name: string | null
  name: string
  description: string
  unit: string
  price: number
  bulk_price: number
  min_bulk_quantity: number
  stock_quantity: number
  reserved_quantity: number
  image_url: string | null
  active: boolean
}

export interface CartItem {
  id: string
  product_id: string
  product_name: string
  unit: string
  unit_price: number
  quantity: number
  line_total: number
  stock_quantity: number
  image_url: string | null
}

export interface ShoppingCart {
  items: CartItem[]
  item_count: number
  subtotal: number
  delivery_charge: number
  total_price: number
}

export interface MarketplaceOrderItem {
  id: string
  product_id: string
  product_name: string
  unit: string
  quantity: number
  unit_price: number
  line_total: number
}

export interface MarketplaceOrder {
  id: string
  order_reference: string
  resident_id: string
  apartment_id: string
  apartment_label: string | null
  fulfillment_type: FulfillmentType
  subtotal: number
  delivery_charge: number
  total_price: number
  status: MarketplaceOrderStatus
  notes: string | null
  created_at: string
  items: MarketplaceOrderItem[]
}

export interface GroupCampaignParticipant {
  id: string
  resident_id: string
  quantity: number
  estimated_cost: number
  approval_status: string
  joined_at: string
}

export interface GroupCampaign {
  id: string
  campaign_reference: string
  product_id: string
  product_name: string | null
  title: string
  target_quantity: number
  current_quantity: number
  progress_percent: number
  unit: string
  unit_price: number
  bulk_unit_price: number
  savings_percent: number
  status: CampaignStatus
  recommended_by_ai: boolean
  ai_rationale: string | null
  expires_at: string
  approved_by: string | null
  approved_at: string | null
  created_at: string
  participants: GroupCampaignParticipant[]
}

export interface AIDemandRecommendation {
  product_id: string | null
  product_name: string
  unit: string
  combined_demand_quantity: number
  request_count: number
  unique_residents: number
  min_bulk_quantity: number | null
  regular_price: number | null
  bulk_price: number | null
  estimated_savings_pct: number
  meets_bulk_threshold: boolean
  existing_campaign_id: string | null
  rationale: string
}

export interface AIDemandAnalysis {
  analyzed_at: string
  total_open_requests: number
  total_historical_order_lines: number
  llm_mode: string
  summary: string
  recommendations: AIDemandRecommendation[]
  created_campaign_ids: string[]
}

export interface AIAgent {
  id: string
  agent_key: string
  display_name: string
  domain: string
  description: string
  responsibilities: string[]
  enabled: boolean
  created_at: string | null
  updated_at: string | null
}

export interface AgentExecutionRecord {
  id: string
  execution_id: string
  actor_id: string
  actor_role: string
  domain: string
  specialist_agent: string
  intent: string
  trigger_event: string | null
  llm_mode: string
  approval_state: string
  status: string
  summary: string
  duration_ms: number
  started_at: string
  finished_at: string | null
}

export interface WorkflowDefinition {
  id: string
  workflow_key: string
  name: string
  description: string
  trigger_event: string
  agent_key: string
  enabled: boolean
  steps_config: string[]
  max_retries: number
  created_at: string | null
}

export interface WorkflowExecutionStep {
  id: string
  workflow_execution_id: string
  step_order: number
  step_name: string
  action_type: string
  agent_key: string | null
  tool_name: string | null
  status: string
  input_summary: Record<string, unknown>
  output_summary: Record<string, unknown>
  error_message: string | null
  duration_ms: number
  started_at: string
  finished_at: string | null
}

export type WorkflowStatus =
  | 'queued'
  | 'running'
  | 'waiting_approval'
  | 'completed'
  | 'failed'
  | 'cancelled'

export interface WorkflowExecution {
  id: string
  workflow_id: string | null
  workflow_key: string
  trigger_event: string
  entity_type: string
  entity_id: string
  actor_id: string
  idempotency_key: string | null
  status: WorkflowStatus
  retry_count: number
  max_retries: number
  error_message: string | null
  context: Record<string, unknown>
  started_at: string
  finished_at: string | null
  created_at: string
  steps: WorkflowExecutionStep[]
}

export interface ApprovalRequest {
  id: string
  workflow_execution_id: string | null
  request_type:
    | 'supplier_bulk_purchase'
    | 'emergency_escalation'
    | 'workflow_action'
    | 'visitor_host_approval'
  entity_type: string
  entity_id: string
  title: string
  description: string
  requested_by: string | null
  assigned_role: string
  target_user_id: string | null
  status: 'pending' | 'approved' | 'rejected' | 'cancelled'
  decision_note: string | null
  decided_by: string | null
  decided_at: string | null
  metadata: Record<string, unknown>
  created_at: string
}

export interface AIControlCenterDashboard {
  total_agents: number
  active_agents: number
  workflows_executed: number
  successful_executions: number
  failed_executions: number
  pending_approvals: number
  agents: AIAgent[]
  workflow_definitions: WorkflowDefinition[]
  workflow_executions: WorkflowExecution[]
  approvals: ApprovalRequest[]
  agent_executions: AgentExecutionRecord[]
  tool_logs: AgentExecutionSummary[]
}
