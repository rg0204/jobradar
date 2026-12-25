import D from '../public/vo/durations.json';
export const FPS = 30;
// Spoken clips in order, with the on-screen (Hinglish) caption for each.
export const CLIPS = [
  ['hook1', 'hook', '10th ya 12th pass ho? Ye 2 sarkari naukri miss mat karna!'],
  ['hook2', 'hook', 'Aur number 1 pe pure 2,954 posts hain'],
  ['crpf1', 'crpf', 'Number 2! CRPF Constable. Sirf 10th pass chahiye'],
  ['crpf2', 'crpf', 'Safai Karamchari, Kitchen Service, Ward Boy/Girl, aur Dhobi'],
  ['crpf3', 'crpf', 'Tankhwah ₹21,700 se shuru. Ladkiyon ke liye form free!'],
  ['form', 'form', 'Form 1 January se 30 January tak bharenge'],
  ['big', 'big', 'Ab sabse badi bharti!'],
  ['up1', 'up', 'Number 1 pe UP Police mein sipahi bharti!'],
  ['up2', 'up', '2,954 posts. Sirf 12th pass chahiye'],
  ['up3', 'up', 'Ladke aur ladkiyan dono! Salary ₹21,700 se shuru'],
  ['up4', 'up', 'Last date 10 January. Der mat karna!'],
  ['cta1', 'cta', 'Apply link chahiye? Follow karo aur comment mein qualification likho'],
  ['cta2', 'cta', 'Link DM mein bhejenge!'],
];
let at = 3;
export const C = {};
for (const [id, scene, text] of CLIPS) {
  const len = Math.round(D[id] * FPS);
  C[id] = {id, scene, text, from: at, len};
  // a breath after each line; a shorter one where the sentence carries on
  at += len + (id === 'cta1' || id === 'up1' ? 6 : 10);
}
export const SCENES = {};
for (const c of Object.values(C)) {
  if (!SCENES[c.scene]) SCENES[c.scene] = {from: c.from - 3, to: 0};
}
SCENES.hook.from = 0;
export const TOTAL = at + 30;
const names = Object.keys(SCENES);
names.forEach((n, i) => (SCENES[n].to = i < names.length - 1 ? SCENES[names[i + 1]].from : TOTAL));
// frame inside a clip, as a fraction of its length
export const cue = (id, frac = 0) => C[id].from + Math.round(C[id].len * frac);
