import json
import os
import random
import subprocess
import time
from datetime import datetime, timezone, timedelta
import requests
from google import genai
from google.genai import types
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# ==========================================================
# செட்டிங்ஸ் — ₹1,100 மாதாந்திர பட்ஜெட் & 1080x1920 Full HD (60fps)
# ==========================================================
NUM_SCENES = 5
MAX_VIDEO_SECONDS = 59.0        # Shorts & Reels-க்காக 60 விநாடிக்குள் துல்லியமாக இருக்க

SHOW_ENGLISH_SUBTITLES = True   # சப்டைட்டில் வேண்டாம் என்றால் False என மாற்றவும்
SUBTITLE_FONT_SIZE = 8          # சிறிய அளவு: 8 அல்லது 9 | முக்கியக் காட்சிகளை மறைக்காதவாறு

# வீடியோ முடிவில் சேரும் இயல்பான தமிழ் சப்ஸ்கிரைப் குரல்
SUBSCRIBE_OUTRO_TAMIL = "இந்த மாதிரி இன்னும் பல சுவாரசியமான தகவல்களுக்கு, இப்பவே சேனலை சப்ஸ்கிரைப் பண்ணிக்கோங்க."
SUBSCRIBE_OUTRO_ENGLISH = "Subscribe for more wild facts."

# ஒவ்வொரு வீடியோவுக்கும் ஆண்/பெண் குரல் தானாக மாறும்
TAMIL_VOICES = [
    "ta-IN-ValluvarNeural",     # ஆண் குரல்
    "ta-IN-PallaviNeural",      # பெண் குரல்
]
VOICE_RATE = "-2%"

HISTORY_FILE = "history.txt"
MAX_HISTORY_IN_PROMPT = 80

SLOT_7PM_TOPICS = [
    "இயற்கை மற்றும் விலங்குகளின் விசித்திரமான, யாரும் எளிதில் நம்பாத நடத்தை அல்லது நிகழ்வு",
    "அறிவியல் மற்றும் விண்வெளியில் நடந்த வினோதமான, வியப்பூட்டும் உண்மைத் தகவல்",
    "மனித உடல் அல்லது மூளை பற்றிய விசித்திரமான, அதிர்ச்சியூட்டும் உண்மை",
    "கடலுக்கு அடியில் உள்ள விசித்திரமான உயிரினங்கள் அல்லது அரிய இயற்கை அதிசயம்",
]

SLOT_10PM_TOPICS = [
    "வரலாறு மற்றும் பண்டைய நாகரிகங்களில் பதிவான விசித்திரமான, சுவாரசியமான ரகசியம்",
    "உலகில் உள்ள விசித்திரமான இடங்கள் அல்லது யாராலும் விளக்க முடியாத அரிய நிகழ்வு",
    "பழங்கால கண்டுபிடிப்புகள் அல்லது மர்மமான புராதன இடங்கள் பற்றிய சுவாரசியத் தகவல்",
    "உலக நாடுகளில் உள்ள விசித்திரமான சட்டங்கள், பழக்கவழக்கங்கள் அல்லது அரிய உண்மை",
]

# Google AI பட மாடல்கள் (முதலில் Nano Banana 2.1, பிஸியாக இருந்தால் 3.1 Flash Lite Image)
IMAGE_MODELS = ["gemini-nano-banana-2.1", "gemini-3.1-flash-lite-image"]

# பாதுகாப்பான இணைப்புகள்
TOKEN_URI = "https" + "://oauth2.googleapis.com/token"
YOUTUBE_SCOPE = "https" + "://www.googleapis.com/auth/youtube.upload"
YT_SHORTS_BASE = "https" + "://youtube.com/shorts/"
GRAPH_API_BASE = "https" + "://graph.facebook.com/v21.0"
GITHUB_API_BASE = "https" + "://api.github.com"


def get_genai_client():
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip())


def load_past_topics():
    """history.txt கோப்பில் உள்ள பழைய தலைப்புகளைப் படித்தல்"""
    if not os.path.exists(HISTORY_FILE):
        return []
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]
    return lines[-MAX_HISTORY_IN_PROMPT:]


def save_topic_to_history(title):
    """புதிய தலைப்பை history.txt கோப்பில் சேமித்தல்"""
    clean_title = title.replace("#Shorts", "").strip()
    if not clean_title:
        return
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(f"{clean_title}\n")
    print(f"  [History] '{clean_title}' தலைப்பு {HISTORY_FILE}-ல் சேமிக்கப்பட்டது.")


