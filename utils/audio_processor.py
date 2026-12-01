import yt_dlp
import os
from pydub import AudioSegment

DOWNLOAD_DIR="downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)



def download_youtube_audio(url: str) -> str:

    output_path = os.path.join(
        DOWNLOAD_DIR,
        "%(title)s.%(ext)s"
    )

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": output_path,
        "noplaylist": True,

        # YouTube extraction settings
        "extractor_args": {
            "youtube": {
                "player_client": ["android"]
            }
        },

        # Download retry settings
        "retries": 5,
        "fragment_retries": 5,
        "file_access_retries": 3,

        # FFmpeg post-processing
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],

        "quiet": False,
        "no_warnings": False,
        "verbose": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:

            info = ydl.extract_info(url, download=True)

            downloaded_file = ydl.prepare_filename(info)

            audio_file = os.path.splitext(downloaded_file)[0] + ".mp3"

            if not os.path.exists(audio_file):
                raise FileNotFoundError(
                    "Downloaded audio file not found."
                )

            return audio_file

    except Exception as e:
        print(f"YouTube download failed: {e}")
        raise



#8d to mono , in 16khz which is sutiable for whisper , file to wave format

def convert_to_wav(input_path: str) -> str:
    """Convert any audio/video file to WAV format using pydub."""
    output_path = os.path.splitext(input_path)[0] + "_converted.wav" #split into name of the file and wav then add converted.wav
    audio = AudioSegment.from_file(input_path)  #identifies the type of ffile format mp4,mp3
    audio = audio.set_channels(1).set_frame_rate(16000) #16khz and monoaudio 
    audio.export(output_path, format="wav")
    return output_path



#chunking of audio (so that whisper can transcribe large video or audio )
#it divides based on minutes and all the chunks will be saved in dwnloads as a list
def chunks(wav_path:str,chunk_minutes:int= 10)->list: 
    audio=AudioSegment.from_wav(wav_path)
    chunk_milisec=chunk_minutes * 60 * 1000  #convert minutes into milliseconds

    chunks=[]
    for i ,start in enumerate(range(0,len(audio),chunk_milisec)):
        chunk=audio[start : start + chunk_milisec] #break the audi into 10 min 
        chunk_path=f"{wav_path}_chunk_{i}.wav"
        chunk.export(chunk_path,format="wav")
        chunks.append(chunk_path)


    return chunks

def process_input(source: str) -> list:
    if source.startswith("http://") or source.startswith("https://"):
        print("Detected YouTube URL. Downloading audio...")
        wav_path = download_youtube_audio(source)
    else:
        print("Detected local file. Converting to WAV...")
        wav_path = convert_to_wav(source)

    print("Chunking audio...")
    audio_chunks = chunks(wav_path)
    print(f"Audio ready — {len(audio_chunks)} chunk(s) created.")
    return audio_chunks 
                              

def test_youtube_download(url):

    opts = {
        "format": "bestaudio/best",
        "quiet": False,
        "verbose": True,
        "noplaylist": True,
        "sleep_requests": 2,
        "retries": 2,
    }

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)

            print("Title:", info.get("title"))
            print("Formats available:", len(info.get("formats", [])))

            ydl.download([url])

    except Exception as e:
        print("ERROR:", repr(e))




