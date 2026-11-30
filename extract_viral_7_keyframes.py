import os
import subprocess
from pathlib import Path
import imageio_ffmpeg

ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
base_dir = Path(r"C:\Users\jpsh9\.gemini\antigravity\scratch\shorts_generator")
out_dir = base_dir / "output"
art_dir = Path(r"C:\Users\jpsh9\.gemini\antigravity\brain\f2ce8922-9ce1-4cea-ba35-4bd9d8177bed")

shorts = [
    ("viral_peregrine_falcon_terminal_dive.mp4", "falcon"),
    ("viral_mantis_shrimp_bullet_punch.mp4", "shrimp"),
    ("viral_cheetah_catapult_spine.mp4", "cheetah"),
    ("viral_blue_whale_golf_cart_heart.mp4", "whale"),
    ("viral_barn_owl_acoustic_stealth.mp4", "owl"),
    ("viral_chameleon_photonic_crystals.mp4", "chameleon"),
    ("viral_hummingbird_vortex_flight.mp4", "hummingbird"),
    ("viral_archerfish_sniper_upgrade.mp4", "archerfish")
]

for vid_name, tag in shorts:
    v_path = out_dir / vid_name
    if not v_path.exists():
        print(f"Skipping {vid_name} (not finished yet)")
        continue
    f1 = art_dir / f"viral_7_{tag}_1.jpg"
    f2 = art_dir / f"viral_7_{tag}_2.jpg"
    
    # Frame at 1.5s (Hook)
    subprocess.run([ffmpeg_exe, "-y", "-ss", "00:00:01.500", "-i", str(v_path), "-vframes", "1", "-q:v", "2", str(f1)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # Frame at 12.0s (Middle explanation cut)
    subprocess.run([ffmpeg_exe, "-y", "-ss", "00:00:12.000", "-i", str(v_path), "-vframes", "1", "-q:v", "2", str(f2)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"Extracted keyframes for {tag}")

print("Done extracting keyframes for all completed Shorts.")
