#!/usr/bin/env python3
"""Capture a repeatable engine state from the simulator's own AudioWorklet.

This keeps the simulator's vehicle physics out of the audio comparison: set
the same RPM, load, overrun, and valve state for every capture, then compare
the resulting file with a reference clip using engine_audio_profile.py. The
browser page stays local; no reference recording is uploaded or committed.

Requires Chromium and Python Playwright. Example:
  python tools/capture_engine_state.py --engine e46-m3-s54 --rpm 1800 \
    --load .22 --duration 4 --output /tmp/e46-1800.webm
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import shutil
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from functools import partial

from playwright.async_api import async_playwright


ROOT = Path(__file__).resolve().parents[1]


async def capture(page_url: str, engine_id: str, rpm: float, load: float,
                  overrun: float, valve: float, perspective: str,
                  duration: float, output: Path) -> None:
    chromium = shutil.which("chromium") or shutil.which("chromium-browser")
    if not chromium:
        raise RuntimeError("Chromium was not found on PATH.")
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            executable_path=chromium,
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required"],
        )
        page = await browser.new_page()
        await page.goto(page_url, wait_until="load")
        await page.wait_for_function("typeof workletSource === 'string' && typeof getAudioConfig === 'function'")
        encoded = await page.evaluate(
            """async ({engineId, rpm, load, overrun, valve, perspective, duration}) => {
              const profile = engines.find(item => item.id === engineId);
              if (!profile) throw new Error(`Unknown engine id: ${engineId}`);
              const context = new AudioContext({latencyHint: 'interactive'});
              const moduleUrl = URL.createObjectURL(new Blob([workletSource], {type: 'text/javascript'}));
              try { await context.audioWorklet.addModule(moduleUrl); }
              finally { URL.revokeObjectURL(moduleUrl); }
              const node = new AudioWorkletNode(context, 'live-motor', {
                numberOfInputs: 0, numberOfOutputs: 1, outputChannelCount: [4]
              });
              const splitter = context.createChannelSplitter(4);
              const stereo = context.createChannelMerger(2);
              const destination = context.createMediaStreamDestination();
              node.connect(splitter);
              splitter.connect(stereo, 0, 0);
              splitter.connect(stereo, 1, 1);
              stereo.connect(destination);
              // Keep the worklet pulled by Chromium's real-time render loop as
              // well as the recorder stream; headless captures can otherwise
              // stop advancing intermittently on quiet states.
              stereo.connect(context.destination);
              await context.resume();
              if (context.state !== 'running') throw new Error(`AudioContext is ${context.state}`);
              node.port.postMessage({kind: 'engine', config: getAudioConfig(profile)});
              node.port.postMessage({kind: 'state', rpm, load, throttle: load,
                charge: load, boost: load * (profile.aspiration === 'turbo' ? .55 : 0),
                overrun, on: true, ignition: 1, crank: 0, valve,
                exhaustTemp: 400, cabin: perspective === 'cabin' || perspective === 'race',
                raceCabin: perspective === 'race', front: perspective === 'front', interval: .005});
              await new Promise(resolve => setTimeout(resolve, 900));
              if (!MediaRecorder.isTypeSupported('audio/webm;codecs=opus'))
                throw new Error('Chromium does not support WebM/Opus capture.');
              const recorder = new MediaRecorder(destination.stream, {mimeType: 'audio/webm;codecs=opus'});
              const chunks = [];
              recorder.ondataavailable = event => { if (event.data.size) chunks.push(event.data); };
              const stopped = new Promise(resolve => { recorder.onstop = resolve; });
              recorder.start();
              await new Promise(resolve => setTimeout(resolve, duration * 1000));
              recorder.stop();
              await stopped;
              const blob = new Blob(chunks, {type: 'audio/webm'});
              const bytes = new Uint8Array(await blob.arrayBuffer());
              let binary = '';
              for (let start = 0; start < bytes.length; start += 0x8000)
                binary += String.fromCharCode(...bytes.subarray(start, start + 0x8000));
              await context.close();
              return btoa(binary);
            }""",
            {"engineId": engine_id, "rpm": rpm, "load": load, "overrun": overrun,
             "valve": valve, "perspective": perspective, "duration": duration},
        )
        await browser.close()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(base64.b64decode(encoded))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", required=True, help="built-in engine id")
    parser.add_argument("--rpm", type=float, required=True)
    parser.add_argument("--load", type=float, default=0.0, help="0 to 1")
    parser.add_argument("--overrun", type=float, default=0.0, help="0 to 1")
    parser.add_argument("--valve", type=float, default=1.0, help="0 closed, 1 open")
    parser.add_argument("--perspective", choices=("outside", "front", "cabin", "race"), default="outside")
    parser.add_argument("--duration", type=float, default=4.0)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 0 <= args.load <= 1 or not 0 <= args.overrun <= 1 or not 0 <= args.valve <= 1:
        parser.error("load, overrun, and valve must be in 0..1")
    if args.rpm <= 0 or args.duration <= 0:
        parser.error("rpm and duration must be positive")
    try:
        handler = partial(SimpleHTTPRequestHandler, directory=str(ROOT))
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            page_url = f"http://127.0.0.1:{server.server_port}/index.html"
            asyncio.run(capture(page_url, args.engine, args.rpm, args.load,
                            args.overrun, args.valve, args.perspective,
                            args.duration, args.output))
            server.shutdown()
    except Exception as error:
        parser.exit(2, f"capture failed: {error}\n")
    print(f"Captured {args.engine} at {args.rpm:.0f} RPM to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
