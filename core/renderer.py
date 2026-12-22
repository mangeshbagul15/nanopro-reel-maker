import subprocess
import shutil
import time
from queue import Empty, Queue
from threading import Thread
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from core.config import FFMPEG_EXE, VIDEO_WIDTH, VIDEO_HEIGHT, VIDEO_FPS, OUTPUT_DIR, SFX_DIR

_CACHED_ENCODER_MAP: Dict[str, List[str]] = {}
_ENCODER_LABELS: Dict[str, str] = {}
_LAST_ENCODER_LABEL: str = ""

def _spec_key(export_spec: Optional[Dict[str, Any]] = None) -> str:
    """Stable cache key for a quality spec (NVENC CQ / bitrate / x264 CRF)."""
    spec = dict(export_spec or {})
    cq = str(spec.get("nvenc_cq") or "16")
    bv = str(spec.get("nvenc_bv") or "12M")
    crf = str(spec.get("x264_crf") or "16")
    preset = str(spec.get("x264_preset") or "veryfast")
    return f"{cq}|{bv}|{crf}|{preset}"

def active_encoder_label(export_spec: Optional[Dict[str, Any]] = None) -> str:
    """Return the encoder that will be used for ``export_spec`` (detects & caches).

    Safe to call before encoding to surface dry-run status; the detection result is
    cached so the real encode re-uses it without re-probing FFmpeg.
    """
    spec = dict(export_spec or {})
    _get_encoder_args(spec)
    return _ENCODER_LABELS.get(_spec_key(spec), "libx264 High Profile (software)")

def last_encoder_label() -> str:
    """Label of the encoder actually used by the most recent :func:`render_final_reel`."""
    return _LAST_ENCODER_LABEL

