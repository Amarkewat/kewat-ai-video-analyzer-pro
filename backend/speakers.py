"""Optional two-voice review aid. Labels describe passages, never speaker identity."""

import wave

from .core import progress, read, write


def key(seg):
    return f"{seg['start']}-{seg['end']}"


def labeled(p, words):
    labels = read(p / "transcription/speakers.json", {})
    return [dict(w, **labels.get(key(w), {})) for w in words]


def assign(p, index, value):
    words = read(p / "transcription/segments.json", [])
    if not 0 <= index < len(words):
        raise ValueError("Select a transcript segment.")
    path = p / "transcription/speakers.json"
    labels = read(path, {})
    token = key(words[index])
    label = " ".join(value.split())[:60]
    if label:
        labels[token] = dict(speaker_label=label, speaker_method="Manual")
    else:
        labels.pop(token, None)
    write(path, labels)


def sample_features(pcm):
    import numpy as np
    from scipy.fft import dct

    # Short voiced windows only, with a limit on work per transcript passage.
    if len(pcm) < 8000:
        return None
    slices = np.lib.stride_tricks.sliding_window_view(pcm, 640)[::320].astype(float)
    slices -= slices.mean(axis=1, keepdims=True)
    rms = np.sqrt((slices**2).mean(axis=1))
    frames = slices[rms > max(75, np.percentile(rms, 90) * 0.25)]
    if len(frames) < 10:
        return None
    spec = np.abs(np.fft.rfft(frames * np.hanning(640), n=1280)) ** 2
    ac = np.fft.irfft(spec)
    ac /= np.maximum(ac[:, :1], 1)
    period = ac[:, 46:214].argmax(axis=1) + 46
    valid = ac[np.arange(len(ac)), period] > 0.4
    if valid.sum() < 9:
        return None
    f0 = 16000 / np.median(period[valid])
    # Relative log energies in increasing frequency bands capture timbre.
    edges = np.round(np.geomspace(6, 520, 23)).astype(int)
    bands = np.stack(
        [spec[valid, a:b].mean(axis=1) for a, b in zip(edges, edges[1:])], axis=1
    )
    cep = dct(np.log(bands + 1), norm="ortho", axis=1)[:, 1:9]
    return np.r_[np.log2(f0) * 8, np.median(cep, axis=0) * 0.35]


def split_voices(matrix):
    import numpy as np

    if len(matrix) < 6:
        return {}
    x = np.asarray(matrix)
    low, high = np.percentile(x[:, 0], [20, 80])
    if high - low < 2:
        return {}
    centers = np.array(
        [np.median(x[x[:, 0] <= low], axis=0), np.median(x[x[:, 0] >= high], axis=0)]
    )
    for _ in range(12):
        dist = np.linalg.norm(x[:, None, :] - centers, axis=2)
        tag = dist.argmin(axis=1)
        if min((tag == j).sum() for j in (0, 1)) < 2:
            return {}
        means = np.array([np.median(x[tag == j], axis=0) for j in (0, 1)])
        if np.allclose(means, centers):
            break
        centers = means
    dist = np.linalg.norm(x[:, None, :] - centers, axis=2)
    spread = np.median(dist.min(axis=1))
    if np.linalg.norm(centers[0] - centers[1]) < max(3, 2.5 * spread):
        return {}
    return {
        i: ("Voice A" if row[0] < row[1] else "Voice B")
        for i, row in enumerate(dist)
        if row.min() < 0.65 * row.max()
    }


def suggest(p):
    import numpy as np

    segments = read(p / "transcription/segments.json", [])
    offset = read(p / "metadata/media.json", {}).get("audio_offset_ms", 0)
    if not segments or not (p / "audio/speech.wav").is_file():
        raise ValueError("Extract audio and transcribe speech first.")
    matrix = []
    keys = []
    with wave.open(str(p / "audio/speech.wav")) as audio:
        if (audio.getframerate(), audio.getsampwidth(), audio.getnchannels()) != (
            16000,
            2,
            1,
        ):
            raise ValueError("Regenerate the audio mix before analyzing speakers.")
        for i, s in enumerate(segments):
            if i % 20 == 0:
                progress("Comparing voiced passages", i, len(segments))
            a = max(0, s["start"] - offset)
            b = min(audio.getnframes() // 16, s["end"] - offset)
            if b - a < 500:
                continue
            audio.setpos((a + max(0, b - a - 3500) // 2) * 16)
            features = sample_features(
                np.frombuffer(audio.readframes(min(b - a, 3500) * 16), dtype="<i2")
            )
            if features is not None:
                keys.append(key(s))
                matrix.append(features)
    guesses = split_voices(matrix)
    path = p / "transcription/speakers.json"
    labels = {
        k: v for k, v in read(path, {}).items() if v.get("speaker_method") == "Manual"
    }
    added = 0
    for i, name in guesses.items():
        if keys[i] not in labels:
            labels[keys[i]] = dict(
                speaker_label=name, speaker_method="Acoustic estimate"
            )
            added += 1
    write(path, labels)
    return dict(
        text=f"Suggested voice groups for {added} passages. Review by ear."
        if added
        else "No clear pair of voices. Manual labels are preserved."
    )
