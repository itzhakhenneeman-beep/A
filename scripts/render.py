#!/usr/bin/env python3
"""Render a 5-minute Hebrew neo-noir animated short with FFmpeg."""
from __future__ import annotations
import asyncio, json, math, os, shutil, subprocess, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import edge_tts

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
WORK = OUT / "work"
W, H, FPS = 1280, 720, 25
DURATION = 15
VOICE = "he-IL-AvriNeural"

def run(cmd):
    subprocess.run(cmd, check=True)

def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/noto/NotoSansHebrew-Bold.ttf" if bold else "/usr/share/fonts/truetype/noto/NotoSansHebrew-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def rtl(draw, xy, text, fnt, fill, anchor="ra"):
    try:
        draw.text(xy, text, font=fnt, fill=fill, anchor=anchor, direction="rtl", language="he")
    except Exception:
        draw.text(xy, text, font=fnt, fill=fill, anchor=anchor)

def make_poster(scene, idx, total):
    rng = np.random.default_rng(2314 + idx)
    y = np.linspace(0, 1, H)[:, None, None]
    top = np.array([5, 10, 22])[None, None, :]
    bottom = np.array([21, 35, 49])[None, None, :]
    arr = (top * (1-y) + bottom*y)
    arr = np.repeat(arr, W, axis=1)
    # A restrained amber glow and cool neon pools.
    yy, xx = np.mgrid[0:H, 0:W]
    glow = np.exp(-(((xx-980)/330)**2 + ((yy-330)/270)**2)) * 35
    blue = np.exp(-(((xx-220)/280)**2 + ((yy-470)/220)**2)) * 23
    arr[:,:,0] += glow
    arr[:,:,1] += glow * .48 + blue * .15
    arr[:,:,2] += blue
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    im = Image.fromarray(arr, "RGB")
    d = ImageDraw.Draw(im, "RGBA")
    # distant skyline and windows
    x = -10
    while x < W:
        bw = int(rng.integers(45, 115)); bh = int(rng.integers(120, 330))
        d.rectangle((x, H-180-bh, x+bw, H-180), fill=(7, 13, 24, 230), outline=(64, 94, 113, 65), width=2)
        for wy in range(H-180-bh+22, H-195, 35):
            for wx in range(x+12, x+bw-8, 24):
                if rng.random() > .48:
                    d.rectangle((wx, wy, wx+7, wy+12), fill=(238, 170, 88, int(rng.integers(45,130))))
        x += bw + int(rng.integers(5, 18))
    # wet street reflections
    d.rectangle((0, H-180, W, H), fill=(4, 8, 16, 210))
    for k in range(70):
        xx0 = int(rng.integers(0, W)); yy0 = int(rng.integers(H-165, H))
        length = int(rng.integers(12, 100))
        color = (90, 158, 190, int(rng.integers(12, 55))) if k%2 else (239, 166, 85, int(rng.integers(10, 50)))
        d.line((xx0, yy0, min(W,xx0+length), yy0+rng.integers(-2,3)), fill=color, width=int(rng.integers(1,4)))
    # rain streaks
    for _ in range(170):
        rx = int(rng.integers(0,W)); ry = int(rng.integers(0,H))
        d.line((rx,ry,rx-8,ry+int(rng.integers(12,35))), fill=(175,205,220,int(rng.integers(18,65))), width=1)
    # foreground silhouette
    cx = int(rng.integers(490, 790))
    d.ellipse((cx-48, 250, cx+48, 348), fill=(3,6,12,245))
    d.polygon([(cx-92, H-175),(cx-62,390),(cx,350),(cx+62,390),(cx+105,H-175)], fill=(3,6,12,250))
    # cinematic framing and typography
    d.rectangle((0,0,W,12), fill=(214,155,82,220))
    d.rectangle((0,H-12,W,H), fill=(214,155,82,220))
    rtl(d,(W-76,105),scene["title"],font(48,True),(248,238,220,255))
    rtl(d,(W-80,165),scene["tagline"],font(25),(222,177,119,255))
    d.line((W-600,196,W-80,196),fill=(217,164,98,170),width=2)
    # narration caption panel
    d.rounded_rectangle((58, H-150, W-58, H-52), radius=18, fill=(2,7,14,190), outline=(202,151,91,110), width=2)
    # wrap Hebrew into two lines by approximate character count
    words = scene["narration"].split()
    lines=[]; line=""
    for word in words:
        trial=(line+" "+word).strip()
        if len(trial)>76 and line:
            lines.append(line); line=word
        else: line=trial
    if line: lines.append(line)
    if len(lines)>2:
        lines=[lines[0], " ".join(lines[1:])]
    for j, txt in enumerate(lines):
        rtl(d,(W-90,H-119+j*35),txt,font(22),(244,242,235,255))
    d.text((72,42),f"{idx+1:02d} / {total:02d}",font=font(18,True),fill=(222,177,119,220))
    # vignette
    vign = Image.new("L",(W,H),0); vd=ImageDraw.Draw(vign)
    vd.ellipse((-220,-170,W+220,H+170),fill=255)
    vign=vign.filter(ImageFilter.GaussianBlur(90))
    dark=Image.new("RGB",(W,H),(0,0,0))
    im=Image.composite(im,dark,Image.eval(vign,lambda p:int(p*.88+20)))
    return im

