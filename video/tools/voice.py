# Run with the voice environment: ~/AI/voice-env/bin/python voice.py [line numbers...]
import sys
from pathlib import Path
from mlx_audio.audio_io import write
from mlx_audio.tts.utils import load

LINES = [
 "दसवीं या बारहवीं पास हो? ये दो सरकारी नौकरी मिस मत करना!",
 "और नंबर एक पे, पूरे दो हज़ार नौ सौ चौवन पोस्ट्स हैं।",
 "नंबर दो! सी आर पी एफ़ कॉन्स्टेबल। सिर्फ़ दसवीं पास चाहिए।",
 "सफ़ाई कर्मचारी, किचन सर्विस, और वार्ड बॉय, वार्ड गर्ल।",
 "सैलरी इक्कीस हज़ार सात सौ से शुरू। और लड़कियों की फ़ीस, बिल्कुल ज़ीरो!",
 "फ़ॉर्म एक से तीस जनवरी तक।",
 "अब सबसे बड़ी भर्ती!",
 "नंबर एक! यू पी पुलिस कॉन्स्टेबल। दो हज़ार नौ सौ चौवन पोस्ट्स, सिर्फ़ बारहवीं पास।",
 "लड़के और लड़कियाँ, दोनों! सैलरी इक्कीस हज़ार सात सौ से शुरू।",
 "लास्ट डेट दस जनवरी। देर मत करना!",
 "अप्लाई लिंक चाहिए? फ़ॉलो करो, और कमेंट में अपनी क्वालिफ़िकेशन लिखो।",
 "लिंक डी एम में भेजेंगे!",
]
out = Path(__file__).resolve().parents[1] / "public" / "vo"
model = load("maya-research/maya2-native")
want = [int(a) for a in sys.argv[1:]] or range(1, len(LINES) + 1)
for i in want:
    r = next(model.generate(LINES[i - 1], voice="Charvi", lang_code="hi"))
    write(str(out / f"raw{i:02d}.wav"), r.audio, r.sample_rate)
    print(i, f"{len(r.audio) / r.sample_rate:.2f}s")
