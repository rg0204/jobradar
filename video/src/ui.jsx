import React from 'react';
import {interpolate, spring, useCurrentFrame, Easing} from 'remotion';
export const NAVY = '#0F1A39', ORANGE = '#F97316', GREEN = '#0A7856', BLUE = '#1D4ED8', AMBER = '#D97706', RED = '#DC2626', YELLOW = '#FACC15';
export const FONT = 'Poppins, "Apple Color Emoji", "Noto Color Emoji", sans-serif';
export const pop = (frame, at) => spring({frame: frame - at, fps: 30, config: {damping: 14, stiffness: 260, mass: 0.7}});
export const soft = (frame, at) => spring({frame: frame - at, fps: 30, config: {damping: 18, stiffness: 160, mass: 0.9}});
export const Pop = ({at, children, style, rot = 0, from = 0.6}) => {
  const f = useCurrentFrame();
  if (f < at) return null;
  const s = pop(f, at);
  return <div style={{...style, opacity: interpolate(f - at, [0, 2], [0, 1], {extrapolateRight: 'clamp'}), transform: `scale(${from + (1 - from) * s}) rotate(${rot}deg)`}}>{children}</div>;
};
export const Rise = ({at, children, style, dist = 260}) => {
  const f = useCurrentFrame();
  if (f < at) return null;
  return <div style={{...style, transform: `translateY(${(1 - soft(f, at)) * dist}px)`, opacity: interpolate(f - at, [0, 4], [0, 1], {extrapolateRight: 'clamp'})}}>{children}</div>;
};
export const Pill = ({children, bg = NAVY, color = '#fff', size = 34, border = '3px solid #fff', style}) => (
  <div style={{display: 'inline-block', background: bg, color, fontWeight: 800, fontSize: size, padding: `${size * 0.32}px ${size * 0.8}px`, borderRadius: 999, border, boxShadow: '0 8px 20px rgba(15,26,57,.18)', whiteSpace: 'nowrap', ...style}}>{children}</div>
);
export const Head = ({at, lines, size = 120, color = NAVY, style}) => (
  <div style={{textAlign: 'center', ...style}}>
    {lines.map((l, i) => (
      <Pop key={i} at={at + i * 3} from={0.82}>
        <div style={{fontWeight: 900, fontSize: size, lineHeight: 1.06, letterSpacing: -2, color: Array.isArray(color) ? color[i] : color, textTransform: 'uppercase'}}>{l}</div>
      </Pop>
    ))}
  </div>
);
export const count = (f, at, to, dur = 34) => (f >= at + dur ? to : Math.round(interpolate(f, [at, at + dur], [0, to], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.exp)}))).toLocaleString('en-IN');
export const Card = ({color, title, badge, children, style}) => (
  <div style={{width: 970, background: '#fff', borderRadius: 30, border: `4px solid ${color}`, overflow: 'hidden', boxShadow: '0 22px 48px rgba(15,26,57,.14)', ...style}}>
    <div style={{background: color, color: '#fff', display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '20px 26px'}}>
      <div style={{fontWeight: 800, fontSize: 42}}>{title}</div>
      <div style={{background: NAVY, borderRadius: 999, padding: '8px 22px', fontWeight: 800, fontSize: 30, whiteSpace: 'nowrap'}}>{badge}</div>
    </div>
    <div style={{padding: '8px 0 20px'}}>{children}</div>
  </div>
);
export const Row = ({at, icon, label, value, sub, tone = 'plain', color = GREEN}) => {
  const bg = {plain: '#F8FAFC', alert: '#FEF2F2', hi: '#FFFBEB'}[tone];
  const bd = {plain: '#E2E8F0', alert: '#FECACA', hi: '#FDE68A'}[tone];
  return (
    <Rise at={at} dist={60} style={{margin: '16px 20px 0', padding: '17px 20px', background: bg, border: `3px solid ${bd}`, borderRadius: 20, display: 'flex', alignItems: 'center', gap: 20}}>
      <div style={{width: 62, height: 62, borderRadius: 31, background: (tone === 'alert' ? RED : color) + '1F', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 34, flexShrink: 0}}>{icon}</div>
      <div style={{flex: 1}}>
        <div style={{fontWeight: 700, fontSize: 40, color: tone === 'alert' ? RED : NAVY, lineHeight: 1.2}}>{label}</div>
        {sub ? <div style={{fontWeight: 500, fontSize: 27, color: '#475569', lineHeight: 1.25}}>{sub}</div> : null}
      </div>
      <div style={{fontWeight: 900, fontSize: 46, color: tone === 'alert' ? RED : color, whiteSpace: 'nowrap'}}>{value}</div>
    </Rise>
  );
};
// flat vector person in uniform (generic: no emblems)
export const Person = ({shirt, dark, female = false, size = 1}) => (
  <svg width={150 * size} height={240 * size} viewBox="0 0 150 240">
    <ellipse cx="75" cy="232" rx="56" ry="8" fill="rgba(0,0,0,.22)" />
    <rect x="50" y="150" width="21" height="80" rx="6" fill={dark} /><rect x="79" y="150" width="21" height="80" rx="6" fill={dark} />
    <rect x="44" y="222" width="30" height="11" rx="5" fill="#111827" /><rect x="76" y="222" width="30" height="11" rx="5" fill="#111827" />
    {female ? <path d="M48 62 Q45 112 58 112 L95 112 Q106 110 102 62 Z" fill="#1F2937" /> : null}
    <path d="M38 96 Q75 78 112 96 L106 162 L44 162 Z" fill={shirt} />
    <rect x="24" y="96" width="19" height="64" rx="9" fill={shirt} transform="rotate(9 33 100)" /><rect x="107" y="96" width="19" height="64" rx="9" fill={shirt} transform="rotate(-9 117 100)" />
    <rect x="44" y="150" width="62" height="12" fill="#111827" /><rect x="68" y="150" width="14" height="12" fill={YELLOW} />
    <circle cx="75" cy="62" r="29" fill="#E6AE83" />
    <path d="M44 52 Q48 20 75 19 Q102 20 106 52 Z" fill={dark} /><rect x="42" y="47" width="66" height="10" rx="5" fill="#111827" /><circle cx="75" cy="36" r="6" fill={YELLOW} />
    <circle cx="65" cy="66" r="3.4" fill={NAVY} /><circle cx="85" cy="66" r="3.4" fill={NAVY} /><path d="M65 77 Q75 84 85 77" stroke={NAVY} strokeWidth="3" fill="none" strokeLinecap="round" />
  </svg>
);
export const Pedestal = ({w = 300, h = 200, top, mid, dark, label, at, children}) => {
  const f = useCurrentFrame();
  const g = soft(f, at), H = Math.max(2, h * g), c = w * 0.22;
  return (
    <div style={{position: 'relative', width: w, height: h + c, display: 'flex', alignItems: 'flex-end'}}>
      <svg width={w} height={H + c} viewBox={`0 0 ${w} ${H + c}`}>
        <polygon points={`0,${c / 2} ${w * 0.25},${c} ${w * 0.25},${H + c} 0,${H + c / 2}`} fill={mid} />
        <polygon points={`${w * 0.25},${c} ${w * 0.75},${c} ${w * 0.75},${H + c} ${w * 0.25},${H + c}`} fill={mid} />
        <polygon points={`${w * 0.75},${c} ${w},${c / 2} ${w},${H + c / 2} ${w * 0.75},${H + c}`} fill={dark} />
        <polygon points={`0,${c / 2} ${w * 0.25},0 ${w * 0.75},0 ${w},${c / 2} ${w * 0.75},${c} ${w * 0.25},${c}`} fill={top} />
      </svg>
      <div style={{position: 'absolute', left: 0, width: w, bottom: H - 36, display: 'flex', justifyContent: 'center', opacity: g}}>
        <Pill size={29} border="3px solid #fff">{label}</Pill>
      </div>
      {children ? <div style={{position: 'absolute', left: 0, width: w, bottom: H + c * 0.35, display: 'flex', justifyContent: 'center', transform: `translateY(${(1 - pop(f, at + 6)) * -80}px)`, opacity: pop(f, at + 6)}}>{children}</div> : null}
    </div>
  );
};
export const Confetti = ({at, x, y}) => {
  const f = useCurrentFrame() - at;
  if (f < 0 || f > 34) return null;
  const cols = ['#E83420', '#1C60F0', '#F59E0B', '#088C48', '#EC4899'];
  return <>{Array.from({length: 26}).map((_, i) => {
    const a = (i / 26) * Math.PI * 2 + (i % 3) * 0.3, v = 14 + (i % 5) * 3.5;
    return <div key={i} style={{position: 'absolute', left: x + Math.cos(a) * v * f * 0.75, top: y + Math.sin(a) * v * f * 0.55 + 0.6 * f * f, width: 16, height: 26, background: cols[i % 5], transform: `rotate(${f * 17 + i * 40}deg)`, opacity: 1 - f / 34}} />;
  })}</>;
};
