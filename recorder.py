"""Screen + audio recorder. All capture/encoding happens in background threads."""
import os, threading, time, queue
from datetime import datetime
import numpy as np

try:
    import av, mss as _mss
    HAS_RECORDING = True
except ImportError:
    HAS_RECORDING = False

try:
    import sounddevice as sd
    HAS_AUDIO = True
except ImportError:
    HAS_AUDIO = False

try:
    import pyaudiowpatch as _pyaw
    HAS_LOOPBACK = True
except ImportError:
    HAS_LOOPBACK = False


def find_loopback_device():
    """Return the pyaudiowpatch loopback device for the default speakers, or None."""
    try:
        p      = _pyaw.PyAudio()
        wasapi = p.get_host_api_info_by_type(_pyaw.paWASAPI)
        spk    = p.get_device_info_by_index(wasapi["defaultOutputDevice"])
        for lb in p.get_loopback_device_info_generator():
            if spk["name"] in lb["name"]:
                p.terminate()
                return lb
        p.terminate()
    except Exception:
        pass
    return None


class Recorder:
    FPS   = 20
    CHUNK = 1024   # AAC-LC native frame size

    def __init__(self, save_path, on_done):
        self.save_path = save_path
        self.on_done   = on_done
        self._running  = False

    def start(self):
        self._running = True
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self):
        self._running = False

    @staticmethod
    def _drain(q):
        chunks = []
        while True:
            try:   chunks.append(q.get_nowait())
            except queue.Empty: break
        return np.concatenate(chunks) if chunks else np.empty(0, dtype=np.float32)

    def _run(self):
        """Thin wrapper — ensures on_done fires AFTER mss is fully torn down."""
        ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = os.path.join(self.save_path, f"recording_{ts}.mp4")
        os.makedirs(self.save_path, exist_ok=True)
        try:
            self._record(filepath)
        except Exception:
            pass
        finally:
            self.on_done(filepath)

    def _record(self, filepath):
        lb_dev      = find_loopback_device() if HAS_LOOPBACK else None
        sample_rate = int(lb_dev["defaultSampleRate"]) if lb_dev else 48000
        lb_ch       = int(lb_dev["maxInputChannels"])  if lb_dev else 2

        with _mss.mss() as sct:
            mon    = sct.monitors[1]
            sw, sh = mon["width"], mon["height"]

            container   = av.open(filepath, "w")
            vid         = container.add_stream("libx264", rate=self.FPS)
            vid.width   = sw
            vid.height  = sh
            vid.pix_fmt = "yuv420p"
            vid.options = {"preset": "ultrafast", "tune": "zerolatency", "crf": "26"}

            aud = None
            if HAS_AUDIO:
                aud                      = container.add_stream("aac", rate=sample_rate)
                aud.codec_context.layout = "mono"

            # Single mux thread — both encode threads push packets here,
            # serialising container.mux() without any lock.
            mux_q    = queue.Queue(maxsize=500)
            mux_done = threading.Event()

            def _mux_worker():
                while True:
                    pkt = mux_q.get()
                    if pkt is None:
                        break
                    try:
                        container.mux(pkt)
                    except Exception:
                        pass
                mux_done.set()

            threading.Thread(target=_mux_worker, daemon=True).start()

            rec_start = time.perf_counter()

            # ── Microphone (sounddevice callback → queue) ─────────────────────
            mic_q = queue.Queue()

            def _mic_cb(indata, *_):
                mic_q.put_nowait(indata[:, 0].copy())

            mic_stream = None
            if HAS_AUDIO:
                try:
                    mic_stream = sd.InputStream(
                        channels=1, samplerate=sample_rate,
                        dtype="float32", callback=_mic_cb,
                        blocksize=self.CHUNK)
                    mic_stream.start()
                except Exception:
                    mic_stream = None

            # ── System loopback (blocking reads in its own thread) ─────────────
            sys_q     = queue.Queue()
            pa_inst   = None
            lb_stream = None
            has_lb    = False

            if HAS_LOOPBACK and lb_dev:
                try:
                    pa_inst   = _pyaw.PyAudio()
                    lb_stream = pa_inst.open(
                        format=_pyaw.paFloat32, channels=lb_ch,
                        rate=sample_rate, input=True,
                        input_device_index=int(lb_dev["index"]),
                        frames_per_buffer=self.CHUNK)
                    has_lb = True

                    def _lb_reader():
                        while self._running:
                            try:
                                raw = lb_stream.read(self.CHUNK,
                                                     exception_on_overflow=False)
                                arr = np.frombuffer(raw, np.float32)
                                if lb_ch > 1:
                                    arr = arr.reshape(-1, lb_ch).mean(axis=1)
                                sys_q.put_nowait(arr.copy())
                            except Exception:
                                break

                    threading.Thread(target=_lb_reader, daemon=True).start()
                except Exception:
                    has_lb = False
                    try:
                        if lb_stream: lb_stream.close()
                        if pa_inst:   pa_inst.terminate()
                    except Exception:
                        pass
                    lb_stream = pa_inst = None

            # ── Audio encoder thread ───────────────────────────────────────────
            audio_done = threading.Event()

            def _audio_worker():
                mic_buf = np.empty(0, dtype=np.float32)
                sys_buf = np.empty(0, dtype=np.float32)
                aud_pts = None
                CH      = self.CHUNK

                while True:
                    new_m = self._drain(mic_q)
                    new_s = self._drain(sys_q)
                    if len(new_m): mic_buf = np.concatenate([mic_buf, new_m])
                    if len(new_s): sys_buf = np.concatenate([sys_buf, new_s])

                    # Only emit when ALL active sources have real data —
                    # zero-padding injects silence that creates codec artifacts.
                    if mic_stream and has_lb:
                        avail = min(len(mic_buf), len(sys_buf))
                        # If one source drifts >4 chunks ahead, re-align them.
                        gap = abs(len(mic_buf) - len(sys_buf))
                        if gap > 4 * CH:
                            if len(mic_buf) > len(sys_buf):
                                mic_buf = mic_buf[gap - len(sys_buf):]
                            else:
                                sys_buf = sys_buf[gap - len(mic_buf):]
                    elif mic_stream:
                        avail = len(mic_buf)
                    elif has_lb:
                        avail = len(sys_buf)
                    else:
                        avail = 0

                    while avail >= CH:
                        if mic_stream and has_lb:
                            m, s    = mic_buf[:CH], sys_buf[:CH]
                            mic_buf = mic_buf[CH:]
                            sys_buf = sys_buf[CH:]
                            mixed   = (m + s) * 0.5   # true average — cannot clip
                        elif mic_stream:
                            mixed, mic_buf = mic_buf[:CH], mic_buf[CH:]
                        else:
                            mixed, sys_buf = sys_buf[:CH], sys_buf[CH:]
                        avail -= CH

                        if aud_pts is None:
                            aud_pts = int((time.perf_counter() - rec_start) * sample_rate)

                        af             = av.AudioFrame(format="fltp", layout="mono", samples=CH)
                        af.sample_rate = sample_rate
                        af.pts         = aud_pts
                        aud_pts       += CH
                        af.planes[0].update(mixed.astype(np.float32).tobytes())

                        for pkt in aud.encode(af):
                            mux_q.put(pkt)

                    if not self._running:
                        break
                    time.sleep(0.004)

                for pkt in aud.encode(None):
                    mux_q.put(pkt)
                audio_done.set()

            if HAS_AUDIO:
                threading.Thread(target=_audio_worker, daemon=True).start()

            # ── Video loop ─────────────────────────────────────────────────────
            # Wall-clock PTS: if encoding falls behind, the PTS skips ahead so
            # video duration matches wall-clock time and stays in sync with audio.
            vid_pts  = 0
            deadline = time.perf_counter()

            try:
                while self._running:
                    deadline += 1.0 / self.FPS
                    raw     = np.array(sct.grab(mon))
                    elapsed = time.perf_counter() - rec_start
                    vf      = av.VideoFrame.from_ndarray(raw[:, :, :3], format="bgr24")
                    vf.pts  = max(vid_pts, int(elapsed * self.FPS))
                    vid_pts = vf.pts + 1
                    for pkt in vid.encode(vf):
                        mux_q.put(pkt)
                    wait = deadline - time.perf_counter()
                    if wait > 0:
                        time.sleep(wait)

            finally:
                self._running = False

                if mic_stream:
                    try: mic_stream.stop(); mic_stream.close()
                    except Exception: pass
                if lb_stream:
                    try: lb_stream.close()
                    except Exception: pass
                if pa_inst:
                    try: pa_inst.terminate()
                    except Exception: pass

                if HAS_AUDIO:
                    audio_done.wait(timeout=5)

                try:
                    for pkt in vid.encode(None):
                        mux_q.put(pkt)
                except Exception:
                    pass

                mux_q.put(None)
                mux_done.wait(timeout=10)

                try:
                    container.close()
                except Exception:
                    pass