def generate_strange_info(client, num_scenes, past_topics):
    """Gemini AI மூலம் இயல்பான வேகத்தில் 55-59 விநாடி ஸ்கிரிப்ட், மாறுபட்ட காட்சி வேகம் மற்றும் சுருக்கமான சப்டைட்டில் உருவாக்குதல்"""
    ist = timezone(timedelta(hours=5, minutes=30))
    now_ist = datetime.now(ist)
    today_str = now_ist.strftime("%Y-%m-%d %I:%M %p IST")

    # 7 PM மற்றும் 10 PM நேரங்களுக்கு வெவ்வேறு தலைப்புப் பிரிவுகள்
    if now_ist.hour < 21:
        topic = random.choice(SLOT_7PM_TOPICS)
        slot_label = "இரவு 7 மணிப் பதிவு (7 PM Edition)"
    else:
        topic = random.choice(SLOT_10PM_TOPICS)
        slot_label = "இரவு 10 மணிப் பதிவு (10 PM Edition)"

    words_per_scene = "16 முதல் 20"

    history_rule = ""
    if past_topics:
        joined_topics = "\n".join(f"- {t}" for t in past_topics)
        history_rule = (
            "\nமுக்கிய விதி (மீண்டும் வரக்கூடாது): கீழே உள்ள தலைப்புகள் ஏற்கனவே வீடியோவாகப் போடப்பட்டுவிட்டன. "
            "இவற்றையோ, வேறு வார்த்தைகளில் எழுதப்பட்ட இவற்றின் அதே மையப் பொருள்/நிகழ்வையோ கண்டிப்பாகத் தவிர்த்து, "
            "முற்றிலும் புதிய தகவலை மட்டும் எழுது:\n"
            f"{joined_topics}\n"
        )

    scene_examples = ",\n        ".join(
        [
            f'{{"tamil_text": "காட்சி {i + 1} இயல்பான பேச்சுத்தமிழ் விளக்கம்", '
            f'"english_subtitle": "Short punchy subtitle for scene {i + 1}", '
            f'"pace": "slow_mystery", '
            f'"pan": "center", '
            f'"image_prompt": "Scene {i + 1} detailed cinematic English visual prompt"}}'
            for i in range(num_scenes)
        ]
    )

    models_to_try = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.5-flash-lite"]
    info_data = None

    for length_try in range(2):
        extra_rule = ""
        if length_try == 1:
            extra_rule = (
                "\nமுக்கிய எச்சரிக்கை: முந்தைய விளக்கம் மிகவும் சிறியதாக இருந்தது. "
                f"இந்த முறை ஒவ்வொரு காட்சியிலும் கட்டாயம் {words_per_scene} தமிழ் வார்த்தைகள் "
                "இருக்கும்படி (மொத்தம் 85 முதல் 100 தமிழ் வார்த்தைகள்) எழுது."
            )

        prompt = f"""
        இன்றைய நேரம்: {today_str} ({slot_label})
        தகவல் வகை: {topic}
        {history_rule}
        "தினமும் ஒரு விசித்திரமான தகவல்" என்ற தலைப்பில் YouTube Shorts, Facebook மற்றும் Instagram Reels-க்காக (கடைசி சப்ஸ்கிரைப் வாக்கியத்துடன் சேர்த்து மொத்தம் 54 முதல் 58 விநாடிகள் ஓடும் அளவுக்கு — குரல் வேகத்தை மாற்றத் தேவையில்லாத அளவுக்கு) ஒரே ஒரு விசித்திரமான, தனித்துவமான உண்மைத் தகவலை மட்டும் சுவாரசியமாக விளக்கும் தமிழ் ஸ்கிரிப்ட் உருவாக்கு. அதை சரியாக {num_scenes} காட்சிகளாக (scenes) பிரித்துக் கொடு.{extra_rule}

        விதிகள்:
        1. முதல் காட்சி (Scene 1 - முதல் 2–3 விநாடி Hook): "இன்று நாம்...", "வாங்க பார்க்கலாம்..." போன்ற சாதாரண முன்னுரைகளைத் தவிர்த்து, உடனே யோசிக்க வைக்கும் முரண்பாடு (Paradox), அதிர்ச்சி தரும் எண், அல்லது கவனத்தை இழுக்கும் கேள்வியுடன் நேரடியாகத் தொடங்க வேண்டும். முதல் காட்சியின் படமும் (image_prompt) கண்களை உடனே இழுக்கும் உயர்-முரண்பாடு (high-contrast visual) கொண்டதாக இருக்க வேண்டும்.
        2. நடுக் காட்சிகள் (Scenes 2–4): அந்த விசித்திரமான உண்மை எப்படி நடக்கிறது என்பதை எளிமையாகவும் சுவாரசியமாகவும் விளக்க வேண்டும். முக்கியமான திருப்பம் (twist/reveal) வரும் காட்சிகளில் சற்று அழுத்தமான, நெருக்கமான காட்சிகள் அமைய வேண்டும்.
        3. கடைசி காட்சி (Scene 5): மனதைக் கவரும் அல்லது வியப்பூட்டும் ஒரு முக்கிய உண்மை/முடிவு இருக்க வேண்டும்.
        4. ஒவ்வொரு காட்சியின் tamil_text-ம் கட்டாயம் {words_per_scene} தமிழ் வார்த்தைகளில் (மொத்தம் 82 முதல் 98 தமிழ் வார்த்தைகள்), செய்தி வாசிப்பது போல் இல்லாமல், ஒரு YouTuber நண்பரிடம் சுவாரசியமாகப் பேசுவது போல் இயல்பான பேச்சுத்தமிழில் இருக்க வேண்டும். சரியான இடங்களில் கமா (,) மற்றும் முற்றுப்புள்ளி (.) இட்டு எழுது. எமோஜி, ஸ்டார் (*), ஹேஷ்டேக் (#), அடைப்புக்குறி எதுவும் வேண்டாம்.
        5. ஒவ்வொரு காட்சியின் english_subtitle-ம் கீழே சிறியதாக வரும்; முக்கியக் காட்சிப் பொருட்களை மறைக்காதவாறு மிகச் சுருக்கமாகவும் தெளிவாகவும் (8 முதல் 11 ஆங்கில வார்த்தைகளுக்குள்) இருக்க வேண்டும்.
        6. ஒவ்வொரு காட்சிக்கும் "pace" மதிப்பை "slow_mystery" (அமைதியான/மர்மமான காட்சி) அல்லது "intense_twist" (முக்கியத் திருப்பம்/அழுத்தமான காட்சி) என இரண்டில் ஒன்றைத் தேர்ந்தெடு.
        7. ஒவ்வொரு காட்சிக்கும் "pan" மதிப்பை "center", "left_to_right", "right_to_left", அல்லது "top_to_bottom" என மாற்றித் தேர்ந்தெடு.
        8. ஒவ்வொரு image_prompt-ம் அந்தக் காட்சியின் ஒளி, சூழல், கேமரா கோணம் ஆகியவற்றை 25-35 ஆங்கில வார்த்தைகளில் 8K நிஜ சினிமா காட்சி போலத் தெளிவாக விவரிக்க வேண்டும் (படத்தில் எந்த எழுத்தும்/text-ம் வரக்கூடாது, மிக வன்முறையான காட்சிகளைத் தவிர்க்கவும்).

        கீழே உள்ள சரியான JSON வடிவத்தில் மட்டும் பதில் கொடு:
        {{
          "title": "விசித்திரமான தகவலைக் கூறும் கவர்ச்சியான தமிழ் தலைப்பு (75 எழுத்துகளுக்குள், கடைசியில் #Shorts சேர்க்கவும்)",
          "description": "இந்த விசித்திரமான தகவலின் 2 வரி தமிழ் சுருக்கம் மற்றும் #Shorts #StrangeFacts #TamilFacts #UnknownFacts #TamilShorts ஹேஷ்டேக்குகள்",
          "tags": ["Strange Facts Tamil", "Unknown Facts Tamil", "Tamil Facts", "Science Facts Tamil", "Shorts"],
          "scenes": [
            {scene_examples}
          ]
        }}
        """

        response = None
        last_error = None

        for attempt in range(3):
            for model_name in models_to_try:
                try:
                    print(f"  {model_name} மூலம் விசித்திரத் தகவல் எழுதப்படுகிறது (சுற்று {attempt + 1})...")
                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=types.GenerateContentConfig(response_mime_type="application/json"),
                    )
                    break
                except Exception as exc:
                    last_error = exc
                    print(f"  {model_name} தற்காலிக பிஸி: {exc}")
                    time.sleep(5)
            if response is not None:
                break
            time.sleep(15)

        if response is None:
            raise last_error

        raw_text = response.text.strip()
        if raw_text.startswith("```"):
            raw_text = raw_text.strip("`").replace("json\n", "", 1).strip()

        parsed = json.loads(raw_text)
        scenes = parsed.get("scenes", [])[:num_scenes]
        total_words = sum(len(s.get("tamil_text", "").split()) for s in scenes)
        info_data = parsed

        if len(scenes) >= num_scenes and total_words >= 75:
            print(f"  மொத்த தமிழ் வார்த்தைகள்: {total_words}")
            break

        print(f"  ஸ்கிரிப்ட் சற்று சிறியது ({total_words} வார்த்தைகள்) — 58 விநாடிக்கு ஏற்றபடி விரிவாக்கப்படுகிறது...")

    return info_data


