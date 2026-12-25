import React from 'react';
import {AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame, interpolate, Easing} from 'remotion';
import {C, SCENES, TOTAL, cue} from './timeline';
import {FONT, NAVY, YELLOW} from './ui';
import {Hook, Crpf, Form, Big, Up, Cta} from './Scenes';

const COMPONENTS = {hook: Hook, crpf: Crpf, form: Form, big: Big, up: Up, cta: Cta};
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};

const Background = () => {
  const f = useCurrentFrame();
  const hex = [[80, 330, 90, '#D97706'], [970, 560, 66, '#1D4ED8'], [110, 1080, 56, '#0A7856'], [990, 1250, 100, '#D97706'], [180, 1650, 80, '#1D4ED8'], [870, 1760, 60, '#0A7856'], [930, 300, 44, '#0A7856']];
  return (
    <AbsoluteFill style={{background: 'linear-gradient(180deg,#FAE9C2 0%,#EBEDE1 52%,#D9EAE2 100%)'}}>
      <AbsoluteFill style={{backgroundImage: 'linear-gradient(rgba(15,26,57,.055) 2px, transparent 2px), linear-gradient(90deg, rgba(15,26,57,.055) 2px, transparent 2px)', backgroundSize: '60px 60px', backgroundPosition: `0 ${(f * 0.6) % 60}px`}} />
      <svg width="1080" height="1920" style={{position: 'absolute'}}>
        {hex.map(([x, y, r, c], i) => (
          <polygon key={i} points={[0, 1, 2, 3, 4, 5].map((k) => `${r * Math.cos((k * Math.PI) / 3)},${r * Math.sin((k * Math.PI) / 3)}`).join(' ')}
            transform={`translate(${x + Math.sin(f / 45 + i) * 18},${y + Math.cos(f / 52 + i * 2) * 22}) rotate(${f * 0.25 * (i % 2 ? 1 : -1)})`} fill="none" stroke={c} strokeWidth="4" opacity=".28" />
        ))}
      </svg>
    </AbsoluteFill>
  );
};

// Word-by-word captions, spread over each clip by word length.
const Captions = () => {
  const f = useCurrentFrame();
  const c = Object.values(C).find((k) => f >= k.from && f < k.from + k.len + 10);
  if (!c || c.scene === 'big') return null;
  const words = c.text.split(' ');
  const weight = (w) => w.length + 2 + (/[.!?]$/.test(w) ? 6 : /,$/.test(w) ? 4 : 0);
  const total = words.reduce((a, w) => a + weight(w), 0);
  let acc = 0, active = words.length - 1;
  for (let i = 0; i < words.length; i++) {
    acc += weight(words[i]);
    if ((f - c.from) / c.len < acc / total) { active = i; break; }
  }
  const start = Math.floor(active / 4) * 4;
  return (
    <div style={{position: 'absolute', top: 1535, left: 60, width: 960, display: 'flex', justifyContent: 'center'}}>
      <div style={{background: 'rgba(255,255,255,.95)', borderRadius: 24, padding: '12px 26px', boxShadow: `0 7px 0 ${NAVY}`, display: 'flex', gap: 6, flexWrap: 'wrap', justifyContent: 'center', maxWidth: 940}}>
        {words.slice(start, start + 4).map((w, i) => (
          <span key={start + i} style={{fontWeight: 800, fontSize: 46, color: NAVY, padding: '0 8px', borderRadius: 12, background: start + i === active ? YELLOW : 'transparent'}}>{w}</span>
        ))}
      </div>
    </div>
  );
};

const Wipe = ({at, color}) => {
  const f = useCurrentFrame();
  if (f < at - 8 || f > at + 9) return null;
  const x = interpolate(f, [at - 8, at, at + 9], [1500, -190, -1900], {...clamp, easing: Easing.inOut(Easing.quad)});
  return <div style={{position: 'absolute', top: -100, left: x, width: 1460, height: 2120, background: color, borderLeft: `26px solid ${YELLOW}`, transform: 'skewX(-18deg)'}} />;
};

