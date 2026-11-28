import json
import os
import random
import subprocess
import time
from datetime import datetime
from google import genai
from google.genai import types
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# ==========================================================
# Settings — ₹500 Monthly Budget & 60-Second Tamil Shorts
# ==========================================================
# 5 scenes = ~₹469/month for daily uploads (stops cleanly at $5 cap)
NUM_SCENES = 5
MAX_VIDEO_SECONDS = 59.0        # Keeps video strictly under 60s for Shorts

SHOW_ENGLISH_SUBTITLES = True   # Set False to completely remove subtitles
SUBTITLE_FONT_SIZE = 9          # Small & clean: 8 or 9 | Medium: 11

# Tamil voiceover subscribe line appended naturally at the end
SUBSCRIBE_OUTRO_TAMIL = "மேலும் பயனுள்ள வீடியோக்களுக்கு இந்த சேனலை சப்ஸ்கிரைப் செய்யவும்."
SUBSCRIBE_OUTRO_ENGLISH = "Subscribe to this channel for more useful videos."

# Male voice (best for strange/mysterious facts): "ta-IN-ValluvarNeural"
# Female voice: "ta-IN-PallaviNeural"
TAMIL_VOICE = "ta-IN-ValluvarNeural"
VOICE_RATE = "-7%"

STRANGE_TOPICS = [
    "இயற்கை மற்றும் விலங்குகளின் விசித்திரமான, யாரும் எளிதில் நம்பாத நடத்தை அல்லது நிகழ்வு",
    "அறிவியல் மற்றும் விண்வெளியில் நடந்த வினோதமான, வியப்பூட்டும் உண்மைத் தகவல்",
    "வரலாறு மற்றும் பண்டைய நாகரிகங்களில் பதிவான விசித்திரமான, சுவாரசியமான ரகசியம்",
    "மனித உடல் அல்லது மூளை பற்றிய விசித்திரமான, அதிர்ச்சியூட்டும் உண்மை",
    "உலகில் உள்ள வினோதமான இடங்கள் அல்லது அரிய நிகழ்வுகள் பற்றிய ஒரு சுவாரசியத் தகவல்",
]

# Google AI Image Models (Nano Banana 2.1 primary, 3.1 Flash Lite Image fallback)
IMAGE_MODELS = ["gemini-nano-banana-2.1", "gemini-3.1-flash-lite-image"]

# Safe URL construction so copy-paste never breaks links
TOKEN_URI = "https" + "://oauth2.googleapis.com/token"
YOUTUBE_SCOPE = "https" + "://www.googleapis.com/auth/youtube.upload"
YT_SHORTS_BASE = "https" + "://youtube.com/shorts/"


def get_genai_client():
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip())


