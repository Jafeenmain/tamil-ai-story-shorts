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
# எளிய செட்டிங்ஸ் — இங்கே உங்கள் விருப்பப்படி மாற்றிக்கொள்ளலாம்
# ==========================================================
SHOW_ENGLISH_SUBTITLES = True   # சப்டைட்டில் சுத்தமாக வேண்டாம் என்றால் False என மாற்றவும்
SUBTITLE_FONT_SIZE = 9          # சிறிய அளவு: 8 அல்லது 9 | சற்று பெரியது: 11

# ஆண் குரல் (திகில் & வரலாற்றுக்கு சிறந்தது): "ta-IN-ValluvarNeural"
# பெண் குரல் வேண்டுமென்றால்: "ta-IN-PallaviNeural"
TAMIL_VOICE = "ta-IN-ValluvarNeural"
VOICE_RATE = "-5%"

STORY_GENRES = [
    "நடுங்க வைக்கும் குட்டித் திகில் கதை (தமிழ்நாட்டுப் பின்னணி, எதிர்பாராத மர்ம முடிவு)",
    "அதிர்ச்சியூட்டும் பண்டைய தமிழ் வரலாற்று ரகசியம் அல்லது மர்மக் கோயில் கதை",
    "உலக வரலாற்றில் யாரும் விளக்க முடியாத உண்மையான மர்ம நிகழ்வு",
    "நள்ளிரவுப் பயணத்தில் நடக்கும் திகில் மர்மக் கதை (சஸ்பென்ஸ் திருப்பத்துடன்)",
    "நெஞ்சைத் தொடும் உணர்ச்சிகரமான மற்றும் ஆழமான திருப்பம் கொண்ட குட்டிக் கதை",
]

# காப்பி-பேஸ்ட் செய்யும்போது URL உடையாமல் இருக்க பாதுகாப்பான இணைப்பு
POLLINATIONS_BASE = "https" + "://image.pollinations.ai/prompt/"
TOKEN_URI = "https" + "://oauth2.googleapis.com/token"
YOUTUBE_SCOPE = "https" + "://www.googleapis.com/auth/youtube.upload"
YT_SHORTS_BASE = "https" + "://youtube.com/shorts/"


