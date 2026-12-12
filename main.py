import json
import os
import random
import re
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
# மாற்றங்கள் (v2):
#  1. 9 காட்சிகள் — ஒவ்வொரு 4-6 விநாடிக்கும் படம் மாறும்
#  2. 8 வார்த்தைக்குள் Hook + அதிர்ச்சி/முரண்பாடு
#  3. நீண்ட சப்ஸ்கிரைப் முடிவுரைக்குப் பதில் சிறிய கமெண்ட் கேள்வி
#  4. திரையில் தமிழ் கேப்ஷன் (Noto Sans Tamil)
#  5. Zoom-in / Pan L→R / Zoom-out / Pan R→L என மாறி மாறி வரும் கேமரா இயக்கம்
# ==========================================================

# ==========================================================
# செட்டிங்ஸ் — ₹1,100 மாதாந்திர பட்ஜெட் & 1080x1920 Full HD (60fps)
# ==========================================================
NUM_SCENES = 9
MAX_VIDEO_SECONDS = 59.0        # Shorts & Reels-க்காக 60 விநாடிக்குள் துல்லியமாக இருக்க

THUMBNAIL_SCENE_INDEX = 0       # 0 = Scene 1 (Hook), 1 = Scene 2 ...

# சப்டைட்டில் மொழி: "tamil" | "english" | "none"
SUBTITLE_LANGUAGE = "none"
SUBTITLE_MAX_WORDS = 3          # ஒரு கேப்ஷன் துண்டில் அதிகபட்ச வார்த்தைகள் (தமிழ்: 3, ஆங்கிலம்: 5)
SUBTITLE_FONT_SIZE_TAMIL = 11   # தமிழ் கேப்ஷன் அளவு (பெரிதாக்க 12-13, சிறிதாக்க 9-10)
SUBTITLE_FONT_SIZE_ENGLISH = 8
SUBTITLE_FONT_TAMIL = "Noto Sans Tamil"
SUBTITLE_FONT_ENGLISH = "Noto Sans"

# காட்சி மாற்ற Fade நேரம் (விநாடி) — வேகமான கட்களுக்குச் சிறியது
FADE_SECONDS = 0.12

# வீடியோ முடிவில் சேரும் சிறிய கமெண்ட் கேள்வி (நீண்ட சப்ஸ்கிரைப் அழைப்பு நீக்கப்பட்டது)
OUTRO_TAMIL = "நீங்க இதை நம்புறீங்களா? கமெண்ட்ல சொல்லுங்க."
OUTRO_ENGLISH = "Would you believe it? Comment below."

# அனைத்து வீடியோக்களுக்கும் ஆண் தமிழ் குரல் மட்டும் (Valluvar Neural)
TAMIL_VOICE = "ta-IN-ValluvarNeural"
VOICE_RATE = "-2%"

HISTORY_FILE = "history.txt"
MAX_HISTORY_IN_PROMPT = 400

SLOT_7PM_TOPICS = [
    "ஆழ்கடல் உயிரினங்களின் விசித்திரமான உயிர்வாழும் தந்திரம்",
    "பூச்சிகள் அல்லது சிலந்திகளின் யாரும் அறியாத வினோதமான நடத்தை",
    "பாலைவனம் அல்லது துருவப் பகுதி விலங்குகளின் அரிய இயற்கை அதிசயம்",
    "தாவரங்கள் மற்றும் காடுகளில் நடக்கும் நம்ப முடியாத அறிவியல் நிகழ்வு",
    "விண்வெளி, நட்சத்திரங்கள் அல்லது பிற கோள்களில் நடக்கும் அரிய நிகழ்வு",
    "மனித மூளை, தூக்கம் அல்லது நினைவாற்றல் பற்றிய விசித்திரமான உண்மை",
    "மனித உடலில் உள்ள யாரும் கவனிக்காத அரிய உயிரியல் ரகசியம்",
    "வானிலை, மின்னல், எரிமலை அல்லது பூமியின் வினோதமான இயற்கை நிகழ்வு",
    "பறவைகளின் அசாதாரணமான இடப்பெயர்வு அல்லது வேட்டைத் திறன்",
    "அறிவியல் ஆய்வகங்களில் தற்செயலாகக் கண்டுபிடிக்கப்பட்ட வினோத உண்மை",
]

