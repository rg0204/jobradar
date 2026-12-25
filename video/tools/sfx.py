# Original sound effects and music bed, synthesised with the standard library (no samples, no licences).
import math, random, struct, wave
from pathlib import Path
SR = 48000
out = Path(__file__).resolve().parents[1] / "public" / "sfx"
out.mkdir(parents=True, exist_ok=True)
random.seed(7)

def save(name, s, peak=0.8):
    m = max(1e-9, max(abs(v) for v in s))
    with wave.open(str(out / f"{name}.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(v / m * peak * 32767)) for v in s))

def buf(sec): return [0.0] * int(sec * SR)
def noise(): return random.uniform(-1, 1)

def pop(name, f0, f1):
    b = buf(0.11); ph = 0
    for i in range(len(b)):
        t = i / SR; ph += 2 * math.pi * (f0 + (f1 - f0) * min(1, t / 0.05)) / SR
        b[i] = math.sin(ph) * math.exp(-t * 38) * min(1, t * 900)
    save(name, b, 0.7)
pop("pop", 420, 920); pop("pop2", 500, 1100); pop("pop3", 580, 1300)

b = buf(0.42); lp = hp = prev = 0
for i in range(len(b)):
    x = i / SR / 0.42
    lp += (0.03 + 0.35 * math.sin(math.pi * x) ** 2) * (noise() - lp)
    hp = 0.96 * (hp + lp - prev); prev = lp
    b[i] = hp * math.sin(math.pi * x) ** 1.6
save("whoosh", b, 0.75)

def thud(name, f, dec, sec, hit):
    b = buf(sec); ph = 0
    for i in range(len(b)):
        t = i / SR; ph += 2 * math.pi * f * (1 + 1.6 * math.exp(-t * 30)) / SR
        b[i] = math.sin(ph) * math.exp(-t * dec) + noise() * hit * math.exp(-t * 90)
    save(name, b, 0.9)
thud("boom", 48, 7, 0.7, 0.25); thud("stamp", 90, 16, 0.3, 0.6)

save("tick", [(noise() * 0.5 + math.sin(2 * math.pi * 2600 * i / SR)) * math.exp(-i / SR * 220) for i in range(int(0.03 * SR))], 0.45)
save("click", [noise() * math.exp(-i / SR * 300) + 0.6 * math.sin(2 * math.pi * 1500 * i / SR) * math.exp(-i / SR * 160) for i in range(int(0.05 * SR))], 0.7)

def chime(name, notes, step, sec):
    b = buf(sec)
    for n, f in enumerate(notes):
        start = int(n * step * SR)
        for i in range(start, len(b)):
            t = (i - start) / SR
            b[i] += (math.sin(2 * math.pi * f * t) + 0.3 * math.sin(2 * math.pi * f * 2.01 * t)) * math.exp(-t * 7) * min(1, t * 400)
    save(name, b, 0.65)
chime("ding", [1318.5, 1760], 0.07, 0.8)
chime("success", [784, 988, 1175, 1568], 0.065, 0.9)

# Music bed: 112 BPM, kick, soft hats and a four-chord bass with plucks.
beat = 60 / 112; total = 52
m = buf(total)
def add(at, sig):
    s = int(at * SR)
    for i, v in enumerate(sig):
        if s + i < len(m): m[s + i] += v
def kick():
    ph = 0; o = []
    for i in range(int(0.22 * SR)):
        t = i / SR; ph += 2 * math.pi * (50 + 90 * math.exp(-t * 35)) / SR
        o.append(math.sin(ph) * math.exp(-t * 15) * 0.9)
    return o
def hat(v):
    prev = 0; o = []
    for i in range(int(0.05 * SR)):
        n = noise(); o.append((n - prev) * math.exp(-i / SR * 110) * v); prev = n
    return o
def tone(f, sec, v, dec, harm=0.0):
    return [(math.sin(2 * math.pi * f * i / SR) + harm * math.sin(4 * math.pi * f * i / SR)) * math.exp(-i / SR * dec) * min(1, i / SR * 200) * v for i in range(int(sec * SR))]
K = kick()
roots = [55.0, 43.65, 65.41, 49.0]
chords = [[440, 523.25, 659.25], [349.23, 440, 523.25], [523.25, 659.25, 783.99], [392, 493.88, 587.33]]
for n in range(int(total / beat)):
    at = n * beat; bar = (n // 4) % 4
    add(at, K); add(at + beat / 2, hat(0.28)); add(at + beat * 0.75, hat(0.12))
    add(at + beat / 2, tone(roots[bar] * 2, beat * 0.45, 0.5, 6, 0.25))
    for j, k in enumerate([0, 1, 2, 1]):
        add(at + j * beat / 4, tone(chords[bar][k], 0.18, 0.07, 22))
save("music", m, 0.6)
print("ok")
