import subprocess
import shutil
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from core.config import FFMPEG_EXE, VIDEO_WIDTH, VIDEO_HEIGHT, VIDEO_FPS, OUTPUT_DIR, SFX_DIR

_CACHED_ENCODER_MAP: Dict[str, List[str]] = {}

def _get_encoder_args(export_spec: Optional[Dict[str, Any]] = None) -> List[str]:
    """
    Dynamically tests and selects the best available hardware or software encoder
    calibrated to `export_spec` (High Profile NVENC / libx264 CRF / MediaFoundation).
    """
    spec = dict(export_spec or {})
    cq = str(spec.get("nvenc_cq") or "16")
    bv = str(spec.get("nvenc_bv") or "12M")
    crf = str(spec.get("x264_crf") or "16")
    cache_key = f"{cq}|{bv}|{crf}"
    if cache_key in _CACHED_ENCODER_MAP:
        return _CACHED_ENCODER_MAP[cache_key]

    bv_num = int("".join(ch for ch in bv if ch.isdigit()) or "12")
    max_bv = f"{max(10, int(bv_num * 1.4))}M"
    buf_bv = f"{max(16, int(bv_num * 2))}M"

    candidates = [
        # Candidate 1: NVIDIA NVENC High Profile (p5 HQ preset + BT.709 color prevents text ringing/flicker on dark UI)
        (
            ["-c:v", "h264_nvenc", "-profile:v", "high", "-preset", "p5", "-cq", cq, "-b:v", bv, "-maxrate", max_bv, "-bufsize", buf_bv, "-g", "60", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-pix_fmt", "yuv420p"],
            f"NVIDIA NVENC High Profile ({bv} / CQ {cq})"
        ),
        # Candidate 2: libx264 High Profile CPU (stillimage tuning preserves razor-sharp UI strokes without ringing/dropouts)
        (
            ["-c:v", "libx264", "-profile:v", "high", "-preset", "veryfast", "-tune", "stillimage", "-crf", crf, "-g", "60", "-threads", "2", "-x264-params", "ref=2:bframes=2:rc-lookahead=6:sync-lookahead=0:aq-mode=1", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-pix_fmt", "yuv420p"],
            f"libx264 High Profile StillImage Crisp (CRF {crf})"
        ),
        # Candidate 3: Windows Media Foundation Hardware Acceleration
        (
            ["-c:v", "h264_mf", "-b:v", bv, "-pix_fmt", "yuv420p"],
            f"Windows Media Foundation Hardware ({bv})"
        ),
    ]

    for args, name in candidates:
        try:
            test_cmd = [
                str(FFMPEG_EXE), "-y",
                "-f", "lavfi", "-i", "color=c=black:s=128x128:d=0.1",
                *args,
                "-f", "null", "-"
            ]
            res = subprocess.run(test_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=5)
            if res.returncode == 0:
                print(f"[Renderer] Active Video Encoder: {name}")
                _CACHED_ENCODER_MAP[cache_key] = args
                return _CACHED_ENCODER_MAP[cache_key]
        except Exception:
            continue

    _CACHED_ENCODER_MAP[cache_key] = ["-c:v", "libx264", "-profile:v", "high", "-preset", "veryfast", "-tune", "stillimage", "-crf", "12", "-g", "60", "-threads", "2", "-x264-params", "ref=2:bframes=2:rc-lookahead=6:sync-lookahead=0:aq-mode=1", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-pix_fmt", "yuv420p"]
    return _CACHED_ENCODER_MAP[cache_key]

BGM_TRACK_MAP = {
    "none": None,
    "lofi_cyber": "lofi_cyber_bgm.wav",
    "dark_cyber_suspense": "dark_cyber_suspense.wav",
    "upbeat_electro_pulse": "upbeat_electro_pulse.wav",
}


def render_final_reel(
    all_scene_frame_dirs: List[Path],
    audio_path: Path,
    subtitles_path: Path = None,
    output_filename: str = None,
    sfx_events: Optional[List[Dict[str, Any]]] = None,
    bgm_style: str = "lofi_cyber",
    bgm_volume: float = 0.18,
    fps: int = VIDEO_FPS,
    export_spec: Optional[Dict[str, Any]] = None,
) -> Path:
    """
    Assembles all scene image frames, audio, micro-SFX cues, selected BGM track/volume,
    and karaoke subtitles into a polished MP4 video using high-speed FFmpeg encoding.
    """
    eff_fps = max(15, int((export_spec or {}).get("fps") or fps or VIDEO_FPS))
    timestamp = int(time.time())
    if not output_filename:
        output_filename = f"reel_{timestamp}.mp4"
    final_output_path = OUTPUT_DIR / output_filename

    # 1. Create FFmpeg concat demuxer file, collapsing consecutive identical/hardlinked PNGs into
    # run-length durations so 4K@60fps UI frames decode only unique keyframes (~18x less RAM & time!)
    concat_list_file = OUTPUT_DIR / f"concat_frames_{timestamp}.txt"
    frames: List[Path] = []
    runs: List[tuple[Path, int]] = []
    for scene_dir in all_scene_frame_dirs:
        sc_frames = sorted([p for p in scene_dir.iterdir() if p.name.startswith("frame_") and p.suffix.lower() in [".jpg", ".png", ".jpeg"]])
        frames.extend(sc_frames)

    def _frame_sig(p: Path):
        try:
            st = p.stat()
            if getattr(st, "st_ino", 0):
                return ("ino", st.st_dev, st.st_ino, st.st_size)
            return ("sz", st.st_size, p.read_bytes()[:4096])
        except Exception:
            return ("path", str(p))

    prev_sig = None
    for fr in frames:
        sig = _frame_sig(fr)
        if runs and prev_sig == sig:
            runs[-1] = (runs[-1][0], runs[-1][1] + 1)
        else:
            runs.append((fr, 1))
            prev_sig = sig

    with open(concat_list_file, "w", encoding="utf-8") as f:
        for fr_path, count in runs:
            safe_path = str(fr_path.resolve()).replace("\\", "/")
            f.write(f"file '{safe_path}'\n")
            f.write(f"duration {count / eff_fps:.6f}\n")
        if frames:
            last_frame_path = str(frames[-1].resolve()).replace("\\", "/")
            f.write(f"file '{last_frame_path}'\n")
            f.write("duration 1.0\n")
            f.write(f"file '{last_frame_path}'\n")

    bgm_file_name = BGM_TRACK_MAP.get(str(bgm_style or "lofi_cyber").lower().strip(), "lofi_cyber_bgm.wav")
    bgm_vol = max(0.0, min(0.38, float(bgm_volume)))
    bgm_path = (SFX_DIR / bgm_file_name) if bgm_file_name else None
    has_bgm = (bgm_path is not None) and bgm_path.exists() and bgm_vol >= 0.005
    has_subs = subtitles_path is not None and subtitles_path.exists()
    safe_subs_path = str(subtitles_path.resolve()).replace("\\", "/").replace(":", "\\:") if has_subs else ""

    # Upgrade encoder spec automatically when actual frames are 4K (>= 1800px wide) so UI text stays razor-sharp
    eff_spec = dict(export_spec or {})
    if frames:
        try:
            from PIL import Image
            with Image.open(frames[0]) as _im0:
                _fw, _fh = _im0.size
            if max(_fw, _fh) >= 2400 or min(_fw, _fh) >= 1800:
                eff_spec["nvenc_cq"] = "12"
                eff_spec["x264_crf"] = "11"
                eff_spec["nvenc_bv"] = "45M" if eff_fps >= 50 else "38M"
        except Exception:
            pass

    encoder_args = _get_encoder_args(eff_spec)

    # Build High-Speed Single-Pass FFmpeg Command (single-thread PNG decode prevents ENOMEM on 4K frame sequences)
    inputs = [
        str(FFMPEG_EXE), "-y",
        "-threads", "1",
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_list_file.resolve()),
        "-i", str(audio_path.resolve())
    ]
    if has_bgm:
        inputs.extend(["-stream_loop", "-1", "-i", str(bgm_path.resolve())])

    valid_sfx: List[Dict[str, Any]] = []
    if sfx_events:
        for ev in sfx_events[:12]:
            s_name = str(ev.get("sfx") or "").strip().lower()
            s_file = SFX_DIR / f"{s_name}.wav"
            if s_file.exists():
                valid_sfx.append({
                    "path": s_file,
                    "delay_ms": max(0, int(round(float(ev.get("time", 0.0)) * 1000.0))),
                    "gain": max(0.04, min(0.18, float(ev.get("gain", 0.13)))),
                })
                inputs.extend(["-i", str(s_file.resolve())])

    # Filter Complex Construction
    filter_parts = []
    if has_subs:
        filter_parts.append(f"[0:v]subtitles='{safe_subs_path}'[v_out]")
        video_map = "[v_out]"
    else:
        video_map = "0:v"

    bed_labels: List[str] = []
    sfx_base_idx = 2
    if has_bgm:
        filter_parts.append(f"[2:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={bgm_vol:.2f}[bgm]")
        bed_labels.append("[bgm]")
        sfx_base_idx = 3

    for si, sx in enumerate(valid_sfx):
        in_i = sfx_base_idx + si
        ms = sx["delay_ms"]
        gn = sx["gain"]
        lbl = f"[sx{si}]"
        # Trim SFX tail cleanly to <= 0.30s + soft fade-out so effects accent visuals cleanly without masking dialogue
        filter_parts.append(
            f"[{in_i}:a]aformat=sample_rates=44100:channel_layouts=stereo,atrim=0:0.30,afade=t=out:st=0.16:d=0.14,adelay={ms}|{ms},volume={gn:.2f}{lbl}"
        )
        bed_labels.append(lbl)

    if bed_labels:
        # Uniform stereo voice + sidechain-ducked BGM/SFX bed so opening Beat-0 & spoken dialogue stay 100% clear
        filter_parts.append("[1:a]aformat=sample_rates=44100:channel_layouts=stereo,asplit=2[sp_mix][sp_sc]")
        if len(bed_labels) > 1:
            filter_parts.append(f"{''.join(bed_labels)}amix=inputs={len(bed_labels)}:duration=longest:dropout_transition=0:normalize=0[bed_raw]")
        else:
            filter_parts.append(f"{bed_labels[0]}acopy[bed_raw]")
        filter_parts.append("[bed_raw][sp_sc]sidechaincompress=threshold=0.016:ratio=3.8:attack=15:release=220:makeup=1[bed_duck]")
        filter_parts.append("[sp_mix][bed_duck]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[a_out]")
        audio_map = "[a_out]"
    else:
        audio_map = "1:a"

    # Filter-level thread cap = 1 avoids allocating multiple simultaneous 4K image buffers on concat demuxer
    cmd = list(inputs)
    cmd.extend(["-filter_threads", "1", "-filter_complex_threads", "1"])
    if filter_parts:
        cmd.extend(["-filter_complex", ";".join(filter_parts)])
    cmd.extend(["-map", video_map, "-map", audio_map])
    cmd.extend(encoder_args)
    cmd.extend(["-fps_mode", "cfr", "-r", str(eff_fps), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(final_output_path.resolve())])

    try:
        _run_ffmpeg(cmd)
    except Exception as e:
        print(f"[Renderer] Primary encode failed ({e}), falling back to low-memory High-Profile 4K CPU...")
        # Keep true 4K resolution with minimal lookahead & stillimage crispness
        fallback_cmd = [
            str(FFMPEG_EXE), "-y",
            "-threads", "1", "-filter_threads", "1",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_list_file.resolve()),
            "-i", str(audio_path.resolve()),
            "-c:v", "libx264", "-profile:v", "high", "-preset", "veryfast", "-tune", "stillimage", "-crf", "12", "-g", "60", "-threads", "1",
            "-x264-params", "ref=1:bframes=0:rc-lookahead=2:sync-lookahead=0:aq-mode=1",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-pix_fmt", "yuv420p",
            "-fps_mode", "cfr", "-r", str(eff_fps),
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            "-shortest",
            str(final_output_path.resolve())
        ]
        try:
            _run_ffmpeg(fallback_cmd)
        except Exception as e2:
            print(f"[Renderer] Low-RAM 4K encode failed ({e2}), rescuing via crisp 1080p Lanczos encode...")
            rescue_cmd = [
                str(FFMPEG_EXE), "-y",
                "-threads", "1", "-filter_threads", "1",
                "-f", "concat", "-safe", "0",
                "-i", str(concat_list_file.resolve()),
                "-i", str(audio_path.resolve()),
                "-vf", "scale=1080:-2:flags=lanczos",
                "-c:v", "libx264", "-profile:v", "high", "-preset", "veryfast", "-crf", "14", "-g", "60", "-threads", "1",
                "-deblock", "0:0", "-x264-params", "ref=1:bframes=1:rc-lookahead=4:sync-lookahead=0:aq-mode=2:psy-rd=0.4,0.0",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-pix_fmt", "yuv420p",
                "-r", str(eff_fps),
                "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart",
                "-shortest",
                str(final_output_path.resolve())
            ]
            _run_ffmpeg(rescue_cmd)

    # Cleanup temporary frame files and concat manifest
    if concat_list_file.exists():
        concat_list_file.unlink()
    for s_dir in all_scene_frame_dirs:
        if s_dir.exists():
            shutil.rmtree(s_dir, ignore_errors=True)

    return final_output_path

def _run_ffmpeg(cmd: List[str]) -> None:
    """Executes FFmpeg command and raises on error with informative output."""
    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    if result.returncode != 0:
        stderr_txt = result.stderr or ""
        err_lines = [ln for ln in stderr_txt.splitlines() if any(k in ln.lower() for k in ("error", "cannot", "failed", "invalid", "unable"))]
        tail = "\n".join(err_lines[-8:]) if err_lines else (stderr_txt[-800:] if stderr_txt else "Unknown error")
        raise RuntimeError(f"FFmpeg failed with code {result.returncode}:\n{tail}")
