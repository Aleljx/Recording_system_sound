"""
Ядро записи системного (loopback) звука в MP3.
Не содержит UI — используется из app.py.
"""

import time
import threading

import numpy as np
import pyaudiowpatch as pyaudio
import lameenc

CHUNK_SIZE = 1024


def downmix_to_stereo(pcm_bytes, channels):
    """Сводит многоканальный (например, 7.1) int16-поток в стерео (L/R)."""
    if channels == 2:
        return pcm_bytes

    audio = np.frombuffer(pcm_bytes, dtype=np.int16)
    audio = audio.reshape(-1, channels)

    # Простой даунмикс: берём передние левый/правый каналы.
    # Типичная раскладка WASAPI 7.1: 0=FL, 1=FR, 2=FC, 3=LFE, 4=BL, 5=BR, 6=SL, 7=SR
    left = audio[:, 0].astype(np.int32)
    right = audio[:, 1].astype(np.int32)

    stereo = np.stack([left, right], axis=1).astype(np.int16)
    return stereo.tobytes()


def list_loopback_devices():
    """
    Возвращает список словарей {index, name, is_default} для всех
    WASAPI loopback-устройств (то, что можно "подслушать" из динамиков).
    """
    devices = []
    with pyaudio.PyAudio() as p:
        try:
            default_index = p.get_default_wasapi_loopback()["index"]
        except OSError:
            default_index = None

        wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
        for i in range(p.get_device_count()):
            info = p.get_device_info_by_index(i)
            is_loopback = info.get("hostApi") == wasapi_info["index"] and info.get(
                "maxInputChannels", 0
            ) > 0
            # pyaudiowpatch помечает loopback-устройства в имени или через isLoopbackDevice
            if is_loopback and info.get("isLoopbackDevice", True):
                devices.append(
                    {
                        "index": info["index"],
                        "name": info["name"],
                        "is_default": info["index"] == default_index,
                    }
                )
    return devices


def record_system_audio_to_mp3(
    duration,
    filename,
    bitrate=192,
    device_index=None,
    progress_callback=None,
    stop_event: threading.Event = None,
):
    """
    Записывает системный звук в MP3.

    duration — целевая длительность в секундах (запись остановится точно
        по числу собранных семплов, а не по time.sleep).
    device_index — индекс WASAPI loopback-устройства; None = устройство по умолчанию.
    progress_callback(elapsed_sec, total_sec) — вызывается на каждый чанк, если задан.
    stop_event — если .set() вызван снаружи, запись останавливается досрочно
        (файл сохранится с тем, что успели захватить).

    Возвращает путь к сохранённому файлу.
    """
    with pyaudio.PyAudio() as p:
        if device_index is not None:
            device_info = p.get_device_info_by_index(device_index)
        else:
            try:
                device_info = p.get_default_wasapi_loopback()
            except OSError:
                raise RuntimeError(
                    "Не удалось найти loopback-устройство по умолчанию. "
                    "Выберите устройство вручную в списке."
                )

        channels = device_info["maxInputChannels"]
        samplerate = int(device_info["defaultSampleRate"])
        total_chunks = max(1, int(samplerate * duration / CHUNK_SIZE))

        frames = []
        state = {"chunks_done": 0}

        def callback(in_data, frame_count, time_info, status):
            frames.append(in_data)
            state["chunks_done"] += 1

            if progress_callback:
                elapsed = min(state["chunks_done"] * CHUNK_SIZE / samplerate, duration)
                progress_callback(elapsed, duration)

            if stop_event is not None and stop_event.is_set():
                return (in_data, pyaudio.paComplete)
            if state["chunks_done"] >= total_chunks:
                return (in_data, pyaudio.paComplete)
            return (in_data, pyaudio.paContinue)

        stream = p.open(
            format=pyaudio.paInt16,
            channels=channels,
            rate=samplerate,
            frames_per_buffer=CHUNK_SIZE,
            input=True,
            input_device_index=device_info["index"],
            stream_callback=callback,
        )

        stream.start_stream()
        try:
            while stream.is_active():
                time.sleep(0.05)
                if stop_event is not None and stop_event.is_set():
                    break
        finally:
            stream.stop_stream()
            stream.close()

        if not frames:
            raise RuntimeError("Не удалось записать ни одного фрейма аудио.")

        pcm_data = b"".join(frames)

        if channels > 2:
            pcm_data = downmix_to_stereo(pcm_data, channels)
            output_channels = 2
        else:
            output_channels = channels

        encoder = lameenc.Encoder()
        encoder.set_bit_rate(bitrate)
        encoder.set_in_sample_rate(samplerate)
        encoder.set_channels(output_channels)
        encoder.set_quality(2)

        mp3_data = encoder.encode(pcm_data)
        mp3_data += encoder.flush()

        with open(filename, "wb") as f:
            f.write(mp3_data)

        return filename