def format_srt_time(seconds):
    ms = max(0, int(round(seconds * 1000)))
    hours = ms // 3600000
    ms %= 3600000
    minutes = ms // 60000
    ms %= 60000
    secs = ms // 1000
    ms %= 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def split_subtitle_chunks(text, max_words=5):
    """கீழே வரும் சப்டைட்டில் காட்சியின் முக்கியப் பகுதியை மறைக்காதவாறு சிறிய துண்டுகளாகப் பிரித்தல்"""
    words = text.strip().split()
    if not words:
        return []
    if len(words) <= max_words:
        return [" ".join(words)]

    num_chunks = (len(words) + max_words - 1) // max_words
    chunk_size = (len(words) + num_chunks - 1) // num_chunks
    return [
        " ".join(words[i : i + chunk_size])
        for i in range(0, len(words), chunk_size)
    ]


def get_audio_duration(filepath):
    output = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            filepath,
        ]
    )
    return float(output.decode().strip())


def synth_tts_segment(text, out_file, voice_name):
    for attempt in range(3):
        try:
            subprocess.run(
                [
                    "edge-tts",
                    "--voice",
                    voice_name,
                    f"--rate={VOICE_RATE}",
                    "--text",
                    text,
                    "--write-media",
                    out_file,
                ],
                check=True,
            )
            return get_audio_duration(out_file)
        except Exception as exc:
            if attempt == 2:
                raise exc
            time.sleep(2)


