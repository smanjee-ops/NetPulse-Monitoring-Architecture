import { type FormEvent, useEffect, useState } from 'react'
import {
  Activity,
  ArrowUpRight,
  Check,
  CircleCheck,
  CircleDashed,
  Clock3,
  Network,
  LogOut,
  Plus,
  RotateCcw,
  RefreshCw,
  Router,
  Search,
  Server,
  Wifi,
  WifiOff,
  X,
} from 'lucide-react'
import {
  ApiError,
  fetchDeviceAnalytics,
  fetchDeviceSummary,
  fetchDevices,
  registerDevice,
  updateDeviceStatus,
  type Device,
  type DeviceAnalytics,
  type DeviceDraft,
  type DeviceStatus,
  type DeviceType,
} from './api'
import { useAuth } from './auth-context'
import { LoginPage } from './LoginPage'
import './netpulse.css'

function DeviceTypeIcon({ type }: { type: Device['device_type'] }) {
  const Icon = type === 'router' ? Router : type === 'switch' ? Network : Server
  return <Icon aria-hidden="true" size={17} strokeWidth={1.8} />
}

const emptyDraft: DeviceDraft = {
  device_id: '',
  name: '',
  device_type: 'router',
  ip_address: '',
  status: 'online',
}

function Dashboard() {
  const { user, signOut } = useAuth()
  const [devices, setDevices] = useState<Device[] | null>(null)
  const [summary, setSummary] = useState<Awaited<ReturnType<typeof fetchDeviceSummary>> | null>(null)
  const [analytics, setAnalytics] = useState<DeviceAnalytics | null>(null)
  const [analyticsLoading, setAnalyticsLoading] = useState(true)
  const [analyticsError, setAnalyticsError] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [refreshVersion, setRefreshVersion] = useState(0)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<DeviceStatus | 'all'>('all')
  const [typeFilter, setTypeFilter] = useState<DeviceType | 'all'>('all')
  const [isAddOpen, setIsAddOpen] = useState(false)
  const [draft, setDraft] = useState<DeviceDraft>(emptyDraft)
  const [formError, setFormError] = useState<string | null>(null)
  const [formSuccess, setFormSuccess] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  useEffect(() => {
    const controller = new AbortController()

    async function loadDevices() {
      setIsLoading(true)
      setError(null)
      try {
        const [result, summaryResult] = await Promise.all([
          fetchDevices(
            {
              search,
              status: statusFilter === 'all' ? undefined : statusFilter,
              device_type: typeFilter === 'all' ? undefined : typeFilter,
            },
            controller.signal,
          ),
          fetchDeviceSummary(controller.signal),
        ])
        setDevices(result)
        setSummary(summaryResult)
        setLastUpdated(new Date())
      } catch {
        if (!controller.signal.aborted) {
          setError('Could not load devices. Check that the NetPulse API is running.')
        }
      } finally {
        if (!controller.signal.aborted) setIsLoading(false)
      }
    }

    void loadDevices()
    return () => controller.abort()
  }, [refreshVersion, search, statusFilter, typeFilter])

  useEffect(() => {
    const controller = new AbortController()
    async function loadAnalytics() {
      setAnalyticsLoading(true)
      setAnalyticsError(false)
      try {
        setAnalytics(await fetchDeviceAnalytics(controller.signal))
      } catch {
        if (!controller.signal.aborted) setAnalyticsError(true)
      } finally {
        if (!controller.signal.aborted) setAnalyticsLoading(false)
      }
    }
    void loadAnalytics()
    return () => controller.abort()
  }, [refreshVersion])

  const hasActiveFilters = Boolean(search.trim()) || statusFilter !== 'all' || typeFilter !== 'all'

  async function handleRegister(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const newDevice = {
      ...draft,
      device_id: draft.device_id.trim(),
      name: draft.name.trim(),
      ip_address: draft.ip_address.trim(),
    }
    const octets = newDevice.ip_address.split('.')
    const validIp = octets.length === 4 && octets.every(
      (octet) => /^\d{1,3}$/.test(octet) && Number(octet) <= 255,
    )
    if (!newDevice.device_id || !newDevice.name || !newDevice.ip_address) {
      setFormError('Enter a device ID, name, and IP address.')
      return
    }
    if (!validIp) {
      setFormError('Enter a valid IPv4 address, such as 192.168.80.10.')
      return
    }

    setIsSubmitting(true)
    try {
      const registered = await registerDevice(newDevice)
      setFormSuccess(`${registered.name} was added to the inventory.`)
      setIsAddOpen(false)
      setDraft(emptyDraft)
      setRefreshVersion((version) => version + 1)
    } catch (submitError) {
      if (submitError instanceof ApiError && submitError.status === 409) {
        setFormError(submitError.message)
      } else if (submitError instanceof ApiError && submitError.status === 422) {
        setFormError(`Check the device details: ${submitError.message}`)
      } else {
        setFormError(submitError instanceof Error ? submitError.message : 'Device registration failed.')
      }
    } finally {
      setIsSubmitting(false)
    }
  }

  function clearFilters() {
    setSearch('')
    setStatusFilter('all')
    setTypeFilter('all')
  }

  async function changeStatus(device: Device, status: DeviceStatus) {
    try {
      await updateDeviceStatus(device.device_id, status)
      setRefreshVersion((version) => version + 1)
    } catch (failure) {
      setError(failure instanceof ApiError && failure.status === 403 ? 'You do not have permission to change device status.' : 'Could not update device status.')
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Main navigation">
        <a className="brand" href="#overview" aria-label="NetPulse overview">
          <span className="brand-mark"><Activity size={21} strokeWidth={2.2} /></span>
          <span className="brand-copy"><strong>NetPulse</strong><small>NETWORK OPERATIONS</small></span>
        </a>
        <div className="sidebar-caption">WORKSPACE</div>
        <nav className="sidebar-nav">
          <a className="nav-item nav-item-active" href="#overview" aria-current="page">
            <Network size={17} /><span>Overview</span><span className="nav-indicator" />
          </a>
        </nav>
        <div className="sidebar-bottom">
          <div className="api-status">
            <span className={`api-status-dot ${error ? 'api-status-dot-error' : isLoading ? 'api-status-dot-pending' : ''}`} />
            <span><strong>{error ? 'API unavailable' : isLoading ? 'Connecting to API' : 'API connected'}</strong><small>Local proxy</small></span>
          </div>
          <div className="sidebar-version">NETPULSE MONITORING</div>
        </div>
      </aside>

      <main className="main-content" id="overview">
        <header className="topbar">
          <div className="breadcrumbs"><span>Network</span><span className="breadcrumb-slash">/</span><strong>Overview</strong></div>
          <div className="topbar-right">
            <span className="environment"><span />LOCAL ENVIRONMENT</span>
            <span className="account-name">{user?.username} <strong>{user?.role}</strong></span>
            <button type="button" className="icon-button" onClick={signOut} aria-label="Log out" title="Log out"><LogOut size={16} /></button>
          </div>
        </header>

        <section className="dashboard-content" aria-labelledby="page-title">
          <div className="page-heading">
            <div>
              <div className="eyebrow">MONITORING / INVENTORY</div>
              <h1 id="page-title">Device overview</h1>
              <p className="page-description">A live view of registered network equipment.</p>
            </div>
            <div className="heading-actions">
              {user?.role === 'admin' && <button className="add-device-button" type="button" onClick={() => { setFormError(null); setIsAddOpen(true) }}>
                <Plus size={16} /><span>Add Device</span>
              </button>}
              <button
                className="refresh-button"
                type="button"
                onClick={() => setRefreshVersion((version) => version + 1)}
                disabled={isLoading}
                aria-label="Refresh device inventory"
                title="Refresh data"
              >
                <RefreshCw size={15} className={isLoading ? 'refresh-spinning' : ''} />
                <span>Refresh data</span>
              </button>
            </div>
          </div>

          {formSuccess && (
            <div className="success-banner" role="status">
              <Check size={16} /><span>{formSuccess}</span>
              <button type="button" onClick={() => setFormSuccess(null)} aria-label="Dismiss success message"><X size={15} /></button>
            </div>
          )}

          {error && (
            <div className="error-banner" role="alert">
              <WifiOff size={17} /><span>{error}</span>
              <button type="button" onClick={() => setRefreshVersion((version) => version + 1)}>Retry</button>
            </div>
          )}

          <section className="summary-grid" aria-label="Device totals">
            <article className="summary-card summary-card-total">
              <div className="summary-card-top"><span className="summary-label">Total devices</span><span className="summary-icon summary-icon-total"><Network size={18} /></span></div>
              <div className="summary-value">{summary === null ? '—' : summary.total_devices}</div>
              <div className="summary-note">Registered in NetPulse</div>
            </article>
            <article className="summary-card">
              <div className="summary-card-top"><span className="summary-label">Online devices</span><span className="summary-icon summary-icon-online"><Wifi size={18} /></span></div>
              <div className="summary-value">{summary === null ? '—' : summary.online_count}</div>
              <div className="summary-note"><span className="status-dot status-dot-online" />Responding normally</div>
            </article>
            <article className="summary-card">
              <div className="summary-card-top"><span className="summary-label">Offline devices</span><span className="summary-icon summary-icon-offline"><WifiOff size={18} /></span></div>
              <div className="summary-value">{summary === null ? '—' : summary.offline_count}</div>
              <div className="summary-note"><span className="status-dot status-dot-offline" />Requires attention</div>
            </article>
          </section>

          <section className="analytics-section" aria-labelledby="device-analytics-title">
            <div className="analytics-heading"><div><h2 id="device-analytics-title">Device analytics</h2><p>Saved status by device type</p></div><div className="analytics-legend"><span><i className="legend-online" />Online</span><span><i className="legend-offline" />Offline</span></div></div>
            {analyticsError ? <p className="analytics-state" role="alert">Analytics unavailable. Use Refresh data to retry.</p> : analyticsLoading && !analytics ? <p className="analytics-state" role="status">Loading analytics...</p> : analytics && analytics.total_devices === 0 ? <p className="analytics-state">No devices registered.</p> : analytics && (
              <div className="analytics-bars">
                {(['router', 'switch', 'server'] as const).map((type) => {
                  const group = analytics.by_type.find((item) => item.device_type === type)
                  const online = group?.online ?? 0
                  const offline = group?.offline ?? 0
                  const total = online + offline
                  return <div className="analytics-bar-row" key={type}><strong>{type}</strong><div className="analytics-bar" role="img" aria-label={`${type}: ${online} online, ${offline} offline`}><span className="bar-online" style={{ width: `${total ? online / total * 100 : 0}%` }} /><span className="bar-offline" style={{ width: `${total ? offline / total * 100 : 0}%` }} /></div><span className="bar-count">{online} online / {offline} offline</span></div>
                })}
              </div>
            )}
          </section>
          <section className="analytics-section" aria-labelledby="alert-analytics-title">
            <div className="analytics-heading"><div><h2 id="alert-analytics-title">Alert analytics</h2><p>Latest alert per device</p></div></div>
            {analyticsError ? <p className="analytics-state" role="alert">Alert analytics unavailable.</p> : analyticsLoading && !analytics ? <p className="analytics-state" role="status">Loading alerts...</p> : analytics && (
              <>
                <div className="alert-totals"><div><span>Total alerts</span><strong>{analytics.total_alerts}</strong></div><div><span>Repeated-alert devices</span><strong>{analytics.repeated_alert_devices.length}</strong></div></div>
                <div className="alert-columns">
                  <div><h3>Repeated alerts</h3>{analytics.repeated_alert_devices.length === 0 ? <p className="analytics-state">No repeated alerts.</p> : <div className="table-scroll"><table className="device-table"><thead><tr><th>Device</th><th>Name</th><th>Alerts</th></tr></thead><tbody>{analytics.repeated_alert_devices.map((device) => <tr key={device.device_id}><td className="device-id">{device.device_id}</td><td>{device.name}</td><td>{device.alert_count}</td></tr>)}</tbody></table></div>}</div>
                  <div><h3>Latest alerts</h3>{analytics.latest_alerts.length === 0 ? <p className="analytics-state">No alerts yet.</p> : <div className="latest-alerts">{analytics.latest_alerts.map((alert) => <article className="latest-alert" key={alert.id}><div><strong>{alert.name}</strong><span>{alert.device_id}</span></div><p>{alert.message}</p><time dateTime={alert.timestamp}>{new Date(alert.timestamp).toLocaleString()}</time></article>)}</div>}</div>
                </div>
              </>
            )}
          </section>

          <section className="inventory-panel" aria-labelledby="inventory-title">
            <div className="inventory-header">
              <div><h2 id="inventory-title">Device inventory</h2><p>Registered devices and their current saved status</p></div>
              <div className="inventory-meta">
                <span className="inventory-count">{devices?.length ?? 0} records</span>
                {lastUpdated && <span className="last-updated"><Clock3 size={14} />Updated {lastUpdated.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>}
              </div>
            </div>

            <div className="filter-toolbar" aria-label="Search and filter devices">
              <label className="search-field">
                <Search size={16} aria-hidden="true" />
                <span className="visually-hidden">Search devices by name or IP address</span>
                <input
                  type="search"
                  placeholder="Search name or IP address"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                />
              </label>
              <label className="filter-control">
                <span>Status</span>
                <select aria-label="Status" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value as DeviceStatus | 'all')}>
                  <option value="all">All statuses</option>
                  <option value="online">Online</option>
                  <option value="offline">Offline</option>
                </select>
              </label>
              <label className="filter-control">
                <span>Device type</span>
                <select aria-label="Device type" value={typeFilter} onChange={(event) => setTypeFilter(event.target.value as DeviceType | 'all')}>
                  <option value="all">All types</option>
                  <option value="router">Router</option>
                  <option value="switch">Switch</option>
                  <option value="server">Server</option>
                </select>
              </label>
              {hasActiveFilters && (
                <button className="clear-filters-button" type="button" onClick={clearFilters}>
                  <RotateCcw size={14} /><span>Clear filters</span>
                </button>
              )}
            </div>

            {error && devices === null ? (
              <div className="error-state" role="status"><WifiOff size={22} /><strong>Inventory unavailable</strong><span>Retry after the API is available.</span></div>
            ) : isLoading && devices === null ? (
              <div className="loading-state" role="status" aria-live="polite">
                <span className="loading-mark"><RefreshCw size={20} className="refresh-spinning" /></span>
                <strong>Loading device inventory</strong><span>Connecting to the NetPulse API…</span>
              </div>
            ) : devices?.length === 0 ? (
              <div className="empty-state" role="status">
                <CircleDashed size={23} /><strong>{hasActiveFilters ? 'No matching devices' : 'No devices registered'}</strong>
                <span>{hasActiveFilters ? 'Try adjusting the search or filters.' : 'New devices will appear here when they are added to NetPulse.'}</span>
                {hasActiveFilters && <button className="clear-empty-button" type="button" onClick={clearFilters}>Clear filters</button>}
              </div>
            ) : devices ? (
              <div className="table-scroll">
                <table className="device-table">
                  <thead><tr><th scope="col">Device ID</th><th scope="col">Name</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Status</th><th scope="col" aria-label="Details" /></tr></thead>
                  <tbody>
                    {devices.map((device) => (
                      <tr key={device.device_id}>
                        <td><span className="device-id">{device.device_id}</span></td>
                        <td><span className="device-name">{device.name}</span></td>
                        <td><span className="device-type"><DeviceTypeIcon type={device.device_type} />{device.device_type}</span></td>
                        <td><span className="device-ip">{device.ip_address}</span></td>
                        <td>{user?.role === 'admin' ? <select aria-label={`Status for ${device.device_id}`} value={device.status} onChange={(event) => void changeStatus(device, event.target.value as DeviceStatus)}><option value="online">Online</option><option value="offline">Offline</option></select> : <span className={`status-pill status-pill-${device.status}`}>{device.status === 'online' ? <CircleCheck size={13} /> : <CircleDashed size={13} />}{device.status}</span>}</td>
                        <td><ArrowUpRight className="row-arrow" size={15} aria-hidden="true" /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}

            {isLoading && devices !== null && <div className="refreshing-bar" role="status">Refreshing inventory…</div>}
            <div className="panel-footer"><span><span className="live-dot" />Live API data</span><span>Sorted by device ID</span></div>
          </section>

          <footer className="page-footer"><span>NetPulse Monitoring</span><span>Device status reflects the latest saved API record.</span></footer>
        </section>

        {isAddOpen && (
          <div className="dialog-backdrop">
            <section className="device-dialog" role="dialog" aria-modal="true" aria-labelledby="dialog-title">
              <header className="dialog-header">
                <div><div className="eyebrow">DEVICE INVENTORY</div><h2 id="dialog-title">Add a device</h2></div>
                <button className="icon-button" type="button" onClick={() => setIsAddOpen(false)} aria-label="Close form" title="Close">
                  <X size={18} />
                </button>
              </header>
              <p className="dialog-description">Register a network device in NetPulse.</p>
              <form className="device-form" onSubmit={handleRegister} noValidate>
                <label className="form-field">
                  <span>Device ID <b aria-hidden="true">*</b></span>
                  <input autoFocus required value={draft.device_id} onChange={(event) => setDraft({ ...draft, device_id: event.target.value })} placeholder="e.g. RTR-106" />
                </label>
                <label className="form-field">
                  <span>Device name <b aria-hidden="true">*</b></span>
                  <input required value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} placeholder="e.g. Chennai-Edge-Router" />
                </label>
                <div className="form-row">
                  <label className="form-field">
                    <span>Device type <b aria-hidden="true">*</b></span>
                    <select value={draft.device_type} onChange={(event) => setDraft({ ...draft, device_type: event.target.value as DeviceType })}>
                      <option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option>
                    </select>
                  </label>
                  <label className="form-field">
                    <span>Initial status</span>
                    <select value={draft.status} onChange={(event) => setDraft({ ...draft, status: event.target.value as DeviceStatus })}>
                      <option value="online">Online</option><option value="offline">Offline</option>
                    </select>
                  </label>
                </div>
                <label className="form-field">
                  <span>IPv4 address <b aria-hidden="true">*</b></span>
                  <input required inputMode="decimal" value={draft.ip_address} onChange={(event) => setDraft({ ...draft, ip_address: event.target.value })} placeholder="192.168.80.10" />
                </label>
                {formError && <div className="form-error" role="alert"><WifiOff size={15} /><span>{formError}</span></div>}
                <div className="dialog-actions">
                  <button className="cancel-button" type="button" onClick={() => setIsAddOpen(false)} disabled={isSubmitting}>Cancel</button>
                  <button className="add-device-button submit-button" type="submit" disabled={isSubmitting}>
                    {isSubmitting ? <RefreshCw size={15} className="refresh-spinning" /> : <Plus size={15} />}
                    <span>{isSubmitting ? 'Adding device…' : 'Add device'}</span>
                  </button>
                </div>
              </form>
            </section>
          </div>
        )}
      </main>
    </div>
  )
}

function App() {
  const { user } = useAuth()
  return user ? <Dashboard /> : <LoginPage />
}

export default App
