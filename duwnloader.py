import os
import sys
import time
import subprocess
from typing import List, Optional
import yt_dlp

# --- Configuration ---
FFMPEG_BIN_DIR = r"C:\ffmpeg\bin"  # your path
DOWNLOAD_DIR = "downloads"

# Format preferences:
# 1) Prefer mp4 video + m4a (AAC) audio (no re-encode)
PREFERRED_FMT = 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]'
# 2) Fallback: any bestvideo + bestaudio, then transcode audio to AAC
FALLBACK_FMT = 'bestvideo+bestaudio/best'

def ensure_ffmpeg_on_path(ffmpeg_dir: str) -> Optional[str]:
    """
    Ensure ffmpeg is discoverable. Returns the ffmpeg executable path if found, else None.
    """
    if ffmpeg_dir and os.path.isdir(ffmpeg_dir):
        os.environ["PATH"] = ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")
    # Try to locate ffmpeg
    candidates = []
    if os.name == "nt":
        candidates = [os.path.join(ffmpeg_dir, "ffmpeg.exe"), "ffmpeg.exe"]
    else:
        candidates = [os.path.join(ffmpeg_dir, "ffmpeg"), "ffmpeg"]
    for exe in candidates:
        try:
            p = subprocess.run([exe, "-version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if p.returncode == 0:
                return exe
        except Exception:
            continue
    return None

def progress_hook(d):
    if d["status"] == "downloading":
        # Shows % and speed; carriage return to update same line
        print(f"⬇️  {d.get('filename','')} — {d.get('_percent_str','?')} at {d.get('_speed_str','?')}", end="\r", flush=True)
    elif d["status"] == "finished":
        print(f"\n✅ Finished: {d.get('filename','')}")

def make_ydl(base_opts: dict) -> yt_dlp.YoutubeDL:
    return yt_dlp.YoutubeDL(base_opts)

def download_one(url: str, ffmpeg_location: Optional[str]) -> None:
    """
    Download a single URL:
    1) Try mp4+AAC path without re-encoding.
    2) If that fails or no m4a available, try generic best and transcode audio -> AAC during merge.
    """
    # Common options
    common = {
        "ffmpeg_location": ffmpeg_location or FFMPEG_BIN_DIR,
        "outtmpl": os.path.join(DOWNLOAD_DIR, "%(title).200s.%(ext)s"),
        "noplaylist": True,
        "ignoreerrors": True,
        "continuedl": True,
        "retries": 5,
        "fragment_retries": 10,
        "windowsfilenames": True,
        "progress_hooks": [progress_hook],
        # Force final container mp4
        "merge_output_format": "mp4",
        # Prefer non-free formats OFF so we choose m4a over opus
        "prefer_free_formats": False,
        "quiet": False,
    }

    # Pass 1: Prefer mp4 video + m4a audio (no transcode)
    opt_try_aac = common.copy()
    opt_try_aac.update({
        "format": PREFERRED_FMT,
        # No extra ffmpeg args; will remux only if codecs already OK
    })

    try:
        print(f"\n▶️  Trying MP4+M4A (no transcode): {url}")
        with make_ydl(opt_try_aac) as ydl:
            ydl.download([url])
        return
    except Exception as e:
        print(f"\nℹ️  MP4+M4A not available or failed for this URL. Reason: {e}")

    # Pass 2: Fallback to best video + audio, but force audio transcode to AAC during merge
    # postprocessor_args apply to ffmpeg merge step; we copy video and transcode audio -> AAC
    opt_force_aac = common.copy()
    opt_force_aac.update({
        "format": FALLBACK_FMT,
        "postprocessor_args": [
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k"
        ],
    })

    try:
        print(f"▶️  Fallback: transcode audio to AAC during merge: {url}")
        with make_ydl(opt_force_aac) as ydl:
            ydl.download([url])
    except Exception as e:
        print(f"❌ Failed to download: {url}\n   Reason: {e}")

def main():
    # Ensure downloads dir
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)

    # Ensure ffmpeg is available
    ffmpeg_exe = ensure_ffmpeg_on_path(FFMPEG_BIN_DIR)
    if not ffmpeg_exe:
        print(f"⚠️  FFmpeg not found at '{FFMPEG_BIN_DIR}' or in PATH.")
        print("   Either adjust FFMPEG_BIN_DIR in this script or add FFmpeg to your system PATH.")
        if os.name == "nt":
            print("   Windows (temporary): setx PATH \"%PATH%;C:\\ffmpeg\\bin\"")
        else:
            print("   Linux: sudo apt install ffmpeg")
        # We continue anyway; yt_dlp will error clearly if ffmpeg is missing.

    print("Paste YouTube URLs (one per line). Press ENTER on an empty line to start:")
    urls: List[str] = []
    while True:
        try:
            line = input().strip()
        except EOFError:
            break
        if not line:
            break
        # Allow space-separated on one line too
        urls.extend([u for u in line.split() if u])

    if not urls:
        print("No URLs provided. Exiting.")
        return

    print(f"\nFound {len(urls)} URL(s). Starting...\n")
    for u in urls:
        download_one(u, ffmpeg_exe)

    print("\n🎉 All done. Check the 'downloads' folder.")

if __name__ == "__main__":
    main()
