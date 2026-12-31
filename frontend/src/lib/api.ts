import type {
  AccountStatus,
  AdminUserDirectory,
  AgentExecuteResponse,
  AgentExecutionSummary,
  AgentMetrics,
  AlertSeverity,
  AlertStatus,
  AlertType,
  ApartmentRecord,
  AuditLogEntry,
  Booking,
  BookingListResponse,
  CommunityContact,
  CommunityEvent,
  CommunityInfoResponse,
  CommunityNotice,
  Complaint,
  ComplaintCategory,
  ComplaintClassification,
  ComplaintCreateInput,
  ComplaintListResponse,
  CurrentUser,
  DailyVisitorReport,
  DeliveryRecord,
  DeliveryStatus,
  DeliveryType,
  DemandAggregation,
  EligibleTechnician,
  Facility,
  FacilityAvailability,
  FacilityWeeklyAvailability,
  FamilyMember,
  FamilyMemberCreateInput,
  GroceryListResponse,
  GroceryRequest,
  GroceryRequestCreateInput,
  GroupOrder,
  NotificationItem,
  NotificationListResponse,
  ResidentActivityItem,
  ResidentDashboardSummary,
  SecurityAlert,
  SecurityDashboardSummary,
  StaffInvitation,
  Technician,
  UserRole,
  Vendor,
  VendorComparisonOption,
  AIAgent,
  AIControlCenterDashboard,
  AIDemandAnalysis,
  ApprovalRequest,
  CampaignStatus,
  FulfillmentType,
  GroceryCategory,
  GroceryProduct,
  GroupCampaign,
  MarketplaceOrder,
  MarketplaceOrderStatus,
  NotificationPreference,
  ShoppingCart,
  WorkflowExecution,
  VendorQuote,
  Visitor,
  VisitorCategory,
  VisitorCreateInput,
  VisitorEntryLog,
  VisitorListResponse,
  VisitorStatus,
  WorkOrder,
  WorkOrderListResponse,
  WorkOrderStatus,
} from '../types/nestly'

const API_BASE_URL = (
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim() || 'http://localhost:8000'
).replace(/\/+$/, '')

export class ApiClientError extends Error {
  status: number
  errorCode: string

  constructor(message: string, status: number, errorCode = 'API_ERROR') {
    super(message)
    this.name = 'ApiClientError'
    this.status = status
    this.errorCode = errorCode
  }
}

