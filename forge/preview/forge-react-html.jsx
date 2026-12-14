// Preview double for @forge/react: maps UI Kit components to plain HTML styled like the Atlassian Design System,
// so the real panel components can be rendered to a static page for design review and screenshots.
// It is an approximation of UI Kit, not the real renderer.
import React from 'react';

const SPACE = { 'space.025': 2, 'space.050': 4, 'space.075': 6, 'space.100': 8, 'space.150': 12, 'space.200': 16, 'space.250': 20, 'space.300': 24, 'space.400': 32 };
const TOKENS = {
  'color.border': '#0B120E24', 'color.border.warning': '#E06C00', 'color.background.information': '#E9F2FE',
  'color.background.warning': '#FFF5DB', 'color.background.neutral': '#0515240F', 'color.text.subtle': '#505258',
  'radius.small': 4, 'radius.medium': 6, 'border.width.selected': 2, 'border.width': 1,
};
const tok = (v) => (v in TOKENS ? TOKENS[v] : v in SPACE ? SPACE[v] : v);
const css = (o) => Object.fromEntries(Object.entries(o ?? {}).map(([k, v]) => [k, tok(v)]));

export const xcss = (o) => o;
export const Box = ({ xcss: x, children }) => <div style={css(x)}>{children}</div>;
export const Stack = ({ space, children }) => <div style={{ display: 'flex', flexDirection: 'column', gap: SPACE[space] ?? 0 }}>{children}</div>;
export const Inline = ({ space, children, shouldWrap, alignBlock }) => <div style={{ display: 'flex', gap: SPACE[space] ?? 0, flexWrap: shouldWrap ? 'wrap' : 'nowrap', alignItems: alignBlock === 'center' ? 'center' : 'flex-start' }}>{children}</div>;
export const Text = ({ children, color, size, weight }) => <p style={{ margin: 0, fontWeight: weight === 'medium' ? 500 : 400, color: tok(color) ?? '#292A2E', fontSize: size === 'small' ? 12 : 14, lineHeight: size === 'small' ? '16px' : '20px' }}>{children}</p>;
export const Strong = ({ children }) => <strong style={{ fontWeight: 653 }}>{children}</strong>;
export const Em = ({ children }) => <em>{children}</em>;
export const Code = ({ children }) => <code style={{ background: '#0515240F', padding: '0 4px', borderRadius: 3, fontSize: 12 }}>{children}</code>;
const HSIZE = { large: 24, medium: 20, small: 16, xsmall: 14, xxsmall: 12 };
export const Heading = ({ as = 'h2', size = 'medium', children }) => React.createElement(as, { style: { margin: 0, fontSize: HSIZE[size], fontWeight: 653, lineHeight: 1.25, color: '#292A2E' } }, children);
export const Link = ({ href, children, openNewTab }) => <a href={href} style={{ color: '#1868DB', textDecoration: 'underline', fontSize: 14 }}>{children}</a>;
export const List = ({ children }) => <ul style={{ margin: 0, paddingLeft: 20, display: 'flex', flexDirection: 'column', gap: 10 }}>{children}</ul>;
export const ListItem = ({ children }) => <li>{children}</li>;
const LOZ = {
  removed: ['#FFECEB', '#AE2E24', '#C9372C'], moved: ['#FFF5DB', '#7F5F01', '#E2B203'], inprogress: ['#E9F2FE', '#1558BC', '#1868DB'],
  new: ['#F8EEFE', '#803FA5', '#964AC0'], success: ['#EFFFD6', '#4C6B1F', '#6A9A23'], default: ['#0515240F', '#505258', '#7D818A'],
};
export const Lozenge = ({ appearance = 'default', isBold, children }) => {
  const [bg, fg, bold] = LOZ[appearance] ?? LOZ.default;
  return <span style={{ display: 'inline-block', alignSelf: 'flex-start', padding: '0 4px', borderRadius: 3, fontSize: 11, fontWeight: 700, textTransform: 'uppercase', lineHeight: '16px', background: isBold ? bold : bg, color: isBold ? (appearance === 'moved' ? '#292A2E' : '#fff') : fg }}>{children}</span>;
};
export const Button = ({ appearance = 'default', children, spacing, isSelected }) => {
  const s = isSelected ? ['#E9F2FE', '#1558BC'] : { primary: ['#1868DB', '#fff'], subtle: ['transparent', '#505258'], default: ['#0515240F', '#292A2E'] }[appearance] ?? ['#0515240F', '#292A2E'];
  return <button type="button" style={{ background: s[0], color: s[1], border: 0, borderRadius: 3, padding: spacing === 'compact' ? '2px 6px' : '6px 12px', fontSize: 14, fontWeight: 500, cursor: 'pointer' }}>{children}</button>;
};
export const Tag = ({ text }) => <span style={{ display: 'inline-block', background: '#0515240F', borderRadius: 3, padding: '2px 6px', fontSize: 12, color: '#292A2E' }}>{text}</span>;
export const TagGroup = ({ children }) => <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>{children}</div>;
export const Spinner = () => <span aria-label="loading" style={{ width: 20, height: 20, borderRadius: '50%', border: '2px solid #1868DB', borderRightColor: 'transparent', display: 'inline-block' }} />;
const SM = { error: ['#FFECEB', '#C9372C'], information: ['#E9F2FE', '#1868DB'], warning: ['#FFF5DB', '#E06C00'] };
export const SectionMessage = ({ appearance = 'information', title, children, actions }) => (
  <div style={{ background: SM[appearance][0], borderRadius: 6, padding: 16, display: 'flex', flexDirection: 'column', gap: 8 }}>
    <strong style={{ fontSize: 14 }}>{title}</strong>{children}
    {actions ? <div style={{ display: 'flex', gap: 12 }}>{actions}</div> : null}
  </div>
);
export const SectionMessageAction = ({ children }) => <a href="#" style={{ color: '#1868DB', fontSize: 14 }}>{children}</a>;
export const EmptyState = ({ header, description, primaryAction }) => (
  <div style={{ textAlign: 'center', padding: 24, display: 'flex', flexDirection: 'column', gap: 12, alignItems: 'center' }}>
    <h4 style={{ margin: 0, fontSize: 16 }}>{header}</h4><p style={{ margin: 0, color: '#505258', fontSize: 14, maxWidth: 360 }}>{description}</p>{primaryAction}
  </div>
);
export const DynamicTable = ({ caption, head, rows }) => (
  <table style={{ width: '100%', alignSelf: 'stretch', borderCollapse: 'collapse', fontSize: 14 }}>
    <caption style={{ position: 'absolute', left: -9999 }}>{caption}</caption>
    <thead><tr>{head.cells.map((c) => <th key={c.key} style={{ textAlign: 'left', color: '#505258', fontSize: 12, fontWeight: 653, padding: '4px 8px', borderBottom: '2px solid #0B120E24' }}>{c.content}</th>)}</tr></thead>
    <tbody>{rows.map((r) => <tr key={r.key}>{r.cells.map((c) => <td key={c.key} style={{ padding: '8px', borderBottom: '1px solid #0B120E24', verticalAlign: 'middle' }}>{c.content}</td>)}</tr>)}</tbody>
  </table>
);
export default { render: () => {} };
export const Label = ({ children, labelFor }) => <label htmlFor={labelFor} style={{ fontSize: 12, fontWeight: 653, color: '#505258' }}>{children}</label>;
export const Textfield = ({ id, placeholder, value }) => <input id={id} placeholder={placeholder} defaultValue={value} style={{ width: 320, padding: '6px 8px', border: '1px solid #8C8F97', borderRadius: 3, fontSize: 14 }} />;
