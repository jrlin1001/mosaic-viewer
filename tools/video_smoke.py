"""Record XT344 offline with a real browser encoder. Simulate only the tab picker."""
import json
import os
from pathlib import Path
from shutil import which
from subprocess import check_output
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]


def check(browser, folder):
    page = browser.new_page(offline=True, viewport=dict(width=1440, height=940))
    page.set_default_timeout(20000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    page.goto((ROOT / "tutorial/XT344.html").as_uri())
    page.wait_for_function("()=>!!im && !waiting && !dirty")
    assert page.evaluate("steps.length===8 && angle!==0 && !missing")

    def save(name, audio=False):
        page.wait_for_selector("#saveVideo")
        assert page.evaluate("!movie && testStream.getTracks().every(t=>t.readyState==='ended')")
        with page.expect_download() as download:
            page.click("#saveVideo")
        ext = Path(download.value.suggested_filename).suffix
        dest = folder / (name + ext)
        download.value.save_as(dest)
        data = dest.read_bytes()
        if ext == ".mp4":
            assert data[4:8] == b"ftyp"
        else:
            assert ext == ".webm" and data[:4] == bytes.fromhex("1a45dfa3")
        if which("ffprobe"):
            streams = json.loads(check_output([
                "ffprobe", "-v", "error", "-count_frames", "-show_streams", "-of", "json", dest
            ]))["streams"]
            assert any(s["codec_type"] == "audio" for s in streams) == audio
            video = next(s for s in streams if s["codec_type"] == "video")
            assert int(video["nb_read_frames"]) > 1
            if not audio:
                assert (video["width"], video["height"]) == (1920, 1080)
            if name == "tour" and ext == ".mp4":
                assert float(video["duration"]) >= 7.5
        print(dest.name, len(data), "bytes")
        page.click("#discardVideo")
        assert page.evaluate("!clip")
        return ext

    page.fill("#interval", "1")
    page.check("#loop")
    page.click("#next")
    page.click("#rotate")
    page.fill("#rotationInput", "27.5")
    page.click("#flipH")
    page.click("#saveAngle")
    page.click("#record")
    page.click("#startVideo")
    page.wait_for_function("()=>!!movie?.started")
    supports_mp4 = page.evaluate("""()=>{
        window.testStream=movie.stream;
        return MediaRecorder.isTypeSupported('video/mp4;codecs=avc1')
    }""")
    for i, count in enumerate([0, 0, 3, 2, 1, 3, 3, 0]):
        page.wait_for_function("i=>index===i && !waiting && !dirty && movie?.lastDraw===drawID", arg=i)
        assert page.evaluate("flipH") == (i == 1)
        assert page.evaluate("viewDegrees") == (27.5 if i == 1 else -137)
        assert page.evaluate("!missing && showMarks && marks.length===%d" % count)
    page.wait_for_selector("#saveVideo")
    assert "All waypoints recorded" in page.inner_text("#videoInfo")
    assert page.evaluate("!playing && index===7 && loop.checked")
    ext = save("tour")
    if supports_mp4:
        assert ext == ".mp4"

    # Manual capture keeps unsaved annotations and the starting viewpoint.
    page.click("#polygon")
    r = page.locator("#view").bounding_box()
    x, y = r["x"] + r["width"]/2, r["y"] + r["height"]/2
    page.mouse.move(x, y)
    page.mouse.down()
    for dx, dy in [(50, 0), (50, 50), (0, 50)]:
        page.mouse.move(x+dx, y+dy, steps=3)
    page.mouse.up()
    page.click("#export")
    page.click("#exportVideo")
    page.uncheck("#videoTour")
    page.click("#startVideo")
    page.wait_for_function("()=>!!movie?.started")
    page.evaluate("window.testStream=movie.stream")
    assert page.evaluate("!playing && index===7 && marks[0].type==='polygon'")
    page.click("#in")
    page.wait_for_timeout(1400)
    page.click("#record")
    save("manual")

    # Never prompt for access to a real screen, tab or microphone in CI.
    page.evaluate("""()=>{
        navigator.mediaDevices.getDisplayMedia=async options=>{
            if(surface==='deny')throw new DOMException('Denied','NotAllowedError');
            const c=document.createElement('canvas');
            const ctx=c.getContext('2d');
            window.testStream=c.captureStream(10);
            const [t]=testStream.getVideoTracks();
            t.getSettings=()=>({displaySurface:surface});
            const paint=()=>{
                ctx.fillRect(0,0,80,80);
                if(t.readyState==='live')requestAnimationFrame(paint);
            };
            paint();
            if(options.audio){
                const ac=window.testAudio=new AudioContext();
                const output=ac.createMediaStreamDestination();
                const tone=ac.createOscillator();
                tone.connect(output);tone.start();
                testStream.addTrack(output.stream.getAudioTracks()[0]);
            }
            return testStream;
        };
        const supports=MediaRecorder.isTypeSupported.bind(MediaRecorder);
        MediaRecorder.isTypeSupported=t=>t.includes('webm') && supports(t);
    }""")
    for surface in ["deny", "monitor", "browser"]:
        page.evaluate("s=>window.surface=s", surface)
        page.click("#record")
        page.select_option("#videoSource", "tab")
        if surface == "browser":
            page.check("#videoAudio")
        page.click("#startVideo")
        if surface != "browser":
            page.wait_for_function("()=>!movie")
            assert page.evaluate("!clip && testStream.getTracks().every(t=>t.readyState==='ended')")
            assert ("denied" if surface == "deny" else "disabled") in page.inner_text("#notice")
    page.wait_for_function("()=>!!movie?.started")
    page.wait_for_timeout(1500)
    page.evaluate("testStream.getVideoTracks()[0].dispatchEvent(new Event('ended'))")
    assert save("tab", audio=True) == ".webm"
    page.evaluate("testAudio.close()")
    assert not errors, errors
    print("XT344 tour, manual ROI, tab cancellation, capture restrictions and WebM audio passed")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
        check(browser, Path(tmp))
        browser.close()
