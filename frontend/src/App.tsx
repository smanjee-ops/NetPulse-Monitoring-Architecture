import { useEffect, useState } from 'react'
import {
  Activity,
  ArrowUpRight,
  CircleCheck,
  CircleDashed,
  Clock3,
  Network,
  RefreshCw,
  Router,
  Server,
  Wifi,
  WifiOff,
} from 'lucide-react'
import { fetchDevices, type Device } from './api'
import './netpulse.css'

function DeviceTypeIcon({ type }: { type: Device['device_type'] }) {
  const Icon = type === 'router' ? Router : type === 'switch' ? Network : Server
  return <Icon aria-hidden="true" size={17} strokeWidth={1.8} />
}

function App() {
  const [devices, setDevices] = useState<Device[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [refreshVersion, setRefreshVersion] = useState(0)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)

  useEffect(() => {
    const controller = new AbortController()

    async function loadDevices() {
      setIsLoading(true)
      setError(null)
      try {
        const result = await fetchDevices(controller.signal)
        setDevices(result)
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
  }, [refreshVersion])

  const onlineCount = devices?.filter((device) => device.status === 'online').length ?? 0
  const offlineCount = devices?.filter((device) => device.status === 'offline').length ?? 0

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
            <span><strong>{error ? 'API unavailable' : isLoading ? 'Connecting to API' : 'API connected'}</strong><small>127.0.0.1:8000</small></span>
          </div>
          <div className="sidebar-version">NETPULSE MONITORING</div>
        </div>
      </aside>

      <main className="main-content" id="overview">
        <header className="topbar">
          <div className="breadcrumbs"><span>Network</span><span className="breadcrumb-slash">/</span><strong>Overview</strong></div>
          <div className="topbar-right">
            <span className="environment"><span />LOCAL ENVIRONMENT</span>
          </div>
        </header>

        <section className="dashboard-content" aria-labelledby="page-title">
          <div className="page-heading">
            <div>
              <div className="eyebrow">MONITORING / INVENTORY</div>
              <h1 id="page-title">Device overview</h1>
              <p className="page-description">A live view of registered network equipment.</p>
            </div>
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

          {error && (
            <div className="error-banner" role="alert">
              <WifiOff size={17} /><span>{error}</span>
              <button type="button" onClick={() => setRefreshVersion((version) => version + 1)}>Retry</button>
            </div>
          )}

          <section className="summary-grid" aria-label="Device totals">
            <article className="summary-card summary-card-total">
              <div className="summary-card-top"><span className="summary-label">Total devices</span><span className="summary-icon summary-icon-total"><Network size={18} /></span></div>
              <div className="summary-value">{devices === null ? '—' : devices.length}</div>
              <div className="summary-note">Registered in NetPulse</div>
            </article>
            <article className="summary-card">
              <div className="summary-card-top"><span className="summary-label">Online devices</span><span className="summary-icon summary-icon-online"><Wifi size={18} /></span></div>
              <div className="summary-value">{devices === null ? '—' : onlineCount}</div>
              <div className="summary-note"><span className="status-dot status-dot-online" />Responding normally</div>
            </article>
            <article className="summary-card">
              <div className="summary-card-top"><span className="summary-label">Offline devices</span><span className="summary-icon summary-icon-offline"><WifiOff size={18} /></span></div>
              <div className="summary-value">{devices === null ? '—' : offlineCount}</div>
              <div className="summary-note"><span className="status-dot status-dot-offline" />Requires attention</div>
            </article>
          </section>

          <section className="inventory-panel" aria-labelledby="inventory-title">
            <div className="inventory-header">
              <div><h2 id="inventory-title">Device inventory</h2><p>Registered devices and their current saved status</p></div>
              <div className="inventory-meta">
                <span className="inventory-count">{devices?.length ?? 0} records</span>
                {lastUpdated && <span className="last-updated"><Clock3 size={14} />Updated {lastUpdated.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>}
              </div>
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
                <CircleDashed size={23} /><strong>No devices registered</strong>
                <span>New devices will appear here when they are added to NetPulse.</span>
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
                        <td><span className={`status-pill status-pill-${device.status}`}>{device.status === 'online' ? <CircleCheck size={13} /> : <CircleDashed size={13} />}{device.status}</span></td>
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
      </main>
    </div>
  )
}

export default App
