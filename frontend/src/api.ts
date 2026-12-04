export type DeviceStatus = 'online' | 'offline'
export type DeviceType = 'router' | 'switch' | 'server'

export interface Device {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

export async function fetchDevices(signal?: AbortSignal): Promise<Device[]> {
  const response = await fetch('/devices', { signal })
  if (!response.ok) {
    throw new Error(`Device service returned HTTP ${response.status}`)
  }

  const payload: unknown = await response.json()
  if (!Array.isArray(payload)) {
    throw new Error('Device service returned an unexpected response')
  }
  return payload as Device[]
}