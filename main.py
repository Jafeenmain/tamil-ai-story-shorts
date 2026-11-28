import json
import os
import random
import subprocess
import time
import urllib.parse
from datetime import datetime
import requests
from google import genai
from google.genai import types
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# ==========================================================
# உங்கள் சேனலுக்கு ஏற்ற கதை வகைகளை இங்கே மாற்றிக்கொள்ளலாம்!
# (எ.கா: திகில் கதை மட்டும் வேண்டுமென்றால் மற்ற வரிகளை நீக்கவும்)
# ==========================================================
STORY_GENRES = [
    "நடுங்க வைக்கும் குட்டித் திகில் கதை (தமிழ்நாட்டுப் பின்னணி, எதிர்பாராத மர்ம முடிவு)",
    "அதிர்ச்சியூட்டும் பண்டைய தமிழ் வரலாற்று ரகசியம் அல்லது மர்மக் கோயில் கதை",
    "உலக வரலாற்றில் யாரும் விளக்க முடியாத உண்மையான மர்ம நிகழ்வு",
    "நள்ளிரவுப் பயணத்தில் நடக்கும் திகில் மர்மக் கதை (சஸ்பென்ஸ் திருப்பத்துடன்)",
    "நெஞ்சைத் தொடும் உணர்ச்சிகரமான மற்றும் ஆழமான திருப்பம் கொண்ட குட்டிக் கதை",
]

# ஆண் குரல் (திகில் & வரலாற்றுக்கு சிறந்தது): "ta-IN-ValluvarNeural"
# பெண் குரல் வேண்டுமென்றால்: "ta-IN-PallaviNeural"
TAMIL_VOICE = "ta-IN-ValluvarNeural"
VOICE_RATE = "-5%"  # கதை சொல்ல சற்று நிதானமான அழுத்தமான வேகம்


def generate_story():
    """Gemini AI மூலம் தமிழ் கதை மற்றும் 6 காட்சி AI படப் ப்ராம்ட்கள் உருவாக்குதல்"""
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    today = datetime.now().strftime("%Y-%m-%d")
    genre = random.choice(STORY_GENRES)

    prompt = f"""
    இன்றைய தேதி: {today}
    கதை வகை: {genre}

    YouTube Shorts-க்காக (40 முதல் 50 விநாடிகள்) பார்வையாளர்களை கடைசி விநாடி வரை கட்டிப்போடும் ஒரு தமிழ் கதை உருவாக்கு.

    விதிகள்:
    1. முதல் வாக்கியம் மிகத் தீவிரமான ஆர்வத்தைத் தூண்டும் Hook ஆக இருக்க வேண்டும்.
    2. கதை 65 முதல் 85 வார்த்தைகளுக்குள் இருக்க வேண்டும்.
    3. கடைசி வாக்கியத்தில் அதிர்ச்சியான அல்லது சிந்திக்க வைக்கும் திருப்பம் (Twist) இருக்க வேண்டும்.
    4. story_script-ல் எமோஜி, ஸ்டார் (*), ஹேஷ்டேக் (#), அடைப்புக்குறி எதுவும் வேண்டாம். சுத்தமான தமிழ் உரை மட்டும்.
    5. image_prompts பகுதியில் கதையின் 6 காட்சிகளைத் தொடக்கத்திலிருந்து முடிவு வரை வரிசையாக விவரிக்கும் 6 ஆங்கில ப்ராம்ட்கள் கொடுக்க வேண்டும். ஒவ்வொரு ப்ராம்ட்டும் 15-25 ஆங்கில வார்த்தைகளில் தெளிவான காட்சியை விவரிக்க வேண்டும் (எந்த எழுத்தும்/text-ம் படத்தில் வரக்கூடாது).

    கீழே உள்ள சரியான JSON வடிவத்தில் மட்டும் பதில் கொடு:
    {{
      "title": "கவர்ச்சியான தமிழ் தலைப்பு (75 எழுத்துகளுக்குள், கடைசியில் #Shorts சேர்க்கவும்)",
      "description": "2 வரி சுவாரசியமான தமிழ் விளக்கம் மற்றும் #Shorts #TamilStories #TamilHorror #TamilHistory ஹேஷ்டேக்குகள்",
      "tags": ["Tamil Stories", "Tamil Horror Story", "Tamil History", "AI Story Tamil", "Shorts"],
      "story_script": "முழு தமிழ் கதை இங்கே...",
      "image_prompts": [
        "Scene 1 detailed English visual prompt",
        "Scene 2 detailed English visual prompt",
        "Scene 3 detailed English visual prompt",
        "Scene 4 detailed English visual prompt",
        "Scene 5 detailed English visual prompt",
        "Scene 6 detailed English visual prompt"
      ]
    }}
    """

    models_to_try = ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.5-flash-lite"]
    response = None
    last_error = None

    for attempt in range(3):
        for model_name in models_to_try:
            try:
                print(f"  {model_name} மூலம் முயற்சிக்கப்படுகிறது (சுற்று {attempt + 1})...")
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
        time.sleep(20)

    if response is None:
        raise last_error

    raw_text = response.text.strip()
    if raw_text.startswith("```"):
        raw_text = raw_text.strip("`").replace("json\n", "", 1).strip()

    return json.loads(raw_text)


def create_voice_and_subtitles(script_text):
    """edge-tts மூலம் தமிழ் குரல் மற்றும் SRT சப்டைட்டில் உருவாக்குதல்"""
    subprocess.run(
        [
            "edge-tts",
            "--voice",
            TAMIL_VOICE,
            f"--rate={VOICE_RATE}",
            "--text",
            script_text,
            "--write-media",
            "voice.mp3",
            "--write-subtitles",
            "subs.srt",
        ],
        check=True,
    )

    duration_output = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            "voice.mp3",
        ]
    )
    return float(duration_output.decode().strip())


def generate_ai_images(prompts):
    """Pollinations AI மூலம் இலவச 9:16 AI படங்களை உருவாக்குதல்"""
    image_files = []
    style_suffix = (
        ", vertical 9:16 portrait, cinematic dramatic lighting, moody dark atmosphere, "
        "ultra detailed digital painting, photorealistic movie still, no text, no watermark"
    )
    headers = {"User-Agent": "Mozilla/5.0"}

    for idx, scene_prompt in enumerate(prompts[:6]):
        filename = f"scene_{idx}.jpg"
        full_prompt = f"{scene_prompt}{style_suffix}"
        encoded_prompt = urllib.parse.quote(full_prompt)
        saved = False

        for attempt in range(3):
            seed = random.randint(1000, 999999)
            url = (
                f"[https://image.pollinations.ai/prompt/](https://image.pollinations.ai/prompt/){encoded_prompt}"
                f"?width=768&height=1344&nologo=true&seed={seed}"
            )
            try:
                print(f"  படம் {idx + 1}/6 உருவாக்கப்படுகிறது (முயற்சி {attempt + 1})...")
                resp = requests.get(url, headers=headers, timeout=90)
                content_type = resp.headers.get("Content-Type", "")
                if resp.status_code == 200 and "image" in content_type and len(resp.content) > 10000:
                    with open(filename, "wb") as f:
                        f.write(resp.content)
                    image_files.append(filename)
                    saved = True
                    break
            except Exception as exc:
                print(f"  தற்காலிக தாமதம்: {exc}")
            time.sleep(5)

        if not saved and image_files:
            # ஒரு படம் மட்டும் தோல்வியடைந்தால் முந்தைய படத்தை மீண்டும் பயன்படுத்தும்
            image_files.append(image