def _get_encoder_args(export_spec: Optional[Dict[str, Any]] = None) -> List[str]:
    """
    Dynamically tests and selects the best available hardware or software encoder
    calibrated to `export_spec` (High Profile NVENC / libx264 CRF / MediaFoundation).
    """
    spec = dict(export_spec or {})
    cq = str(spec.get("nvenc_cq") or "16")
    bv = str(spec.get("nvenc_bv") or "12M")
    crf = str(spec.get("x264_crf") or "16")
    x264_preset = str(spec.get("x264_preset") or "veryfast")
    cache_key = _spec_key(spec)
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
            ["-c:v", "libx264", "-profile:v", "high", "-preset", x264_preset, "-tune", "stillimage", "-crf", crf, "-g", "60", "-x264-params", "ref=1:bframes=1:rc-lookahead=4:sync-lookahead=0:aq-mode=1", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-pix_fmt", "yuv420p"],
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
                _ENCODER_LABELS[cache_key] = name
                return _CACHED_ENCODER_MAP[cache_key]
        except Exception:
            continue

    _CACHED_ENCODER_MAP[cache_key] = ["-c:v", "libx264", "-profile:v", "high", "-preset", "veryfast", "-tune", "stillimage", "-crf", "12", "-g", "60", "-threads", "2", "-x264-params", "ref=2:bframes=2:rc-lookahead=6:sync-lookahead=0:aq-mode=1", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-pix_fmt", "yuv420p"]
    _ENCODER_LABELS[cache_key] = "libx264 High Profile (CRF 12 · ultimate fallback)"
    print(f"[Renderer] Active Video Encoder: {_ENCODER_LABELS[cache_key]}")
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
    watermark: str = "Projects / @MangeshDataAI",
    progress_callback: Optional[Callable[[float, float], None]] = None,
    duration_sec: Optional[float] = None,
) -> Path:
    """
    Assembles all scene image frames, audio, micro-SFX cues, selected BGM track/volume,
    and karaoke subtitles into a polished MP4 video using high-speed FFmpeg encoding.
    """
    global _LAST_ENCODER_LABEL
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
        if not scene_dir.exists():
            print(f"[Renderer] Frame dir missing, skipping: {scene_dir.name}")
            continue
        sc_frames = sorted([p for p in scene_dir.iterdir() if p.name.startswith("frame_") and p.suffix.lower() in [".jpg", ".png", ".jpeg"]])
        frames.extend(sc_frames)

    if not frames:
        raise RuntimeError(
            "No rendered frames were found for any scene — nothing to encode. "
            "Each scene should have produced at least one fallback frame."
        )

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
    bgm_eff_vol = max(0.0, min(0.48, bgm_vol * 1.55)) if bgm_vol >= 0.005 else 0.0
    bgm_path = (SFX_DIR / bgm_file_name) if bgm_file_name else None
    has_bgm = (bgm_path is not None) and bgm_path.exists() and bgm_eff_vol >= 0.005
    has_subs = subtitles_path is not None and subtitles_path.exists()
    safe_subs_path = str(subtitles_path.resolve()).replace("\\", "/").replace(":", "\\:") if has_subs else ""
    fonts_dir = Path(__file__).resolve().parent.parent / "assets" / "fonts"
    safe_fonts_dir = str(fonts_dir.resolve()).replace("\\", "/").replace(":", "\\:") if fonts_dir.exists() else ""
    sub_filter_arg = (
        f"subtitles='{safe_subs_path}':fontsdir='{safe_fonts_dir}'"
        if (has_subs and safe_fonts_dir)
        else (f"subtitles='{safe_subs_path}'" if has_subs else "")
    )
    font_ttf = fonts_dir / "DejaVuSans-Bold.ttf"
    if not font_ttf.exists():
        font_ttf = fonts_dir / "DejaVuSans.ttf"
    safe_font_ttf = str(font_ttf.resolve()).replace("\\", "/").replace(":", "\\:") if font_ttf.exists() else ""

    # Only restrict FFmpeg decoder/filter threads on 4K inputs (>= 1800px) where
    # multi-threaded PNG buffering can trigger ENOMEM; 1080p uses fast multi-core.
    eff_spec = dict(export_spec or {})
    is_4k_frames = False
    if frames:
        try:
            from PIL import Image
            with Image.open(frames[0]) as _im0:
                _fw, _fh = _im0.size
            if max(_fw, _fh) >= 2400 or min(_fw, _fh) >= 1800:
                is_4k_frames = True
                eff_spec["nvenc_cq"] = "12"
                eff_spec["x264_crf"] = "11"
                eff_spec["nvenc_bv"] = "45M" if eff_fps >= 50 else "38M"
        except Exception:
            pass

    encoder_args = _get_encoder_args(eff_spec)
    _LAST_ENCODER_LABEL = _ENCODER_LABELS.get(_spec_key(eff_spec), "libx264 High Profile (software)")
    print(f"[Renderer] Encoding {len(frames)} frames @ {eff_fps} FPS · {_LAST_ENCODER_LABEL}")

    inputs = [str(FFMPEG_EXE), "-y"]
    if is_4k_frames:
        inputs.extend(["-threads", "1"])
    inputs.extend([
        "-f", "concat",
        "-safe", "0",
        "-i", str(concat_list_file.resolve()),
        "-i", str(audio_path.resolve())
    ])
    if has_bgm:
        inputs.extend(["-stream_loop", "-1", "-i", str(bgm_path.resolve())])

    valid_sfx: List[Dict[str, Any]] = []
    if sfx_events:
        for ev in sfx_events[:48]:
            s_name = str(ev.get("sfx") or "").strip().lower()
            s_file = SFX_DIR / f"{s_name}.wav"
            if s_file.exists():
                valid_sfx.append({
                    "path": s_file,
                    "delay_ms": max(0, int(round(float(ev.get("time", 0.0)) * 1000.0))),
                    "gain": max(0.18, min(0.50, float(ev.get("gain", 0.34)))),
                })
                inputs.extend(["-i", str(s_file.resolve())])

    # Filter Complex Construction
    filter_parts = []
    # Apply branding at the final video layer so it survives every renderer,
    # including Pillow/WebGL fallback scenes.  It is pinned to the right edge of
    # the top safe zone with a compact box so it stays readable over any art.
    brand = str("Projects / @MangeshDataAI" if watermark is None else watermark).strip()
    if brand:
        wm_text = (brand.replace("\\", "\\\\").replace(":", "\\:")
                   .replace("'", "\\'").replace("%", "\\%"))
        font_opt = f"fontfile='{safe_font_ttf}'" if safe_font_ttf else "font='DejaVu Sans'"
        # Brand watermark pinned to the RIGHT side of the top safe zone.
        filter_parts.append(
            "[0:v]drawtext="
            f"{font_opt}:text='{wm_text}':fontcolor=white@0.86:"
            "fontsize=30:x=w-tw-40:y=88:box=1:boxcolor=black@0.34:boxborderw=10"
            "[v_brand]"
        )
        branded_video = "[v_brand]"
    else:
        branded_video = "[0:v]"
    if has_subs:
        filter_parts.append(f"{branded_video}{sub_filter_arg}[v_out]")
        video_map = "[v_out]"
    else:
        video_map = branded_video

    sfx_base_idx = 3 if has_bgm else 2
    sfx_labels: List[str] = []
    for si, sx in enumerate(valid_sfx):
        in_i = sfx_base_idx + si
        ms = sx["delay_ms"]
        gn = sx["gain"]
        lbl = f"[sx{si}]"
        # Let SFX rings play naturally up to 0.48s without choking before fade-out
        filter_parts.append(
            f"[{in_i}:a]aformat=sample_rates=44100:channel_layouts=stereo,atrim=0:0.48,afade=t=out:st=0.28:d=0.18,adelay={ms}|{ms},volume={gn:.2f}{lbl}"
        )
        sfx_labels.append(lbl)

    if has_bgm or sfx_labels:
        # Duck ONLY the continuous BGM track gently under voice; keep crisp transition SFX outside
        # sidechaincompress so background pops/whooshes/chimes stay audible right on beat switches.
        mix_inputs: List[str] = []
        if has_bgm:
            filter_parts.append("[1:a]aformat=sample_rates=44100:channel_layouts=stereo,asplit=2[sp_mix][sp_sc]")
            filter_parts.append(f"[2:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={bgm_eff_vol:.2f}[bgm]")
            filter_parts.append("[bgm][sp_sc]sidechaincompress=threshold=0.028:ratio=2.2:attack=28:release=340:makeup=1[bgm_duck]")
            mix_inputs.extend(["[sp_mix]", "[bgm_duck]"])
        else:
            filter_parts.append("[1:a]aformat=sample_rates=44100:channel_layouts=stereo[sp_mix]")
            mix_inputs.append("[sp_mix]")

        if len(sfx_labels) > 1:
            filter_parts.append(f"{''.join(sfx_labels)}amix=inputs={len(sfx_labels)}:duration=longest:dropout_transition=0:normalize=0[sx_bus]")
            mix_inputs.append("[sx_bus]")
        elif len(sfx_labels) == 1:
            mix_inputs.append(sfx_labels[0])

        filter_parts.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=2:normalize=0,alimiter=limit=0.95[a_out]")
        audio_map = "[a_out]"
    else:
        audio_map = "1:a"

    cmd = list(inputs)
    if is_4k_frames:
        cmd.extend(["-filter_threads", "1", "-filter_complex_threads", "1"])
    else:
        cmd.extend(["-threads", "0"])
    if filter_parts:
        cmd.extend(["-filter_complex", ";".join(filter_parts)])
    cmd.extend(["-map", video_map, "-map", audio_map])
    cmd.extend(encoder_args)
    cmd.extend(["-fps_mode", "cfr", "-r", str(eff_fps), "-c:a", "aac", "-ac", "2", "-ar", "44100", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(final_output_path.resolve())])

    try:
        _run_ffmpeg(cmd, progress_callback=progress_callback, duration_sec=duration_sec)
    except Exception as e:
        print(f"[Renderer] Primary encode failed ({e}), falling back to low-memory High-Profile 4K CPU...")
        fb_audio = audio_path
        mixed_fb_wav = OUTPUT_DIR / f"mixed_fb_{timestamp}.wav"
        if has_bgm or valid_sfx:
            try:
                am_cmd = [str(FFMPEG_EXE), "-y", "-i", str(audio_path.resolve())]
                if has_bgm:
                    am_cmd.extend(["-stream_loop", "-1", "-i", str(bgm_path.resolve())])
                for sx in valid_sfx:
                    am_cmd.extend(["-i", str(sx["path"].resolve())])
                am_parts: List[str] = []
                am_mix: List[str] = []
                b_i = 2 if has_bgm else 1
                sx_lbls: List[str] = []
                for si, sx in enumerate(valid_sfx):
                    lbl = f"[sx{si}]"
                    am_parts.append(f"[{b_i + si}:a]aformat=sample_rates=44100:channel_layouts=stereo,atrim=0:0.48,afade=t=out:st=0.28:d=0.18,adelay={sx['delay_ms']}|{sx['delay_ms']},volume={sx['gain']:.2f}{lbl}")
                    sx_lbls.append(lbl)
                if has_bgm:
                    am_parts.append("[0:a]aformat=sample_rates=44100:channel_layouts=stereo,asplit=2[sp][sc]")
                    am_parts.append(f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={bgm_eff_vol:.2f}[bgm]")
                    am_parts.append("[bgm][sc]sidechaincompress=threshold=0.028:ratio=2.2:attack=28:release=340:makeup=1[bgmd]")
                    am_mix.extend(["[sp]", "[bgmd]"])
                else:
                    am_parts.append("[0:a]aformat=sample_rates=44100:channel_layouts=stereo[sp]")
                    am_mix.append("[sp]")
                if len(sx_lbls) > 1:
                    am_parts.append(f"{''.join(sx_lbls)}amix=inputs={len(sx_lbls)}:duration=longest:dropout_transition=0:normalize=0[sxb]")
                    am_mix.append("[sxb]")
                elif len(sx_lbls) == 1:
                    am_mix.append(sx_lbls[0])
                am_parts.append(f"{''.join(am_mix)}amix=inputs={len(am_mix)}:duration=first:dropout_transition=2:normalize=0,alimiter=limit=0.95[outa]")
                am_cmd.extend(["-filter_complex", ";".join(am_parts), "-map", "[outa]", "-c:a", "pcm_s16le", str(mixed_fb_wav.resolve())])
                _run_ffmpeg(am_cmd)
                if mixed_fb_wav.exists() and mixed_fb_wav.stat().st_size > 1000:
                    fb_audio = mixed_fb_wav
            except Exception:
                fb_audio = audio_path
        # Keep true 4K resolution with minimal lookahead & stillimage crispness
        fb_vf_args = ["-vf", sub_filter_arg] if has_subs else []
        fallback_cmd = [
            str(FFMPEG_EXE), "-y",
            "-threads", "1", "-filter_threads", "1",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_list_file.resolve()),
            "-i", str(fb_audio.resolve()),
            *fb_vf_args,
            "-c:v", "libx264", "-profile:v", "high", "-preset", "veryfast", "-tune", "stillimage", "-crf", "12", "-g", "60", "-threads", "1",
            "-x264-params", "ref=1:bframes=0:rc-lookahead=2:sync-lookahead=0:aq-mode=1",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-pix_fmt", "yuv420p",
            "-fps_mode", "cfr", "-r", str(eff_fps),
            "-c:a", "aac", "-ac", "2", "-ar", "44100", "-b:a", "192k",
            "-movflags", "+faststart",
            "-shortest",
            str(final_output_path.resolve())
        ]
        try:
            _run_ffmpeg(fallback_cmd, progress_callback=progress_callback, duration_sec=duration_sec)
        except Exception as e2:
            print(f"[Renderer] Low-RAM 4K encode failed ({e2}), rescuing via crisp 1080p Lanczos encode...")
            rescue_vf = f"scale=1080:-2:flags=lanczos,{sub_filter_arg}" if has_subs else "scale=1080:-2:flags=lanczos"
            rescue_cmd = [
                str(FFMPEG_EXE), "-y",
                "-threads", "1", "-filter_threads", "1",
                "-f", "concat", "-safe", "0",
                "-i", str(concat_list_file.resolve()),
                "-i", str(fb_audio.resolve()),
                "-vf", rescue_vf,
                "-c:v", "libx264", "-profile:v", "high", "-preset", "veryfast", "-crf", "14", "-g", "60", "-threads", "1",
                "-deblock", "0:0", "-x264-params", "ref=1:bframes=1:rc-lookahead=4:sync-lookahead=0:aq-mode=2:psy-rd=0.4,0.0",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-pix_fmt", "yuv420p",
                "-r", str(eff_fps),
                "-c:a", "aac", "-ac", "2", "-ar", "44100", "-b:a", "192k",
                "-movflags", "+faststart",
                "-shortest",
                str(final_output_path.resolve())
            ]
            _run_ffmpeg(rescue_cmd, progress_callback=progress_callback, duration_sec=duration_sec)
        finally:
            if mixed_fb_wav.exists():
                try:
                    mixed_fb_wav.unlink()
                except Exception:
                    pass

    # Cleanup temporary frame files and concat manifest
    if concat_list_file.exists():
        concat_list_file.unlink()
    for s_dir in all_scene_frame_dirs:
        if s_dir.exists():
            shutil.rmtree(s_dir, ignore_errors=True)

    return final_output_path

def _run_ffmpeg(
    cmd: List[str],
    *,
    progress_callback: Optional[Callable[[float, float], None]] = None,
    duration_sec: Optional[float] = None,
    stall_timeout_sec: Optional[float] = None,
) -> None:
    """Run FFmpeg with bounded waits and optionally stream encoded progress."""
    if progress_callback:
        progress_cmd = [cmd[0], "-progress", "pipe:1", "-nostats", *cmd[1:]]
        proc = subprocess.Popen(
            progress_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        tail: List[str] = []
        progress_values: Dict[str, str] = {}
        lines: Queue[Optional[str]] = Queue()

        def _read_progress() -> None:
            try:
                if proc.stdout is not None:
                    for output_line in proc.stdout:
                        lines.put(output_line)
            finally:
                lines.put(None)

        reader = Thread(target=_read_progress, name="nanopro-ffmpeg-progress", daemon=True)
        reader.start()
        inactivity_limit = max(1.0, float(stall_timeout_sec or 120.0))
        last_activity = time.monotonic()
        from core.render_control import RenderCancelled, is_cancelled
        while True:
            if is_cancelled():
                proc.kill()
                proc.wait()
                raise RenderCancelled("Render stopped by user during video encoding.")
            try:
                output_line = lines.get(timeout=0.5)
                last_activity = time.monotonic()
            except Empty:
                if (time.monotonic() - last_activity) >= inactivity_limit:
                    proc.kill()
                    proc.wait()
                    raise TimeoutError(
                        f"FFmpeg made no progress output for {inactivity_limit:.0f}s; process terminated.\n"
                        + "\n".join(tail[-8:])
                    )
                continue
            if output_line is None:
                break
            line = output_line.rstrip()
            if "=" not in line:
                if line:
                    tail.append(line)
                    tail = tail[-30:]
                continue
            key, value = line.split("=", 1)
            if key in {"out_time_us", "out_time_ms"}:
                progress_values[key] = value
                continue
            if key != "progress" or value not in {"continue", "end"}:
                continue
            timestamp = progress_values.get("out_time_us") or progress_values.get("out_time_ms")
            try:
                encoded_sec = float(duration_sec or 0.0) if value == "end" else max(0.0, float(timestamp or 0.0) / 1_000_000.0)
            except ValueError:
                continue
            total = max(0.0, float(duration_sec or 0.0))
            try:
                progress_callback(min(encoded_sec, total) if total else encoded_sec, total)
            except RenderCancelled:
                proc.kill()
                proc.wait()
                raise
            except Exception as exc:  # Progress UI must never interrupt encoding.
                print(f"[Renderer] Progress callback failed: {exc}")
        try:
            returncode = proc.wait(timeout=10)
        except subprocess.TimeoutExpired as exc:
            proc.kill()
            proc.wait()
            raise TimeoutError("FFmpeg closed its progress pipe but did not exit; process terminated.") from exc
        if returncode != 0:
            raise RuntimeError(f"FFmpeg failed with code {returncode}:\n" + "\n".join(tail[-8:]))
        return

    overall_timeout = float(stall_timeout_sec or max(300.0, float(duration_sec or 0.0) * 10.0))
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=overall_timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError(f"FFmpeg exceeded its {overall_timeout:.0f}s encode timeout and was terminated.") from exc
    if result.returncode != 0:
        stderr_txt = result.stderr or ""
        err_lines = [ln for ln in stderr_txt.splitlines() if any(k in ln.lower() for k in ("error", "cannot", "failed", "invalid", "unable"))]
        tail = "\n".join(err_lines[-8:]) if err_lines else (stderr_txt[-800:] if stderr_txt else "Unknown error")
        raise RuntimeError(f"FFmpeg failed with code {result.returncode}:\n{tail}")
