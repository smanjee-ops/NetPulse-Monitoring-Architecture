export type DeviceStatus = 'online' | 'offline'
export type DeviceType = 'router' | 'switch' | 'server'

export interface User { username: string; role: 'admin' | 'viewer'; is_active: boolean }

let token: string | null = null
let onUnauthorized: (() => void) | null = null

export function setSession(value: string | null, onExpired: (() => void) | null = null) {
  token = value
  onUnauthorized = onExpired
}

async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const requestToken = token
  const headers = new Headers(init.headers)
  if (requestToken) headers.set('Authorization', `Bearer ${requestToken}`)
  const response = await fetch(path, { ...init, headers })
  if (response.status === 401 && requestToken && token === requestToken) onUnauthorized?.()
  return response
}

export async function login(username: string, password: string): Promise<{ token: string; user: User }> {
  const response = await fetch('/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username, password }) })
  if (!response.ok) throw await requestError(response)
  const result = await response.json() as { access_token: string }
  const profile = await fetch('/auth/me', { headers: { Authorization: `Bearer ${result.access_token}` } })
  if (!profile.ok) throw await requestError(profile)
  return { token: result.access_token, user: await profile.json() as User }
}

export interface Device {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

export type DeviceDraft = Device

export interface DeviceFilters {
  search?: string
  status?: DeviceStatus
  device_type?: DeviceType
}

export interface DeviceSummary {
  total_devices: number
  online_count: number
  offline_count: number
  device_types: DeviceType[]
}

export interface DeviceAnalytics {
  total_devices: number
  online_count: number
  offline_count: number
  by_type: { device_type: string; online: number; offline: number }[]
  total_alerts: number
  alerts_per_device: { device_id: string; name: string; alert_count: number }[]
  repeated_alert_devices: { device_id: string; name: string; alert_count: number }[]
  latest_alerts: { id: number; device_id: string; name: string; message: string; timestamp: string }[]
}

export async function fetchDeviceAnalytics(signal?: AbortSignal): Promise<DeviceAnalytics> {
  const response = await apiFetch('/analytics/devices', { signal })
  if (!response.ok) throw await requestError(response)
  return response.json() as Promise<DeviceAnalytics>
}

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function requestError(response: Response): Promise<ApiError> {
  try {
    const payload: unknown = await response.json()
    if (typeof payload === 'object' && payload !== null && 'detail' in payload) {
      const detail = payload.detail
      if (typeof detail === 'string') return new ApiError(detail, response.status)
      if (Array.isArray(detail)) {
        const messages = detail
          .map((item) => typeof item === 'object' && item !== null && 'msg' in item ? item.msg : null)
          .filter((message): message is string => typeof message === 'string')
        if (messages.length > 0) return new ApiError(messages.join('; '), response.status)
      }
    }
  } catch {
    return new ApiError(`Request failed with HTTP ${response.status}`, response.status)
  }
  return new ApiError(`Request failed with HTTP ${response.status}`, response.status)
}

export async function fetchDevices(
  filters: DeviceFilters = {},
  signal?: AbortSignal,
): Promise<Device[]> {
  const query = new URLSearchParams()
  if (filters.search?.trim()) query.set('search', filters.search.trim())
  if (filters.status) query.set('status', filters.status)
  if (filters.device_type) query.set('device_type', filters.device_type)
  const queryString = query.size > 0 ? `?${query.toString()}` : ''
  const response = await apiFetch(`/devices${queryString}`, { signal })
  if (!response.ok) {
    throw await requestError(response)
  }

  const payload: unknown = await response.json()
  if (!Array.isArray(payload)) {
    throw new Error('Device service returned an unexpected response')
  }
  return payload as Device[]
}

export async function fetchDeviceSummary(signal?: AbortSignal): Promise<DeviceSummary> {
  const response = await apiFetch('/devices/summary', { signal })
  if (!response.ok) throw await requestError(response)
  return response.json() as Promise<DeviceSummary>
}

export async function registerDevice(device: DeviceDraft): Promise<Device> {
  const response = await apiFetch('/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device),
  })
  if (!response.ok) throw await requestError(response)
  return response.json() as Promise<Device>
}

export async function updateDeviceStatus(deviceId: string, status: DeviceStatus): Promise<Device> {
  const response = await apiFetch(`/devices/${encodeURIComponent(deviceId)}/status`, {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ status }),
  })
  if (!response.ok) throw await requestError(response)
  return response.json() as Promise<Device>
}