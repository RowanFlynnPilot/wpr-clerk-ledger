import { useEffect, useMemo, useRef, useState } from 'react'

const WPR_URL = 'https://wausaupilotandreview.com/'
const WPR_LOGO = 'https://wausaupilotandreview.com/wp-content/uploads/2024/04/WausauPilotandReviewLogo.png'
const DATA = `${import.meta.env.BASE_URL}data/`
const MONTHS = ['Jan.', 'Feb.', 'March', 'April', 'May', 'June', 'July', 'Aug.', 'Sept.', 'Oct.', 'Nov.', 'Dec.']

const day = (iso) => Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10))
const apDate = (iso) => `${MONTHS[+iso.slice(5, 7) - 1]} ${+iso.slice(8, 10)}, ${iso.slice(0, 4)}`
const pct = (share) => `${Math.round(share * 100)}%`
const plural = (n, one, many) => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`

async function getJson(path) {
  const r = await fetch(DATA + path)
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`)
  return r.json()
}

/* The address carries what is on screen: ?county=polk, ?place=<state code>
   (which also picks its county) and ?view=all for the statewide list. */
function fromUrl(index) {
  const q = new URLSearchParams(window.location.search)
  const view = q.get('view') === 'all' ? 'state' : 'county'
  const key = q.get('place')
  if (key) {
    const place = index.places.find((p) => p[0] === key)
    if (!place) throw new Error(`No Wisconsin municipality with the code "${key}".`)
    return { slug: place[3], focus: key, view }
  }
  const want = (q.get('county') || 'Marathon').trim().toLowerCase()
  const hit = index.counties.find((c) => c.county.toLowerCase() === want || c.slug === want)
  if (!hit) throw new Error(`No Wisconsin county named "${want}".`)
  return { slug: hit.slug, focus: null, view }
}

/* One strip per municipality. Each confirmed change is a bar covering the
   two snapshots it falls between: the change happened somewhere in that
   range. The shaded lead-in marks time before the municipality's record starts. */
function Strip({ row, snapshots }) {
  const t0 = day(snapshots[0])
  const t1 = day(snapshots[snapshots.length - 1])
  const x = (iso) => ((day(iso) - t0) / (t1 - t0)) * 100
  const label = row.changes.length
    ? `${plural(row.changes.length, 'clerk change', 'clerk changes')} recorded: ` +
      row.changes.map((c) => `between ${apDate(c.after)} and ${apDate(c.by)}`).join('; ')
    : 'No clerk change recorded'
  return (
    <svg className="strip" viewBox="0 0 100 18" preserveAspectRatio="none" role="img" aria-label={label}>
      <title>{label}</title>
      <line x1="0" x2="100" y1="9" y2="9" className="strip-axis" />
      {row.first_seen !== snapshots[0] && (
        <rect x="0" y="3" width={x(row.first_seen)} height="12" className="strip-before" />
      )}
      {row.changes.map((c) => (
        <rect key={c.by} x={x(c.after) + 0.25} y="3" width={Math.max(x(c.by) - x(c.after) - 0.5, 0.8)}
              height="12" rx="0.6" className="strip-change" />
      ))}
    </svg>
  )
}

function YearAxis({ snapshots }) {
  const t0 = day(snapshots[0])
  const t1 = day(snapshots[snapshots.length - 1])
  const years = []
  for (let y = +snapshots[0].slice(0, 4) + 1; y <= +snapshots[snapshots.length - 1].slice(0, 4); y++) years.push(y)
  return (
    <div className="years" aria-hidden="true">
      {years.map((y) => (
        <span key={y} style={{ left: `${((Date.UTC(y, 0, 1) - t0) / (t1 - t0)) * 100}%` }}>{y}</span>
      ))}
    </div>
  )
}

