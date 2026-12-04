export type DeviceStatus = 'online' | 'offline'
export type DeviceType = 'router' | 'switch' | 'server'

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
  const response = await fetch('/analytics/devices', { signal })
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
  const response = await fetch(`/devices${queryString}`, { signal })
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
  const response = await fetch('/devices/summary', { signal })
  if (!response.ok) throw await requestError(response)
  return response.json() as Promise<DeviceSummary>
}

export async function registerDevice(device: DeviceDraft): Promise<Device> {
  const response = await fetch('/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device),
  })
  if (!response.ok) throw await requestError(response)
  return response.json() as Promise<Device>
}