SLOT_10PM_TOPICS = [
    "பண்டைய எகிப்து, ரோம் அல்லது கிரேக்க நாகரிகங்களின் விசித்திரமான ரகசியம்",
    "இந்தியா மற்றும் ஆசியாவின் பழங்காலக் கட்டிடக்கலை அல்லது வரலாற்று அதிசயம்",
    "உலகில் உள்ள யாராலும் முழுமையாக விளக்க முடியாத மர்மமான இடங்கள் அல்லது தீவுகள்",
    "பழங்கால மருத்துவம் அல்லது வினோதமான வரலாற்றுப் பழக்கவழக்கங்கள்",
    "உலக நாடுகளில் இன்றும் இருக்கும் விசித்திரமான சட்டங்கள் அல்லது விதிமுறைகள்",
    "கடலில் மூழ்கிய நகரங்கள் அல்லது பழங்காலக் கப்பல் மர்மங்கள்",
    "வரலாற்றில் நடந்த நம்ப முடியாத தற்செயல் நிகழ்வு அல்லது வினோதப் போர்",
    "பழங்காலக் கண்டுபிடிப்புகள் மற்றும் இன்றும் செயல்படும் புராதனத் தொழில்நுட்பம்",
    "உலகின் விசித்திரமான கிராமங்கள் அல்லது தனித்துவமான பழங்குடி மரபுகள்",
    "புகழ்பெற்ற ஓவியங்கள், புத்தகங்கள் அல்லது நினைவுச்சின்னங்களில் மறைந்திருக்கும் ரகசியம்",
]

# ஒவ்வொரு முறையும் வேறு கோணத்தில் தகவலைத் தேட வைக்கும் சீட் பட்டியல் (மீண்டும் வருவதைத் தடுக்க)
ANGLES = [
    "ஆசியா", "ஆப்பிரிக்கா", "தென் அமெரிக்கா", "வட அமெரிக்கா", "ஐரோப்பா",
    "ஆஸ்திரேலியா மற்றும் பசிபிக் தீவுகள்", "ஆர்க்டிக் மற்றும் அண்டார்டிகா", "இந்தியா",
    "தமிழ்நாடு அல்லது தென்னிந்தியா", "2000 ஆண்டுகளுக்கு முந்தைய பழங்காலம்",
    "இடைக்காலம் (500 முதல் 1500 வரை)", "19 ஆம் நூற்றாண்டு", "20 ஆம் நூற்றாண்டு",
    "கடந்த 20 ஆண்டுகளின் புதிய ஆராய்ச்சி", "மிகச் சிறிய (நுண்) அளவிலான உலகம்",
    "மிகப் பெரிய (பிரம்மாண்ட) அளவிலான உலகம்",
]

# Google AI பட மாடல்கள் (முதலில் Nano Banana 2.1, பிஸியாக இருந்தால் 3.1 Flash Lite Image)
IMAGE_MODELS = ["gemini-nano-banana-2.1", "gemini-3.1-flash-lite-image"]

# பாதுகாப்பான இணைப்புகள்
TOKEN_URI = "https" + "://oauth2.googleapis.com/token"
YOUTUBE_SCOPE = "https" + "://www.googleapis.com/auth/youtube.upload"
YT_SHORTS_BASE = "https" + "://youtube.com/shorts/"
GRAPH_API_BASE = "https" + "://graph.facebook.com/v21.0"
GITHUB_API_BASE = "https" + "://api.github.com"

SUBS_FILE = "subs.srt"


def get_genai_client():
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip())


def load_past_topics():
    """history.txt கோப்பில் உள்ள பழைய தலைப்புகள் மற்றும் ஆங்கில மையப் பொருட்களைப் படித்தல்"""
    if not os.path.exists(HISTORY_FILE):
        return []
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]
    return lines[-MAX_HISTORY_IN_PROMPT:]


def normalize_words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def is_duplicate_topic(core_topic_en, title, past_topics):
    """புதிய தகவல் ஏற்கனவே history.txt-ல் உள்ள மையப் பொருளுடன் ஒத்துப்போகிறதா எனச் சரிபார்த்தல்"""
    clean_core = core_topic_en.strip().lower()
    clean_title = title.replace("#Shorts", "").strip().lower()
    new_words = normalize_words(clean_core)

    for entry in past_topics:
        entry_lower = entry.lower()
        if clean_title and clean_title in entry_lower:
            return True
        if clean_core and clean_core in entry_lower:
            return True

        parts = [p.strip() for p in entry.split("|")]
        if len(parts) >= 4 and re.match(r"^\d{4}-\d{2}-\d{2}$", parts[0]):
            past_core = parts[2].lower()
        else:
            past_core = parts[0].lower()

        past_words = normalize_words(past_core)
        if new_words and past_words:
            overlap = len(new_words & past_words) / max(1, min(len(new_words), len(past_words)))
            if overlap >= 0.6:
                return True
    return False