def generate_story():
    """Gemini AI மூலம் 6 காட்சிகள் கொண்ட தமிழ் கதை + ஆங்கில சப்டைட்டில் + HD படப் ப்ராம்ட்கள்"""
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip())
    today = datetime.now().strftime("%Y-%m-%d")
    genre = random.choice(STORY_GENRES)

    prompt = f"""
    இன்றைய தேதி: {today}
    கதை வகை: {genre}

    YouTube Shorts-க்காக (40 முதல் 50 விநாடிகள்) பார்வையாளர்களை கடைசி விநாடி வரை கட்டிப்போடும் ஒரு தமிழ் கதை உருவாக்கி, அதை சரியாக 6 காட்சிகளாக (scenes) பிரித்துக் கொடு.

    விதிகள்:
    1. முதல் காட்சி மிகத் தீவிரமான ஆர்வத்தைத் தூண்டும் Hook ஆக இருக்க வேண்டும்.
    2. 6-வது காட்சியில் அதிர்ச்சியான அல்லது சிந்திக்க வைக்கும் திருப்பம் (Twist) இருக்க வேண்டும்.
    3. ஒவ்வொரு காட்சியின் tamil_text-ம் 10 முதல் 14 தமிழ் வார்த்தைகளில் இயல்பாக இருக்க வேண்டும் (எமோஜி, ஸ்டார் *, ஹேஷ்டேக் #, அடைப்புக்குறி எதுவும் வேண்டாம்).
    4. ஒவ்வொரு காட்சியின் english_subtitle-ம் அந்தத் தமிழ் வசனத்தின் சுருக்கமான, தெளிவான ஆங்கில மொழிபெயர்ப்பாக (அதிகபட்சம் 10-12 ஆங்கில வார்த்தைகள்) இருக்க வேண்டும்.
    5. ஒவ்வொரு image_prompt-ம் அந்தக் காட்சியின் ஒளி, கதாபாத்திரத்தின் முகபாவனை, கேமரா கோணம் ஆகியவற்றை 20-30 ஆங்கில வார்த்தைகளில் சினிமா காட்சி போலத் தெளிவாக விவரிக்க வேண்டும் (படத்தில் எந்த எழுத்தும்/text-ம் வரக்கூடாது).

    கீழே உள்ள சரியான JSON வடிவத்தில் மட்டும் பதில் கொடு:
    {{
      "title": "கவர்ச்சியான தமிழ் தலைப்பு (75 எழுத்துகளுக்குள், கடைசியில் #Shorts சேர்க்கவும்)",
      "description": "2 வரி சுவாரசியமான தமிழ் விளக்கம் மற்றும் #Shorts #TamilStories #TamilHorror #TamilHistory ஹேஷ்டேக்குகள்",
      "tags": ["Tamil Stories", "Tamil Horror Story", "Tamil History", "AI Story Tamil", "Shorts"],
      "scenes": [
        {{
          "tamil_text": "காட்சி 1 தமிழ் வசனம்",
          "english_subtitle": "Short English subtitle for scene 1",
          "image_prompt": "Scene 1 detailed English visual prompt"
        }},
        {{
          "tamil_text": "காட்சி 2 தமிழ் வசனம்",
          "english_subtitle": "Short English subtitle for scene 2",
          "image_prompt": "Scene 2 detailed English visual prompt"
        }},
        {{
          "tamil_text": "காட்சி 3 தமிழ் வசனம்",
          "english_subtitle": "Short English subtitle for scene 3",
          "image_prompt": "Scene 3 detailed English visual prompt"
        }},
        {{
          "tamil_text": "காட்சி 4 தமிழ் வசனம்",
          "english_subtitle": "Short English subtitle for scene 4",
          "image_prompt": "Scene 4 detailed English visual prompt"
        }},
        {{
          "tamil_text": "காட்சி 5 தமிழ் வசனம்",
          "english_subtitle": "Short English subtitle for scene 5",
          "image_prompt": "Scene 5 detailed English visual prompt"
        }},
        {{
          "tamil_text": "காட்சி 6 தமிழ் வசனம் (திருப்பம்)",
          "english_subtitle": "Short English subtitle for scene 6 twist",
          "image_prompt": "Scene 6 detailed English visual prompt"
        }}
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


def format_srt_time(seconds):
    """விநாடிகளை SRT நேர வடிவமாக (HH:MM:SS,mmm) மாற்றுதல்"""
    ms = max(0, int(round(seconds * 1000)))
    hours = ms // 3600000
    ms %= 3600000
    minutes = ms // 60000
    ms %= 60000
    secs = ms // 1000
    ms %= 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def split_subtitle_chunks(text, max_words=6):
    """ஆங்கில சப்டைட்டிலைச் சிறிய 4-6 வார்த்தை வரிகளாகச் சமமாகப் பிரித்தல்"""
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
    """ffprobe மூலம் ஆடியோ கோப்பின் துல்லியமான நீளத்தைப் பெறுதல்"""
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


def create_voice_and_english_subtitles(scenes):
    """ஒவ்வொரு காட்சிக்கும் தமிழ் குரல் + துல்லியமாகப் பொருந்தும் ஆங்கில SRT சப்டைட்டில் உருவாக்குதல்"""
    seg_files = []
    scene_durations = []
    srt_entries = []
    current_time = 0.0
    srt_index = 1

    for idx, scene in enumerate(scenes):
        tamil_text = scene["tamil_text"].strip()
        english_text = scene.get("english_subtitle", "").strip()
        seg_file = f"seg_{idx}.mp3"

        for attempt in range(3):
            try:
                subprocess.run(
                    [
                        "edge-tts",
                        "--voice",
                        TAMIL_VOICE,
                        f"--rate={VOICE_RATE}",
                        "--text",
                        tamil_text,
                        "--write-media",
                        seg_file,
                    ],
                    check=True,
                )
                break
            except Exception as exc:
                if attempt == 2:
                    raise exc
                time.sleep(2)

        seg_dur = get_audio_duration(seg_file)
        seg_files.append(seg_file)
        scene_durations.append(seg_dur)

        chunks = split_subtitle_chunks(english_text, max_words=6)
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
            "192k",
            "voice.m4a",
        ],
        check=True,
    )

    with open("english_subs.srt", "w", encoding="utf-8") as f:
        f.write("\n".join(srt_entries))

    return "voice.m4a", scene_durations, current_time


def generate_ai_images(prompts):
    """Pollinations Flux மாடலில் Full HD (1080x1920) சினிமா தர AI படங்களை உருவாக்குதல்"""
    image_files = []
    style_suffix = (
        ", vertical 9:16 portrait, cinematic 8k photorealistic film still, shot on 35mm lens, "
        "sharp focus, hyper-detailed textures, dramatic volumetric lighting, high contrast, "
        "rich dark moody atmosphere, realistic shadows, no blur, no text, no watermark"
    )
    headers = {"User-Agent": "Mozilla/5.0"}

    # முதலில் Full HD Flux முயற்சிக்கும்; பிஸியாக இருந்தால் மட்டுமே மாற்று அளவுக்குச் செல்லும்
    attempt_configs = [
        (1080, 1920, "flux"),
        (1080, 1920, "flux"),
        (1024, 1792, "flux"),
        (1080, 1920, ""),
    ]

    for idx, scene_prompt in enumerate(prompts):
        filename = f"scene_{idx}.jpg"
        full_prompt = f"{scene_prompt}{style_suffix}"
        encoded_prompt = urllib.parse.quote(full_prompt, safe="")
        saved = False

        for attempt_idx, (w, h, model_name) in enumerate(attempt_configs):
            seed = random.randint(1000, 999999)
            model_param = f"&model={model_name}" if model_name else ""
            url = (
                f"{POLLINATIONS_BASE}{encoded_prompt}"
                f"?width={w}&height={h}{model_param}&nologo=true&seed={seed}"
            )
            try:
                print(
                    f"  Full HD படம் {idx + 1}/{len(prompts)} உருவாக்கப்படுகிறது "
                    f"({w}x{h}, முயற்சி {attempt_idx + 1})..."
                )
                resp = requests.get(url, headers=headers, timeout=120)
                content_type = resp.headers.get("Content-Type", "")
                if resp.status_code == 200 and "image" in content_type and len(resp.content) > 25000:
                    with open(filename, "wb") as f:
                        f.write(resp.content)
                    image_files.append(filename)
                    saved = True
                    break
                print(f"  படம் கிடைக்கவில்லை (Status: {resp.status_code}, Size: {len(resp.content)})")
            except Exception as exc:
                print(f"  தற்காலிக தாமதம்: {exc}")
            time.sleep(5)

        if not saved and image_files:
            image_files.append(image_files[-1])

        time.sleep(3)

    if not image_files:
        raise RuntimeError("AI படங்களை உருவாக்க முடியவில்லை. சிறிது நேரம் கழித்து மீண்டும் முயலவும்.")

    while len(image_files) < len(prompts):
        image_files.append(image_files[-1])

    return image_files


def prepare_final_audio(voice_file):
    """ரெப்போசிட்டரியில் bgm.mp3 கோப்பு இருந்தால் அதை 12% சத்தத்தில் பின்னணி இசையாகச் சேர்க்கும்"""
    if os.path.exists("bgm.mp3"):
        print("  bgm.mp3 கண்டறியப்பட்டது! பின்னணி இசை சேர்க்கப்படுகிறது...")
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
    return voice_file


def build_story_video(image_files, scene_durations, audio_file):
    """High-Bitrate HD தரத்தில் Zoom எஃபெக்ட் + கூர்மைப்படுத்தல் + சிறிய ஆங்கில சப்டைட்டில் சேர்த்தல்"""
    fps = 30
    clip_files = []

    for idx, (img_path, scene_dur) in enumerate(zip(image_files, scene_durations)):
        clip_name = f"clip_{idx}.mp4"
        frames = max(30, int(scene_dur * fps) + 4)
        fade_out_start = max(0.3, scene_dur - 0.25)

        if idx % 2 == 0:
            zoom_filter = (
                f"zoompan=z='min(zoom+0.0007,1.18)':"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={frames}:s=1080x1920:fps={fps}"
            )
        else:
            zoom_filter = (
                f"zoompan=z='if(lte(on,1),1.18,max(1.0,zoom-0.0007))':"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={frames}:s=1080x1920:fps={fps}"
            )

        # Lanczos ஸ்கேலிங் + Unsharp கூர்மைப்படுத்தல் + மென்மையான கலர் பூஸ்ட்
        vf_chain = (
            f"scale=1620:2880:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop=1620:2880,{zoom_filter},"
            f"unsharp=5:5:0.45:5:5:0.0,"
            f"eq=contrast=1.04:saturation=1.07,"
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
            "BorderStyle=1,Outline=1.5,Shadow=1,Alignment=2,MarginV=55"
        )
        cmd += ["-vf", f"subtitles=english_subs.srt:force_style='{subtitle_style}'"]

    cmd += [
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-c:v",
        "libx264",
        "-crf",
        "16",
        "-preset",
        "medium",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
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
    print(f"வெற்றிகரமாக அப்லோட் ஆனது! {YT_SHORTS_BASE}{video_id}")


if __name__ == "__main__":
    print("1. Gemini மூலம் 6 காட்சி தமிழ் கதை + ஆங்கில சப்டைட்டில் உருவாக்கப்படுகிறது...")
    story = generate_story()
    scenes = story["scenes"][:6]
    print("தலைப்பு:", story["title"])

    print("2. தமிழ் குரல் மற்றும் சிறிய ஆங்கில சப்டைட்டில் உருவாக்கப்படுகிறது...")
    voice_file, durations, total_dur = create_voice_and_english_subtitles(scenes)
    print(f"கதை நீளம்: {total_dur:.1f} விநாடிகள் ({len(scenes)} காட்சிகள்)")

    print("3. Full HD (1080x1920) Flux AI படங்கள் உருவாக்கப்படுகின்றன...")
    prompts = [s["image_prompt"] for s in scenes]
    images = generate_ai_images(prompts)

    print("4. ஆடியோ தயார் செய்யப்படுகிறது...")
    audio_track = prepare_final_audio(voice_file)

    print("5. High-Bitrate HD Zoom எஃபெக்ட் மற்றும் சப்டைட்டிலுடன் இறுதி வீடியோ உருவாக்கப்படுகிறது...")
    final_video = build_story_video(images, durations, audio_track)

    print("6. YouTube-ல் பதிவேற்றப்படுகிறது...")
    upload_to_youtube(final_video, story)
