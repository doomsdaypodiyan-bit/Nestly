import type {
  Complaint,
  ComplaintCreateInput,
  ComplaintListResponse,
  CurrentUser,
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
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${accessToken}`,
      ...(options.headers ?? {}),
    },
  })

  const payload = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new ApiClientError(
      payload?.detail || `Request failed with status ${response.status}`,
      response.status,
      payload?.error_code || 'HTTP_ERROR',
    )
  }

  return payload as T
}

export function fetchCurrentUser(accessToken: string): Promise<CurrentUser> {
  return requestJson<CurrentUser>('/api/me', accessToken)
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
