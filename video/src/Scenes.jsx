import React from 'react';
import {useCurrentFrame, interpolate, Img, staticFile, Easing} from 'remotion';
import {C, SCENES, cue} from './timeline';
import {NAVY, ORANGE, GREEN, BLUE, AMBER, RED, YELLOW, Pop, Rise, Pill, Head, Card, Row, Person, Pedestal, Confetti, count} from './ui';

const center = {position: 'absolute', left: 0, width: 1080, display: 'flex', justifyContent: 'center'};
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'};

export const Hook = () => {
  const f = useCurrentFrame();
  const two = C.hook2.from;
  return (
    <>
      <div style={{...center, top: 262}}><Pop at={-6}><Pill bg={GREEN} size={46}>10th / 12th PASS?</Pill></Pop></div>
      <Head at={-5} lines={['2 Sarkari', 'Naukri']} size={142} color={[NAVY, ORANGE]} style={{position: 'absolute', top: 372, width: 1080}} />
      <div style={{...center, top: 705}}><Pop at={cue('hook1', 0.55)} rot={-4}><Pill bg={RED} size={44}>MISS MAT KARNA ✋</Pill></Pop></div>
      <div style={{position: 'absolute', top: 830, left: 90, width: 900, display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', height: 500}}>
        <Pedestal w={380} h={130} top="#29C790" mid="#0A7856" dark="#085E43" label="#2 · CRPF" at={2}><Person shirt="#4D6B3C" dark="#33492A" size={1.2} /></Pedestal>
        <Pedestal w={430} h={220} top="#FBBF24" mid="#E08708" dark="#CB7704" label="#1 · ???" at={5}><Person shirt="#B89A6A" dark="#8C7145" size={1.35} female /></Pedestal>
      </div>
      {f >= two ? (
        <div style={{...center, top: 1345}}>
          <Pop at={two}><div style={{background: NAVY, borderRadius: 34, padding: '0 56px', display: 'flex', alignItems: 'baseline', gap: 22, border: `6px solid ${YELLOW}`}}>
            <span style={{fontWeight: 900, fontSize: 104, color: YELLOW}}>{count(f, two, 2954, 34)}</span>
            <span style={{fontWeight: 800, fontSize: 50, color: '#fff'}}>POSTS</span>
          </div></Pop>
        </div>
      ) : null}
      {f >= two + 20 ? <div style={{position: 'absolute', right: 60, top: 790}}><Pop at={two + 20} rot={6}><Pill bg={YELLOW} color={NAVY} size={36}>WAIT FOR #1 👀</Pill></Pop></div> : null}
    </>
  );
};

export const Crpf = () => (
  <>
    <Head at={C.crpf1.from} lines={['CRPF', 'Constable']} size={104} color={[NAVY, GREEN]} style={{position: 'absolute', top: 250, width: 1080}} />
    <div style={{position: 'absolute', top: 268, left: 56}}><Pop at={C.crpf1.from + 4} rot={-8}><Pill bg={GREEN} size={66}>#2</Pill></Pop></div>
    <div style={{...center, top: 474}}><Pop at={cue('crpf1', 0.6)} rot={-2}><Pill bg={YELLOW} color={NAVY} size={48}>SIRF 10th PASS ✅</Pill></Pop></div>
    <div style={{...center, top: 602, transform: 'scale(.89)', transformOrigin: 'top center'}}>
      <Rise at={C.crpf2.from - 6}>
        <Card color={GREEN} title="CONSTABLE POSTS" badge="₹21,700 se">
          <Row at={C.crpf2.from} icon="🧹" label="Safai Karamchari" value="71" />
          <Row at={cue('crpf2', 0.34)} icon="🍳" label="Kitchen Service" sub="1 saal cooking experience · age 18–23" value="47" />
          <Row at={cue('crpf2', 0.62)} icon="🏥" label="Ward Boy / Ward Girl" sub="First Aid certificate zaroori" value="21" />
          <Row at={cue('crpf2', 0.82)} icon="🧺" label="Dhobi / Washerman" value="2" />
          <Row at={C.crpf3.from} tone="hi" icon="💰" label="Salary" sub="Pay Level 3" value="₹21,700–69,100" />
          <Row at={cue('crpf3', 0.55)} tone="hi" icon="👩" label="Ladkiyon ki fees" sub="SC / ST ki bhi maaf" value="₹0" />
        </Card>
      </Rise>
    </div>
    <div style={{...center, top: 1450}}><Pop at={cue('crpf3', 0.8)}><Pill size={29} bg="#fff" color={NAVY} border={`3px solid ${NAVY}`}>Age 18–25 · Height: ladke 170 / ladkiyan 157 cm</Pill></Pop></div>
  </>
);

// Official notice as proof: the page slides in, zooms, and a marker sweeps over the given boxes.
const Notice = ({src, at, iw, ih, view, boxes, stamp, width = 960, height = 940}) => {
  const f = useCurrentFrame();
  const t = interpolate(f, [at + 6, at + 22], [0, 1], {...clamp, easing: Easing.inOut(Easing.cubic)});
  const [fx, fy, fz] = view; // focus point in image pixels and zoom
  const base = width / iw;
  const s = base * (1 + (fz - 1) * t);
  const x = interpolate(t, [0, 1], [0, width / 2 - fx * s], clamp);
  const y = interpolate(t, [0, 1], [0, height / 2 - fy * s], clamp);
  return (
    <div style={{position: 'relative'}}>
      <div style={{width, height, overflow: 'hidden', background: '#fff', borderRadius: 26, border: '4px solid #E5E7EB', boxShadow: '0 26px 60px rgba(15,26,57,.24)', position: 'relative'}}>
        <div style={{position: 'absolute', left: Math.min(0, Math.max(width - iw * s, x)), top: Math.min(0, Math.max(height - ih * s, y)), width: iw * s, height: ih * s}}>
          <Img src={staticFile(src)} style={{width: '100%', height: '100%'}} />
          {boxes.map(([bx, by, bw, bh, delay], i) => (
            <div key={i} style={{position: 'absolute', left: bx * s, top: by * s, height: bh * s, width: bw * s * interpolate(f, [at + delay, at + delay + 9], [0, 1], clamp), background: 'rgba(250,204,21,.55)', mixBlendMode: 'multiply', borderRadius: 8}} />
          ))}
        </div>
      </div>
      <div style={{position: 'absolute', right: -16, top: -30}}><Pop at={at + 8} rot={5} from={1.6}><Pill bg={RED} size={32}>{stamp}</Pill></Pop></div>
    </div>
  );
};

export const Form = () => (
  <>
    <Head at={C.form.from} lines={['Form 1–30 Jan']} size={96} style={{position: 'absolute', top: 278, width: 1080}} />
    <div style={{...center, top: 470}}>
      <Rise at={SCENES.form.from} dist={500}>
        <Notice src="img/crpf.png" at={SCENES.form.from} iw={1190} ih={1684} view={[640, 420, 1.18]} boxes={[[590, 164, 420, 32, 16], [578, 193, 420, 32, 22]]} stamp="OFFICIAL NOTICE" />
      </Rise>
    </div>
  </>
);

export const Big = () => {
  const f = useCurrentFrame(), a = SCENES.big.from;
  const shake = f < a + 16 ? Math.sin(f * 2.4) * (a + 16 - f) * 1.1 : 0;
  return (
    <div style={{position: 'absolute', inset: 0, background: NAVY, transform: `translateX(${shake}px)`}}>
      <Head at={a + 2} lines={['Ab sabse', 'badi', 'bharti!']} size={170} color={['#fff', '#fff', YELLOW]} style={{position: 'absolute', top: 590, width: 1080}} />
      <div style={{...center, top: 1230}}><Pop at={a + 14}><Pill bg={RED} size={66}>#1 🔥</Pill></Pop></div>
    </div>
  );
};

export const Up = () => {
  const f = useCurrentFrame();
  const proofAt = cue('up2', 0.1), proofEnd = C.up3.from;
  return (
    <>
      <div style={{position: 'absolute', top: 268, left: 56}}><Pop at={C.up1.from} rot={-8}><Pill bg={AMBER} size={66}>#1</Pill></Pop></div>
      <Head at={C.up1.from} lines={['UP Police', 'Constable']} size={104} color={[NAVY, AMBER]} style={{position: 'absolute', top: 250, width: 1080}} />
      {f < proofAt ? (
        <div style={{...center, top: 800}}>
          <Pedestal w={560} h={260} top="#FBBF24" mid="#E08708" dark="#CB7704" label="#1 UP POLICE" at={C.up1.from}>
            <div style={{display: 'flex'}}><Person shirt="#B89A6A" dark="#8C7145" size={1.6} /><Person shirt="#B89A6A" dark="#8C7145" size={1.6} female /></div>
          </Pedestal>
        </div>
      ) : null}
      {f >= proofAt && f < proofEnd ? (
        <>
          <div style={{...center, top: 490}}><Pop at={proofAt}><div style={{display: 'flex', gap: 20, alignItems: 'baseline', background: '#fff', borderRadius: 28, padding: '0 44px', border: `5px solid ${AMBER}`}}>
            <span style={{fontWeight: 900, fontSize: 104, color: AMBER}}>{count(f, proofAt, 2954, 28)}</span><span style={{fontWeight: 800, fontSize: 46, color: NAVY}}>POSTS · 12th PASS</span></div></Pop></div>
          <div style={{...center, top: 690}}>
            <Rise at={proofAt} dist={500}>
              <Notice src="img/up.png" at={proofAt} iw={1190} ih={1684} view={[660, 1080, 1.2]} height={760} boxes={[[760, 958, 320, 30, 18], [760, 1304, 320, 30, 28]]} stamp="NOTICE · 10 DEC" />
            </Rise>
          </div>
        </>
      ) : null}
      {f >= proofEnd ? (
        <div style={{...center, top: 510}}>
          <Rise at={proofEnd}>
            <Card color={AMBER} title="2,954 POSTS" badge="12th PASS">
              <Row color={AMBER} at={proofEnd + 2} icon="👫" label="Civil Police" sub="ladke + ladkiyan" value="2,060" />
              <Row color={AMBER} at={proofEnd + 10} icon="🛡️" label="Special Security Force" sub="sirf ladke" value="894" />
              <Row color={AMBER} at={cue('up3', 0.45)} tone="hi" icon="💰" label="Salary" sub="Pay Level 3" value="₹21,700–69,100" />
              <Row color={AMBER} at={cue('up3', 0.7)} icon="🎂" label="Age (1 July 2026)" sub="aarakshit varg ko chhoot" value={<div style={{fontSize: 30, textAlign: 'right'}}>Ladke 18–22<br />Ladkiyan 18–25</div>} />
              <Row color={AMBER} at={C.up4.from} tone="alert" icon="⏳" label="LAST DATE" sub="pehle One Time Registration" value="10 JAN 2027" />
            </Card>
          </Rise>
        </div>
      ) : null}
      {f >= C.up4.from + 14 ? <div style={{...center, top: 1395}}><Pop at={C.up4.from + 14} rot={-4} from={2}>
        <div style={{border: `8px solid ${RED}`, color: RED, borderRadius: 22, padding: '0 34px', fontWeight: 900, fontSize: 58, background: 'rgba(255,255,255,.95)'}}>DER MAT KARNA!</div></Pop></div> : null}
    </>
  );
};

export const Cta = () => {
  const f = useCurrentFrame();
  const tap = cue('cta1', 0.36), type0 = cue('cta1', 0.55);
  const followed = f >= tap;
  const text = '12th pass';
  const typed = text.slice(0, Math.max(0, Math.floor((f - type0) / 3)));
  const cx = interpolate(f, [tap - 14, tap - 2], [900, 610], {...clamp, easing: Easing.out(Easing.cubic)});
  const cy = interpolate(f, [tap - 14, tap - 2], [950, 800], {...clamp, easing: Easing.out(Easing.cubic)});
  return (
    <>
      <Head at={C.cta1.from} lines={['Apply link', 'chahiye?']} size={116} color={[NAVY, ORANGE]} style={{position: 'absolute', top: 250, width: 1080}} />
      <div style={{...center, top: 600}}>
        <Rise at={C.cta1.from} dist={500}>
          <div style={{width: 900, background: '#fff', borderRadius: 60, border: `14px solid #111827`, padding: '40px 40px 50px', boxShadow: '0 30px 60px rgba(15,26,57,.25)'}}>
            <div style={{display: 'flex', alignItems: 'center', gap: 24}}>
              <div style={{width: 110, height: 110, borderRadius: 55, background: `linear-gradient(135deg, ${ORANGE}, #EC4899)`, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 58}}>📡</div>
              <div style={{flex: 1}}><div style={{fontWeight: 800, fontSize: 42, color: NAVY}}>@bhartiradar</div><div style={{fontWeight: 500, fontSize: 28, color: '#475569'}}>Sarkari bharti updates</div></div>
            </div>
            <div style={{marginTop: 30, height: 110, borderRadius: 22, background: followed ? '#0D9448' : '#1D63F0', color: '#fff', fontWeight: 800, fontSize: 46, display: 'flex', alignItems: 'center', justifyContent: 'center', transform: `scale(${f >= tap - 2 && f < tap + 3 ? 0.93 : 1})`}}>
              <span style={{marginRight: 14}}>1.</span>{followed ? 'Following ✓' : 'Follow'}
            </div>
            <div style={{marginTop: 38, fontWeight: 800, fontSize: 36, color: NAVY}}>2. Comment mein qualification likho 👇</div>
            <div style={{marginTop: 20, height: 120, borderRadius: 60, border: `4px solid ${f >= type0 ? ORANGE : '#CBD5E1'}`, display: 'flex', alignItems: 'center', padding: '0 40px', fontWeight: 700, fontSize: 46, color: typed ? NAVY : '#94A3B8', justifyContent: 'space-between'}}>
              <span>{typed || 'Add a comment…'}{typed && f % 16 < 8 ? '|' : ''}</span><span style={{color: '#1D63F0', fontWeight: 800}}>Post</span>
            </div>
            <Rise at={C.cta2.from} dist={80} style={{marginTop: 38, display: 'flex', gap: 20, alignItems: 'center', background: '#EFF6FF', border: '3px solid #BFDBFE', borderRadius: 30, padding: '24px 30px'}}>
              <span style={{fontSize: 56}}>📩</span><span style={{fontWeight: 800, fontSize: 36, color: BLUE}}>Official apply link aapke DM mein!</span>
            </Rise>
          </div>
        </Rise>
      </div>
      {f >= tap - 14 && f < tap + 16 ? <svg style={{position: 'absolute', left: cx, top: cy}} width="70" height="80" viewBox="0 0 24 28"><path d="M2 2 L2 22 L7.5 17 L11 26 L15 24.5 L11.5 16 L19 16 Z" fill="#fff" stroke="#000" strokeWidth="2" /></svg> : null}
      <Confetti at={tap} x={540} y={820} />
      <div style={{...center, top: 1420}}><Pop at={cue('cta2', 0.3)}><Pill size={38} bg={YELLOW} color={NAVY}>SAVE karo 🔖 · Dost ko SHARE karo</Pill></Pop></div>
    </>
  );
};