def create_voice_and_english_subtitles(scenes):
    """ஆண்/பெண் தமிழ் குரலை மாற்றி உருவாக்கி இயல்பான வேகத்தில் 60 விநாடிக்குள் பொருத்துதல்"""
    selected_voice = random.choice(TAMIL_VOICES)
    print(f"  தேர்ந்தெடுக்கப்பட்ட தமிழ் குரல்: {selected_voice} (வேகம்: {VOICE_RATE})")

    seg_files = []
    scene_durations = []
    subtitle_segments = []

    for idx, scene in enumerate(scenes):
        tamil_text = scene["tamil_text"].strip()
        english_text = scene.get("english_subtitle", "").strip()
        seg_file = f"seg_{idx}.mp3"

        seg_dur = synth_tts_segment(tamil_text, seg_file, selected_voice)
        seg_files.append(seg_file)
        scene_durations.append(seg_dur)
        subtitle_segments.append((seg_dur, english_text))

    # இறுதியில் இயல்பான தமிழ் சப்ஸ்கிரைப் குரலைச் சேர்த்தல்
    outro_file = "seg_outro.mp3"
    outro_dur = synth_tts_segment(SUBSCRIBE_OUTRO_TAMIL, outro_file, selected_voice)
    seg_files.append(outro_file)
    scene_durations[-1] += outro_dur
    subtitle_segments.append((outro_dur, SUBSCRIBE_OUTRO_ENGLISH))

    with open("audio_concat.txt", "w", encoding="utf-8") as f:
        for sf in seg_files:
            f.write(f"file '{sf}'\n")

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            "audio_concat.txt",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-ar",
            "48000",
            "-ac",
            "2",
            "voice_raw.m4a",
        ],
        check=True,
    )

    raw_total = sum(scene_durations)

    if raw_total > 59.5:
        speed = min(raw_total / MAX_VIDEO_SECONDS, 1.35)
        print(f"  ஆடியோ {raw_total:.1f}s ஆக இருந்தது — {MAX_VIDEO_SECONDS:.0f}s-க்குள் சரிசெய்யப்படுகிறது...")
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                "voice_raw.m4a",
                "-filter:a",
                f"atempo={speed:.4f}",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-ar",
                "48000",
                "-ac",
                "2",
                "voice.m4a",
            ],
            check=True,
        )
        scene_durations = [d / speed for d in scene_durations]
        subtitle_segments = [(d / speed, txt) for d, txt in subtitle_segments]
    else:
        print(f"  ஆடியோ இயல்பான நீளத்தில் ({raw_total:.1f}s) உள்ளது — atempo மாற்றம் தேவையில்லை.")
        os.replace("voice_raw.m4a", "voice.m4a")

    srt_entries = []
    current_time = 0.0
    srt_index = 1

    for seg_dur, english_text in subtitle_segments:
        chunks = split_subtitle_chunks(english_text, max_words=5)
        if chunks:
            total_chars = sum(max(1, len(c)) for c in chunks)
            chunk_start = current_time
            for c_idx, chunk in enumerate(chunks):
                if c_idx == len(chunks) - 1:
                    chunk_end = current_time + seg_dur - 0.05
                else:
                    chunk_dur = seg_dur * (max(1, len(chunk)) / total_chars)
                    chunk_end = chunk_start + chunk_dur

                if chunk_end <= chunk_start:
                    chunk_end = chunk_start + 0.3

                srt_entries.append(
                    f"{srt_index}\n"
                    f"{format_srt_time(chunk_start)} --> {format_srt_time(chunk_end)}\n"
                    f"{chunk}\n"
                )
                srt_index += 1
                chunk_start = chunk_end

        current_time += seg_dur

    with open("english_subs.srt", "w", encoding="utf-8") as f:
        f.write("\n".join(srt_entries))

    return "voice.m4a", scene_durations, current_time