def save_topic_to_history(title, core_topic_en=""):
    """புதிய ஆங்கில மையப் பொருள் + தலைப்பை history.txt கோப்பில் சேமித்தல்"""
    clean_title = title.replace("#Shorts", "").strip()
    clean_core = core_topic_en.strip()
    if not clean_title:
        return
    entry = f"{clean_core} | {clean_title}" if clean_core else clean_title
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(f"{entry}\n")
    print(f"  [History] '{entry}' {HISTORY_FILE}-ல் சேமிக்கப்பட்டது.")


def generate_strange_info(client, num_scenes, past_topics):
    """Gemini AI மூலம் முற்றிலும் புதிய 55-59 விநாடி தமிழ் ஸ்கிரிப்ட் + ஆங்கில தலைப்பு/ஹேஷ்டேக் உருவாக்குதல்"""
    ist = timezone(timedelta(hours=5, minutes=30))
    now_ist = datetime.now(ist)
    today_str = now_ist.strftime("%Y-%m-%d %I:%M %p IST")

    # ஒரே தினசரிப் பதிவு — அறிவியல் மற்றும் வரலாறு/மர்மத் தலைப்புகள் அனைத்தும் ஒரே தொகுப்பில்
    topic_pool = SLOT_7PM_TOPICS + SLOT_10PM_TOPICS

    words_per_scene = "11 முதல் 13"
    hook_words = "6 முதல் 8"
    last_mid_scene = num_scenes - 1

    history_rule = ""
    if past_topics:
        joined_topics = "\n".join(f"- {t}" for t in past_topics)
        history_rule = (
            "\nமுக்கிய விதி (கண்டிப்பாக மீண்டும் வரக்கூடாது): கீழே உள்ள தலைப்புகள் மற்றும் மையப் பொருட்கள் "
            "ஏற்கனவே வீடியோவாகப் போடப்பட்டுவிட்டன. இவற்றையோ, வேறு வார்த்தைகளில் எழுதப்பட்ட இவற்றின் "
            "அதே உயிரினம்/இடம்/நிகழ்வையோ 100% தவிர்த்து, முற்றிலும் அரிதான புதிய தகவலை மட்டும் எழுது:\n"
            f"{joined_topics}\n"
        )

    scene_examples = ",\n        ".join(
        [
            f'{{"tamil_text": "காட்சி {i + 1} இயல்பான பேச்சுத்தமிழ் விளக்கம்", '
            f'"english_subtitle": "Short punchy subtitle for scene {i + 1}", '
            f'"pace": "slow_mystery", '
            f'"image_prompt": "Scene {i + 1} detailed cinematic English visual prompt"}}'
            for i in range(num_scenes)
        ]
    )

    models_to_try = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.5-flash-lite"]
    info_data = None
    rejected_cores = []

    fallback_data = None

    for unique_try in range(5):
        topic = random.choice(topic_pool)
        angle = random.choice(ANGLES)
        extra_reject_rule = ""
        if rejected_cores:
            extra_reject_rule = (
                "\nகூடுதல் எச்சரிக்கை: முந்தைய முயற்சியில் வந்த "
                f"{', '.join(rejected_cores)} ஆகியவை ஏற்கனவே பயன்படுத்தப்பட்டவை. "
                "இவற்றை முழுமையாகத் தவிர்த்து முற்றிலும் வேறுபட்ட அரிதான தகவலைத் தேர்ந்தெடு."
            )

        prompt = f"""
        இன்றைய நேரம்: {today_str}
        தகவல் வகை: {topic}
        இந்த முறை கவனம் செலுத்த வேண்டிய கோணம்: {angle}
        மிகவும் பிரபலமான, எல்லோரும் ஏற்கனவே கேட்ட தகவல்களைத் தவிர்த்து, குறைவாக அறியப்பட்ட தகவலைத் தேர்ந்தெடு.
        {history_rule}{extra_reject_rule}
        "தினமும் ஒரு விசித்திரமான தகவல்" என்ற தலைப்பில் YouTube Shorts, Facebook மற்றும் Instagram Reels-க்காக (கடைசி கேள்வி வாக்கியத்துடன் சேர்த்து மொத்தம் 50 முதல் 58 விநாடிகள் ஓடும் அளவுக்கு) ஒரே ஒரு அரிதான, தனித்துவமான உண்மைத் தகவலை மட்டும் சுவாரசியமாக விளக்கும் தமிழ் ஸ்கிரிப்ட் உருவாக்கு. அதை சரியாக {num_scenes} காட்சிகளாக (scenes) பிரித்துக் கொடு. ஒவ்வொரு காட்சியும் குறுகியதாக, ஒவ்வொரு 4-6 விநாடிக்கும் புதிய படம் வருமாறு இருக்க வேண்டும்.

        விதிகள்:
        1. முதல் காட்சி (Scene 1 - Hook, முதல் 2–3 விநாடி): கண்டிப்பாக {hook_words} தமிழ் வார்த்தைகளுக்குள் மட்டும் இருக்க வேண்டும். "இன்று நாம்...", "வாங்க பார்க்கலாம்..." போன்ற முன்னுரைகள் கூடாது. உடனே யோசிக்க வைக்கும் முரண்பாடு (Paradox), அதிர்ச்சி தரும் எண், அல்லது "இது உண்மையா?" போன்ற கேள்வியுடன் நேரடியாகத் தொடங்கு. விளக்கத்தை Scene 2-ல் தொடங்கு. முதல் காட்சியின் படமும் (image_prompt) கண்களை உடனே இழுக்கும் உயர்-முரண்பாடு (high-contrast visual) கொண்டதாக இருக்க வேண்டும்.
        2. நடுக் காட்சிகள் (Scenes 2 முதல் {last_mid_scene}): ஒவ்வொரு காட்சியிலும் ஒரே ஒரு புதிய தகவல் துண்டு மட்டும் இருக்க வேண்டும். அந்த விசித்திரமான உண்மை எப்படி நடக்கிறது என்பதைப் படிப்படியாக, சஸ்பென்ஸ் கூட்டிக்கொண்டே விளக்க வேண்டும். முக்கியமான திருப்பம் (twist/reveal) வரும் காட்சிகளில் அழுத்தமான, நெருக்கமான காட்சிகள் அமைய வேண்டும்.
        3. கடைசி காட்சி (Scene {num_scenes}): மனதைக் கவரும் அல்லது வியப்பூட்டும் இறுதித் திருப்பம் இருக்க வேண்டும். அது Scene 1-ல் எழுப்பிய கேள்வி அல்லது முரண்பாட்டை மீண்டும் நினைவூட்டி, பார்வையாளர் மறுபடி பார்க்கத் தூண்டும்படி (loop போல) முடிய வேண்டும். சப்ஸ்கிரைப் செய்யச் சொல்லும் வாக்கியம் இதில் வேண்டாம்; கேள்வி வாக்கியம் தனியாகச் சேர்க்கப்படும்.
        4. Scene 1-ன் tamil_text {hook_words} தமிழ் வார்த்தைகளிலும், மற்ற ஒவ்வொரு காட்சியின் tamil_text-ம் கட்டாயம் {words_per_scene} தமிழ் வார்த்தைகளிலும், செய்தி வாசிப்பது போல் இல்லாமல், ஒரு YouTuber நண்பரிடம் சுவாரசியமாகப் பேசுவது போல் இயல்பான பேச்சுத்தமிழில் இருக்க வேண்டும். சரியான இடங்களில் கமா (,) மற்றும் முற்றுப்புள்ளி (.) இட்டு எழுது. எமோஜி, ஸ்டார் (*), ஹேஷ்டேக் (#), அடைப்புக்குறி எதுவும் வேண்டாம்.
        5. ஒவ்வொரு காட்சியின் english_subtitle-ம் மிகச் சுருக்கமாகவும் தெளிவாகவும் (4 முதல் 7 ஆங்கில வார்த்தைகளுக்குள்) இருக்க வேண்டும்.
        6. ஒவ்வொரு காட்சிக்கும் "pace" மதிப்பை "slow_mystery" (அமைதியான/மர்மமான காட்சி) அல்லது "intense_twist" (முக்கியத் திருப்பம்/அழுத்தமான காட்சி) என இரண்டில் ஒன்றைத் தேர்ந்தெடு. {num_scenes} காட்சிகளில் 2 அல்லது 3 மட்டும் intense_twist ஆக இருக்கட்டும்.
        7. ஒவ்வொரு image_prompt-ம் அந்தக் காட்சியின் ஒளி, சூழல், கேமரா கோணம் ஆகியவற்றை 25-35 ஆங்கில வார்த்தைகளில் 8K நிஜ சினிமா காட்சி போலத் தெளிவாக விவரிக்க வேண்டும். அடுத்தடுத்த காட்சிகளின் படங்கள் ஒன்றுக்கொன்று கோணத்திலும் நெருக்கத்திலும் (wide, close-up, macro, aerial) வேறுபட வேண்டும் (படத்தில் எந்த எழுத்தும்/text-ம் வரக்கூடாது, மிக வன்முறையான காட்சிகளைத் தவிர்க்கவும்).
        8. "core_topic_en" என்பதில் இந்தத் தகவலின் மையப் பொருளை 2 முதல் 4 ஆங்கில வார்த்தைகளில் தெளிவாக எழுது (உயிரினம்/இடம்/நிகழ்வின் பெயர் + முக்கிய அம்சம்; முந்தைய வீடியோக்களின் பெயர்களை மீண்டும் எழுதாதே).
        9. முக்கியம்: "title", "description", ஹேஷ்டேக்குகள் மற்றும் "tags" ஆகியவை 100% ஆங்கிலத்தில் (English only — தமிழ் எழுத்துகள் வேண்டாம்) மட்டும் இருக்க வேண்டும். ஆனால் scenes-க்குள் உள்ள "tamil_text" மட்டும் இயல்பான பேச்சுத்தமிழில் இருக்க வேண்டும்.

        கீழே உள்ள சரியான JSON வடிவத்தில் மட்டும் பதில் கொடு:
        {{
          "core_topic_en": "2-4 word English core subject",
          "title": "Catchy, curiosity-driven English title under 70 characters (English only, ending with #Shorts)",
          "description": "Short 2-line English summary of this strange fact + 6 to 8 relevant English hashtags including #Shorts #StrangeFacts #DidYouKnow #UnknownFacts #MindBlowingFacts #TamilFacts",
          "tags": ["Strange Facts", "Did You Know", "Unknown Facts", "Mind Blowing Facts", "Tamil Facts", "Shorts"],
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
                    print(f"  {model_name} மூலம் புதிய தகவல் எழுதப்படுகிறது (முயற்சி {unique_try + 1}.{attempt + 1})...")
                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            temperature=1.0,
                        ),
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
        core_en = parsed.get("core_topic_en", "").strip()
        title = parsed.get("title", "").strip()
        scenes = parsed.get("scenes", [])[:num_scenes]
        total_words = sum(len(s.get("tamil_text", "").split()) for s in scenes)

        if is_duplicate_topic(core_en, title, past_topics):
            print(f"  [Duplicate] '{core_en}' ஏற்கனவே உள்ளது — வேறு புதிய தகவல் கேட்கப்படுகிறது...")
            rejected_cores.append(core_en or title)
            continue

        if len(scenes) >= num_scenes and total_words >= 80:
            print(f"  புதிய மையப் பொருள்: {core_en} | மொத்த தமிழ் வார்த்தைகள்: {total_words}")
            info_data = parsed
            break

        # புதிய தலைப்பு, ஆனால் ஸ்கிரிப்ட் சிறியது — கடைசி வாய்ப்பாக மட்டும் வைத்துக்கொள்
        if len(scenes) >= num_scenes:
            fallback_data = parsed
        print(f"  ஸ்கிரிப்ட் சற்று சிறியது ({total_words} வார்த்தைகள்) — மீண்டும் உருவாக்கப்படுகிறது...")

    if info_data is None:
        info_data = fallback_data
    if info_data is None:
        raise RuntimeError(
            "5 முயற்சிகளிலும் புதிய (மீண்டும் வராத) தலைப்பு கிடைக்கவில்லை — மீண்டும் இயக்கவும். "
            "(பழைய தலைப்பு மீண்டும் பதிவேற்றப்படாமல் தடுக்கப்பட்டது)"
        )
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
    """கேப்ஷனைச் சிறிய துண்டுகளாகப் பிரித்தல் (வார்த்தைகள் எண்ணிக்கை அடிப்படையில்)"""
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


def clean_caption_text(text):
    """கேப்ஷனில் தேவையற்ற கமா, முற்றுப்புள்ளி போன்றவற்றை நீக்குதல்"""
    text = re.sub(r"[,.;:!]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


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


def create_voice_and_subtitles(scenes):
    """ஆண் தமிழ் குரலில் (ta-IN-ValluvarNeural) ஆடியோ உருவாக்கி 60 விநாடிக்குள் பொருத்துதல் + கேப்ஷன் SRT"""
    selected_voice = TAMIL_VOICE
    print(f"  தேர்ந்தெடுக்கப்பட்ட தமிழ் குரல்: {selected_voice} (வேகம்: {VOICE_RATE})")

    use_tamil_subs = SUBTITLE_LANGUAGE == "tamil"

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
        subtitle_segments.append((seg_dur, tamil_text if use_tamil_subs else english_text))

    # இறுதியில் சிறிய கமெண்ட் கேள்வியைச் சேர்த்தல்
    outro_file = "seg_outro.mp3"
    outro_dur = synth_tts_segment(OUTRO_TAMIL, outro_file, selected_voice)
    seg_files.append(outro_file)
    scene_durations[-1] += outro_dur
    subtitle_segments.append((outro_dur, OUTRO_TAMIL if use_tamil_subs else OUTRO_ENGLISH))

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
        os.replace("voice_raw.m4a", "voice.m4a")

    if SUBTITLE_LANGUAGE == "none":
        return "voice.m4a", scene_durations, sum(scene_durations)

    max_words = SUBTITLE_MAX_WORDS if use_tamil_subs else 5

    srt_entries = []
    current_time = 0.0
    srt_index = 1

    for seg_dur, caption_text in subtitle_segments:
        chunks = split_subtitle_chunks(clean_caption_text(caption_text), max_words=max_words)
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

    with open(SUBS_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(srt_entries))

    return "voice.m4a", scene_durations, current_time


def generate_google_ai_images(client, prompts):
    """Google Gemini Nano Banana 2.1 மூலம் 9:16 1K படங்களை உருவாக்குதல்"""
    image_files = []
    style_suffix = (
        " Vertical 9:16 portrait composition, cinematic photorealistic film still, "
        "shot on 35mm cinema lens, dramatic volumetric lighting, sharp focus, "
        "keep key visual subject in upper-middle frame leaving bottom margin clear for captions, "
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
                                image_size="1K",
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


def create_thumbnail(image_files, scene_index=THUMBNAIL_SCENE_INDEX):
    """தேர்ந்தெடுத்த காட்சிப் படத்தை 1080x1920 JPEG தம்ப்நெயிலாக உருவாக்குதல்"""
    safe_index = max(0, min(scene_index, len(image_files) - 1))
    chosen_img = image_files[safe_index]
    thumb_path = "thumbnail.jpg"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            chosen_img,
            "-vf",
            "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,eq=contrast=1.06:saturation=1.08",
            "-frames:v",
            "1",
            "-q:v",
            "2",
            thumb_path,
        ],
        check=True,
    )
    print(f"  [Thumbnail] காட்சி {safe_index + 1} படத்திலிருந்து {thumb_path} உருவாக்கப்பட்டது.")
    return thumb_path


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


def build_zoompan_filter(idx, pace, frames, fps):
    """காட்சிக்கு ஏற்ற கேமரா இயக்கம்: intense_twist = வேகமான Zoom-in;
    மற்றவை = Zoom-in / Pan L→R / Zoom-out / Pan R→L என மாறி மாறி"""
    y_expr = "ih/2.2-(ih/zoom/2)"

    if pace == "intense_twist":
        return (
            f"zoompan=z='min(zoom+0.0008,1.30)':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2.3-(ih/zoom/2)':"
            f"d={frames}:s=1080x1920:fps={fps}",
            "eq=contrast=1.10:saturation=1.12",
        )

    motion = idx % 4
    eq_filter = "eq=contrast=1.03:saturation=1.05"

    if motion == 0:  # மெதுவான Zoom-in
        return (
            f"zoompan=z='min(zoom+0.0004,1.18)':"
            f"x='iw/2-(iw/zoom/2)':y='{y_expr}':"
            f"d={frames}:s=1080x1920:fps={fps}",
            eq_filter,
        )
    if motion == 1:  # இடமிருந்து வலமாக Pan
        return (
            f"zoompan=z='1.2':"
            f"x='(iw-iw/1.2)*on/{frames}':y='ih/2.2-(ih/1.2/2)':"
            f"d={frames}:s=1080x1920:fps={fps}",
            eq_filter,
        )
    if motion == 2:  # Zoom-out
        return (
            f"zoompan=z='if(lte(on,1),1.2,max(1.0,zoom-0.0006))':"
            f"x='iw/2-(iw/zoom/2)':y='{y_expr}':"
            f"d={frames}:s=1080x1920:fps={fps}",
            eq_filter,
        )
    # motion == 3: வலமிருந்து இடமாக Pan
    return (
        f"zoompan=z='1.2':"
        f"x='(iw-iw/1.2)*(1-on/{frames})':y='ih/2.2-(ih/1.2/2)':"
        f"d={frames}:s=1080x1920:fps={fps}",
        eq_filter,
    )


def build_story_video(image_files, scene_durations, scenes, audio_file):
    """கருப்புத் தொடக்கம் இல்லாத முதல் காட்சி மற்றும் 1080x1920 (60fps) மாறுபட்ட கேமரா இயக்க வீடியோ"""
    fps = 60
    clip_files = []

    for idx, (img_path, scene_dur) in enumerate(zip(image_files, scene_durations)):
        clip_name = f"clip_{idx}.mp4"
        frames = max(60, int(round(scene_dur * fps)) + 6)
        fade_out_start = max(0.2, scene_dur - FADE_SECONDS)
        pace = scenes[idx].get("pace", "slow_mystery") if idx < len(scenes) else "slow_mystery"

        zoom_filter, eq_filter = build_zoompan_filter(idx, pace, frames, fps)

        # முதல் காட்சியில் (idx == 0) fade-in தவிர்த்தால், முதல் ஃபிரேம் கருப்பாக வராது
        if idx == 0:
            fade_filter = f"fade=t=out:st={fade_out_start:.2f}:d={FADE_SECONDS}"
        else:
            fade_filter = (
                f"fade=t=in:st=0:d={FADE_SECONDS},"
                f"fade=t=out:st={fade_out_start:.2f}:d={FADE_SECONDS}"
            )

        vf_chain = (
            f"scale=1620:2880:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop=1620:2880,{zoom_filter},"
            f"unsharp=5:5:0.5:5:5:0.0,"
            f"{eq_filter},"
            f"{fade_filter},"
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
        SUBTITLE_LANGUAGE in ("tamil", "english")
        and os.path.exists(SUBS_FILE)
        and os.path.getsize(SUBS_FILE) > 0
    ):
        if SUBTITLE_LANGUAGE == "tamil":
            font_name = SUBTITLE_FONT_TAMIL
            font_size = SUBTITLE_FONT_SIZE_TAMIL
            bold = 1
        else:
            font_name = SUBTITLE_FONT_ENGLISH
            font_size = SUBTITLE_FONT_SIZE_ENGLISH
            bold = 0

        subtitle_style = (
            f"FontName={font_name},FontSize={font_size},Bold={bold},"
            "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
            "BorderStyle=1,Outline=1.4,Shadow=1,Alignment=2,MarginV=45"
        )
        cmd += ["-vf", f"subtitles={SUBS_FILE}:force_style='{subtitle_style}'"]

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
            "tags": data.get("tags", ["Strange Facts", "Did You Know", "Tamil Facts", "Shorts"]),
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


def upload_to_facebook_page(video_path, thumbnail_path, data):
    """2. Facebook Page-ல் தம்ப்நெயிலுடன் நேரடியாக வீடியோ பதிவேற்றுதல்"""
    fb_page_id = os.environ.get("FB_PAGE_ID", "").strip()
    fb_token = os.environ.get("FB_PAGE_ACCESS_TOKEN", "").strip()

    if not fb_page_id or not fb_token:
        print("  [Facebook] FB_PAGE_ID அல்லது FB_PAGE_ACCESS_TOKEN இல்லை — தவிர்க்கப்படுகிறது.")
        return

    caption = f"{data['title'].replace('#Shorts', '').strip()}\n\n{data['description'].replace('#Shorts', '#Reels')}"

    try:
        with open(video_path, "rb") as vf:
            files = {"source": ("short.mp4", vf, "video/mp4")}
            thumb_file = None
            if thumbnail_path and os.path.exists(thumbnail_path):
                thumb_file = open(thumbnail_path, "rb")
                files["thumb"] = ("thumbnail.jpg", thumb_file, "image/jpeg")

            try:
                resp = requests.post(
                    f"{GRAPH_API_BASE}/{fb_page_id}/videos",
                    data={
                        "access_token": fb_token,
                        "title": data["title"].replace("#Shorts", "").strip()[:95],
                        "description": caption,
                    },
                    files=files,
                    timeout=180,
                )
            finally:
                if thumb_file:
                    thumb_file.close()

        result = resp.json()
        if "id" in result:
            print(f"  [Facebook] Page-ல் தம்ப்நெயிலுடன் வெற்றிகரமாக அப்லோட் ஆனது! Video ID: {result['id']}")
        else:
            print(f"  [Facebook] அப்லோட் பிழை: {result}")
    except Exception as exc:
        print(f"  [Facebook] விதிவிலக்கு பிழை (YouTube பாதிக்கப்படவில்லை): {exc}")


def upload_to_instagram_reels(video_path, thumbnail_path, data):
    """3. தற்காலிக GitHub Release URL வழியாக கவர் படத்துடன் Instagram Reels-ல் பதிவேற்றுதல்"""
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

        public_cover_url = None
        if thumbnail_path and os.path.exists(thumbnail_path):
            with open(thumbnail_path, "rb") as tf:
                cover_resp = requests.post(
                    f"{upload_url}?name=cover.jpg",
                    headers={
                        "Authorization": f"Bearer {gh_token}",
                        "Content-Type": "image/jpeg",
                    },
                    data=tf.read(),
                    timeout=60,
                )
            public_cover_url = cover_resp.json().get("browser_download_url")

        caption = f"{data['title'].replace('#Shorts', '').strip()}\n\n{data['description'].replace('#Shorts', '#Reels #InstagramReels')}"
        media_payload = {
            "media_type": "REELS",
            "video_url": public_video_url,
            "caption": caption,
            "share_to_feed": "true",
            "access_token": ig_token,
        }
        if public_cover_url:
            media_payload["cover_url"] = public_cover_url

        container_resp = requests.post(
            f"{GRAPH_API_BASE}/{ig_user_id}/media",
            data=media_payload,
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
            print(f"  [Instagram] Reels-ல் கவர் படத்துடன் வெற்றிகரமாக அப்லோட் ஆனது! Media ID: {pub_resp['id']}")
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
            except Exception:
                pass


if __name__ == "__main__":
    genai_client = get_genai_client()
    past_topics = load_past_topics()
    print(f"0. {HISTORY_FILE}-ல் இருந்து {len(past_topics)} பழைய தலைப்புகள் படிக்கப்பட்டன.")

    print(f"1. Gemini மூலம் விசித்திரத் தகவல் ({NUM_SCENES} காட்சிகள்) உருவாக்கப்படுகிறது...")
    info_data = generate_strange_info(genai_client, NUM_SCENES, past_topics)
    scenes = info_data["scenes"][:NUM_SCENES]
    print("தலைப்பு:", info_data["title"])
    # படங்கள்/அப்லோட் தோல்வியடைந்தாலும் தலைப்பு மீண்டும் வராதபடி உடனே சேமிக்கிறோம்
    save_topic_to_history(info_data["title"], info_data.get("core_topic_en", ""))

    print("2. தமிழ் குரல், கமெண்ட் கேள்வி முடிவுரை மற்றும் கேப்ஷன் உருவாக்கப்படுகிறது...")
    voice_file, durations, total_dur = create_voice_and_subtitles(scenes)
    print(f"இறுதி வீடியோ நீளம்: {total_dur:.1f} விநாடிகள் ({len(scenes)} காட்சிகள்)")

    print(f"3. Google AI மூலம் {len(scenes)} உயர் தர 9:16 படங்கள் உருவாக்கப்படுகின்றன...")
    prompts = [s["image_prompt"] for s in scenes]
    images = generate_google_ai_images(genai_client, prompts)
    thumbnail_file = create_thumbnail(images, THUMBNAIL_SCENE_INDEX)

    print("4. ஆடியோ தயார் செய்யப்படுகிறது...")
    audio_track = prepare_final_audio(voice_file)

    print("5. 1080x1920 Full HD (60fps) மாறுபட்ட கேமரா இயக்கம் & தமிழ் கேப்ஷனுடன் இறுதி வீடியோ உருவாக்கப்படுகிறது...")
    final_video = build_story_video(images, durations, scenes, audio_track)

    print("6. YouTube, Facebook Page மற்றும் Instagram Reels-ல் பதிவேற்றப்படுகிறது...")
    try:
        upload_to_youtube(final_video, info_data)
    except Exception as exc:
        print(f"  [YouTube] அப்லோட் பிழை (மற்ற தளங்கள் தொடரும்): {exc}")

    upload_to_facebook_page(final_video, thumbnail_file, info_data)
    upload_to_instagram_reels(final_video, thumbnail_file, info_data)
