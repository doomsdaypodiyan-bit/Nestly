import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  Bot,
  CheckCircle2,
  Minus,
  Package,
  Plus,
  RefreshCw,
  Scale,
  Search,
  ShoppingBasket,
  ShoppingCart as CartIcon,
  Sparkles,
  Store,
  Trash2,
  Truck,
  Users,
} from 'lucide-react'
import {
  addCartItem,
  adjustGroupOrderPrice,
  ApiClientError,
  approveGroupCampaign,
  checkoutMarketplaceOrder,
  compareVendors,
  createGroceryProduct,
  createGroupCampaign,
  decideGroupOrder,
  fetchDemandAggregation,
  fetchGroceryCategories,
  fetchGroceryProducts,
  fetchGroupCampaigns,
  fetchMarketplaceOrders,
  fetchShoppingCart,
  fetchVendorQuotes,
  joinGroupCampaign,
  proposeGroupOrder,
  removeCartItem,
  runAiGroceryAnalysis,
  submitGroceryRequest,
  updateCartItemQty,
  updateGroceryProduct,
  updateGroupCampaignStatus,
  updateGroupOrderStatus,
  updateMarketplaceOrderStatus,
} from '../lib/api'
import type {
  AIDemandAnalysis,
  CampaignStatus,
  CurrentUser,
  DemandAggregation,
  FulfillmentType,
  GroceryCategory,
  GroceryProduct,
  GroceryRequest,
  GroupCampaign,
  GroupOrder,
  MarketplaceOrder,
  MarketplaceOrderStatus,
  ShoppingCart,
  Vendor,
  VendorComparisonOption,
  VendorQuote,
} from '../types/nestly'
import { LinkApartmentCard } from './LinkApartmentCard'

interface GroceryPanelProps {
  accessToken: string
  user: CurrentUser
  requests: GroceryRequest[]
  vendors: Vendor[]
  groupOrders: GroupOrder[]
  loading: boolean
  error: string | null
  onRefresh: () => void
  onUserUpdated?: (updated: CurrentUser) => void
}

type SectionView = 'marketplace' | 'group_buy' | 'orders' | 'admin_inventory' | 'legacy_demand'

const ORDER_STEPS: { key: MarketplaceOrderStatus; label: string }[] = [
  { key: 'order_placed', label: 'Order Placed' },
  { key: 'confirmed', label: 'Confirmed' },
  { key: 'processing', label: 'Processing' },
  { key: 'ready_for_delivery', label: 'Ready' },
  { key: 'delivered', label: 'Delivered' },
]

const NEXT_ORDER_STATUS: Partial<Record<MarketplaceOrderStatus, MarketplaceOrderStatus>> = {
  order_placed: 'confirmed',
  confirmed: 'processing',
  processing: 'ready_for_delivery',
  ready_for_delivery: 'delivered',
}

function formatStatusBadge(status: string): string {
  switch (status) {
    case 'order_placed':
    case 'pending':
      return 'bg-amber-50 text-amber-800 border-amber-200'
    case 'confirmed':
    case 'processing':
    case 'open':
      return 'bg-sky-50 text-sky-800 border-sky-200'
    case 'target_reached':
      return 'bg-indigo-50 text-indigo-800 border-indigo-200'
    case 'admin_approved':
    case 'ready_for_delivery':
      return 'bg-violet-50 text-violet-800 border-violet-200'
    case 'delivered':
    case 'ordered':
    case 'approved':
      return 'bg-emerald-50 text-emerald-800 border-emerald-200'
    case 'cancelled':
    case 'rejected':
      return 'bg-rose-50 text-rose-800 border-rose-200'
    default:
      return 'bg-slate-100 text-slate-700 border-slate-200'
  }
}