function Search({ places, counties, onPick }) {
  const [q, setQ] = useState('')
  const countyName = useMemo(() => Object.fromEntries(counties.map((c) => [c.slug, c.county])), [counties])
  const hits = useMemo(() => {
    const needle = q.trim().toLowerCase()
    if (needle.length < 2) return []
    const all = places.filter(([, type, name]) => `${type} of ${name}`.toLowerCase().includes(needle))
    all.sort((a, b) => a[2].toLowerCase().indexOf(needle) - b[2].toLowerCase().indexOf(needle) || a[2].localeCompare(b[2]))
    return all.slice(0, 8)
  }, [q, places])
  return (
    <div className="search">
      <label htmlFor="q">Who runs elections in your town?</label>
      <input id="q" type="search" autoComplete="off" placeholder="City, village or town" value={q}
             onChange={(e) => setQ(e.target.value)} />
      {q.trim().length >= 2 && (
        <ul className="hits">
          {hits.length === 0 && <li className="none">No Wisconsin municipality matches “{q.trim()}”.</li>}
          {hits.map(([key, type, name, slug]) => (
            <li key={key}>
              <button type="button" onClick={() => { onPick(slug, key); setQ('') }}>
                <strong>{type} of {name}</strong>
                <span>{countyName[slug]} County</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function CountyView({ county, index, focus }) {
  const focusRef = useRef(null)
  useEffect(() => { focusRef.current?.scrollIntoView({ block: 'center', behavior: 'smooth' }) }, [focus, county])
  const meta = index.counties.find((c) => c.slug === county.slug)
  const first = index.snapshots[0]
  return (
    <section>
      <h2>{county.county} County</h2>
      <p className="summary">
        <b>{meta.municipalities}</b> {meta.municipalities === 1 ? 'municipality' : 'municipalities'}.{' '}
        <b>{meta.confirmed_changes}</b> clerk {meta.confirmed_changes === 1 ? 'change' : 'changes'} recorded
        since {apDate(first)}{meta.municipalities === 1 ? '.'
          : <>, in <b>{meta.municipalities_with_change}</b> of them ({pct(meta.share_with_change)}).</>}
      </p>
      <div className="legend">
        <span><i className="key key-change" /> Clerk change recorded in this period</span>
        <span><i className="key key-before" /> Before this municipality’s record starts</span>
      </div>
      <div className="rows">
        <div className="row head">
          <span>Municipality</span><span>Current clerk</span>
          <span className="axis-cell"><YearAxis snapshots={index.snapshots} /></span>
        </div>
        {county.municipalities.map((m) => (
          <div key={m.key} className={`row${m.key === focus ? ' focus' : ''}`} ref={m.key === focus ? focusRef : null}>
            <span className="place">
              <a href={index.source} target="_blank" rel="noopener noreferrer"
                 title="Contact details are in the state’s clerk directory">
                {m.type} of {m.municipality}
              </a>
              {m.multi_county && <em>Spans more than one county</em>}
            </span>
            <span className="clerk"><b>{m.clerk}</b><small>{m.title}</small></span>
            <span className="strip-cell">
              <Strip row={m} snapshots={index.snapshots} />
              <small>
                {m.changes.length ? plural(m.changes.length, 'change', 'changes') : 'No change recorded'}
                {m.pending_review > 0 && ` · ${m.pending_review} held for review`}
              </small>
            </span>
          </div>
        ))}
      </div>
      <p className="note">
        Municipality names link to the <a href={index.source} target="_blank" rel="noopener noreferrer">state’s
        clerk directory</a> for contact details. Municipalities that span county lines are listed once,
        under the county the state files them with.
      </p>
    </section>
  )
}

function StateView({ index, onPick }) {
  const ranked = [...index.counties].sort((a, b) => b.share_with_change - a.share_with_change || a.county.localeCompare(b.county))
  return (
    <section>
      <h2>Counties by share of municipalities with a clerk change</h2>
      <p className="summary">
        Statewide, <b>{index.confirmed_changes.toLocaleString('en-US')}</b> clerk changes are recorded since{' '}
        {apDate(index.snapshots[0])}, in <b>{index.municipalities_with_change.toLocaleString('en-US')}</b> of{' '}
        <b>{index.municipalities.toLocaleString('en-US')}</b> municipalities ({pct(index.municipalities_with_change / index.municipalities)}).
      </p>
      <ol className="rank">
        {ranked.map((c, i) => (
          <li key={c.slug}>
            <span className="n">{i + 1}</span>
            <button type="button" onClick={() => onPick(c.slug, null)}>{c.county}</button>
            <svg viewBox="0 0 100 10" preserveAspectRatio="none" aria-hidden="true">
              <rect width="100" height="10" className="bar-bg" />
              <rect width={c.share_with_change * 100} height="10" className="bar" />
            </svg>
            <span className="fig">{pct(c.share_with_change)}</span>
            <span className="of">{c.municipalities_with_change} of {c.municipalities}</span>
          </li>
        ))}
      </ol>
    </section>
  )
}

export default function App() {
  const [index, setIndex] = useState(null)
  const [slug, setSlug] = useState(null)
  const [county, setCounty] = useState(null)
  const [focus, setFocus] = useState(null)
  const [view, setView] = useState('county')
  const [error, setError] = useState(null)

  useEffect(() => {
    getJson('index.json').then((ix) => {
      const at = fromUrl(ix)
      setIndex(ix); setSlug(at.slug); setFocus(at.focus); setView(at.view)
    }).catch(setError)
  }, [])
  useEffect(() => {
    if (!slug) return
    const q = new URLSearchParams()
    if (view === 'state') q.set('view', 'all')
    else if (focus) q.set('place', focus)
    else q.set('county', slug)
    window.history.replaceState(null, '', `${window.location.pathname}?${q}`)
  }, [slug, focus, view])
  useEffect(() => {
    if (slug) getJson(`counties/${slug}.json`).then(setCounty).catch(setError)
  }, [slug])

  const pick = (s, key) => { setSlug(s); setFocus(key); setView('county') }
  if (error) return <p className="error">The clerk ledger could not load. {String(error.message || error)}</p>
  if (!index || !county) return <p className="loading">Loading the clerk ledger…</p>
  const snaps = index.snapshots

  return (
    <div className="wrap">
      <header className="flag">
        <a href={WPR_URL} target="_blank" rel="noopener noreferrer" aria-label="Wausau Pilot & Review home">
          <img src={`${import.meta.env.BASE_URL}wpr-badge.png`} alt="" width="56" height="56" />
          <img className="wordmark" src={WPR_LOGO} alt="Wausau Pilot & Review"
               onError={(e) => { e.currentTarget.style.display = 'none' }} />
        </a>
        <div className="tagline">Where Locals Look First For News</div>
      </header>

      <div className="banner">
        <div className="kicker">Wisconsin municipal clerks</div>
        <h1>The Clerk Ledger</h1>
        <p>Who serves as clerk in every Wisconsin city, village and town, and every clerk change
          recorded in the state’s directory since {apDate(snaps[0])}.</p>
      </div>

      <div className="controls">
        <Search places={index.places} counties={index.counties} onPick={pick} />
        <div className="pick">
          <label htmlFor="county">County</label>
          <select id="county" value={slug} onChange={(e) => pick(e.target.value, null)}>
            {index.counties.map((c) => <option key={c.slug} value={c.slug}>{c.county}</option>)}
          </select>
        </div>
      </div>

      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={view === 'county'} onClick={() => setView('county')}>{county.county} County</button>
        <button role="tab" aria-selected={view === 'state'} onClick={() => setView('state')}>All 72 counties</button>
      </div>

      {view === 'county'
        ? <CountyView county={county} index={index} focus={focus} />
        : <StateView index={index} onPick={pick} />}

      <footer>
        <h3>How this is counted</h3>
        <p><b>Source.</b> The Wisconsin Elections Commission’s public{' '}
          <a href={index.source} target="_blank" rel="noopener noreferrer">Directory of Wisconsin Clerks</a>.
          The current roster is the directory dated {apDate(snaps[snaps.length - 1])}. Earlier copies come from
          the Internet Archive.</p>
        <p><b>Snapshots.</b> {snaps.length} copies of the directory: {snaps.map(apDate).join('; ')}.</p>
        <p><b>What counts as a change.</b> A clerk change is recorded when the clerk’s first name and last name
          both differ between one copy of the directory and the next. When only one of them differs, the entry
          is checked against public records first and counts only if it turned out to be a different person.</p>
        <p><b>What is held back.</b> When only the first name or only the last name differs, the entry may be
          the same person under a new name or spelling. {index.pending_review} such entries have not been
          settled and are excluded from every count here.</p>
        <p><b>Dates are ranges.</b> The directory is not copied every day. A change is dated to the period
          between two copies, not to a day, and two changes inside one period show as one.</p>
        <p><b>New municipalities.</b> A town that becomes a village gets a new state code, so its record here
          starts at that point.</p>
        <p className="sig">
          <img src={`${import.meta.env.BASE_URL}wpr-badge.png`} alt="" width="36" height="36" />
          <span>Wausau Pilot &amp; Review. Not affiliated with or endorsed by the Wisconsin Elections Commission.</span>
        </p>
      </footer>
    </div>
  )
}