const Sfx = ({at, name, vol}) => <Sequence from={Math.max(0, at)} durationInFrames={40}><Audio src={staticFile(`sfx/${name}.wav`)} volume={vol} /></Sequence>;

const soundCues = () => {
  const s = [];
  const add = (at, name, vol) => s.push({at, name, vol});
  add(0, 'boom', 0.55); add(2, 'pop', 0.4); add(8, 'pop2', 0.4); add(cue('hook1', 0.55), 'stamp', 0.45);
  for (let i = 0; i < 11; i++) add(C.hook2.from + i * 3, 'tick', 0.25);
  add(C.hook2.from + 34, 'ding', 0.35);
  Object.values(SCENES).slice(1).forEach((sc) => add(sc.from - 7, 'whoosh', 0.55));
  add(C.crpf1.from + 4, 'pop', 0.4); add(cue('crpf1', 0.6), 'ding', 0.3);
  [C.crpf2.from, cue('crpf2', 0.34), cue('crpf2', 0.62), cue('crpf2', 0.82), C.crpf3.from, cue('crpf3', 0.55)].forEach((t, i) => add(t, ['pop', 'pop2', 'pop3'][i % 3], 0.4));
  add(SCENES.form.from + 8, 'stamp', 0.55); add(SCENES.form.from + 16, 'tick', 0.4);
  add(SCENES.big.from + 2, 'boom', 0.8); add(SCENES.big.from + 14, 'stamp', 0.5);
  for (let i = 0; i < 9; i++) add(cue('up2', 0.1) + i * 3, 'tick', 0.25);
  add(cue('up2', 0.1) + 28, 'ding', 0.4);
  [C.up3.from + 2, C.up3.from + 10, cue('up3', 0.45), cue('up3', 0.7), C.up4.from].forEach((t, i) => add(t, ['pop', 'pop2', 'pop3'][i % 3], 0.4));
  add(C.up4.from + 14, 'boom', 0.5);
  add(cue('cta1', 0.36), 'click', 0.75); add(cue('cta1', 0.36) + 2, 'success', 0.45);
  for (let i = 0; i < 9; i++) add(cue('cta1', 0.55) + i * 3, 'click', 0.22);
  add(C.cta2.from, 'ding', 0.45);
  return s;
};

export const Reel = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{fontFamily: FONT}}>
      <Background />
      {Object.entries(SCENES).map(([name, sc]) => {
        const S = COMPONENTS[name];
        return f >= sc.from && f < sc.to ? <S key={name} /> : null;
      })}
      <Captions />
      {f < SCENES.big.from || f >= SCENES.big.to ? (
        <>
          <div style={{position: 'absolute', top: 160, left: 56, background: NAVY, color: '#fff', borderRadius: 999, padding: '12px 30px', fontWeight: 700, fontSize: 28}}>SARKARI BHARTI ALERT</div>
          <div style={{position: 'absolute', top: 160, right: 56, background: '#fff', color: NAVY, borderRadius: 999, padding: '12px 28px', fontWeight: 800, fontSize: 28, border: `3px solid ${NAVY}`}}>📡 @bhartiradar</div>
        </>
      ) : null}
      {Object.values(SCENES).slice(1).map((sc, i) => <Wipe key={i} at={sc.from} color={i % 2 ? '#1D4ED8' : '#0C1838'} />)}
      <div style={{position: 'absolute', top: 0, left: 0, height: 12, width: `${(f / TOTAL) * 100}%`, background: '#1F63F0'}} />
      <Audio src={staticFile('sfx/music.wav')} volume={(t) => interpolate(t, [0, 10, TOTAL - 24, TOTAL], [0.1, 0.12, 0.12, 0], clamp)} />
      {Object.values(C).map((c) => <Sequence key={c.id} from={c.from} durationInFrames={c.len + 6}><Audio src={staticFile(`vo/${c.id}.wav`)} volume={1} /></Sequence>)}
      {soundCues().map((s, i) => <Sfx key={i} {...s} />)}
    </AbsoluteFill>
  );
};
