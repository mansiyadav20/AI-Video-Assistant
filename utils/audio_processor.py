
import os
import time
import requests

from dotenv import load_dotenv
from pydub import AudioSegment


load_dotenv()

DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY")

API_HOST = (
    "youtube-to-mp3-m4a-audio-downloader.p.rapidapi.com"
)

API_HEADERS = {
    "x-rapidapi-host": API_HOST,
    "x-rapidapi-key": RAPIDAPI_KEY
}


# ==========================================
# YOUTUBE AUDIO DOWNLOAD USING RAPIDAPI
# ==========================================

def download_youtube_audio(url: str) -> str:

    if not RAPIDAPI_KEY:
        raise ValueError(
            "RAPIDAPI_KEY missing. Add it to your .env file."
        )

    print("Starting YouTube audio extraction...")

    # STEP 1: Start audio conversion
    response = requests.get(
        f"https://{API_HOST}/audio",
        headers=API_HEADERS,
        params={
            "url": url,
            "format": "mp3",
            "bitrate": "128"
        },
        timeout=60
    )

    response.raise_for_status()

    result = response.json()

    # STEP 2: Wait for audio extraction to finish
    attempts = 0
    max_attempts = 180

    while result.get("status") == "processing":

        job_id = result.get("jobId")

        if not job_id:
            raise RuntimeError(
                "API did not return a jobId."
            )

        retry_after = result.get("retryAfter", 5)

        print(
            f"Audio processing... "
            f"checking again in {retry_after} seconds"
        )

        time.sleep(retry_after)

        response = requests.get(
            f"https://{API_HOST}/audio/result",
            headers=API_HEADERS,
            params={
                "id": job_id
            },
            timeout=60
        )

        response.raise_for_status()

        result = response.json()

        attempts += 1

        if attempts >= max_attempts:
            raise TimeoutError(
                "Audio extraction took too long."
            )

    # STEP 3: Check API result
    if result.get("status") != "ok":

        raise RuntimeError(
            f"YouTube API failed: "
            f"{result.get('code')} - "
            f"{result.get('error')}"
        )

    # STEP 4: Get direct audio download URL
    audio_url = result.get("downloadUrl")

    if not audio_url:
        raise RuntimeError(
            "API did not return downloadUrl."
        )

    video_id = result.get(
        "videoId",
        "youtube_audio"
    )

    audio_path = os.path.join(
        DOWNLOAD_DIR,
        f"{video_id}.mp3"
    )

    # STEP 5: Download MP3 from the direct URL
    print("Downloading extracted MP3...")

    with requests.get(
        audio_url,
        stream=True,
        timeout=120
    ) as audio_response:

        audio_response.raise_for_status()

        with open(audio_path, "wb") as audio_file:

            for chunk in audio_response.iter_content(
                chunk_size=1024 * 1024
            ):
                if chunk:
                    audio_file.write(chunk)

    print("Audio downloaded:", audio_path)

    return audio_path


# ==========================================
# CONVERT AUDIO TO WAV
# MONO + 16 KHZ FOR WHISPER
# ==========================================

def convert_to_wav(input_path: str) -> str:

    output_path = (
        os.path.splitext(input_path)[0]
        + "_converted.wav"
    )

    audio = AudioSegment.from_file(input_path)

    audio = (
        audio
        .set_channels(1)
        .set_frame_rate(16000)
    )

    audio.export(
        output_path,
        format="wav"
    )

    print("Converted to WAV:", output_path)

    return output_path


# ==========================================
# AUDIO CHUNKING
# ==========================================

def chunks(
    wav_path: str,
    chunk_minutes: int = 10
) -> list:

    audio = AudioSegment.from_wav(wav_path)

    chunk_milisec = (
        chunk_minutes * 60 * 1000
    )

    audio_chunks = []

    for i, start in enumerate(
        range(0, len(audio), chunk_milisec)
    ):

        chunk = audio[
            start:start + chunk_milisec
        ]

        chunk_path = (
            f"{wav_path}_chunk_{i}.wav"
        )

        chunk.export(
            chunk_path,
            format="wav"
        )

        audio_chunks.append(chunk_path)

    return audio_chunks


# ==========================================
# PROCESS INPUT
# YOUTUBE URL OR LOCAL AUDIO FILE
# ==========================================

def process_input(source: str) -> list:

    if (
        source.startswith("http://")
        or source.startswith("https://")
    ):

        print(
            "Detected YouTube URL. "
            "Extracting audio using API..."
        )

        # Download MP3 using RapidAPI
        mp3_path = download_youtube_audio(source)

        # Convert MP3 to WAV before chunking
        wav_path = convert_to_wav(mp3_path)

    else:

        print(
            "Detected local file. "
            "Converting to WAV..."
        )

        wav_path = convert_to_wav(source)

    print("Chunking audio...")

    audio_chunks = chunks(wav_path)

    print(
        f"Audio ready — "
        f"{len(audio_chunks)} chunk(s) created."
    )

    return audio_chunks


# ==========================================
# TEST YOUTUBE API
# ==========================================

def test_youtube_download(url: str):

    try:

        audio_file = download_youtube_audio(url)

        print("SUCCESS!")
        print("Downloaded file:", audio_file)

    except Exception as e:

        print("ERROR:", repr(e))
