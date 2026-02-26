"""Diagnose audio capture device availability."""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

print("=== Step 1: Check pyaudiowpatch import ===")
try:
    import pyaudiowpatch as pyaudio
    print(f"  OK: pyaudiowpatch version = {pyaudio.__version__}")
except ImportError as e:
    print(f"  FAIL: {e}")
    sys.exit(1)

print("\n=== Step 2: Create PyAudio instance ===")
try:
    pa = pyaudio.PyAudio()
    print(f"  OK: device count = {pa.get_device_count()}")
except Exception as e:
    print(f"  FAIL: {e}")
    sys.exit(1)

print("\n=== Step 3: List output devices ===")
for i in range(pa.get_device_count()):
    info = pa.get_device_info_by_index(i)
    if info.get("maxOutputChannels", 0) > 0:
        print(f"  [{i}] {info['name']}  (out={info['maxOutputChannels']}, rate={info['defaultSampleRate']})")

print("\n=== Step 4: Get default WASAPI loopback ===")
try:
    if hasattr(pa, "get_default_wasapi_loopback"):
        lb = pa.get_default_wasapi_loopback()
        print(f"  OK: loopback device = {lb}")
    else:
        print("  WARN: get_default_wasapi_loopback not available")
        info = pa.get_default_output_device_info()
        print(f"  Fallback: default output = {info}")
except Exception as e:
    print(f"  FAIL: {e}")

print("\n=== Step 5: Try opening loopback stream ===")
try:
    if hasattr(pa, "get_default_wasapi_loopback"):
        lb = pa.get_default_wasapi_loopback()
        dev_idx = lb["index"]
    else:
        dev_idx = pa.get_default_output_device_info()["index"]
    
    stream = pa.open(
        format=pyaudio.paInt16,
        channels=1,
        rate=16000,
        input=True,
        frames_per_buffer=1600,
        input_device_index=dev_idx,
    )
    data = stream.read(1600, exception_on_overflow=False)
    print(f"  OK: read {len(data)} bytes")
    stream.stop_stream()
    stream.close()
except Exception as e:
    print(f"  FAIL: {type(e).__name__}: {e}")

pa.terminate()
print("\nDone.")