def generate_google_ai_images(client, prompts):
    """Google Gemini பட மாடல்கள் மூலம் 9:16 இயல்பு உயர் தரப் படங்களை உருவாக்குதல்"""
    image_files = []
    style_suffix = (
        " Vertical 9:16 portrait composition, cinematic photorealistic film still, "
        "shot on 35mm cinema lens, dramatic volumetric lighting, sharp focus, "
        "keep key visual subject in upper-middle frame leaving bottom margin clear, "
        "rich dark moody atmosphere, realistic textures, strictly no text, no watermark."
    )

    for idx, scene_prompt in enumerate(prompts):
        full_prompt = f"{scene_prompt}.{style_suffix}"
        saved = False

        for attempt in range(2):
            for model_name in IMAGE_MODELS:
                try:
                    print(
                        f"  Google படம் {idx + 1}/{len(prompts)} உருவாக்கப்படுகிறது "
                        f"({model_name}, முயற்சி {attempt + 1})..."
                    )
                    response = client.models.generate_content(
                        model=model_name,
                        contents=full_prompt,
                        config=types.GenerateContentConfig(
                            response_modalities=["IMAGE"],
                            image_config=types.ImageConfig(
                                aspect_ratio="9:16",
                            ),
                        ),
                    )

                    parts = getattr(response, "parts", None)
                    if not parts and getattr(response, "candidates", None):
                        parts = response.candidates[0].content.parts

                    for part in parts or []:
                        if getattr(part, "thought", False):
                            continue
                        inline = getattr(part, "inline_data", None)
                        if inline and getattr(inline, "data", None):
                            mime = getattr(inline, "mime_type", "image/png") or "image/png"
                            ext = "jpg" if "jpeg" in mime else "png"
                            filename = f"scene_{idx}.{ext}"
                            with open(filename, "wb") as f:
                                f.write(inline.data)
                            image_files.append(filename)
                            saved = True
                            break

                    if saved:
                        break
                    print(f"  {model_name} படம் திருப்பி அனுப்பவில்லை; மீண்டும் முயற்சி...")
                except Exception as exc:
                    print(f"  {model_name} பிழை: {exc}")
                    time.sleep(4)

            if saved:
                break
            time.sleep(8)

        if not saved and image_files:
            image_files.append(image_files[-1])

        time.sleep(2)

    if not image_files:
        raise RuntimeError(
            "Google AI படங்களை உருவாக்க முடியவில்லை. Paid Billing மற்றும் Spend Cap வரம்பைச் சரிபார்க்கவும்."
        )

    while len(image_files) < len(prompts):
        image_files.append(image_files[-1])

    return image_files


def prepare_final_audio(voice_file):
    """குரலுக்கு Podcast-Mic தரம் (EQ) மற்றும் bgm.mp3 இருந்தால் பின்னணி இசை சேர்த்தல்"""
    voice_eq = "highpass=f=80,equalizer=f=200:t=q:w=1:g=2.5,equalizer=f=3500:t=q:w=1.5:g=2,dynaudnorm"
    if os.path.exists("bgm.mp3"):
        print("  bgm.mp3 கண்டறியப்பட்டது — Podcast EQ & பின்னணி இசை சேர்க்கப்படுகிறது...")
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                voice_file,
                "-stream_loop",
                "-1",
                "-i",
                "bgm.mp3",
                "-filter_complex",
                f"[0:a]{voice_eq},volume=1.0[v];[1:a]volume=0.12[b];[v][b]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map",
                "[aout]",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-ar",
                "48000",
                "-ac",
                "2",
                "final_audio.m4a",
            ],
            check=True,
        )
        return "final_audio.m4a"

    print("  Podcast EQ ஃபில்டர் குரலுக்குச் சேர்க்கப்படுகிறது...")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            voice_file,
            "-af",
            voice_eq,
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-ar",
            "48000",
            "-ac",
            "2",
            "final_audio.m4a",
        ],
        check=True,
    )
    return "final_audio.m4a"