async def make_voice(text, target):
    for voice in (VOICE, "he-IL-HilaNeural"):
        try:
            communicate = edge_tts.Communicate(text, voice, rate="+2%", volume="+0%")
            await communicate.save(str(target))
            return
        except Exception as exc:
            print(f"TTS voice {voice} failed: {exc}")
    raise RuntimeError("Hebrew TTS failed for a scene; check GitHub Actions internet access.")

def make_ambience(path, seconds):
    sr=48000
    n=sr*seconds
    t=np.arange(n,dtype=np.float64)/sr
    # Original low cinematic drone with distant pulses; no copyrighted music.
    left=(0.10*np.sin(2*np.pi*55*t)+0.045*np.sin(2*np.pi*82.4*t+0.4*np.sin(2*np.pi*.07*t)))
    right=(0.095*np.sin(2*np.pi*55.3*t+0.2)+0.04*np.sin(2*np.pi*73.4*t))
    pulse=(0.5+0.5*np.sin(2*np.pi*.12*t))**5
    left += .035*pulse*np.sin(2*np.pi*110*t)
    right += .03*pulse*np.sin(2*np.pi*98*t)
    rng=np.random.default_rng(2314)
    noise=rng.normal(0,.006,n)
    left+=noise; right+=np.roll(noise,137)
    fade=np.minimum(1,np.minimum(t/3,(seconds-t)/4))
    stereo=np.stack([left*fade,right*fade],axis=1)
    pcm=np.clip(stereo,-1,1)
    with wave.open(str(path),"wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes((pcm*32767).astype("<i2").tobytes())

def main():
    OUT.mkdir(exist_ok=True); WORK.mkdir(parents=True,exist_ok=True)
    data=json.loads((ROOT/"film/scenes.json").read_text(encoding="utf-8"))
    scenes=data["scenes"]
    if len(scenes)*DURATION != data["duration_seconds"]:
        raise ValueError("Scene count and target duration do not match.")
    video_parts=[]; audio_parts=[]
    for i,scene in enumerate(scenes):
        print(f"Rendering scene {i+1}/{len(scenes)}: {scene['title']}")
        poster=WORK/f"scene_{i:02d}.png"
        make_poster(scene,i,len(scenes)).save(poster)
        clip=WORK/f"video_{i:02d}.mp4"
        # Slow, steady push-in gives each still a cinematic camera move.
        run(["ffmpeg","-y","-loop","1","-i",str(poster),"-t",str(DURATION),"-vf",
             f"zoompan=z='min(zoom+0.00018,1.07)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={DURATION*FPS}:s={W}x{H}:fps={FPS},format=yuv420p",
             "-an","-c:v","libx264","-preset","ultrafast","-crf","21",str(clip)])
        video_parts.append(clip)
        mp3=WORK/f"voice_{i:02d}.mp3"; wav=WORK/f"voice_{i:02d}.wav"
        asyncio.run(make_voice(scene["narration"],mp3))
        run(["ffmpeg","-y","-i",str(mp3),"-af",f"apad=pad_dur={DURATION},atrim=duration={DURATION}",
             "-ar","48000","-ac","2","-c:a","pcm_s16le",str(wav)])
        audio_parts.append(wav)
    # Concatenate the 20 visual scenes without gaps.
    concat=WORK/"videos.txt"
    concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in video_parts),encoding="utf-8")
    silent_video=WORK/"picture.mp4"
    run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),"-c","copy",str(silent_video)])
    # Concatenate narration segments in exact scene order.
    alist=WORK/"audio.txt"
    alist.write_text("".join(f"file '{p.as_posix()}'\n" for p in audio_parts),encoding="utf-8")
    narration=WORK/"narration.wav"
    run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(alist),"-c","copy",str(narration)])
    ambience=WORK/"ambience.wav"
    make_ambience(ambience,data["duration_seconds"])
    final=OUT/"the-recording-2314.mp4"
    run(["ffmpeg","-y","-i",str(silent_video),"-i",str(narration),"-i",str(ambience),
         "-filter_complex","[1:a]volume=1.0[voice];[2:a]volume=0.28[music];[voice][music]amix=inputs=2:duration=longest:dropout_transition=2,alimiter=limit=0.95[a]",
         "-map","0:v:0","-map","[a]","-t",str(data["duration_seconds"]),
         "-c:v","libx264","-preset","medium","-crf","20","-pix_fmt","yuv420p",
         "-c:a","aac","-b:a","192k","-movflags","+faststart",str(final)])
    print(f"SUCCESS: {final} ({data['duration_seconds']} seconds)")
    print(f"Size: {final.stat().st_size/1024/1024:.1f} MiB")

if __name__=="__main__":
    main()
