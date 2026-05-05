import { useState } from 'react';

export default function CriteriaTree({ node, depth = 0 }) {
  const [open, setOpen] = useState(true);
  if (!node) return null;

  const hasChildren = Array.isArray(node.rules) && node.rules.length > 0;
  const isRoot = depth === 0;

  return (
    <div style={{ marginLeft: depth === 0 ? 0 : 20, marginTop: 6 }}>
      <div style={styles.nodeRow}>
        {hasChildren ? (
          <button onClick={() => setOpen((o) => !o)} style={styles.toggle}>
            {open ? '▾' : '▸'}
          </button>
        ) : (
          <span style={styles.leaf}>·</span>
        )}

        <span style={{ ...styles.ruleId, fontSize: isRoot ? 13 : 12 }}>
          {node.rule_id}
        </span>

        {node.operator && (
          <span style={{ ...styles.operator, background: node.operator === 'AND' ? '#dbeafe' : '#fce7f3', color: node.operator === 'AND' ? '#1d4ed8' : '#be185d' }}>
            {node.operator}
          </span>
        )}

        <span style={{ ...styles.ruleText, fontWeight: isRoot ? 600 : 400 }}>
          {node.rule_text}
        </span>
      </div>

      {hasChildren && open && (
        <div style={{ borderLeft: '2px solid #e2e8f0', marginLeft: 10, paddingLeft: 4 }}>
          {node.rules.map((child) => (
            <CriteriaTree key={child.rule_id} node={child} depth={depth + 1} />
          ))}
        </div>
      )}
    </div>
  );
}

const styles = {
  nodeRow: {
    display: 'flex',
    alignItems: 'flex-start',
    gap: 6,
    padding: '3px 0',
    flexWrap: 'wrap',
  },
  toggle: {
    color: '#64748b',
    width: 18,
    flexShrink: 0,
    fontSize: 12,
    paddingTop: 2,
  },
  leaf: {
    width: 18,
    flexShrink: 0,
    color: '#cbd5e1',
    textAlign: 'center',
  },
  ruleId: {
    color: '#94a3b8',
    fontFamily: 'monospace',
    flexShrink: 0,
  },
  operator: {
    borderRadius: 4,
    padding: '1px 6px',
    fontSize: 11,
    fontWeight: 700,
    flexShrink: 0,
    alignSelf: 'center',
  },
  ruleText: {
    fontSize: 14,
    lineHeight: 1.4,
    flex: 1,
  },
};