def build_story_video(image_files, scene_durations, scenes, audio_file):
    """அமைதியான காட்சிகளுக்கு மெதுவான Zoom/Pan மற்றும் திருப்பங்களுக்கு அழுத்தமான Zoom-உடன் 1080x1920 (60fps) வீடியோ"""
    fps = 60
    clip_files = []
    fallback_pans = ["left_to_right", "right_to_left", "top_to_bottom", "center"]

    for idx, (img_path, scene_dur) in enumerate(zip(image_files, scene_durations)):
        clip_name = f"clip_{idx}.mp4"
        frames = max(60, int(round(scene_dur * fps)) + 6)
        denom = max(1, frames - 1)
        fade_out_start = max(0.3, scene_dur - 0.25)
        scene_meta = scenes[idx] if idx < len(scenes) else {}
        pace = scene_meta.get("pace", "slow_mystery")
        pan = scene_meta.get("pan", fallback_pans[idx % len(fallback_pans)])

        if pan == "left_to_right":
            x_expr = f"(iw-iw/zoom)*on/{denom}"
            y_expr = "ih/2.2-(ih/zoom/2)"
        elif pan == "right_to_left":
            x_expr = f"(iw-iw/zoom)*(1-on/{denom})"
            y_expr = "ih/2.2-(ih/zoom/2)"
        elif pan == "top_to_bottom":
            x_expr = "iw/2-(iw/zoom/2)"
            y_expr = f"(ih-ih/zoom)*0.75*on/{denom}"
        else:
            x_expr = "iw/2-(iw/zoom/2)"
            y_expr = "ih/2.2-(ih/zoom/2)"

        if pace == "intense_twist":
            # முக்கியத் திருப்பம் / அழுத்தமான காட்சி: சற்று வேகமான Zoom மற்றும் தெளிவான Contrast
            zoom_filter = (
                f"zoompan=z='min(zoom+0.00045,1.24)':"
                f"x='{x_expr}':y='{y_expr}':"
                f"d={frames}:s=1080x1920:fps={fps}"
            )
            eq_filter = "eq=contrast=1.10:saturation=1.12"
        elif idx % 2 == 0:
            # அமைதியான / மர்மமான காட்சி: மெதுவான Zoom In
            zoom_filter = (
                f"zoompan=z='min(zoom+0.00022,1.15)':"
                f"x='{x_expr}':y='{y_expr}':"
                f"d={frames}:s=1080x1920:fps={fps}"
            )
            eq_filter = "eq=contrast=1.03:saturation=1.05"
        else:
            # அமைதியான / மர்மமான காட்சி: மெதுவான Zoom Out
            zoom_filter = (
                f"zoompan=z='if(lte(on,1),1.15,max(1.0,zoom-0.00022))':"
                f"x='{x_expr}':y='{y_expr}':"
                f"d={frames}:s=1080x1920:fps={fps}"
            )
            eq_filter = "eq=contrast=1.03:saturation=1.05"

        vf_chain = (
            f"scale=1620:2880:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop=1620:2880,{zoom_filter},"
            f"unsharp=5:5:0.5:5:5:0.0,"
            f"{eq_filter},"
            f"fade=t=in:st=0:d=0.25,fade=t=out:st={fade_out_start:.2f}:d=0.25,"
            f"format=yuv420p"
        )

        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                img_path,
                "-vf",
                vf_chain,
                "-t",
                f"{scene_dur:.2f}",
                "-c:v",
                "libx264",
                "-crf",
                "14",
                "-preset",
                "fast",
                "-pix_fmt",
                "yuv420p",
                "-an",
                clip_name,
            ],
            check=True,
        )
        clip_files.append(clip_name)

    with open("concat.txt", "w", encoding="utf-8") as f:
        for cf in clip_files:
            f.write(f"file '{cf}'\n")

    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        "concat.txt",
        "-i",
        audio_file,
    ]

    if (
        SHOW_ENGLISH_SUBTITLES
        and os.path.exists("english_subs.srt")
        and os.path.getsize("english_subs.srt") > 0
    ):
        subtitle_style = (
            f"FontName=Noto Sans,FontSize={SUBTITLE_FONT_SIZE},"
            "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
            "BorderStyle=1,Outline=1.2,Shadow=1,Alignment=2,MarginV=45"
        )
        cmd += ["-vf", f"subtitles=english_subs.srt:force_style='{subtitle_style}'"]

    cmd += [
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-c:v",
        "libx264",
        "-profile:v",
        "high",
        "-level",
        "4.2",
        "-crf",
        "18",
        "-maxrate",
        "8M",
        "-bufsize",
        "16M",
        "-preset",
        "medium",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-shortest",
        "final_story_short.mp4",
    ]

    subprocess.run(cmd, check=True)
    return "final_story_short.mp4"


