"""
Record a demo video + screenshots of the AskData UI automatically (for README and LinkedIn).

    python -m scripts.capture_demo --out media/phase3 --questions "Q1" "Q2" ...

* Starts Streamlit, drives it with Playwright (Edge/Chrome), asks each question.
* Saves one screenshot per answer, plus one with the SQL + agent trace opened.
* Converts the recording to MP4 and speeds up only the "model is thinking" parts,
  so the video stays short but typing and answers play at normal speed.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PORT = 8502
W, H = 1440, 900
FAST = 8.0  # speed-up factor for waiting segments


def start_streamlit() -> subprocess.Popen:
    proc = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "ui/app.py", "--server.port", str(PORT),
         "--server.headless", "true"], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    import urllib.request
    for _ in range(60):
        try:
            urllib.request.urlopen(f"http://localhost:{PORT}/_stcore/health", timeout=1)
            return proc
        except Exception:
            time.sleep(1)
    proc.kill()
    raise RuntimeError("Streamlit did not start")


def warm_up_model() -> None:
    """Load the model into GPU memory first, so the video doesn't show a 60s cold start."""
    from app.config import get_settings
    from app.llm import get_provider
    get_provider(get_settings()).chat("Reply OK", [{"role": "user", "content": "hi"}])


def ask(page: Page, question: str, n_done: int, timeout_s: int = 300) -> None:
    box = page.locator('[data-testid="stChatInput"] textarea')
    box.click()
    box.press_sequentially(question, delay=35)
    time.sleep(0.4)
    box.press("Enter")
    # done when a new set of metrics appears and the spinner is gone
    page.wait_for_function(
        f"document.querySelectorAll('[data-testid=\"stMetric\"]').length >= {4 * (n_done + 1)} && "
        "document.querySelectorAll('[data-testid=\"stSpinner\"]').length === 0",
        timeout=timeout_s * 1000)
    time.sleep(1.5)  # let the chart animate in


def speed_up(src: Path, dst: Path, slow_parts: list[tuple[float, float]]) -> None:
    """Re-encode to MP4; segments in slow_parts (model thinking) play FAST x faster."""
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    segs, t = [], 0.0
    for a, b in slow_parts:
        if a > t:
            segs.append((t, a, 1.0))
        segs.append((a, b, FAST))
        t = b
    segs.append((t, None, 1.0))
    parts, labels = [], []
    for i, (a, b, sp) in enumerate(segs):
        trim = f"trim=start={a:.2f}" + (f":end={b:.2f}" if b else "")
        parts.append(f"[0:v]{trim},setpts=(PTS-STARTPTS)/{sp}[v{i}]")
        labels.append(f"[v{i}]")
    graph = ";".join(parts) + f";{''.join(labels)}concat=n={len(segs)}:v=1:a=0[out]"
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(src), "-filter_complex", graph, "-map", "[out]",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-r", "30",
                    "-movflags", "+faststart", str(dst)], check=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="media/demo")
    ap.add_argument("--questions", nargs="+", required=True)
    ap.add_argument("--detail", type=int, default=1, help="index of the answer to open SQL + trace for")
    args = ap.parse_args()
    out = ROOT / args.out
    tmp = ROOT / "media" / "_tmp"
    out.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(tmp, ignore_errors=True)

    print("warming up model...")
    warm_up_model()
    proc = start_streamlit()
    slow_parts: list[tuple[float, float]] = []
    try:
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(channel="msedge")
            except Exception:
                browser = p.chromium.launch(channel="chrome")
            ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=1,
                                      record_video_dir=str(tmp), record_video_size={"width": W, "height": H})
            page = ctx.new_page()
            t0 = time.monotonic()
            page.goto(f"http://localhost:{PORT}")
            page.wait_for_selector('[data-testid="stChatInput"] textarea', timeout=60000)
            time.sleep(2)
            page.screenshot(path=str(out / "00_home.png"))
            for i, q in enumerate(args.questions):
                print(f"asking: {q}")
                start = time.monotonic() - t0 + len(q) * 0.035 + 1.0
                ask(page, q, i)
                end = time.monotonic() - t0 - 1.0
                if end > start:
                    slow_parts.append((start, end))
                msg = page.locator('[data-testid="stChatMessage"]').nth(2 * i + 1)
                msg.scroll_into_view_if_needed()
                time.sleep(1)
                page.screenshot(path=str(out / f"{i + 1:02d}_answer.png"))
                msg.screenshot(path=str(out / f"{i + 1:02d}_answer_card.png"))
                if i == args.detail:
                    exp = msg.locator('[data-testid="stExpander"]')
                    for label in ("SQL", "Agent trace"):
                        exp.filter(has_text=label).first.locator("summary").click()
                        time.sleep(0.8)
                    exp.filter(has_text="SQL").first.scroll_into_view_if_needed()
                    page.mouse.wheel(0, 120)
                    time.sleep(1)
                    page.screenshot(path=str(out / f"{i + 1:02d}_sql_and_trace.png"))
                    time.sleep(2)
            time.sleep(2)
            video = page.video.path()
            ctx.close()
            browser.close()
        speed_up(Path(video), out / "demo.mp4", slow_parts)
        print(f"saved screenshots + {out.relative_to(ROOT) / 'demo.mp4'}")
    finally:
        proc.terminate()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
