import os
import json
import subprocess
import shutil
import wave
import numpy as np
from pathlib import Path
import imageio_ffmpeg
import edge_tts
import asyncio
from stock_media import fetch_pexels_video, reset_used_media

ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
base_dir = Path(r"C:\Users\jpsh9\.gemini\antigravity\scratch\shorts_generator")
cache_dir = base_dir / "cache"
output_dir = base_dir / "output"
sfx_dir = cache_dir / "sfx"
bg_music = base_dir / "assets" / "music" / "ambient_pad.wav"

cache_dir.mkdir(parents=True, exist_ok=True)
output_dir.mkdir(parents=True, exist_ok=True)
sfx_dir.mkdir(parents=True, exist_ok=True)

# Format seconds into ASS timestamp: H:MM:SS.cc
def format_ass_time(sec):
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        s += 1
        cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

async def synthesize_voice(text: str, out_audio_path: Path):
    comm = edge_tts.Communicate(text, voice="en-US-GuyNeural", rate="+14%", boundary="WordBoundary")
    words = []
    with open(out_audio_path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({
                    "word": chunk["text"],
                    "start": chunk["offset"] / 10_000_000.0,
                    "end": (chunk["offset"] + chunk["duration"]) / 10_000_000.0
                })
    return words

def build_subtitles(words, out_ass_path: Path):
    ass_lines = [
        "[Script Info]",
        "Title: Viral High Retention Subtitles",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,Impact,70,&H00FFFFFF&,&H0000FFFF&,&H00000000&,&H80000000,-1,0,0,0,100,100,1,0,1,5,3,5,0,0,0,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
    ]
    chunk_size = 2
    for i in range(0, len(words), chunk_size):
        chunk = words[i:i+chunk_size]
        for w in chunk:
            st = format_ass_time(w["start"])
            et = format_ass_time(w["end"])
            phrase_parts = []
            for cw in chunk:
                clean = cw["word"].upper().strip()
                if cw == w:
                    phrase_parts.append(f"{{\\c&H0000FFFF&}}{clean}{{\\c&H00FFFFFF&}}")
                else:
                    phrase_parts.append(f"{clean}")
            phrase_text = " ".join(phrase_parts)
            ass_lines.append(f"Dialogue: 0,{st},{et},Default,,0,0,0,,{{\\pos(540,1120)}}{phrase_text}")

    with open(out_ass_path, "w", encoding="utf-8") as f:
        f.write("\n".join(ass_lines))


def process_single_viral_short(item: dict):
    sid = item["id"]
    text = item["text"]
    title = item["title"]
    desc = item["description"]
    queries = item["queries"]
    
    print(f"\n==================================================")
    print(f"🎬 Producing Viral Short: {sid}")
    print(f"==================================================")
    
    work_dir = cache_dir / f"work_{sid}"
    work_dir.mkdir(parents=True, exist_ok=True)
    
    # 1. Voiceover
    audio_path = work_dir / "voice.mp3"
    words_file = work_dir / "words.json"
    if not audio_path.exists() or audio_path.stat().st_size < 1000 or not words_file.exists():
        print("🗣️  Synthesizing voiceover (en-US-GuyNeural @ +14% speed)...")
        words = asyncio.run(synthesize_voice(text, audio_path))
        with open(words_file, "w", encoding="utf-8") as f:
            json.dump(words, f)
    else:
        with open(words_file, "r", encoding="utf-8") as f:
            words = json.load(f)
    total_dur = round(words[-1]["end"] + 0.15, 3)
    print(f"   Voice duration: {total_dur:.2f}s ({len(words)} words)")
    
    # 2. Subtitles
    ass_path = work_dir / "subtitles.ass"
    if not ass_path.exists():
        build_subtitles(words, ass_path)
        print("📝 Dynamic 2-word mobile captions generated.")
    
    concat_file = work_dir / "concat_list.txt"
    if not concat_file.exists():
        # 3. Stock Footage (5 unique stock video clips)
        reset_used_media()
        raw_video_paths = []
        print(f"🖼️  Fetching {len(queries)} verified authentic stock video clips...")
        for idx, q in enumerate(queries):
            cached_vid = cache_dir / f"{sid}_clip_{idx}.mp4"
            if not cached_vid.exists() or cached_vid.stat().st_size < 50000:
                res = fetch_pexels_video(q, cached_vid)
                if not res or not cached_vid.exists():
                    # Fallback to secondary search
                    alt_q = item["animal"]
                    fetch_pexels_video(alt_q, cached_vid)
            raw_video_paths.append(cached_vid)
            print(f"   [{idx+1}/{len(queries)}] '{q}' -> {cached_vid.name}")

        # 4. Create ~10 micro-cut segments from the 5 stock clips
        num_cuts = 10
        cut_dur = round(total_dur / num_cuts, 3)
        rendered_segments = []
        
        for i in range(num_cuts):
            src_idx = (i // 2) % len(raw_video_paths)
            sub_offset = (i % 2) * 3.5
            src_path = raw_video_paths[src_idx]
            seg_file = work_dir / f"seg_{i:02d}.mp4"
            
            vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30"
            cmd = [
                ffmpeg_exe, "-y",
                "-ss", str(sub_offset),
                "-i", str(src_path),
                "-vf", vf,
                "-t", f"{cut_dur:.3f}",
                "-an",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                str(seg_file)
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            rendered_segments.append(seg_file)
                
        with open(concat_file, "w", encoding="utf-8") as f:
            for c in rendered_segments:
                f.write(f"file '{c.resolve().as_posix()}'\n")

        print(f"✂️  Sliced into {len(rendered_segments)} micro-cuts (~{cut_dur}s per scene).")
    else:
        print("⚡ Using existing video segments in work_dir.")

    # 5. Audio Mix (Clean Voiceover + Ducked Background Ambient Music, ZERO sound effects)
    output_mp4 = output_dir / f"{sid}.mp4"
    
    cmd_render = [
        ffmpeg_exe, "-y",
        "-f", "concat", "-safe", "0", "-i", "concat_list.txt",
        "-i", str(audio_path.resolve()),
        "-stream_loop", "-1", "-i", str(bg_music.resolve()),
        "-filter_complex",
        (
            "[0:v]subtitles=subtitles.ass[v];"
            "[1:a]volume=1.0[voice];"
            "[2:a]volume=0.10[bg];"
            "[voice][bg]amix=inputs=2:duration=first:dropout_transition=1[a]"
        ),
        "-map", "[v]",
        "-map", "[a]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-t", f"{total_dur:.3f}",
        str(output_mp4.resolve())
    ]
    subprocess.run(cmd_render, cwd=str(work_dir), check=True)
    print(f"✅ Rendered without sound effects: {output_mp4} ({total_dur:.2f}s)")
    
    # 7. Metadata companion
    meta_path = output_dir / f"{sid}_metadata.txt"
    with open(meta_path, "w", encoding="utf-8") as f:
        f.write(f"TITLE:\n{title}\n\n")
        f.write(f"DESCRIPTION:\n{desc}\n\n")
        f.write(f"HOOK:\n{item['hook']}\n\n")
        f.write(f"FULL SCRIPT (SEAMLESS LOOP):\n{text}\n\n")
        f.write(f"PINNED COMMENT:\nWhat creature's insane superpower should we break down next?\n")
        
    return output_mp4

def run_all():
    batch_file = base_dir / "viral_batch_scripts.json"
    with open(batch_file, "r", encoding="utf-8") as f:
        items = json.load(f)
        
    print(f"🚀 Starting viral batch generation for {len(items)} Shorts...")
    for idx, item in enumerate(items):
        process_single_viral_short(item)
    print(f"\n🎉 ALL {len(items)} VIRAL SHORTS GENERATED SUCCESSFULLY!")

if __name__ == "__main__":
    run_all()