def upload_to_youtube(video_path, data):
    """1. YouTube Shorts-ல் பதிவேற்றுதல்"""
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"].strip(),
        token_uri=TOKEN_URI,
        client_id=os.environ["YOUTUBE_CLIENT_ID"].strip(),
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"].strip(),
        scopes=[YOUTUBE_SCOPE],
    )

    youtube = build("youtube", "v3", credentials=creds)
    privacy = os.environ.get("PRIVACY_STATUS", "").strip().lower()
    if privacy not in ("public", "private", "unlisted"):
        privacy = "private"

    title = data["title"].strip()
    if "#Shorts" not in title and len(title) <= 90:
        title = f"{title} #Shorts"

    body = {
        "snippet": {
            "title": title[:95],
            "description": data["description"],
            "tags": data.get("tags", ["Strange Facts Tamil", "Shorts"]),
            "categoryId": "24",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(
        video_path, chunksize=1024 * 1024, resumable=True, mimetype="video/mp4"
    )
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        _, response = request.next_chunk()

    video_id = response["id"]
    print(f"  [YouTube] வெற்றிகரமாக அப்லோட் ஆனது! {YT_SHORTS_BASE}{video_id}")


def upload_to_facebook_page(video_path, data):
    """2. Facebook Page-ல் நேரடியாக வீடியோ பதிவேற்றுதல்"""
    fb_page_id = os.environ.get("FB_PAGE_ID", "").strip()
    fb_token = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()

    if not fb_page_id or not fb_token:
        print("  [Facebook] FB_PAGE_ID அல்லது FB_PAGE_ACCESS_TOKEN இல்லை — தவிர்க்கப்படுகிறது.")
        return

    caption = f"{data['title'].replace('#Shorts', '').strip()}\n\n{data['description'].replace('#Shorts', '#Reels')}"

    try:
        with open(video_path, "rb") as vf:
            resp = requests.post(
                f"{GRAPH_API_BASE}/{fb_page_id}/videos",
                data={
                    "access_token": fb_token,
                    "title": data["title"].replace("#Shorts", "").strip()[:95],
                    "description": caption,
                },
                files={"source": ("short.mp4", vf, "video/mp4")},
                timeout=180,
            )
        result = resp.json()
        if "id" in result:
            print(f"  [Facebook] Page-ல் வெற்றிகரமாக அப்லோட் ஆனது! Video ID: {result['id']}")
        else:
            print(f"  [Facebook] அப்லோட் பிழை: {result}")
    except Exception as exc:
        print(f"  [Facebook] விதிவிலக்கு பிழை (YouTube பாதிக்கப்படவில்லை): {exc}")


def upload_to_instagram_reels(video_path, data):
    """3. தற்காலிக GitHub Release URL வழியாக Instagram Reels-ல் பதிவேற்றுதல்"""
    ig_user_id = os.environ.get("IG_USER_ID", "").strip()
    ig_token = os.environ.get("IG_ACCESS_TOKEN", "").strip()
    gh_token = os.environ.get("GITHUB_TOKEN", "").strip()
    gh_repo = os.environ.get("GITHUB_REPOSITORY", "").strip()

    if not ig_user_id or not ig_token:
        print("  [Instagram] IG_USER_ID அல்லது IG_ACCESS_TOKEN இல்லை — தவிர்க்கப்படுகிறது.")
        return

    if not gh_token or not gh_repo:
        print("  [Instagram] தற்காலிக URL உருவாக்க GITHUB_TOKEN / GITHUB_REPOSITORY தேவை.")
        return

    gh_headers = {
        "Authorization": f"Bearer {gh_token}",
        "Accept": "application/vnd.github+json",
    }
    tag_name = f"temp-ig-{int(time.time())}"
    release_id = None

    try:
        rel_resp = requests.post(
            f"{GITHUB_API_BASE}/repos/{gh_repo}/releases",
            headers=gh_headers,
            json={"tag_name": tag_name, "name": tag_name, "prerelease": True},
            timeout=30,
        )
        rel_data = rel_resp.json()
        release_id = rel_data.get("id")
        upload_url = rel_data["upload_url"].split("{")[0]

        with open(video_path, "rb") as vf:
            asset_resp = requests.post(
                f"{upload_url}?name=reel_video.mp4",
                headers={
                    "Authorization": f"Bearer {gh_token}",
                    "Content-Type": "video/mp4",
                },
                data=vf.read(),
                timeout=120,
            )
        public_video_url = asset_resp.json()["browser_download_url"]

        caption = f"{data['title'].replace('#Shorts', '').strip()}\n\n{data['description'].replace('#Shorts', '#Reels #InstagramReels')}"
        container_resp = requests.post(
            f"{GRAPH_API_BASE}/{ig_user_id}/media",
            data={
                "media_type": "REELS",
                "video_url": public_video_url,
                "caption": caption,
                "share_to_feed": "true",
                "access_token": ig_token,
            },
            timeout=60,
        ).json()

        creation_id = container_resp.get("id")
        if not creation_id:
            print(f"  [Instagram] Container உருவாக்க முடியவில்லை: {container_resp}")
            return

        for _ in range(20):
            time.sleep(6)
            status_resp = requests.get(
                f"{GRAPH_API_BASE}/{creation_id}",
                params={"fields": "status_code,status", "access_token": ig_token},
                timeout=30,
            ).json()
            status_code = status_resp.get("status_code")
            if status_code == "FINISHED":
                break
            if status_code == "ERROR":
                print(f"  [Instagram] வீடியோ ப்ராசஸிங் பிழை: {status_resp}")
                return

        pub_resp = requests.post(
            f"{GRAPH_API_BASE}/{ig_user_id}/media_publish",
            data={"creation_id": creation_id, "access_token": ig_token},
            timeout=60,
        ).json()

        if "id" in pub_resp:
            print(f"  [Instagram] Reels-ல் வெற்றிகரமாக அப்லோட் ஆனது! Media ID: {pub_resp['id']}")
        else:
            print(f"  [Instagram] Publish பிழை: {pub_resp}")

    except Exception as exc:
        print(f"  [Instagram] விதிவிலக்கு பிழை (YouTube பாதிக்கப்படவில்லை): {exc}")
    finally:
        if release_id:
            try:
                requests.delete(
                    f"{GITHUB_API_BASE}/repos/{gh_repo}/releases/{release_id}",
                    headers=gh_headers,
                    timeout=30,
                )
                requests.delete(
                    f"{GITHUB_API_BASE}/repos/{gh_repo}/git/refs/tags/{tag_name}",
                    headers=gh_headers,
                    timeout=30,
                )
            except Exception as cleanup_exc:
                print(f"  [Instagram] தற்காலிக Release சுத்தப்படுத்துவதில் சிறிய பிழை: {cleanup_exc}")


if __name__ == "__main__":
    genai_client = get_genai_client()
    past_topics = load_past_topics()
    print(f"0. {HISTORY_FILE}-ல் இருந்து {len(past_topics)} பழைய தலைப்புகள் படிக்கப்பட்டன.")

    print(f"1. Gemini மூலம் விசித்திரத் தகவல் ({NUM_SCENES} காட்சிகள்) உருவாக்கப்படுகிறது...")
    info_data = generate_strange_info(genai_client, NUM_SCENES, past_topics)
    scenes = info_data["scenes"][:NUM_SCENES]
    print("தலைப்பு:", info_data["title"])

    print("2. தமிழ் குரல், சப்ஸ்கிரைப் முடிவுரை மற்றும் ஆங்கில சப்டைட்டில் உருவாக்கப்படுகிறது...")
    voice_file, durations, total_dur = create_voice_and_english_subtitles(scenes)
    print(f"இறுதி வீடியோ நீளம்: {total_dur:.1f} விநாடிகள் ({len(scenes)} காட்சிகள்)")

    print(f"3. Google AI மூலம் {len(scenes)} உயர் தர 9:16 படங்கள் உருவாக்கப்படுகின்றன...")
    prompts = [s["image_prompt"] for s in scenes]
    images = generate_google_ai_images(genai_client, prompts)

    print("4. ஆடியோ தயார் செய்யப்படுகிறது...")
    audio_track = prepare_final_audio(voice_file)

    print("5. 1080x1920 Full HD (60fps) மாறுபட்ட Zoom/Pan & சப்டைட்டிலுடன் இறுதி வீடியோ உருவாக்கப்படுகிறது...")
    final_video = build_story_video(images, durations, scenes, audio_track)

    print("6. YouTube, Facebook Page மற்றும் Instagram Reels-ல் பதிவேற்றப்படுகிறது...")
    upload_to_youtube(final_video, info_data)
    upload_to_facebook_page(final_video, info_data)
    upload_to_instagram_reels(final_video, info_data)

    save_topic_to_history(info_data["title"])
