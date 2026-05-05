import { useState, useEffect } from 'react';
import PolicyList from './components/PolicyList';
import CriteriaTree from './components/CriteriaTree';

export default function App() {
  const [policies, setPolicies] = useState([]);
  const [selected, setSelected] = useState(null);
  const [structured, setStructured] = useState(null);
  const [loading, setLoading] = useState(true);
  const [treeLoading, setTreeLoading] = useState(false);

  useEffect(() => {
    fetch('/policies/')
      .then((r) => r.json())
      .then((data) => { setPolicies(data); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  function selectPolicy(policy) {
    setSelected(policy);
    setStructured(null);
    if (policy.has_structured) {
      setTreeLoading(true);
      fetch(`/structured/${policy.id}`)
        .then((r) => r.json())
        .then((data) => { setStructured(data); setTreeLoading(false); })
        .catch(() => setTreeLoading(false));
    }
  }

  return (
    <div style={{ display: 'flex', height: '100vh', overflow: 'hidden' }}>
      <aside style={styles.sidebar}>
        <div style={styles.sidebarHeader}>
          <h1 style={{ fontSize: 16, fontWeight: 700 }}>Oscar Medical Guidelines</h1>
          <span style={styles.badge}>{policies.length} policies</span>
        </div>
        {loading ? (
          <p style={{ padding: 16, color: '#888' }}>Loading…</p>
        ) : (
          <PolicyList policies={policies} selected={selected} onSelect={selectPolicy} />
        )}
      </aside>

      <main style={styles.main}>
        {!selected && (
          <div style={styles.empty}>
            <p>Select a policy from the sidebar to view details.</p>
          </div>
        )}

        {selected && (
          <div style={styles.detail}>
            <h2 style={styles.policyTitle}>{selected.title}</h2>
            <div style={styles.meta}>
              {selected.pdf_url && (
                <a href={selected.pdf_url} target="_blank" rel="noreferrer">
                  Download PDF ↗
                </a>
              )}
              {selected.source_page_url && (
                <a href={selected.source_page_url} target="_blank" rel="noreferrer" style={{ marginLeft: 16 }}>
                  Source page ↗
                </a>
              )}
            </div>

            <div style={styles.statusRow}>
              <StatusPill label="Download" ok={!!selected.stored_location} error={selected.error} />
              <StatusPill label="Structured" ok={!!selected.has_structured} />
            </div>

            {treeLoading && <p style={{ color: '#888', marginTop: 16 }}>Loading criteria tree…</p>}

            {structured?.structured_json && (
              <>
                <h3 style={styles.sectionHead}>Initial Criteria Tree</h3>
                <CriteriaTree node={structured.structured_json.rules} />
              </>
            )}

            {selected.has_structured && !treeLoading && !structured?.structured_json && (
              <p style={{ color: '#cc6600', marginTop: 16 }}>
                Structured record exists but JSON is missing (validation may have failed).
              </p>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

function StatusPill({ label, ok, error }) {
  const color = ok ? '#1a7f37' : error ? '#b91c1c' : '#888';
  const bg = ok ? '#dcfce7' : error ? '#fee2e2' : '#f1f5f9';
  const text = ok ? '✓' : error ? '✗ ' + error : '–';
  return (
    <span style={{ ...styles.pill, color, background: bg }}>
      {label}: {text}
    </span>
  );
}

const styles = {
  sidebar: {
    width: 300,
    minWidth: 300,
    background: '#fff',
    borderRight: '1px solid #e2e8f0',
    display: 'flex',
    flexDirection: 'column',
    overflow: 'hidden',
  },
  sidebarHeader: {
    padding: '16px',
    borderBottom: '1px solid #e2e8f0',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  badge: {
    background: '#e2e8f0',
    borderRadius: 99,
    padding: '2px 8px',
    fontSize: 12,
    color: '#555',
  },
  main: {
    flex: 1,
    overflow: 'auto',
    padding: 32,
  },
  empty: {
    height: '100%',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    color: '#888',
  },
  detail: { maxWidth: 820 },
  policyTitle: { fontSize: 22, fontWeight: 700, marginBottom: 8 },
  meta: { marginBottom: 16, fontSize: 14 },
  statusRow: { display: 'flex', gap: 8, marginBottom: 24, flexWrap: 'wrap' },
  pill: {
    borderRadius: 99,
    padding: '4px 12px',
    fontSize: 13,
    fontWeight: 500,
  },
  sectionHead: { fontSize: 16, fontWeight: 600, marginBottom: 12 },
};