export function GroceryPanel({
  accessToken,
  user,
  requests,
  vendors,
  groupOrders,
  loading,
  error,
  onRefresh,
  onUserUpdated,
}: GroceryPanelProps) {
  const isResident = user.role === 'resident'
  const isAdmin = user.role === 'admin'

  const [section, setSection] = useState<SectionView>('marketplace')
  const [banner, setBanner] = useState<{ kind: 'success' | 'error'; text: string } | null>(null)
  const [busyKey, setBusyKey] = useState<string | null>(null)

  // Live Marketplace DB State
  const [categories, setCategories] = useState<GroceryCategory[]>([])
  const [products, setProducts] = useState<GroceryProduct[]>([])
  const [selectedCategoryId, setSelectedCategoryId] = useState<string>('')
  const [searchQuery, setSearchQuery] = useState('')
  const [cart, setCart] = useState<ShoppingCart>({
    items: [],
    item_count: 0,
    subtotal: 0,
    delivery_charge: 0,
    total_price: 0,
  })
  const [fulfillmentType, setFulfillmentType] = useState<FulfillmentType>('delivery')
  const [selectedAptId, setSelectedAptId] = useState<string>(user.apartments[0]?.id ?? '')
  const [orderNotes, setOrderNotes] = useState('')

  useEffect(() => {
    if (!selectedAptId && user.apartments[0]?.id) {
      setSelectedAptId(user.apartments[0].id)
    }
  }, [selectedAptId, user.apartments])
  const [orders, setOrders] = useState<MarketplaceOrder[]>([])
  const [campaigns, setCampaigns] = useState<GroupCampaign[]>([])
  const [joinQtyMap, setJoinQtyMap] = useState<Record<string, string>>({})
  const [aiAnalysis, setAiAnalysis] = useState<AIDemandAnalysis | null>(null)
  const [marketLoading, setMarketLoading] = useState(true)

  // Admin: Add Product & Edit Stock/Price
  const [newProdCatId, setNewProdCatId] = useState('')
  const [newProdName, setNewProdName] = useState('')
  const [newProdDesc, setNewProdDesc] = useState('')
  const [newProdUnit, setNewProdUnit] = useState('kg')
  const [newProdPrice, setNewProdPrice] = useState('4.00')
  const [newProdBulkPrice, setNewProdBulkPrice] = useState('2.80')
  const [newProdMinBulk, setNewProdMinBulk] = useState('10')
  const [newProdStock, setNewProdStock] = useState('30')
  const [newProdImage, setNewProdImage] = useState('')

  const [editDrafts, setEditDrafts] = useState<
    Record<string, { price: string; bulk_price: string; stock_quantity: string }>
  >({})

  // Admin: Launch Custom Group Campaign
  const [campProdId, setCampProdId] = useState('')
  const [campTargetQty, setCampTargetQty] = useState('')
  const [campTitle, setCampTitle] = useState('')

  // Legacy Week 2-7 Demand & Quotes
  const [productInput, setProductInput] = useState('')
  const [qty, setQty] = useState('3')
  const [unit, setUnit] = useState('kg')
  const [requestedFor, setRequestedFor] = useState(
    () => new Date(Date.now() + 2 * 86400 * 1000).toISOString().split('T')[0],
  )
  const [aggregation, setAggregation] = useState<DemandAggregation | null>(null)
  const [vendorQuotes, setVendorQuotes] = useState<VendorQuote[]>([])
  const [comparison, setComparison] = useState<VendorComparisonOption[]>([])
  const [selectedVendorId, setSelectedVendorId] = useState(vendors[0]?.id ?? '')
  const [proposeProduct, setProposeProduct] = useState('')
  const [priceDrafts, setPriceDrafts] = useState<Record<string, string>>({})

  const loadMarketplaceData = useCallback(async () => {
    setMarketLoading(true)
    try {
      const [cats, prods, camps, ords] = await Promise.all([
        fetchGroceryCategories(accessToken),
        fetchGroceryProducts(accessToken, { include_inactive: isAdmin }),
        fetchGroupCampaigns(accessToken),
        fetchMarketplaceOrders(accessToken),
      ])
      setCategories(cats)
      setProducts(prods)
      setCampaigns(camps)
      setOrders(ords)
      if (!newProdCatId && cats[0]) setNewProdCatId(cats[0].id)
      if (!campProdId && prods[0]) setCampProdId(prods[0].id)

      const drafts: Record<string, { price: string; bulk_price: string; stock_quantity: string }> = {}
      for (const p of prods) {
        drafts[p.id] = {
          price: String(p.price),
          bulk_price: String(p.bulk_price),
          stock_quantity: String(p.stock_quantity),
        }
      }
      setEditDrafts(drafts)

      if (isResident) {
        const currentCart = await fetchShoppingCart(accessToken)
        setCart(currentCart)
      }
    } catch (err) {
      const msg =
        err instanceof ApiClientError ? err.message : 'Unable to load grocery marketplace data.'
      setBanner({ kind: 'error', text: msg })
    } finally {
      setMarketLoading(false)
    }
  }, [accessToken, isAdmin, isResident, newProdCatId, campProdId])

  async function refreshLegacyDemand() {
    try {
      const targetVendor = selectedVendorId || vendors[0]?.id
      const [agg, qts] = await Promise.all([
        fetchDemandAggregation(accessToken),
        targetVendor ? fetchVendorQuotes(accessToken, targetVendor) : Promise.resolve([]),
      ])
      setAggregation(agg)
      setVendorQuotes(qts)
    } catch {
      // ignore if user role cannot query
    }
  }

  useEffect(() => {
    void loadMarketplaceData()
    void refreshLegacyDemand()
  }, [loadMarketplaceData])

  useEffect(() => {
    if (!selectedVendorId && vendors[0]?.id) {
      setSelectedVendorId(vendors[0].id)
    }
  }, [vendors, selectedVendorId])

  const filteredProducts = products.filter((p) => {
    if (selectedCategoryId && p.category_id !== selectedCategoryId) return false
    if (searchQuery.trim()) {
      const q = searchQuery.trim().toLowerCase()
      return (
        p.name.toLowerCase().includes(q) ||
        p.description.toLowerCase().includes(q) ||
        (p.category_name ?? '').toLowerCase().includes(q)
      )
    }
    return true
  })

  async function handleAddCart(product: GroceryProduct) {
    setBusyKey(`cart-${product.id}`)
    setBanner(null)
    try {
      const updated = await addCartItem(accessToken, product.id, 1)
      setCart(updated)
      setBanner({ kind: 'success', text: `Added 1 ${product.unit} ${product.name} to cart.` })
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'Failed to add to cart.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleUpdateCartQty(productId: string, nextQty: number) {
    setBusyKey(`cart-${productId}`)
    setBanner(null)
    try {
      const updated =
        nextQty <= 0
          ? await removeCartItem(accessToken, productId)
          : await updateCartItemQty(accessToken, productId, nextQty)
      setCart(updated)
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'Failed to update cart quantity.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleCheckout(e: FormEvent) {
    e.preventDefault()
    setBusyKey('checkout')
    setBanner(null)
    try {
      const order = await checkoutMarketplaceOrder(accessToken, {
        fulfillment_type: fulfillmentType,
        apartment_id: selectedAptId || undefined,
        notes: orderNotes.trim() || undefined,
      })
      setOrderNotes('')
      setBanner({
        kind: 'success',
        text: `Order ${order.order_reference} confirmed ($${order.total_price.toFixed(2)}).`,
      })
      await loadMarketplaceData()
      onRefresh()
      setSection('orders')
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'Checkout failed.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleOrderStatus(orderId: string, status: MarketplaceOrderStatus) {
    setBusyKey(`ord-${orderId}`)
    setBanner(null)
    try {
      const updated = await updateMarketplaceOrderStatus(accessToken, orderId, status)
      setOrders((prev) => prev.map((o) => (o.id === updated.id ? updated : o)))
      setBanner({
        kind: 'success',
        text: `Order ${updated.order_reference} updated to ${updated.status.replace(/_/g, ' ')}.`,
      })
      if (status === 'cancelled') await loadMarketplaceData()
      onRefresh()
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'Failed to update order status.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleRunAiAnalysis(createCampaigns: boolean) {
    setBusyKey(createCampaigns ? 'ai-publish' : 'ai-analyze')
    setBanner(null)
    try {
      const res = await runAiGroceryAnalysis(accessToken, createCampaigns)
      setAiAnalysis(res)
      if (createCampaigns) {
        await loadMarketplaceData()
        onRefresh()
      }
      setBanner({
        kind: 'success',
        text: createCampaigns
          ? `AI analyzed demand and created ${res.created_campaign_ids.length} group campaign(s).`
          : `AI Demand Analysis complete (${res.llm_mode} mode).`,
      })
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'AI demand analysis failed.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleJoinCampaign(campaign: GroupCampaign) {
    const qtyVal = Number(joinQtyMap[campaign.id] || '2')
    if (!Number.isFinite(qtyVal) || qtyVal <= 0) {
      setBanner({ kind: 'error', text: 'Enter a positive quantity to join the group buy.' })
      return
    }
    setBusyKey(`join-${campaign.id}`)
    setBanner(null)
    try {
      const updated = await joinGroupCampaign(accessToken, campaign.id, qtyVal)
      setCampaigns((prev) => prev.map((c) => (c.id === updated.id ? updated : c)))
      setBanner({
        kind: 'success',
        text:
          updated.status === 'target_reached'
            ? `${updated.campaign_reference} reached its bulk target! Residents & admins notified.`
            : `Joined ${updated.campaign_reference} (${qtyVal} ${updated.unit} @ $${updated.bulk_unit_price.toFixed(2)}).`,
      })
      onRefresh()
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'Could not join group purchase.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleApproveCampaign(campaignId: string) {
    setBusyKey(`approve-${campaignId}`)
    setBanner(null)
    try {
      const updated = await approveGroupCampaign(accessToken, campaignId)
      setCampaigns((prev) => prev.map((c) => (c.id === updated.id ? updated : c)))
      setBanner({
        kind: 'success',
        text: `Bulk purchase ${updated.campaign_reference} approved by admin.`,
      })
      onRefresh()
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'Approval failed.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleCampaignStatus(campaignId: string, nextStatus: CampaignStatus) {
    setBusyKey(`cstatus-${campaignId}`)
    setBanner(null)
    try {
      const updated = await updateGroupCampaignStatus(accessToken, campaignId, nextStatus)
      setCampaigns((prev) => prev.map((c) => (c.id === updated.id ? updated : c)))
      setBanner({
        kind: 'success',
        text: `Campaign ${updated.campaign_reference} marked ${updated.status.replace(/_/g, ' ')}.`,
      })
      onRefresh()
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'Failed to update campaign status.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleCreateCampaign(e: FormEvent) {
    e.preventDefault()
    if (!campProdId) return
    setBusyKey('create-camp')
    setBanner(null)
    try {
      const created = await createGroupCampaign(accessToken, {
        product_id: campProdId,
        title: campTitle.trim() || undefined,
        target_quantity: campTargetQty ? Number(campTargetQty) : undefined,
        expires_in_hours: 48,
      })
      setCampaigns((prev) => [created, ...prev])
      setCampTitle('')
      setCampTargetQty('')
      setBanner({
        kind: 'success',
        text: `Launched ${created.campaign_reference}. Residents notified.`,
      })
      onRefresh()
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'Failed to create group campaign.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleCreateProduct(e: FormEvent) {
    e.preventDefault()
    setBusyKey('create-prod')
    setBanner(null)
    try {
      await createGroceryProduct(accessToken, {
        category_id: newProdCatId,
        name: newProdName.trim(),
        description: newProdDesc.trim(),
        unit: newProdUnit.trim() || 'kg',
        price: Number(newProdPrice),
        bulk_price: Number(newProdBulkPrice),
        min_bulk_quantity: Number(newProdMinBulk),
        stock_quantity: Number(newProdStock),
        image_url: newProdImage.trim() || undefined,
      })
      setNewProdName('')
      setNewProdDesc('')
      setNewProdImage('')
      setBanner({ kind: 'success', text: 'Added new grocery product & inventory.' })
      await loadMarketplaceData()
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'Failed to create product.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleSaveProductEdit(productId: string) {
    const draft = editDrafts[productId]
    if (!draft) return
    setBusyKey(`edit-${productId}`)
    setBanner(null)
    try {
      await updateGroceryProduct(accessToken, productId, {
        price: Number(draft.price),
        bulk_price: Number(draft.bulk_price),
        stock_quantity: Number(draft.stock_quantity),
      })
      setBanner({ kind: 'success', text: 'Updated product price & inventory stock.' })
      await loadMarketplaceData()
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'Update failed.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  // Legacy handlers
  async function handleSubmitDemandRequest(e: FormEvent) {
    e.preventDefault()
    setBusyKey('submit-req')
    setBanner(null)
    try {
      await submitGroceryRequest(accessToken, {
        product: productInput.trim(),
        quantity: Number(qty),
        unit: unit.trim(),
        requested_for: requestedFor,
        apartment_id: user.apartments[0]?.id,
      })
      setProductInput('')
      setBanner({ kind: 'success', text: 'Grocery demand request logged for AI aggregation.' })
      onRefresh()
      void refreshLegacyDemand()
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'Failed to submit grocery request.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleCompare(product?: string) {
    setBusyKey('compare')
    try {
      const res = await compareVendors(accessToken, product)
      setComparison(res)
    } finally {
      setBusyKey(null)
    }
  }

  async function handlePropose(e: FormEvent) {
    e.preventDefault()
    if (!selectedVendorId || !proposeProduct.trim()) return
    setBusyKey('propose')
    try {
      await proposeGroupOrder(accessToken, {
        vendor_id: selectedVendorId,
        product: proposeProduct.trim(),
        requested_for: requestedFor,
      })
      setProposeProduct('')
      setBanner({
        kind: 'success',
        text: 'Group order proposal sent. Resident confirmations required.',
      })
      onRefresh()
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'Could not propose group order.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleDecision(orderId: string, decision: 'approved' | 'rejected') {
    setBusyKey(`decide-${orderId}`)
    try {
      await decideGroupOrder(accessToken, orderId, decision)
      onRefresh()
    } finally {
      setBusyKey(null)
    }
  }

  async function handleOrderStatusLegacy(orderId: string, status: string) {
    setBusyKey(`legacy-st-${orderId}`)
    try {
      await updateGroupOrderStatus(accessToken, orderId, status)
      onRefresh()
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof ApiClientError ? err.message : 'Order status update failed.',
      })
    } finally {
      setBusyKey(null)
    }
  }

  async function handleAdjustPrice(orderId: string, currentTotal: number) {
    const newTotal = Number(priceDrafts[orderId] ?? currentTotal)
    setBusyKey(`price-${orderId}`)
    try {
      await adjustGroupOrderPrice(accessToken, orderId, newTotal)
      onRefresh()
    } finally {
      setBusyKey(null)
    }
  }

  return (
    <div className="space-y-6">
      {isResident && user.apartments.length === 0 && onUserUpdated && (
        <LinkApartmentCard
          accessToken={accessToken}
          onLinked={onUserUpdated}
          compact
        />
      )}

      {/* Header & Metrics Bar */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-600 text-white">
                <ShoppingBasket className="h-5 w-5" />
              </span>
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  Nestly AI Grocery Marketplace &amp; Group Purchasing
                </h2>
                <p className="text-xs text-slate-500">
                  Order daily essentials individually or join AI-coordinated community bulk buys.
                </p>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {isResident && (
              <button
                type="button"
                onClick={() => setSection('marketplace')}
                className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-800 border border-emerald-200"
              >
                <CartIcon className="h-3.5 w-3.5" />
                Cart ({cart.item_count}) · ${cart.total_price.toFixed(2)}
              </button>
            )}
            <button
              type="button"
              onClick={() => {
                void loadMarketplaceData()
                onRefresh()
              }}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${marketLoading || loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>
        </div>

        {/* Section Tabs */}
        <div className="mt-4 flex flex-wrap gap-1.5 border-t border-slate-100 pt-3">
          {(
            [
              { id: 'marketplace', label: 'Marketplace & Cart', icon: Store },
              { id: 'group_buy', label: `AI Group Purchasing (${campaigns.length})`, icon: Users },
              { id: 'orders', label: `Individual Orders (${orders.length})`, icon: Package },
              ...(isAdmin
                ? [{ id: 'admin_inventory' as const, label: 'Admin Inventory', icon: Scale }]
                : []),
              { id: 'legacy_demand', label: 'Demand & Vendor Quotes', icon: Truck },
            ] as const
          ).map((tab) => {
            const Icon = tab.icon
            const active = section === tab.id
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setSection(tab.id)}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-medium transition ${
                  active
                    ? 'bg-slate-900 text-white shadow-xs'
                    : 'bg-slate-50 text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {tab.label}
              </button>
            )
          })}
        </div>
      </div>

      {banner && (
        <div
          className={`flex items-center gap-2 rounded-xl border px-4 py-3 text-xs font-medium ${
            banner.kind === 'success'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-rose-200 bg-rose-50 text-rose-800'
          }`}
        >
          {banner.kind === 'success' ? (
            <CheckCircle2 className="h-4 w-4 shrink-0" />
          ) : (
            <AlertCircle className="h-4 w-4 shrink-0" />
          )}
          <span>{banner.text}</span>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
          {error}
        </div>
      )}

      {/* VIEW 1: MARKETPLACE & CART */}
      {section === 'marketplace' && (
        <div className={`grid gap-6 ${isResident ? 'lg:grid-cols-3' : 'lg:grid-cols-1'}`}>
          <div className={`${isResident ? 'lg:col-span-2' : ''} space-y-4`}>
            {/* Search & 7 Category Filters */}
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs space-y-3">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search fruits, dairy, bakery loaves, rice, snacks..."
                  className="w-full rounded-xl border border-slate-200 py-2 pl-9 pr-3 text-xs text-slate-800 focus:border-slate-400 focus:outline-hidden"
                />
              </div>
              <div className="flex flex-wrap gap-1.5">
                <button
                  type="button"
                  onClick={() => setSelectedCategoryId('')}
                  className={`rounded-full px-3 py-1 text-[11px] font-medium transition ${
                    selectedCategoryId === ''
                      ? 'bg-slate-900 text-white'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`}
                >
                  All Categories
                </button>
                {categories.map((cat) => (
                  <button
                    key={cat.id}
                    type="button"
                    onClick={() => setSelectedCategoryId(cat.id)}
                    className={`rounded-full px-3 py-1 text-[11px] font-medium transition ${
                      selectedCategoryId === cat.id
                        ? 'bg-slate-900 text-white'
                        : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                    }`}
                  >
                    {cat.name}
                  </button>
                ))}
              </div>
            </div>

            {/* Product Grid */}
            {marketLoading ? (
              <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-xs text-slate-500">
                Loading fresh grocery catalogue...
              </div>
            ) : filteredProducts.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-xs text-slate-500">
                No grocery products match your filter. Admins can add items in Admin Inventory.
              </div>
            ) : (
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {filteredProducts.map((product) => {
                  const inCart = cart.items.find((i) => i.product_id === product.id)
                  const outOfStock = product.stock_quantity <= 0
                  const savings =
                    product.price > 0
                      ? Math.round(((product.price - product.bulk_price) / product.price) * 100)
                      : 0

                  return (
                    <div
                      key={product.id}
                      className="flex flex-col justify-between overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs transition hover:border-slate-300"
                    >
                      <div>
                        <div className="relative h-36 w-full bg-slate-100">
                          {product.image_url ? (
                            <img
                              src={product.image_url}
                              alt={product.name}
                              className="h-full w-full object-cover"
                            />
                          ) : (
                            <div className="flex h-full items-center justify-center text-slate-400">
                              <ShoppingBasket className="h-8 w-8" />
                            </div>
                          )}
                          {product.category_name && (
                            <span className="absolute left-2.5 top-2.5 rounded-full bg-white/95 px-2 py-0.5 text-[10px] font-semibold text-slate-700 shadow-xs">
                              {product.category_name}
                            </span>
                          )}
                          {savings > 0 && (
                            <span className="absolute right-2.5 top-2.5 rounded-full bg-emerald-600 px-2 py-0.5 text-[10px] font-semibold text-white">
                              Bulk -{savings}%
                            </span>
                          )}
                        </div>

                        <div className="p-4">
                          <h3 className="text-sm font-semibold text-slate-900">{product.name}</h3>
                          <p className="mt-1 line-clamp-2 text-[11px] text-slate-500">
                            {product.description || 'Fresh community grocery essential.'}
                          </p>
                          <div className="mt-3 flex items-baseline justify-between">
                            <div>
                              <span className="text-base font-bold text-slate-900">
                                ${product.price.toFixed(2)}
                              </span>
                              <span className="ml-1 text-[11px] text-slate-500">
                                / {product.unit}
                              </span>
                            </div>
                            <span
                              className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                                outOfStock
                                  ? 'bg-rose-50 text-rose-700'
                                  : product.stock_quantity <= 5
                                    ? 'bg-amber-50 text-amber-700'
                                    : 'bg-emerald-50 text-emerald-700'
                              }`}
                            >
                              {outOfStock
                                ? 'Out of stock'
                                : `${product.stock_quantity} ${product.unit} left`}
                            </span>
                          </div>
                          <p className="mt-1 text-[11px] text-indigo-700">
                            Group rate: ${product.bulk_price.toFixed(2)}/{product.unit} (min{' '}
                            {product.min_bulk_quantity})
                          </p>
                        </div>
                      </div>

                      {isResident && (
                        <div className="border-t border-slate-100 px-4 py-3">
                          {inCart ? (
                            <div className="flex items-center justify-between rounded-xl bg-slate-900 px-2 py-1.5 text-white">
                              <button
                                type="button"
                                disabled={busyKey === `cart-${product.id}`}
                                onClick={() =>
                                  void handleUpdateCartQty(product.id, inCart.quantity - 1)
                                }
                                className="rounded-lg p-1 hover:bg-slate-800"
                                aria-label="Decrease quantity"
                              >
                                <Minus className="h-3.5 w-3.5" />
                              </button>
                              <span className="text-xs font-semibold">
                                {inCart.quantity} {product.unit}
                              </span>
                              <button
                                type="button"
                                disabled={
                                  busyKey === `cart-${product.id}` ||
                                  inCart.quantity >= product.stock_quantity
                                }
                                onClick={() =>
                                  void handleUpdateCartQty(product.id, inCart.quantity + 1)
                                }
                                className="rounded-lg p-1 hover:bg-slate-800 disabled:opacity-40"
                                aria-label="Increase quantity"
                              >
                                <Plus className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          ) : (
                            <button
                              type="button"
                              disabled={outOfStock || busyKey === `cart-${product.id}`}
                              onClick={() => void handleAddCart(product)}
                              className="flex w-full items-center justify-center gap-1.5 rounded-xl bg-slate-900 py-2 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-40"
                            >
                              <Plus className="h-3.5 w-3.5" />
                              Add to Cart
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            )}
          </div>

          {/* Sticky Shopping Cart & Checkout */}
          {isResident && (
            <div className="h-fit rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:sticky lg:top-20">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                  <CartIcon className="h-4 w-4 text-emerald-600" />
                  Shopping Cart ({cart.item_count})
                </h3>
                <span className="text-[11px] text-slate-500">Free delivery $25+</span>
              </div>

              {cart.items.length === 0 ? (
                <div className="py-10 text-center text-xs text-slate-400">
                  Your cart is empty. Add fresh essentials from the marketplace.
                </div>
              ) : (
                <form onSubmit={(e) => void handleCheckout(e)} className="mt-4 space-y-4">
                  <div className="max-h-64 space-y-2.5 overflow-y-auto pr-1">
                    {cart.items.map((item) => (
                      <div
                        key={item.id}
                        className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50 p-2.5 text-xs"
                      >
                        <div className="min-w-0 flex-1">
                          <p className="truncate font-semibold text-slate-800">
                            {item.product_name}
                          </p>
                          <p className="text-[11px] text-slate-500">
                            ${item.unit_price.toFixed(2)} / {item.unit}
                          </p>
                        </div>
                        <div className="flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() =>
                              void handleUpdateCartQty(item.product_id, item.quantity - 1)
                            }
                            className="rounded-md border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-100"
                          >
                            <Minus className="h-3 w-3" />
                          </button>
                          <span className="w-7 text-center font-semibold">{item.quantity}</span>
                          <button
                            type="button"
                            disabled={item.quantity >= item.stock_quantity}
                            onClick={() =>
                              void handleUpdateCartQty(item.product_id, item.quantity + 1)
                            }
                            className="rounded-md border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-40"
                          >
                            <Plus className="h-3 w-3" />
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleUpdateCartQty(item.product_id, 0)}
                            className="ml-1 rounded-md p-1 text-rose-500 hover:bg-rose-50"
                            aria-label="Remove item"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                        <span className="w-14 text-right font-semibold text-slate-900">
                          ${item.line_total.toFixed(2)}
                        </span>
                      </div>
                    ))}
                  </div>

                  {/* Fulfillment Toggle */}
                  <div className="grid grid-cols-2 gap-2">
                    {(
                      [
                        { val: 'delivery', label: 'Doorstep Delivery' },
                        { val: 'collection', label: 'Lobby Collection' },
                      ] as const
                    ).map((opt) => (
                      <button
                        key={opt.val}
                        type="button"
                        onClick={() => setFulfillmentType(opt.val)}
                        className={`rounded-xl border px-3 py-2 text-[11px] font-medium transition ${
                          fulfillmentType === opt.val
                            ? 'border-slate-900 bg-slate-900 text-white'
                            : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                        }`}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>

                  {user.apartments.length > 1 && (
                    <select
                      value={selectedAptId}
                      onChange={(e) => setSelectedAptId(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-800"
                    >
                      {user.apartments.map((apt) => (
                        <option key={apt.id} value={apt.id}>
                          Block {apt.block} · Unit {apt.unit_number}
                        </option>
                      ))}
                    </select>
                  )}

                  <input
                    value={orderNotes}
                    onChange={(e) => setOrderNotes(e.target.value)}
                    placeholder="Delivery / collection note (optional)"
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-800"
                  />

                  <div className="space-y-1.5 rounded-xl bg-slate-50 p-3 text-xs">
                    <div className="flex justify-between text-slate-600">
                      <span>Subtotal</span>
                      <span>${cart.subtotal.toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between text-slate-600">
                      <span>Delivery fee</span>
                      <span>
                        {fulfillmentType === 'collection' || cart.delivery_charge === 0
                          ? '$0.00 (Free)'
                          : `$${cart.delivery_charge.toFixed(2)}`}
                      </span>
                    </div>
                    <div className="flex justify-between border-t border-slate-200 pt-1.5 text-sm font-bold text-slate-900">
                      <span>Total</span>
                      <span>
                        $
                        {(
                          cart.subtotal +
                          (fulfillmentType === 'delivery' ? cart.delivery_charge : 0)
                        ).toFixed(2)}
                      </span>
                    </div>
                  </div>

                  <button
                    type="submit"
                    disabled={busyKey === 'checkout' || (isResident && user.apartments.length === 0)}
                    className="w-full rounded-xl bg-emerald-600 py-2.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                  >
                    {busyKey === 'checkout' ? 'Confirming Order...' : 'Confirm Individual Order'}
                  </button>
                </form>
              )}
            </div>
          )}
        </div>
      )}

      {/* VIEW 2: AI GROUP PURCHASING */}
      {section === 'group_buy' && (
        <div className="space-y-6">
          {/* AI Grocery Agent Demand Analyzer */}
          <div className="rounded-2xl border border-indigo-200 bg-linear-to-br from-indigo-50 via-white to-emerald-50 p-5 shadow-xs">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="max-w-2xl">
                <div className="flex items-center gap-2 text-indigo-800">
                  <Bot className="h-5 w-5" />
                  <h3 className="text-sm font-semibold">
                    AI Grocery Demand Analyzer &amp; Bulk Coordinator
                  </h3>
                  <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-semibold text-indigo-700">
                    Tool-Calling Agent
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-600">
                  Analyzes real resident requests &amp; order history across the community to pool
                  shared demand and unlock wholesale savings. Admin approval is always required
                  before placing supplier orders.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busyKey === 'ai-analyze'}
                  onClick={() => void handleRunAiAnalysis(false)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  {busyKey === 'ai-analyze' ? 'Analyzing DB Demand...' : 'Run AI Demand Analysis'}
                </button>
                {isAdmin && (
                  <button
                    type="button"
                    disabled={busyKey === 'ai-publish'}
                    onClick={() => void handleRunAiAnalysis(true)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                  >
                    {busyKey === 'ai-publish' ? 'Publishing...' : 'Auto-Launch Bulk Campaigns'}
                  </button>
                )}
              </div>
            </div>

            {aiAnalysis && (
              <div className="mt-4 space-y-3 border-t border-indigo-100 pt-4">
                <div className="rounded-xl border border-indigo-100 bg-white p-3.5 text-xs text-slate-700">
                  <div className="mb-1 flex items-center justify-between text-[11px] font-semibold text-indigo-700">
                    <span>Agent Summary ({aiAnalysis.llm_mode})</span>
                    <span>
                      {aiAnalysis.total_open_requests} open requests ·{' '}
                      {aiAnalysis.total_historical_order_lines} historical lines analyzed
                    </span>
                  </div>
                  <p>{aiAnalysis.summary}</p>
                </div>

                {aiAnalysis.recommendations.length > 0 && (
                  <div className="grid gap-3 md:grid-cols-2">
                    {aiAnalysis.recommendations.map((rec) => (
                      <div
                        key={rec.product_id ?? rec.product_name}
                        className="rounded-xl border border-slate-200 bg-white p-3.5 text-xs"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <p className="font-semibold text-slate-900">{rec.product_name}</p>
                            <p className="text-[11px] text-slate-500">
                              {rec.unique_residents} resident(s) · {rec.combined_demand_quantity}{' '}
                              {rec.unit} combined demand
                            </p>
                          </div>
                          <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-800">
                            Save {rec.estimated_savings_pct}%
                          </span>
                        </div>
                        <p className="mt-2 text-[11px] text-slate-600">{rec.rationale}</p>
                        <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                          <span>
                            Bulk: ${(rec.bulk_price ?? 0).toFixed(2)}/{rec.unit} (reg $
                            {(rec.regular_price ?? 0).toFixed(2)})
                          </span>
                          <span>Min lot: {rec.min_bulk_quantity ?? '-'}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Admin Launch Campaign Form */}
          {isAdmin && (
            <form
              onSubmit={(e) => void handleCreateCampaign(e)}
              className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <h3 className="text-sm font-semibold text-slate-900">
                Launch Community Group Purchase Campaign (Admin)
              </h3>
              <div className="mt-3 grid gap-3 sm:grid-cols-4">
                <select
                  value={campProdId}
                  onChange={(e) => setCampProdId(e.target.value)}
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-800"
                >
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} (bulk ${p.bulk_price.toFixed(2)}/{p.unit})
                    </option>
                  ))}
                </select>
                <input
                  value={campTitle}
                  onChange={(e) => setCampTitle(e.target.value)}
                  placeholder="Optional custom campaign title"
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-800"
                />
                <input
                  type="number"
                  min={1}
                  step="0.5"
                  value={campTargetQty}
                  onChange={(e) => setCampTargetQty(e.target.value)}
                  placeholder="Target bulk qty (default min lot)"
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-800"
                />
                <button
                  type="submit"
                  disabled={busyKey === 'create-camp' || !campProdId}
                  className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  Launch &amp; Notify Residents
                </button>
              </div>
            </form>
          )}

          {/* Active & Historical Group Campaigns */}
          {campaigns.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-xs text-slate-500">
              No group purchase campaigns yet. Run AI Demand Analysis or ask your admin to launch
              a bulk campaign.
            </div>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {campaigns.map((camp) => {
                const myShare = camp.participants.find((p) => p.resident_id === user.id)
                const draftQty = Number(joinQtyMap[camp.id] || '2')
                const estCost = Number.isFinite(draftQty)
                  ? (draftQty * camp.bulk_unit_price).toFixed(2)
                  : '0.00'
                const canJoin =
                  isResident && (camp.status === 'open' || camp.status === 'target_reached')

                return (
                  <div
                    key={camp.id}
                    className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
                  >
                    <div className="space-y-3">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="font-mono text-[11px] font-semibold text-slate-500">
                              {camp.campaign_reference}
                            </span>
                            {camp.recommended_by_ai && (
                              <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold text-indigo-700">
                                AI Recommended
                              </span>
                            )}
                          </div>
                          <h4 className="mt-1 text-sm font-semibold text-slate-900">
                            {camp.title}
                          </h4>
                        </div>
                        <span
                          className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold capitalize ${formatStatusBadge(camp.status)}`}
                        >
                          {camp.status.replace(/_/g, ' ')}
                        </span>
                      </div>

                      {camp.ai_rationale && (
                        <p className="rounded-xl bg-slate-50 p-2.5 text-[11px] text-slate-600">
                          {camp.ai_rationale}
                        </p>
                      )}

                      <div className="grid grid-cols-3 gap-2 text-center text-xs">
                        <div className="rounded-xl bg-slate-50 p-2">
                          <p className="text-[10px] text-slate-500">Regular</p>
                          <p className="font-semibold text-slate-700 line-through">
                            ${camp.unit_price.toFixed(2)}
                          </p>
                        </div>
                        <div className="rounded-xl bg-emerald-50 p-2">
                          <p className="text-[10px] text-emerald-700">Bulk Price</p>
                          <p className="font-bold text-emerald-800">
                            ${camp.bulk_unit_price.toFixed(2)}/{camp.unit}
                          </p>
                        </div>
                        <div className="rounded-xl bg-indigo-50 p-2">
                          <p className="text-[10px] text-indigo-700">Neighbors</p>
                          <p className="font-bold text-indigo-800">{camp.participants.length}</p>
                        </div>
                      </div>

                      {/* Progress Bar */}
                      <div>
                        <div className="mb-1 flex justify-between text-[11px] font-medium text-slate-600">
                          <span>
                            {camp.current_quantity} / {camp.target_quantity} {camp.unit} pledged
                          </span>
                          <span>{camp.progress_percent}%</span>
                        </div>
                        <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                          <div
                            className={`h-full rounded-full transition-all ${
                              camp.progress_percent >= 100 ? 'bg-emerald-600' : 'bg-indigo-600'
                            }`}
                            style={{ width: `${Math.min(100, camp.progress_percent)}%` }}
                          />
                        </div>
                      </div>

                      {myShare && (
                        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-[11px] text-emerald-800">
                          Your pledge: <strong>{myShare.quantity} {camp.unit}</strong> · Estimated
                          cost: <strong>${myShare.estimated_cost.toFixed(2)}</strong>
                        </div>
                      )}
                    </div>

                    {/* Controls */}
                    <div className="mt-4 border-t border-slate-100 pt-3">
                      {canJoin && (
                        <div className="flex flex-wrap items-center gap-2">
                          <input
                            type="number"
                            min="0.5"
                            step="0.5"
                            value={joinQtyMap[camp.id] ?? (myShare ? String(myShare.quantity) : '2')}
                            onChange={(e) =>
                              setJoinQtyMap((prev) => ({ ...prev, [camp.id]: e.target.value }))
                            }
                            className="w-20 rounded-xl border border-slate-200 px-2.5 py-1.5 text-xs"
                          />
                          <span className="text-[11px] text-slate-500">
                            {camp.unit} · Est. ${estCost}
                          </span>
                          <button
                            type="button"
                            disabled={busyKey === `join-${camp.id}`}
                            onClick={() => void handleJoinCampaign(camp)}
                            className="ml-auto rounded-xl bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                          >
                            {myShare ? 'Update Share' : 'Join Group Buy'}
                          </button>
                        </div>
                      )}

                      {isAdmin && (
                        <div className="flex flex-wrap items-center gap-2">
                          {(camp.status === 'open' || camp.status === 'target_reached') &&
                            camp.current_quantity > 0 && (
                              <button
                                type="button"
                                disabled={busyKey === `approve-${camp.id}`}
                                onClick={() => void handleApproveCampaign(camp.id)}
                                className="rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                              >
                                Approve Bulk Purchase
                              </button>
                            )}
                          {camp.status === 'admin_approved' && (
                            <button
                              type="button"
                              disabled={busyKey === `cstatus-${camp.id}`}
                              onClick={() => void handleCampaignStatus(camp.id, 'ordered')}
                              className="rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                            >
                              Mark Supplier Ordered
                            </button>
                          )}
                          {camp.status === 'ordered' && (
                            <button
                              type="button"
                              disabled={busyKey === `cstatus-${camp.id}`}
                              onClick={() => void handleCampaignStatus(camp.id, 'delivered')}
                              className="rounded-xl bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white"
                            >
                              Mark Delivered
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}

      {/* VIEW 3: INDIVIDUAL ORDERS */}
      {section === 'orders' && (
        <div className="space-y-4">
          {orders.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-xs text-slate-500">
              No individual grocery orders yet. Add products to your shopping cart to place an
              order.
            </div>
          ) : (
            orders.map((order) => {
              const currentStepIdx = ORDER_STEPS.findIndex((s) => s.key === order.status)
              const nextStatus = NEXT_ORDER_STATUS[order.status]
              return (
                <div
                  key={order.id}
                  className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold text-slate-900">
                          {order.order_reference}
                        </span>
                        <span
                          className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold capitalize ${formatStatusBadge(order.status)}`}
                        >
                          {order.status.replace(/_/g, ' ')}
                        </span>
                        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium capitalize text-slate-600">
                          {order.fulfillment_type}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-500">
                        {order.apartment_label ? `${order.apartment_label} · ` : ''}
                        Placed {new Date(order.created_at).toLocaleString()}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="text-base font-bold text-slate-900">
                        ${order.total_price.toFixed(2)}
                      </p>
                      <p className="text-[11px] text-slate-500">
                        Subtotal ${order.subtotal.toFixed(2)} · Delivery $
                        {order.delivery_charge.toFixed(2)}
                      </p>
                    </div>
                  </div>

                  {/* Stepper */}
                  {order.status !== 'cancelled' && (
                    <div className="grid grid-cols-5 gap-1.5">
                      {ORDER_STEPS.map((step, idx) => {
                        const reached = idx <= currentStepIdx
                        return (
                          <div key={step.key} className="space-y-1">
                            <div
                              className={`h-1.5 rounded-full ${
                                reached ? 'bg-emerald-600' : 'bg-slate-200'
                              }`}
                            />
                            <p
                              className={`text-[10px] font-medium ${
                                reached ? 'text-emerald-700' : 'text-slate-400'
                              }`}
                            >
                              {step.label}
                            </p>
                          </div>
                        )
                      })}
                    </div>
                  )}

                  {/* Order Line Items */}
                  <div className="rounded-xl bg-slate-50 p-3 space-y-1 text-xs">
                    {order.items.map((it) => (
                      <div key={it.id} className="flex justify-between text-slate-700">
                        <span>
                          {it.quantity} {it.unit} × {it.product_name}
                        </span>
                        <span className="font-medium">${it.line_total.toFixed(2)}</span>
                      </div>
                    ))}
                  </div>

                  <div className="flex flex-wrap gap-2">
                    {isResident && order.status === 'order_placed' && (
                      <button
                        type="button"
                        disabled={busyKey === `ord-${order.id}`}
                        onClick={() => void handleOrderStatus(order.id, 'cancelled')}
                        className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-100"
                      >
                        Cancel Order
                      </button>
                    )}
                    {isAdmin && nextStatus && (
                      <button
                        type="button"
                        disabled={busyKey === `ord-${order.id}`}
                        onClick={() => void handleOrderStatus(order.id, nextStatus)}
                        className="rounded-xl bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                      >
                        Advance to {nextStatus.replace(/_/g, ' ')}
                      </button>
                    )}
                  </div>
                </div>
              )
            })
          )}
        </div>
      )}

      {/* VIEW 4: ADMIN INVENTORY & PRODUCT MANAGEMENT */}
      {section === 'admin_inventory' && isAdmin && (
        <div className="space-y-6">
          <form
            onSubmit={(e) => void handleCreateProduct(e)}
            className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3"
          >
            <h3 className="text-sm font-semibold text-slate-900">Add New Grocery Product</h3>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <select
                value={newProdCatId}
                onChange={(e) => setNewProdCatId(e.target.value)}
                required
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              >
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
              <input
                value={newProdName}
                onChange={(e) => setNewProdName(e.target.value)}
                required
                placeholder="Product name"
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <input
                value={newProdUnit}
                onChange={(e) => setNewProdUnit(e.target.value)}
                required
                placeholder="Unit (kg, liter, loaf)"
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <input
                value={newProdImage}
                onChange={(e) => setNewProdImage(e.target.value)}
                placeholder="Image URL (optional)"
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <input
                type="number"
                step="0.01"
                min="0"
                value={newProdPrice}
                onChange={(e) => setNewProdPrice(e.target.value)}
                required
                placeholder="Price"
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <input
                type="number"
                step="0.01"
                min="0"
                value={newProdBulkPrice}
                onChange={(e) => setNewProdBulkPrice(e.target.value)}
                required
                placeholder="Bulk Price"
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <input
                type="number"
                step="0.5"
                min="1"
                value={newProdMinBulk}
                onChange={(e) => setNewProdMinBulk(e.target.value)}
                required
                placeholder="Min Bulk Qty"
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <input
                type="number"
                step="0.5"
                min="0"
                value={newProdStock}
                onChange={(e) => setNewProdStock(e.target.value)}
                required
                placeholder="Initial Stock"
                className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
            </div>
            <div className="flex flex-wrap gap-3">
              <input
                value={newProdDesc}
                onChange={(e) => setNewProdDesc(e.target.value)}
                placeholder="Product description"
                className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-xs"
              />
              <button
                type="submit"
                disabled={busyKey === 'create-prod'}
                className="rounded-xl bg-slate-900 px-5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
              >
                Add Product
              </button>
            </div>
          </form>

          <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-xs">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold text-slate-600">
                <tr>
                  <th className="px-4 py-3">Product</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Price ($)</th>
                  <th className="px-4 py-3">Bulk Price ($)</th>
                  <th className="px-4 py-3">Stock</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {products.map((p) => {
                  const d = editDrafts[p.id] ?? {
                    price: String(p.price),
                    bulk_price: String(p.bulk_price),
                    stock_quantity: String(p.stock_quantity),
                  }
                  return (
                    <tr key={p.id}>
                      <td className="px-4 py-3 font-medium text-slate-900">
                        {p.name} <span className="text-slate-400">/{p.unit}</span>
                      </td>
                      <td className="px-4 py-3 text-slate-600">{p.category_name}</td>
                      <td className="px-4 py-3">
                        <input
                          type="number"
                          step="0.05"
                          value={d.price}
                          onChange={(e) =>
                            setEditDrafts((prev) => ({
                              ...prev,
                              [p.id]: { ...d, price: e.target.value },
                            }))
                          }
                          className="w-20 rounded-lg border border-slate-200 px-2 py-1 text-xs"
                        />
                      </td>
                      <td className="px-4 py-3">
                        <input
                          type="number"
                          step="0.05"
                          value={d.bulk_price}
                          onChange={(e) =>
                            setEditDrafts((prev) => ({
                              ...prev,
                              [p.id]: { ...d, bulk_price: e.target.value },
                            }))
                          }
                          className="w-20 rounded-lg border border-slate-200 px-2 py-1 text-xs"
                        />
                      </td>
                      <td className="px-4 py-3">
                        <input
                          type="number"
                          step="1"
                          value={d.stock_quantity}
                          onChange={(e) =>
                            setEditDrafts((prev) => ({
                              ...prev,
                              [p.id]: { ...d, stock_quantity: e.target.value },
                            }))
                          }
                          className="w-20 rounded-lg border border-slate-200 px-2 py-1 text-xs"
                        />
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          type="button"
                          disabled={busyKey === `edit-${p.id}`}
                          onClick={() => void handleSaveProductEdit(p.id)}
                          className="rounded-lg bg-slate-900 px-3 py-1 text-[11px] font-semibold text-white hover:bg-slate-800"
                        >
                          Save
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* VIEW 5: LEGACY DEMAND REQUESTS & VENDOR QUOTES */}
      {section === 'legacy_demand' && (
        <div className="space-y-6">
          {isResident && (
            <form
              onSubmit={(e) => void handleSubmitDemandRequest(e)}
              className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3"
            >
              <h3 className="text-sm font-semibold text-slate-900">
                Submit Custom Grocery Need for Community Aggregation
              </h3>
              <div className="grid gap-3 sm:grid-cols-4">
                <input
                  value={productInput}
                  onChange={(e) => setProductInput(e.target.value)}
                  required
                  placeholder="Product name (e.g. Organic Tomatoes)"
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
                <input
                  type="number"
                  min="0.5"
                  step="0.5"
                  value={qty}
                  onChange={(e) => setQty(e.target.value)}
                  required
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
                <input
                  value={unit}
                  onChange={(e) => setUnit(e.target.value)}
                  required
                  placeholder="Unit (kg, liter)"
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
                <input
                  type="date"
                  value={requestedFor}
                  onChange={(e) => setRequestedFor(e.target.value)}
                  required
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>
              <button
                type="submit"
                disabled={busyKey === 'submit-req'}
                className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
              >
                Submit Demand Request
              </button>
            </form>
          )}

          {aggregation && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">
                  Open Demand Buckets ({requests.length} requests)
                </h3>
                <button
                  type="button"
                  onClick={() => void handleCompare()}
                  className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  Compare Vendor Quotes ({vendorQuotes.length})
                </button>
              </div>

              {aggregation.unit_mismatches.length > 0 && (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                  <AlertTriangle className="mr-1 inline h-4 w-4" />
                  {aggregation.unit_mismatches.join(' · ')}
                </div>
              )}

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {aggregation.items.map((item) => (
                  <div
                    key={`${item.product}-${item.normalized_unit}`}
                    className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs"
                  >
                    <p className="font-semibold text-slate-900">{item.product}</p>
                    <p className="text-slate-600">
                      Total: {item.total_quantity} {item.normalized_unit} ({item.request_count}{' '}
                      requests)
                    </p>
                  </div>
                ))}
              </div>

              {comparison.length > 0 && (
                <div className="grid gap-3 pt-2 sm:grid-cols-2">
                  {comparison.map((opt) => (
                    <div
                      key={`${opt.vendor_id}-${opt.product}`}
                      className="flex items-center justify-between rounded-xl border border-slate-200 p-3 text-xs"
                    >
                      <div>
                        <p className="font-semibold text-slate-900">{opt.vendor_name}</p>
                        <p className="text-slate-500">
                          {opt.product} · {opt.source_type}
                        </p>
                      </div>
                      <span className="font-bold text-emerald-700">
                        ${opt.unit_price.toFixed(2)}/{opt.unit}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {isAdmin && (
            <form
              onSubmit={(e) => void handlePropose(e)}
              className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3"
            >
              <h3 className="text-sm font-semibold text-slate-900">
                Create Vendor Group Order Proposal
              </h3>
              <div className="grid gap-3 sm:grid-cols-3">
                <select
                  value={selectedVendorId}
                  onChange={(e) => setSelectedVendorId(e.target.value)}
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                >
                  {vendors.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.name}
                    </option>
                  ))}
                </select>
                <input
                  value={proposeProduct}
                  onChange={(e) => setProposeProduct(e.target.value)}
                  placeholder="Product (e.g. Organic Tomatoes)"
                  required
                  className="rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
                <button
                  type="submit"
                  disabled={busyKey === 'propose'}
                  className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white"
                >
                  Propose Vendor Group Order
                </button>
              </div>
            </form>
          )}

          {groupOrders.length > 0 && (
            <div className="space-y-3">
              {groupOrders.map((order) => (
                <div
                  key={order.id}
                  className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs text-xs space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">
                      {order.vendor_name ?? order.vendor_id} · ${order.total_estimate.toFixed(2)}
                    </span>
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium">
                      {order.order_status}
                    </span>
                  </div>
                  {isResident && (
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => void handleDecision(order.id, 'approved')}
                        className="rounded-lg bg-emerald-600 px-3 py-1 text-white"
                      >
                        Approve Share
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleDecision(order.id, 'rejected')}
                        className="rounded-lg border border-rose-200 px-3 py-1 text-rose-700"
                      >
                        Reject
                      </button>
                    </div>
                  )}
                  {isAdmin && (
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        type="number"
                        step="0.5"
                        value={priceDrafts[order.id] ?? String(order.total_estimate)}
                        onChange={(e) =>
                          setPriceDrafts((prev) => ({ ...prev, [order.id]: e.target.value }))
                        }
                        className="w-24 rounded-lg border border-slate-200 px-2 py-1"
                      />
                      <button
                        type="button"
                        onClick={() => void handleAdjustPrice(order.id, order.total_estimate)}
                        className="rounded-lg border border-slate-200 px-2.5 py-1"
                      >
                        Update Price
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleOrderStatusLegacy(order.id, 'ordered')}
                        className="rounded-lg bg-slate-900 px-3 py-1 text-white"
                      >
                        Place Order
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
