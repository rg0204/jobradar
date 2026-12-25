# Pick the clearest take for each line, trim the ends, speed up, then put a pause at every punctuation mark.
# A pause is only inserted where the audio is already quiet, so words are never cut.
import array, json, math, subprocess, wave
from pathlib import Path

vo = Path(__file__).resolve().parents[1] / "public" / "vo"
# line: (take, [phrases], [seconds of pause after each phrase but the last])
LINES = {
    "hook1": ("raw01", ["दसवीं या बारहवीं पास हो?", "ये दो सरकारी नौकरी", "मिस मत करना!"], [.45, .14]),
    "hook2": ("takes/h2a_1", ["और नंबर एक पर हैं,", "पूरे उनतीस सौ चौवन पोस्ट।"], [.22]),
    "crpf1": ("raw03", ["नंबर दो!", "सी आर पी एफ़ कॉन्स्टेबल।", "सिर्फ़ दसवीं पास चाहिए।"], [.40, .45]),
    "crpf2": ("takes/c2_2", ["सफ़ाई कर्मचारी,", "किचन सर्विस,", "वार्ड बॉय वार्ड गर्ल,", "और धोबी।"], [.28, .28, .24]),
    "crpf3": ("takes/t5_0", ["तनख्वाह,", "इक्कीस हज़ार सात सौ से शुरू।", "लड़कियों के लिए फ़ॉर्म", "बिल्कुल फ़्री!"], [.22, .50, .18]),
    "form": ("takes/n6_2", ["फ़ॉर्म,", "एक जनवरी से,", "तीस जनवरी तक भरे जाएँगे।"], [.22, .26]),
    "big": ("raw07", ["अब सबसे बड़ी भर्ती!"], []),
    "up1": ("takes/y8a_0", ["नंबर एक पर,", "उत्तर प्रदेश पुलिस में", "सिपाही भर्ती।"], [.40, .10]),
    "up2": ("takes/u2a_2", ["उनतीस सौ चौवन पोस्ट।", "सिर्फ़ बारहवीं पास चाहिए।"], [.40]),
    "up3": ("raw09", ["लड़के और लड़कियाँ,", "दोनों!", "सैलरी इक्कीस हज़ार सात सौ से शुरू।"], [.16, .45]),
    "up4": ("raw10", ["लास्ट डेट दस जनवरी।", "देर मत करना!"], [.45]),
    "cta1": ("raw11", ["अप्लाई लिंक चाहिए?", "फ़ॉलो करो,", "और कमेंट में अपनी क्वालिफ़िकेशन लिखो।"], [.50, .32]),
    "cta2": ("raw12", ["लिंक डी एम में भेजेंगे!"], []),
}
F = ("silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.03,areverse,"
     "silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.06,areverse,"
     "atempo=1.21,highpass=f=80,acompressor=threshold=-18dB:ratio=3:attack=5:release=80,loudnorm=I=-16:TP=-2:LRA=7")

def db(samples):
    return 10 * math.log10(sum(v * v for v in samples) / max(1, len(samples)) / 32768 ** 2 + 1e-12)

durs = {}
for name, (take, phrases, pauses) in LINES.items():
    tmp = vo / f"_{name}.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(vo / f"{take}.wav"), "-af", F, "-ar", "48000", "-ac", "1", str(tmp)], check=True)
    with wave.open(str(tmp)) as w:
        sr = w.getframerate()
        a = array.array("h", w.readframes(w.getnframes()))
    win, hop = int(.05 * sr), int(.01 * sr)
    env = [db(a[i:i + win]) for i in range(0, max(1, len(a) - win), hop)]
    loud = sorted(env)[int(len(env) * .8)]
    total = sum(len(p) for p in phrases)
    cuts, done, last = [], 0, 0
    for phrase, pause in zip(phrases, pauses):
        done += len(phrase)
        guess = int(done / total * len(env))
        lo, hi = max(last + 30, guess - 55), min(len(env) - 20, guess + 55)
        if lo >= hi:
            continue
        best = min(range(lo, hi), key=lambda i: env[i] + abs(i - guess) * .12)
        if env[best] > loud - 14:
            print(f"  {name}: no quiet spot after '{phrase}', left as recorded")
            continue
        # measure the pause already there, and add only what is missing
        l = r = best
        while l > 0 and env[l - 1] < loud - 20: l -= 1
        while r < len(env) - 1 and env[r + 1] < loud - 20: r += 1
        have = (r - l) * .01 + (.05 if env[best] < loud - 20 else 0)
        add = max(0.0, pause - have)
        cuts.append((best * hop + win // 2, int(add * sr)))
        last = best
    out, prev, fade = array.array("h"), 0, int(.008 * sr)
    for at, n in cuts:
        seg = a[prev:at]
        for i in range(min(fade, len(seg))):
            seg[-1 - i] = int(seg[-1 - i] * i / fade)
        out += seg + array.array("h", bytes(2 * n))
        tail = a[at:at + fade]
        for i in range(len(tail)):
            a[at + i] = int(tail[i] * i / fade)
        prev = at
    out += a[prev:]
    with wave.open(str(vo / f"{name}.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(out.tobytes())
    tmp.unlink()
    durs[name] = round(len(out) / sr, 3)
    print(name, durs[name], "pauses added:", [round(n / sr, 2) for _, n in cuts])
(vo / "durations.json").write_text(json.dumps(durs))
print("total", round(sum(durs.values()), 1))

# The compressor and an added pause blur some takes, so these get the gentle chain only.
for name, take in {"form": "takes/n6_2", "up2": "takes/u2a_2"}.items():
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(vo / f"{take}.wav"), "-af",
                    "adelay=120,apad=pad_dur=0.15,atempo=1.21,loudnorm=I=-16:TP=-2:LRA=7", "-ar", "48000", "-ac", "1", str(vo / f"{name}.wav")], check=True)
    with wave.open(str(vo / f"{name}.wav")) as w:
        durs[name] = round(w.getnframes() / w.getframerate(), 3)
(vo / "durations.json").write_text(json.dumps(durs))