def generate_strange_info(client, num_scenes):
    """Generate one strange Tamil information Short (~55-59s), English subtitles, and 5 image prompts."""
    today = datetime.now().strftime("%Y-%m-%d")
    topic = random.choice(STRANGE_TOPICS)
    words_per_scene = "20 முதல் 24" if num_scenes == 5 else "24 முதல் 28"

    scene_examples = ",\n        ".join(
        [
            f'{{"tamil_text": "காட்சி {i + 1} தமிழ் விளக்கம்", '
            f'"english_subtitle": "Clear English subtitle for scene {i + 1}", '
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
                "இருக்கும்படி (மொத்தம் 105 முதல் 120 தமிழ் வார்த்தைகள்) விரிவாக எழுது."
            )

        prompt = f"""
        இன்றைய தேதி: {today}
        தகவல் வகை: {topic}

        "தினமும் ஒரு விசித்திரமான தகவல்" என்ற தலைப்பில் YouTube Shorts-க்காக (கடைசி சப்ஸ்கிரைப் வாக்கியத்துடன் சேர்த்து மொத்தம் 55 முதல் 59 விநாடிகள் ஓடும் அளவுக்கு) ஒரே ஒரு விசித்திரமான உண்மைத் தகவலை மட்டும் சுவாரசியமாக விளக்கும் தமிழ் ஸ்கிரிப்ட் உருவாக்கு. அதை சரியாக {num_scenes} காட்சிகளாக (scenes) பிரித்துக் கொடு.{extra_rule}

        விதிகள்:
        1. முதல் காட்சி பார்வையாளர்களை உடனே நிறுத்திப் பார்க்க வைக்கும் விசித்திரமான Hook ஆக இருக்க வேண்டும்.
        2. நடுக் காட்சிகள் அந்த விசித்திரமான நிகழ்வு அல்லது உண்மை எப்படி நடக்கிறது/இருக்கிறது என்பதை எளிமையாகவும் சுவாரசியமாகவும் விளக்க வேண்டும்.
        3. கடைசி காட்சியில் மனதைக் கவரும் அல்லது வியப்பூட்டும் ஒரு முக்கிய உண்மை/முடிவு இருக்க வேண்டும்.
        4. ஒவ்வொரு காட்சியின் tamil_text-ம் கட்டாயம் {words_per_scene} தமிழ் வார்த்தைகளில் (மொத்தம் 100 முதல் 118 தமிழ் வார்த்தைகள்) இயல்பாகப் பேசுவது போல் இருக்க வேண்டும். எமோஜி, ஸ்டார் (*), ஹேஷ்டேக் (#), அடைப்புக்குறி எதுவும் வேண்டாம்.
        5. ஒவ்வொரு காட்சியின் english_subtitle-ம் அந்தத் தமிழ் வசனத்தின் தெளிவான, சுருக்கமான ஆங்கில மொழிபெயர்ப்பாக (14 முதல் 18 ஆங்கில வார்த்தைகள்) இருக்க வேண்டும்.
        6. ஒவ்வொரு image_prompt-ம் அந்தக் காட்சியின் ஒளி, சூழல், கேமரா கோணம் ஆகியவற்றை 25-35 ஆங்கில வார்த்தைகளில் 8K நிஜ சினிமா காட்சி போலத் தெளிவாக விவரிக்க வேண்டும் (படத்தில் எந்த எழுத்தும்/text-ம் வரக்கூடாது, மிக வன்முறையான காட்சிகளைத் தவிர்க்கவும்).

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
                    print(f"  Generating strange fact with {model_name} (attempt {attempt + 1})...")
                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                        config=types.GenerateContentConfig(response_mime_type="application/json"),
                    )
                    break
                except Exception as exc:
                    last_error = exc
                    print(f"  {model_name} busy: {exc}")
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

        if len(scenes) >= num_scenes and total_words >= 85:
            print(f"  Total Tamil words: {total_words}")
            break

        print(f"  Script too short ({total_words} words), retrying for ~60s length...")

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


def split_subtitle_chunks(text, max_words=6):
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


def synth_tts_segment(text, out_file):
    for attempt in range(3):
        try:
            subprocess.run(
                [
                    "edge-tts",
                    "--voice",
                    TAMIL_VOICE,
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
    """Generate Tamil voiceover with subscribe outro, fit under 60s, and build synced English SRT."""
    seg_files = []
    scene_durations = []
    subtitle_segments = []

    for idx, scene in enumerate(scenes):
        tamil_text = scene["tamil_text"].strip()
        english_text = scene.get("english_subtitle", "").strip()
        seg_file = f"seg_{idx}.mp3"

        seg_dur = synth_tts_segment(tamil_text, seg_file)
        seg_files.append(seg_file)
        scene_durations.append(seg_dur)
        subtitle_segments.append((seg_dur, english_text))

    # Append spoken Tamil subscribe call-to-action at the end of the last scene
    outro_file = "seg_outro.mp3"
    outro_dur = synth_tts_segment(SUBSCRIBE_OUTRO_TAMIL, outro_file)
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
            "192k",
            "voice_raw.m4a",
        ],
        check=True,
    )

    raw_total = sum(scene_durations)

    if raw_total > 59.5:
        speed = min(raw_total / MAX_VIDEO_SECONDS, 1.35)
        print(f"  Audio was {raw_total:.1f}s — adjusting to fit {MAX_VIDEO_SECONDS:.0f}s ({speed:.2f}x)...")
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
                "192k",
                "voice.m4a",
            ],
            check=True,
        )
        scene_durations = [d / speed for d in scene_durations]
        subtitle_segments = [(d / speed, txt) for d, txt in subtitle_segments]
    else:
        os.replace("voice_raw.m4a", "voice.m4a")

    srt_entries = []
    current_time = 0.0
    srt_index = 1

    for seg_dur, english_text in subtitle_segments:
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

    with open("english_subs.srt", "w", encoding="utf-8") as f:
        f.write("\n".join(srt_entries))

    return "voice.m4a", scene_durations, current_time


def generate_google_ai_images(client, prompts):
    """Generate 9:16 HD images via Google Gemini Nano Banana 2.1."""
    image_files = []
    style_suffix = (
        " Vertical 9:16 portrait composition, cinematic photorealistic film still, "
        "shot on 35mm cinema lens, dramatic volumetric lighting, sharp focus, "
        "rich dark moody atmosphere, realistic textures, strictly no text, no watermark."
    )

    for idx, scene_prompt in enumerate(prompts):
        full_prompt = f"{scene_prompt}.{style_suffix}"
        saved = False

        for attempt in range(2):
            for model_name in IMAGE_MODELS:
                try:
                    print(
                        f"  Generating Google image {idx + 1}/{len(prompts)} "
                        f"({model_name}, attempt {attempt + 1})..."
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
                    print(f"  {model_name} returned no image; retrying...")
                except Exception as exc:
                    print(f"  {model_name} error: {exc}")
                    time.sleep(4)

            if saved:
                break
            time.sleep(8)

        if not saved and image_files:
            image_files.append(image_files[-1])

        time.sleep(2)

    if not image_files:
        raise RuntimeError(
            "Failed to generate Google AI images. Check that Paid Billing is active and balance/spend cap is available."
        )

    while len(image_files) < len(prompts):
        image_files.append(image_files[-1])

    return image_files


def prepare_final_audio(voice_file):
    """Mix bgm.mp3 at 12% volume if present in the repository."""
    if os.path.exists("bgm.mp3"):
        print("  bgm.mp3 found — mixing background music...")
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
    """Render 1080x1920 HD video with smooth zoom effects and small English subtitles."""
    fps = 30
    clip_files = []

    for idx, (img_path, scene_dur) in enumerate(zip(image_files, scene_durations)):
        clip_name = f"clip_{idx}.mp4"
        frames = max(30, int(scene_dur * fps) + 4)
        fade_out_start = max(0.3, scene_dur - 0.25)

        if idx % 2 == 0:
            zoom_filter = (
                f"zoompan=z='min(zoom+0.0005,1.18)':"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={frames}:s=1080x1920:fps={fps}"
            )
        else:
            zoom_filter = (
                f"zoompan=z='if(lte(on,1),1.18,max(1.0,zoom-0.0005))':"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={frames}:s=1080x1920:fps={fps}"
            )

        vf_chain = (
            f"scale=1620:2880:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop=1620:2880,{zoom_filter},"
            f"unsharp=5:5:0.45:5:5:0.0,"
            f"eq=contrast=1.04:saturation=1.06,"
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
    """Upload the final Short via YouTube Data API v3."""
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
    print(f"Uploaded successfully! {YT_SHORTS_BASE}{video_id}")


if __name__ == "__main__":
    genai_client = get_genai_client()

    print(f"1. Generating strange Tamil info ({NUM_SCENES} scenes)...")
    info_data = generate_strange_info(genai_client, NUM_SCENES)
    scenes = info_data["scenes"][:NUM_SCENES]
    print("Title:", info_data["title"])

    print("2. Creating Tamil voiceover with subscribe outro and English subtitles...")
    voice_file, durations, total_dur = create_voice_and_english_subtitles(scenes)
    print(f"Final video duration: {total_dur:.1f}s ({len(scenes)} scenes)")

    print(f"3. Generating {len(scenes)} HD 9:16 images via Google AI...")
    prompts = [s["image_prompt"] for s in scenes]
    images = generate_google_ai_images(genai_client, prompts)

    print("4. Preparing audio track...")
    audio_track = prepare_final_audio(voice_file)

    print("5. Rendering HD video with zoom effects and English subtitles...")
    final_video = build_story_video(images, durations, audio_track)

    print("6. Uploading to YouTube...")
    upload_to_youtube(final_video, info_data)
