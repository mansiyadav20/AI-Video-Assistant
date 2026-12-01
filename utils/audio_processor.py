import yt_dlp
import os
from pydub import AudioSegment

DOWNLOAD_DIR="downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)


def download_youtube_audio(url: str) -> str:
    output_path = os.path.join(DOWNLOAD_DIR, "%(id)s.%(ext)s")

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": output_path,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
            }
        ],
        "quiet": True,
        "noplaylist": True,
        "retries": 3,
        "extractor_retries": 3,
        "socket_timeout": 30,
        "forceipv4": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)

        filename = ydl.prepare_filename(info)
        filename = os.path.splitext(filename)[0] + ".wav"

    if not os.path.exists(filename):
        raise FileNotFoundError(f"Downloaded WAV not found: {filename}")

    return filename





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
                              




