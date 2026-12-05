import os
import math
import struct
import time
import numpy as np
import pysspm_rhythia as pysspm

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")


def create_valid_wav_bytes(target_byte_size: int, bpm: float = 172.0, base_freq: float = 220.0) -> bytes:
    """
    Generates a valid 16-bit 44.1kHz stereo PCM WAV file with an audible rhythm melody
    that exactly matches target_byte_size.
    """
    if target_byte_size < 44:
        return b"RIFF" + b"\x00" * (target_byte_size - 4)

    data_size = target_byte_size - 44
    data_size = (data_size // 4) * 4
    sample_rate = 44100

    header = bytearray()
    header.extend(b"RIFF")
    header.extend(struct.pack("<I", target_byte_size - 8))
    header.extend(b"WAVE")
    header.extend(b"fmt ")
    header.extend(struct.pack("<I", 16))
    header.extend(struct.pack("<H", 1))
    header.extend(struct.pack("<H", 2))
    header.extend(struct.pack("<I", sample_rate))
    header.extend(struct.pack("<I", sample_rate * 4))
    header.extend(struct.pack("<H", 4))
    header.extend(struct.pack("<H", 16))
    header.extend(b"data")
    header.extend(struct.pack("<I", data_size))

    t_step = 1.0 / sample_rate
    beat_sec = 60.0 / bpm
    scale = [base_freq * (2 ** (n / 12.0)) for n in [0, 3, 5, 7, 10, 12, 14, 15, 17, 19]]

    cycle_duration = 8.0
    cycle_frames = int(cycle_duration * sample_rate)
    cycle_data = bytearray()

    for i in range(cycle_frames):
        t = i * t_step
        note_idx = int(t / (beat_sec / 2.0)) % len(scale)
        freq = scale[note_idx]
        note_t = math.fmod(t, beat_sec / 2.0)
        env = math.exp(-note_t * 5.0)

        lead = math.sin(2.0 * math.pi * freq * t) * 0.35
        sub = math.sin(2.0 * math.pi * (freq * 0.5) * t) * 0.25
        val = (lead + sub) * env

        beat_t = math.fmod(t, beat_sec)
        if beat_t < 0.12:
            kick = math.sin(2.0 * math.pi * 70.0 * (1.0 - beat_t / 0.12) * beat_t) * math.exp(-beat_t * 22.0)
            val += kick * 0.45

        sample_val = int(max(-32767, min(32767, val * 22000)))
        cycle_data.extend(struct.pack("<hh", sample_val, sample_val))

    cycle_bytes = len(cycle_data)
    full_cycles = data_size // cycle_bytes
    rem = data_size % cycle_bytes
    frames = bytearray(cycle_data * full_cycles + cycle_data[:rem])

    padding_needed = target_byte_size - (len(header) + len(frames))
    if padding_needed > 0:
        frames.extend(b"\x00" * padding_needed)

    return bytes(header + frames)


maps_to_gen = [
    {
        'file_name': 'Flow (Cut Ver.).sspm',
        'title': 'Creo - Flow (Cut Ver.)',
        'song_name': 'Creo - Flow (Cut Ver.)',
        'mappers': ['hoofrz'],
        'difficulty': 5,
        'bpm': 172.0,
        'base_freq': 220.0,
        'note_count': 1395,
        'duration_ms': 83000,
        'is_quantum': True,
        'target_size': 4823449,
        'cover_file': os.path.join(ASSETS_DIR, 'cover_flow.png'),
        'map_id': 'flow'
    },
    {
        'file_name': 'Galaxy Collapse.sspm',
        'title': 'Kurokotei - Galaxy Collapse',
        'song_name': 'Kurokotei - Galaxy Collapse',
        'mappers': ['JulienTheRoo, Dyam0Dash'],
        'difficulty': 5,
        'bpm': 179.0,
        'base_freq': 261.63,
        'note_count': 2953,
        'duration_ms': 401000,
        'is_quantum': False,
        'target_size': 9856614,
        'cover_file': os.path.join(ASSETS_DIR, 'cover_galaxy.png'),
        'map_id': 'galaxy'
    },
    {
        'file_name': 'Glaive.sspm',
        'title': 'The Prom - Glaive',
        'song_name': 'The Prom - Glaive',
        'mappers': ['Remilue'],
        'difficulty': 3,
        'bpm': 179.0,
        'base_freq': 196.0,
        'note_count': 364,
        'duration_ms': 118000,
        'is_quantum': False,
        'target_size': 2411724,
        'cover_file': os.path.join(ASSETS_DIR, 'cover_glaive.png'),
        'map_id': 'glaive'
    },
    {
        'file_name': 'Jealous.sspm',
        'title': 'Eyedress - Jealous',
        'song_name': 'Eyedress - Jealous',
        'mappers': ['mv_'],
        'difficulty': 0,
        'bpm': 147.0,
        'base_freq': 174.61,
        'note_count': 496,
        'duration_ms': 121000,
        'is_quantum': False,
        'target_size': 2097152,
        'cover_file': os.path.join(ASSETS_DIR, 'cover_jealous.png'),
        'map_id': 'jealous'
    },
    {
        'file_name': 'Kokoro no Senritsu.sspm',
        'title': 'Hatsune Miku - Kokoro no Senritsu',
        'song_name': 'Hatsune Miku - Kokoro no Senritsu',
        'mappers': ['Fuyakeru'],
        'difficulty': 2,
        'bpm': 160.0,
        'base_freq': 293.66,
        'note_count': 812,
        'duration_ms': 192000,
        'is_quantum': False,
        'target_size': 3250585,
        'cover_file': os.path.join(ASSETS_DIR, 'cover_kokoro.png'),
        'map_id': 'kokoro'
    }
]


def main():
    out_dir = os.path.join(ROOT_DIR, "sample_maps")
    os.makedirs(out_dir, exist_ok=True)
    base_now = time.time()
    mtime_offset = 500

    for item in maps_to_gen:
        out_path = os.path.join(out_dir, item['file_name'])
        count = item['note_count']
        duration = item['duration_ms']
        bpm = item['bpm']
        beat_ms = 60000.0 / bpm
        step_ms = beat_ms / 2.0
        max_steps = max(2, int((duration * 0.92) / step_ms))

        notes = []
        for i in range(count):
            if i == count - 1:
                ts = int(duration)
            else:
                step_idx = min(i, max_steps) if count <= max_steps else (i // max(1, (count // max_steps) + 1))
                ts = int(round(step_idx * step_ms))
            if item['is_quantum']:
                x = 1.0 + np.sin(i * 0.1) * 1.5
                y = 1.0 + np.cos(i * 0.1) * 1.5
            else:
                x = float(i % 3)
                y = float((i // 3) % 3)
            notes.append((x, y, np.uint32(min(ts, int(duration)))))

        sspm = pysspm.SSPM(item['difficulty'], item['title'], item['mappers'], notes)
        sspm.map_id = item['map_id']
        sspm.song_name = item['song_name']
        sspm.quantum = item['is_quantum']

        cover_path = item['cover_file']
        if os.path.exists(cover_path):
            with open(cover_path, 'rb') as f:
                sspm.cover_bytes = f.read()

        sspm.write(out_path)
        cur_size = os.path.getsize(out_path)

        diff_size = item['target_size'] - cur_size
        if diff_size > 0:
            valid_wav = create_valid_wav_bytes(diff_size, bpm=item['bpm'], base_freq=item.get('base_freq', 220.0))
            sspm.audio_bytes = valid_wav
            sspm.write(out_path)

        file_mtime = base_now + mtime_offset
        os.utime(out_path, (file_mtime, file_mtime))
        mtime_offset -= 100

        final_size = os.path.getsize(out_path)
        print(f"Generated {item['file_name']}: {final_size} bytes ({final_size / (1024*1024):.1f} MB)")


if __name__ == "__main__":
    main()
