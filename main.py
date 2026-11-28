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

# காப்பி-பேஸ்ட் செய்யும்போது URL உடையாமல் இருக்க பாதுகாப்பான இணைப்பு
POLLINATIONS_BASE = "https" + "://image.pollinations.ai/prompt/"
TOKEN_URI = "https" + "://oauth2.googleapis.com/token"
YOUTUBE_SCOPE = "https" + "://www.googleapis.com/auth/youtube.upload"
YT_SHORTS_BASE = "https" + "://youtube.com/shorts/"


def generate_story():
    """Gemini AI மூலம் தமிழ் கதை மற்றும் 6 காட்சி AI படப் ப்ராம்ட்கள் உருவாக்குதல்"""
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip())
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
        encoded_prompt = urllib.parse.quote(full_prompt, safe="")
        saved = False

        for attempt in range(3):
            seed = random.randint(1000, 999999)
            url = (
                f"{POLLINATIONS_BASE}{encoded_prompt}"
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
                print(f"  படம் கிடைக்கவில்லை (Status: {resp.status_code}, Type: {content_type})")
            except Exception as exc:
                print(f"  தற்காலிக தாமதம்: {exc}")
            time.sleep(5)

        if not saved and image_files:
            # ஒரு படம் மட்டும் தோல்வியடைந்தால் முந்தைய படத்தை மீண்டும் பயன்படுத்தும்
            image_files.append(image_files[-1])

        time.sleep(2)

    if not image_files:
        raise RuntimeError("AI படங்களை உருவாக்க முடியவில்லை. சிறிது நேரம் கழித்து மீண்டும் முயலவும்.")

    return image_files


def prepare_final_audio():
    """ரெப்போசிட்டரியில் bgm.mp3 கோப்பு இருந்தால் அதை 12% சத்தத்தில் பின்னணி இசையாகச் சேர்க்கும்"""
    if os.path.exists("bgm.mp3"):
        print("  bgm.mp3 கண்டறியப்பட்டது! பின்னணி இசை சேர்க்கப்படுகிறது...")
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                "voice.mp3",
                "-stream_loop",
                "-1",
                "-i",
                "bgm.mp3",
                "-filter_complex",
                "[0:a]volume=1.0[v];[1:a]volume=0.12[b];[v][b]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map",
                "[aout]",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "final_audio.m4a",
            ],
            check=True,
        )
        return "final_audio.m4a"
    return "voice.mp3"


def build_story_video(image_files, audio_duration, audio_file):
    """ஒவ்வொரு AI படத்திற்கும் மெதுவான Zoom-In/Zoom-Out எஃபெக்ட் + தமிழ் சப்டைட்டில் சேர்த்தல்"""
    fps = 30
    scene_dur = audio_duration / len(image_files)
    frames = max(30, int(scene_dur * fps) + 4)
    fade_out_start = max(0.4, scene_dur - 0.25)
    clip_files = []

    for idx, img_path in enumerate(image_files):
        clip_name = f"clip_{idx}.mp4"

        # இரட்டைப் படைக் காட்சிகளுக்கு மெதுவாக Zoom-In, ஒற்றைப் படைக் காட்சிகளுக்கு மெதுவாக Zoom-Out
        if idx % 2 == 0:
            zoom_filter = (
                f"zoompan=z='min(zoom+0.0008,1.22)':"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={frames}:s=1080x1920:fps={fps}"
            )
        else:
            zoom_filter = (
                f"zoompan=z='if(lte(on,1),1.22,max(1.0,zoom-0.0008))':"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={frames}:s=1080x1920:fps={fps}"
            )

        vf_chain = (
            f"scale=1620:2880:force_original_aspect_ratio=increase,"
            f"crop=1620:2880,{zoom_filter},"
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

    if os.path.exists("subs.srt") and os.path.getsize("subs.srt") > 0:
        subtitle_style = (
            "FontName=Noto Sans Tamil,FontSize=14,PrimaryColour=&H0000FFFF,"
            "OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,"
            "Alignment=2,MarginV=68"
        )
        cmd += ["-vf", f"subtitles=subs.srt:force_style='{subtitle_style}'"]

    cmd += [
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        "final_story_short.mp4",
    ]

    subprocess.run(cmd, check=True)
    return "final_story_short.mp4"


def upload_to_youtube(video_path, data):
    """YouTube Data API v3 மூலம் Shorts வீடியோவைப் பதிவேற்றுதல்"""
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
            "tags": data.get("tags", ["Tamil Stories", "Shorts"]),
            "categoryId": "24",  # 24 = Entertainment (கதைகள் / திகில் / வரலாறு)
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
    print(f"வெற்றிகரமாக அப்லோட் ஆனது! {YT_SHORTS_BASE}{video_id}")


if __name__ == "__main__":
    print("1. Gemini மூலம் தமிழ் கதை உருவாக்கப்படுகிறது...")
    story = generate_story()
    print("தலைப்பு:", story["title"])

    print("2. தமிழ் குரல் மற்றும் சப்டைட்டில் உருவாக்கப்படுகிறது...")
    duration = create_voice_and_subtitles(story["story_script"])
    print(f"கதை நீளம்: {duration:.1f} விநாடிகள்")

    print("3. 6 AI படங்கள் உருவாக்கப்படுகின்றன...")
    images = generate_ai_images(story["image_prompts"])

    print("4. ஆடியோ தயார் செய்யப்படுகிறது...")
    audio_track = prepare_final_audio()

    print("5. Zoom எஃபெக்ட் மற்றும் சப்டைட்டிலுடன் இறுதி வீடியோ உருவாக்கப்படுகிறது...")
    final_video = build_story_video(images, duration, audio_track)

    print("6. YouTube-ல் பதிவேற்றப்படுகிறது...")
    upload_to_youtube(final_video, story)
