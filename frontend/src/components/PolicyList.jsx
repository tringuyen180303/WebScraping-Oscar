export default function PolicyList({ policies, selected, onSelect }) {
  return (
    <ul style={{ listStyle: 'none', overflowY: 'auto', flex: 1 }}>
      {policies.map((p) => {
        const isActive = selected?.id === p.id;
        return (
          <li key={p.id}>
            <button
              onClick={() => onSelect(p)}
              style={{
                width: '100%',
                textAlign: 'left',
                padding: '10px 16px',
                borderBottom: '1px solid #f1f5f9',
                background: isActive ? '#eff6ff' : 'transparent',
                borderLeft: isActive ? '3px solid #2563eb' : '3px solid transparent',
                cursor: 'pointer',
              }}
            >
              <div style={{ fontSize: 13, fontWeight: 500, marginBottom: 3 }}>
                {p.title || '(untitled)'}
              </div>
              <div style={{ display: 'flex', gap: 6 }}>
                {p.stored_location && (
                  <Dot color="#16a34a" title="Downloaded" />
                )}
                {p.error && (
                  <Dot color="#dc2626" title={`Download failed: ${p.error}`} />
                )}
                {p.has_structured ? (
                  <Dot color="#7c3aed" title="Structured tree available" />
                ) : null}
              </div>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

function Dot({ color, title }) {
  return (
    <span
      title={title}
      style={{
        width: 8,
        height: 8,
        borderRadius: '50%',
        background: color,
        display: 'inline-block',
        marginTop: 2,
      }}
    />
  );
}
