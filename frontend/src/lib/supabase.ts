import { createClient, type SupabaseClient } from '@supabase/supabase-js'
import type { UserRole } from '../types/nestly'

const supabaseUrl = (import.meta.env.VITE_SUPABASE_URL as string | undefined)?.trim() ?? ''
const supabaseAnonKey = (import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined)?.trim() ?? ''
const configuredRedirectUrl =
  (import.meta.env.VITE_AUTH_REDIRECT_URL as string | undefined)?.trim() ?? ''

export const isSupabaseConfigured =
  Boolean(supabaseUrl) &&
  Boolean(supabaseAnonKey) &&
  !supabaseUrl.includes('your-project-ref') &&
  !supabaseAnonKey.includes('your-supabase-anon-key')

export const supabase: SupabaseClient | null = isSupabaseConfigured
  ? createClient(supabaseUrl, supabaseAnonKey, {
      auth: {
        flowType: 'pkce',
        detectSessionInUrl: true,
        persistSession: true,
        autoRefreshToken: true,
      },
    })
  : null

const OAUTH_ENTITY_STORAGE_KEY = 'nestly_oauth_entity'
const VALID_ROLES: UserRole[] = ['resident', 'security', 'admin', 'maintenance']

export interface OAuthCallbackInfo {
  isCallbackPath: boolean
  code: string | null
  error: string | null
  errorCode: string | null
  errorDescription: string | null
}

export function getOAuthRedirectUrl(): string {
  if (configuredRedirectUrl) {
    return configuredRedirectUrl
  }
  return `${window.location.origin}/auth/callback`
}

export function savePendingOAuthEntity(role: UserRole): void {
  try {
    window.sessionStorage.setItem(OAUTH_ENTITY_STORAGE_KEY, role)
  } catch {
    // Ignore storage restrictions
  }
}

export function clearPendingOAuthEntity(): void {
  try {
    window.sessionStorage.removeItem(OAUTH_ENTITY_STORAGE_KEY)
  } catch {
    // Ignore storage restrictions
  }
}

export function consumePendingOAuthEntity(): UserRole | null {
  try {
    const raw = window.sessionStorage.getItem(OAUTH_ENTITY_STORAGE_KEY)
    window.sessionStorage.removeItem(OAUTH_ENTITY_STORAGE_KEY)
    if (raw === 'technician') {
      return 'maintenance'
    }
    if (raw && VALID_ROLES.includes(raw as UserRole)) {
      return raw as UserRole
    }
    return null
  } catch {
    return null
  }
}

export function extractOAuthCallbackInfo(href: string): OAuthCallbackInfo {
  try {
    const url = new URL(href)
    const searchParams = url.searchParams
    const rawHash = url.hash.startsWith('#') ? url.hash.slice(1) : url.hash
    const hashParams = new URLSearchParams(rawHash)

    const getParam = (key: string): string | null =>
      searchParams.get(key) ?? hashParams.get(key) ?? null

    return {
      isCallbackPath: url.pathname.replace(/\/+$/, '') === '/auth/callback',
      code: getParam('code'),
      error: getParam('error'),
      errorCode: getParam('error_code'),
      errorDescription: getParam('error_description'),
    }
  } catch {
    return {
      isCallbackPath: false,
      code: null,
      error: null,
      errorCode: null,
      errorDescription: null,
    }
  }
}

export function formatOAuthErrorMessage(info: OAuthCallbackInfo): string {
  const err = (info.error ?? '').toLowerCase()
  const code = (info.errorCode ?? '').toLowerCase()
  const desc = (info.errorDescription ?? '').replace(/\+/g, ' ').trim()
  const descLower = desc.toLowerCase()

  if (
    err === 'access_denied' ||
    descLower.includes('access_denied') ||
    descLower.includes('user denied') ||
    descLower.includes('cancelled') ||
    descLower.includes('canceled')
  ) {
    return 'Google sign-in was cancelled. You can try again or sign in with email and password.'
  }

  if (
    code === 'identity_already_exists' ||
    code === 'email_exists' ||
    descLower.includes('already exists') ||
    descLower.includes('already registered')
  ) {
    return 'An account with this email already exists and could not be linked automatically. Please sign in using your original email and password.'
  }

  if (descLower.includes('provider is not enabled') || code === 'validation_failed') {
    return 'Google authentication is not enabled yet in Supabase Auth settings.'
  }

  return desc || 'Google authentication failed. Please try again.'
}