async function requestJson<T>(
  path: string,
  accessToken: string,
  options: RequestInit = {},
): Promise<T> {
  const method = (options.method ?? 'GET').toUpperCase()
  const retryDelaysMs = method === 'GET' ? [2500, 5000, 8000] : []
  const maxAttempts = 1 + retryDelaysMs.length
  let response: Response | null = null
  let lastNetworkErr: unknown = null

  for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
    try {
      response = await fetch(`${API_BASE_URL}${path}`, {
        ...options,
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${accessToken}`,
          ...(options.headers ?? {}),
        },
      })
      if (attempt < maxAttempts && [502, 503, 504].includes(response.status)) {
        await new Promise((resolve) => setTimeout(resolve, retryDelaysMs[attempt - 1]))
        continue
      }
      break
    } catch (err) {
      lastNetworkErr = err
      if (attempt < maxAttempts) {
        await new Promise((resolve) => setTimeout(resolve, retryDelaysMs[attempt - 1]))
        continue
      }
      throw new ApiClientError(
        `Backend server is waking up or unreachable (${err instanceof Error ? err.message : 'network error'}). Please wait a moment and retry.`,
        503,
        'BACKEND_UNREACHABLE',
      )
    }
  }

  if (!response) {
    throw new ApiClientError(
      `Backend request did not complete (${lastNetworkErr instanceof Error ? lastNetworkErr.message : 'network error'}).`,
      503,
      'BACKEND_UNREACHABLE',
    )
  }

  const payload = await response.json().catch(() => ({}))
  if (!response.ok) {
    const fallbackMsg = [502, 503, 504].includes(response.status)
      ? 'Backend server is starting up or temporarily unavailable. Please wait a few seconds and retry.'
      : `Request failed with status ${response.status}`
    throw new ApiClientError(
      payload?.detail || fallbackMsg,
      response.status,
      payload?.error_code || 'HTTP_ERROR',
    )
  }

  return payload as T
}

export function fetchCurrentUser(accessToken: string): Promise<CurrentUser> {
  return requestJson<CurrentUser>('/api/me', accessToken)
}

export function updateProfile(
  accessToken: string,
  input: {
    display_name?: string
    phone?: string
    avatar_url?: string
    skills?: string[]
  },
): Promise<CurrentUser> {
  return requestJson<CurrentUser>('/api/profile', accessToken, {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
}

export function fetchApartments(accessToken: string): Promise<ApartmentRecord[]> {
  return requestJson<ApartmentRecord[]>('/api/apartments', accessToken)
}

export function fetchAvailableApartments(accessToken: string): Promise<ApartmentRecord[]> {
  return requestJson<ApartmentRecord[]>('/api/apartments/available', accessToken)
}

export function linkOwnApartment(
  accessToken: string,
  input: { apartment_id: string; relationship: 'owner' | 'tenant' | 'family' },
): Promise<CurrentUser> {
  return requestJson<CurrentUser>('/api/apartments/link', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function fetchResidents(accessToken: string): Promise<CurrentUser[]> {
  return requestJson<CurrentUser[]>('/api/residents', accessToken)
}

export function assignResidentApartment(
  accessToken: string,
  input: {
    resident_id: string
    apartment_id: string
    relationship: 'owner' | 'tenant' | 'family'
  },
): Promise<CurrentUser> {
  return requestJson<CurrentUser>('/api/apartments/assign', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function fetchAdminUsers(accessToken: string): Promise<AdminUserDirectory> {
  return requestJson<AdminUserDirectory>('/api/admin/users', accessToken)
}

export function inviteStaffMember(
  accessToken: string,
  input: {
    email: string
    role: 'security' | 'maintenance'
    display_name?: string
    skills?: string[]
    redirect_url?: string
  },
): Promise<StaffInvitation> {
  return requestJson<StaffInvitation>('/api/admin/users/invite', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function revokeStaffInvitation(
  accessToken: string,
  invitationId: string,
): Promise<{ status: string; id: string }> {
  return requestJson<{ status: string; id: string }>(
    `/api/admin/users/invitations/${invitationId}`,
    accessToken,
    { method: 'DELETE' },
  )
}

export function updateAdminUserStatus(
  accessToken: string,
  userId: string,
  input: { status: AccountStatus; reason?: string },
): Promise<CurrentUser> {
  return requestJson<CurrentUser>(`/api/admin/users/${userId}/status`, accessToken, {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
}

export function updateAdminUserRole(
  accessToken: string,
  userId: string,
  input: { role: UserRole; skills?: string[] },
): Promise<CurrentUser> {
  return requestJson<CurrentUser>(`/api/admin/users/${userId}/role`, accessToken, {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
}

export function fetchComplaints(accessToken: string): Promise<ComplaintListResponse> {
  return requestJson<ComplaintListResponse>('/api/complaints?limit=50&offset=0', accessToken)
}

export function submitComplaint(
  accessToken: string,
  input: ComplaintCreateInput,
): Promise<Complaint> {
  return requestJson<Complaint>('/api/complaints', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function fetchTechnicians(accessToken: string): Promise<Technician[]> {
  return requestJson<Technician[]>('/api/technicians', accessToken)
}

export function fetchWorkOrders(accessToken: string): Promise<WorkOrderListResponse> {
  return requestJson<WorkOrderListResponse>('/api/work-orders?limit=50&offset=0', accessToken)
}

export function assignWorkOrder(
  accessToken: string,
  complaint_id: string,
  technician_id: string,
): Promise<WorkOrder> {
  return requestJson<WorkOrder>('/api/work-orders', accessToken, {
    method: 'POST',
    body: JSON.stringify({ complaint_id, technician_id }),
  })
}

export function updateWorkOrderStatus(
  accessToken: string,
  workOrderId: string,
  status: WorkOrderStatus,
  resolution_note?: string,
): Promise<WorkOrder> {
  return requestJson<WorkOrder>(`/api/work-orders/${workOrderId}/status`, accessToken, {
    method: 'PATCH',
    body: JSON.stringify({ status, resolution_note: resolution_note || undefined }),
  })
}

export function fetchVisitors(
  accessToken: string,
  filters?: {
    q?: string
    category?: VisitorCategory
    status?: VisitorStatus
    date?: string
  },
): Promise<VisitorListResponse> {
  const params = new URLSearchParams({ limit: '100', offset: '0' })
  if (filters?.q?.trim()) params.set('q', filters.q.trim())
  if (filters?.category) params.set('category', filters.category)
  if (filters?.status) params.set('status', filters.status)
  if (filters?.date) params.set('date', filters.date)
  return requestJson<VisitorListResponse>(`/api/visitors?${params.toString()}`, accessToken)
}

export function fetchGateLogs(accessToken: string): Promise<VisitorEntryLog[]> {
  return requestJson<VisitorEntryLog[]>('/api/visitors/logs?limit=30', accessToken)
}

export function registerVisitor(
  accessToken: string,
  input: VisitorCreateInput,
): Promise<Visitor> {
  return requestJson<Visitor>('/api/visitors', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function decideVisitor(
  accessToken: string,
  visitorId: string,
  decision: 'approved' | 'rejected',
): Promise<Visitor> {
  return requestJson<Visitor>(`/api/visitors/${visitorId}/approval`, accessToken, {
    method: 'POST',
    body: JSON.stringify({ decision }),
  })
}

export function logVisitorGateEvent(
  accessToken: string,
  visitorId: string,
  eventType: 'entry' | 'exit',
): Promise<unknown> {
  return requestJson(`/api/visitors/${visitorId}/${eventType}`, accessToken, {
    method: 'POST',
  })
}

export function fetchGroceryRequests(accessToken: string): Promise<GroceryListResponse> {
  return requestJson<GroceryListResponse>('/api/grocery-requests?limit=50&offset=0', accessToken)
}

export function submitGroceryRequest(
  accessToken: string,
  input: GroceryRequestCreateInput,
): Promise<GroceryRequest> {
  return requestJson<GroceryRequest>('/api/grocery-requests', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function fetchVendors(accessToken: string): Promise<Vendor[]> {
  return requestJson<Vendor[]>('/api/vendors', accessToken)
}

export function fetchVendorQuotes(
  accessToken: string,
  vendorId: string,
): Promise<VendorQuote[]> {
  return requestJson<VendorQuote[]>(`/api/vendors/${vendorId}/quotes`, accessToken)
}

export function fetchGroupOrders(accessToken: string): Promise<GroupOrder[]> {
  return requestJson<GroupOrder[]>('/api/group-orders', accessToken)
}

export function decideGroupOrder(
  accessToken: string,
  orderId: string,
  decision: 'approved' | 'rejected',
): Promise<GroupOrder> {
  return requestJson<GroupOrder>(`/api/group-orders/${orderId}/approval`, accessToken, {
    method: 'POST',
    body: JSON.stringify({ decision }),
  })
}

export function fetchFacilities(
  accessToken: string,
  includeInactive = false,
): Promise<Facility[]> {
  const qs = includeInactive ? '?include_inactive=true' : ''
  return requestJson<Facility[]>(`/api/facilities${qs}`, accessToken)
}

export function createFacility(
  accessToken: string,
  input: Record<string, unknown>,
): Promise<Facility> {
  return requestJson<Facility>('/api/facilities', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function updateFacility(
  accessToken: string,
  facilityId: string,
  input: Record<string, unknown>,
): Promise<Facility> {
  return requestJson<Facility>(`/api/facilities/${facilityId}`, accessToken, {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
}

export function deactivateFacility(
  accessToken: string,
  facilityId: string,
): Promise<{ status: string; id: string }> {
  return requestJson(`/api/facilities/${facilityId}`, accessToken, {
    method: 'DELETE',
  })
}

export function fetchFacilityAvailability(
  accessToken: string,
  facilityId: string,
  dateStr: string,
): Promise<FacilityAvailability> {
  return requestJson<FacilityAvailability>(
    `/api/facilities/${facilityId}/availability?date=${encodeURIComponent(dateStr)}`,
    accessToken,
  )
}

export function fetchFacilityWeeklyAvailability(
  accessToken: string,
  facilityId: string,
  startDate: string,
): Promise<FacilityWeeklyAvailability> {
  return requestJson<FacilityWeeklyAvailability>(
    `/api/facilities/${facilityId}/weekly-availability?start_date=${encodeURIComponent(startDate)}`,
    accessToken,
  )
}

export function fetchBookings(accessToken: string): Promise<BookingListResponse> {
  return requestJson<BookingListResponse>('/api/bookings?limit=50&offset=0', accessToken)
}

export function createBooking(
  accessToken: string,
  input: {
    facility_id: string
    start_at: string
    end_at: string
    participants_count?: number
    purpose?: string
  },
): Promise<Booking> {
  return requestJson<Booking>('/api/bookings', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function decideBookingApproval(
  accessToken: string,
  bookingId: string,
  decision: 'approved' | 'rejected',
  note?: string,
): Promise<Booking> {
  return requestJson<Booking>(`/api/bookings/${bookingId}/decision`, accessToken, {
    method: 'POST',
    body: JSON.stringify({ decision, note: note || undefined }),
  })
}

export function cancelBooking(accessToken: string, bookingId: string): Promise<Booking> {
  return requestJson<Booking>(`/api/bookings/${bookingId}`, accessToken, {
    method: 'DELETE',
  })
}

export function classifyComplaint(
  accessToken: string,
  complaintId: string,
): Promise<ComplaintClassification> {
  return requestJson<ComplaintClassification>(
    `/api/complaints/${complaintId}/classify`,
    accessToken,
    { method: 'POST' },
  )
}

export function confirmComplaintResolution(
  accessToken: string,
  complaintId: string,
  note?: string,
): Promise<Complaint> {
  return requestJson<Complaint>(
    `/api/complaints/${complaintId}/confirm-resolution`,
    accessToken,
    {
      method: 'POST',
      body: JSON.stringify({ note: note || undefined }),
    },
  )
}

export function fetchEligibleTechnicians(
  accessToken: string,
  category?: ComplaintCategory,
): Promise<EligibleTechnician[]> {
  const qs = category ? `?category=${encodeURIComponent(category)}` : ''
  return requestJson<EligibleTechnician[]>(`/api/technicians/eligible${qs}`, accessToken)
}

export function fetchDemandAggregation(accessToken: string): Promise<DemandAggregation> {
  return requestJson<DemandAggregation>('/api/grocery-requests/aggregate', accessToken)
}

export function compareVendors(
  accessToken: string,
  product?: string,
): Promise<VendorComparisonOption[]> {
  const qs = product ? `?product=${encodeURIComponent(product)}` : ''
  return requestJson<VendorComparisonOption[]>(`/api/vendors/compare${qs}`, accessToken)
}

export function proposeGroupOrder(
  accessToken: string,
  input: { vendor_id: string; product: string; requested_for?: string },
): Promise<GroupOrder> {
  return requestJson<GroupOrder>('/api/group-orders/propose', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function updateGroupOrderStatus(
  accessToken: string,
  orderId: string,
  order_status: string,
): Promise<GroupOrder> {
  return requestJson<GroupOrder>(`/api/group-orders/${orderId}/status`, accessToken, {
    method: 'PATCH',
    body: JSON.stringify({ order_status }),
  })
}

export function adjustGroupOrderPrice(
  accessToken: string,
  orderId: string,
  total_estimate: number,
): Promise<GroupOrder> {
  return requestJson<GroupOrder>(`/api/group-orders/${orderId}/price`, accessToken, {
    method: 'PATCH',
    body: JSON.stringify({ total_estimate }),
  })
}

export function sendBookingReminder(
  accessToken: string,
  bookingId: string,
): Promise<{ status: string; channel: string; booking_id: string }> {
  return requestJson(`/api/bookings/${bookingId}/reminder`, accessToken, {
    method: 'POST',
  })
}

export function fetchNotifications(accessToken: string): Promise<NotificationListResponse> {
  return requestJson<NotificationListResponse>('/api/notifications', accessToken)
}

export function markNotificationRead(
  accessToken: string,
  notificationId: string,
): Promise<NotificationItem> {
  return requestJson<NotificationItem>(
    `/api/notifications/${notificationId}/read`,
    accessToken,
    { method: 'POST' },
  )
}

export function fetchAuditLogs(accessToken: string): Promise<AuditLogEntry[]> {
  return requestJson<AuditLogEntry[]>('/api/audit-logs', accessToken)
}

export function executeAgent(
  accessToken: string,
  request: string,
  idempotency_key?: string,
): Promise<AgentExecuteResponse> {
  return requestJson<AgentExecuteResponse>('/api/agent/execute', accessToken, {
    method: 'POST',
    body: JSON.stringify({ request, idempotency_key: idempotency_key || undefined }),
  })
}

export function fetchAgentExecutions(accessToken: string): Promise<AgentExecutionSummary[]> {
  return requestJson<AgentExecutionSummary[]>('/api/agent/executions', accessToken)
}

export function fetchAgentMetrics(accessToken: string): Promise<AgentMetrics> {
  return requestJson<AgentMetrics>('/api/agent/metrics', accessToken)
}

export function fetchResidentDashboard(accessToken: string): Promise<ResidentDashboardSummary> {
  return requestJson<ResidentDashboardSummary>('/api/resident/dashboard', accessToken)
}

export function fetchFamilyMembers(accessToken: string): Promise<FamilyMember[]> {
  return requestJson<FamilyMember[]>('/api/resident/family-members', accessToken)
}

export function createFamilyMember(
  accessToken: string,
  input: FamilyMemberCreateInput,
): Promise<FamilyMember> {
  return requestJson<FamilyMember>('/api/resident/family-members', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function deleteFamilyMember(
  accessToken: string,
  memberId: string,
): Promise<{ status: string; id: string }> {
  return requestJson(`/api/resident/family-members/${memberId}`, accessToken, {
    method: 'DELETE',
  })
}

export function fetchResidentActivity(accessToken: string): Promise<ResidentActivityItem[]> {
  return requestJson<ResidentActivityItem[]>('/api/resident/activity', accessToken)
}

export function fetchCommunityInfo(accessToken: string): Promise<CommunityInfoResponse> {
  return requestJson<CommunityInfoResponse>('/api/community/info', accessToken)
}

export function publishCommunityNotice(
  accessToken: string,
  input: { title: string; content: string; category: string; pinned: boolean },
): Promise<CommunityNotice> {
  return requestJson<CommunityNotice>('/api/community/notices', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function publishCommunityEvent(
  accessToken: string,
  input: {
    title: string
    description: string
    location: string
    event_date: string
    organizer: string
  },
): Promise<CommunityEvent> {
  return requestJson<CommunityEvent>('/api/community/events', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function createCommunityContact(
  accessToken: string,
  input: {
    name: string
    role_title: string
    department: string
    phone: string
    email?: string
    availability: string
    is_emergency: boolean
  },
): Promise<CommunityContact> {
  return requestJson<CommunityContact>('/api/community/contacts', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function fetchSecurityDashboard(accessToken: string): Promise<SecurityDashboardSummary> {
  return requestJson<SecurityDashboardSummary>('/api/security/dashboard', accessToken)
}

export function fetchDeliveries(accessToken: string): Promise<DeliveryRecord[]> {
  return requestJson<DeliveryRecord[]>('/api/security/deliveries', accessToken)
}

export function createDelivery(
  accessToken: string,
  input: {
    apartment_id: string
    resident_name?: string
    delivery_type: DeliveryType
    vendor_or_carrier: string
    courier_name: string
    courier_mobile?: string
    tracking_reference?: string
    notes?: string
  },
): Promise<DeliveryRecord> {
  return requestJson<DeliveryRecord>('/api/security/deliveries', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function updateDeliveryStatus(
  accessToken: string,
  deliveryId: string,
  status: DeliveryStatus,
): Promise<DeliveryRecord> {
  return requestJson<DeliveryRecord>(`/api/security/deliveries/${deliveryId}/status`, accessToken, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  })
}

export function fetchSecurityAlerts(accessToken: string): Promise<SecurityAlert[]> {
  return requestJson<SecurityAlert[]>('/api/security/alerts', accessToken)
}

export function createSecurityAlert(
  accessToken: string,
  input: {
    title: string
    description: string
    alert_type: AlertType
    severity: AlertSeverity
    location: string
  },
): Promise<SecurityAlert> {
  return requestJson<SecurityAlert>('/api/security/alerts', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function updateSecurityAlertStatus(
  accessToken: string,
  alertId: string,
  status: AlertStatus,
): Promise<SecurityAlert> {
  return requestJson<SecurityAlert>(`/api/security/alerts/${alertId}/status`, accessToken, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  })
}

export function fetchDailyVisitorReport(
  accessToken: string,
  dateStr: string,
): Promise<DailyVisitorReport> {
  return requestJson<DailyVisitorReport>(
    `/api/security/reports/daily?date=${encodeURIComponent(dateStr)}`,
    accessToken,
  )
}

export function fetchGroceryCategories(accessToken: string): Promise<GroceryCategory[]> {
  return requestJson<GroceryCategory[]>('/api/marketplace/categories', accessToken)
}

export function fetchGroceryProducts(
  accessToken: string,
  options?: { category_id?: string; search?: string; include_inactive?: boolean },
): Promise<GroceryProduct[]> {
  const qs = new URLSearchParams()
  if (options?.category_id) qs.set('category_id', options.category_id)
  if (options?.search) qs.set('search', options.search)
  if (options?.include_inactive) qs.set('include_inactive', 'true')
  const suffix = qs.toString() ? `?${qs.toString()}` : ''
  return requestJson<GroceryProduct[]>(`/api/marketplace/products${suffix}`, accessToken)
}

export function createGroceryProduct(
  accessToken: string,
  input: {
    category_id: string
    name: string
    description: string
    unit: string
    price: number
    bulk_price: number
    min_bulk_quantity: number
    stock_quantity: number
    image_url?: string
  },
): Promise<GroceryProduct> {
  return requestJson<GroceryProduct>('/api/marketplace/products', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function updateGroceryProduct(
  accessToken: string,
  productId: string,
  input: {
    name?: string
    description?: string
    price?: number
    bulk_price?: number
    min_bulk_quantity?: number
    stock_quantity?: number
    active?: boolean
  },
): Promise<GroceryProduct> {
  return requestJson<GroceryProduct>(`/api/marketplace/products/${productId}`, accessToken, {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
}

export function fetchShoppingCart(accessToken: string): Promise<ShoppingCart> {
  return requestJson<ShoppingCart>('/api/marketplace/cart', accessToken)
}

export function addCartItem(
  accessToken: string,
  productId: string,
  quantity: number,
): Promise<ShoppingCart> {
  return requestJson<ShoppingCart>('/api/marketplace/cart/items', accessToken, {
    method: 'POST',
    body: JSON.stringify({ product_id: productId, quantity }),
  })
}

export function updateCartItemQty(
  accessToken: string,
  productId: string,
  quantity: number,
): Promise<ShoppingCart> {
  return requestJson<ShoppingCart>(`/api/marketplace/cart/items/${productId}`, accessToken, {
    method: 'PATCH',
    body: JSON.stringify({ quantity }),
  })
}

export function removeCartItem(accessToken: string, productId: string): Promise<ShoppingCart> {
  return requestJson<ShoppingCart>(`/api/marketplace/cart/items/${productId}`, accessToken, {
    method: 'DELETE',
  })
}

export function checkoutMarketplaceOrder(
  accessToken: string,
  input: { fulfillment_type: FulfillmentType; apartment_id?: string; notes?: string },
): Promise<MarketplaceOrder> {
  return requestJson<MarketplaceOrder>('/api/marketplace/orders', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function fetchMarketplaceOrders(accessToken: string): Promise<MarketplaceOrder[]> {
  return requestJson<MarketplaceOrder[]>('/api/marketplace/orders', accessToken)
}

export function updateMarketplaceOrderStatus(
  accessToken: string,
  orderId: string,
  status: MarketplaceOrderStatus,
): Promise<MarketplaceOrder> {
  return requestJson<MarketplaceOrder>(`/api/marketplace/orders/${orderId}/status`, accessToken, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  })
}

export function fetchGroupCampaigns(accessToken: string): Promise<GroupCampaign[]> {
  return requestJson<GroupCampaign[]>('/api/marketplace/group-campaigns', accessToken)
}

export function createGroupCampaign(
  accessToken: string,
  input: { product_id: string; title?: string; target_quantity?: number; expires_in_hours?: number },
): Promise<GroupCampaign> {
  return requestJson<GroupCampaign>('/api/marketplace/group-campaigns', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function joinGroupCampaign(
  accessToken: string,
  campaignId: string,
  quantity: number,
): Promise<GroupCampaign> {
  return requestJson<GroupCampaign>(
    `/api/marketplace/group-campaigns/${campaignId}/join`,
    accessToken,
    {
      method: 'POST',
      body: JSON.stringify({ quantity }),
    },
  )
}

export function approveGroupCampaign(
  accessToken: string,
  campaignId: string,
): Promise<GroupCampaign> {
  return requestJson<GroupCampaign>(
    `/api/marketplace/group-campaigns/${campaignId}/approve`,
    accessToken,
    { method: 'POST' },
  )
}

export function updateGroupCampaignStatus(
  accessToken: string,
  campaignId: string,
  status: CampaignStatus,
): Promise<GroupCampaign> {
  return requestJson<GroupCampaign>(
    `/api/marketplace/group-campaigns/${campaignId}/status`,
    accessToken,
    {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    },
  )
}

export function runAiGroceryAnalysis(
  accessToken: string,
  createRecommendations = false,
): Promise<AIDemandAnalysis> {
  const qs = createRecommendations ? '?create_recommendations=true' : ''
  return requestJson<AIDemandAnalysis>(`/api/marketplace/ai-analyze${qs}`, accessToken, {
    method: 'POST',
  })
}

export function markAllNotificationsRead(accessToken: string): Promise<{ marked_read: number }> {
  return requestJson<{ marked_read: number }>('/api/notifications/read-all', accessToken, {
    method: 'POST',
  })
}

export function fetchNotificationPreferences(
  accessToken: string,
): Promise<NotificationPreference> {
  return requestJson<NotificationPreference>('/api/notifications/preferences', accessToken)
}

export function updateNotificationPreferences(
  accessToken: string,
  input: Partial<Omit<NotificationPreference, 'user_id' | 'updated_at'>>,
): Promise<NotificationPreference> {
  return requestJson<NotificationPreference>('/api/notifications/preferences', accessToken, {
    method: 'PATCH',
    body: JSON.stringify(input),
  })
}

export function fetchAiControlDashboard(
  accessToken: string,
): Promise<AIControlCenterDashboard> {
  return requestJson<AIControlCenterDashboard>('/api/ai-control/dashboard', accessToken)
}

export function fetchAiAgents(accessToken: string): Promise<AIAgent[]> {
  return requestJson<AIAgent[]>('/api/ai-control/agents', accessToken)
}

export function toggleAiAgent(
  accessToken: string,
  agentKey: string,
  enabled: boolean,
): Promise<AIAgent> {
  return requestJson<AIAgent>(`/api/ai-control/agents/${agentKey}`, accessToken, {
    method: 'PATCH',
    body: JSON.stringify({ enabled }),
  })
}

export function triggerWorkflow(
  accessToken: string,
  input: {
    trigger_event: string
    entity_type: string
    entity_id: string
    context?: Record<string, unknown>
    idempotency_key?: string
    simulate_failure?: boolean
  },
): Promise<WorkflowExecution> {
  return requestJson<WorkflowExecution>('/api/workflows/trigger', accessToken, {
    method: 'POST',
    body: JSON.stringify(input),
  })
}

export function retryWorkflowExecution(
  accessToken: string,
  executionId: string,
): Promise<WorkflowExecution> {
  return requestJson<WorkflowExecution>(`/api/workflows/executions/${executionId}/retry`, accessToken, {
    method: 'POST',
  })
}

export function cancelWorkflowExecution(
  accessToken: string,
  executionId: string,
): Promise<WorkflowExecution> {
  return requestJson<WorkflowExecution>(`/api/workflows/executions/${executionId}/cancel`, accessToken, {
    method: 'POST',
  })
}

export function fetchApprovals(accessToken: string): Promise<ApprovalRequest[]> {
  return requestJson<ApprovalRequest[]>('/api/approvals', accessToken)
}

export function decideApproval(
  accessToken: string,
  approvalId: string,
  decision: 'approved' | 'rejected',
  note?: string,
): Promise<ApprovalRequest> {
  return requestJson<ApprovalRequest>(`/api/approvals/${approvalId}/decide`, accessToken, {
    method: 'POST',
    body: JSON.stringify({ decision, note }),
  })
}
