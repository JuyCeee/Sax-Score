# Tuned to some Razer mic set at 50% Sensitivity, recorded with the Microsoft Recorder app

from scipy.io import wavfile
from scipy.signal import find_peaks
import numpy as np
import math
from note_transcription import analyze_tempo


def analyze_audio_file(audio_file, settings=None):
    db_list = []

    if settings is None:
        settings = {}

    volume_threshold = settings.get("volume_threshold", -50)
    peak_distance = settings.get("peak_distance", 5604)
    prominence_factor = settings.get("prominence_factor", -0.005)
    min_prominence = settings.get("min_prominence", -1)
    sliding_window_size = settings.get("sliding_window_size", 256)
    fft_peak_ratio = settings.get("fft_peak_ratio", 0.15)
    min_length = settings.get("min_length", 10)
    min_split_samples = settings.get("min_split_samples", 7000)

    sample_rate, audio_data = wavfile.read(audio_file)

    alto_pitches = {
        138.59: "A#3",   # Low A#
        146.83: "H3",    # Low B 
        155.56: "C4",    # Low C 
        164.81: "C#4",   # Low C#
        174.61: "D4",    # Low D 
        185.00: "D#4",   # Low D#
        196.00: "E4",    # Low E 
        207.65: "F4",    # Low F 
        220.00: "F#4",   # Low F#
        233.08: "G4",    # Low G 
        246.94: "G#4",   # Low G#
        261.63: "A4",    # Middle A
        277.18: "A#4",   # Middle A#
        293.66: "H4",    # Middle B 
        311.13: "C5",    # Middle C 
        329.63: "C#5",   # Middle C#
        349.23: "D5",    # Middle D 
        369.99: "D#5",   # Middle D#
        392.00: "E5",    # Middle E 
        415.30: "F5",    # Middle F 
        440.00: "F#5",   # Middle F#
        466.16: "G5",    # High G 
        493.88: "G#5",   # High G#
        523.25: "A5",    # High A 
        554.37: "A#5",   # High A#
        587.33: "H5",    # High B 
        622.25: "C6",    # High C 
        659.25: "C#6",   # High C#
        698.46: "D6",    # High D 
        739.99: "D#6",   # High D#
        783.99: "E6",    # High E 
        830.61: "F6",    # High F 
        880.00: "F#6"    # High F#
    }

    alto_frequencies = np.array(list(alto_pitches.keys()))

    if len(audio_data.shape) > 1:
            audio_data = audio_data[:, 0]

    # Filter out only the positive numbers
    positive_values = audio_data[audio_data > 4000]

    # Calculate the average safely using float64 to prevent overflow
    avg = np.mean(positive_values, dtype=np.float64)

    frequencies_t = np.fft.rfftfreq(len(audio_data), d=1/sample_rate)
    amplitudes_t = np.abs(np.fft.rfft(audio_data))

    mask = (frequencies_t >= 120) & (frequencies_t <= 10000)
    vis_freqs_t = frequencies_t[mask]
    vis_amps_t = amplitudes_t[mask]

    step_t = 500

    sampled_data_t = audio_data[::step_t].tolist()

    freqs_list_t = vis_freqs_t[::step_t].tolist()
    amps_list_t = vis_amps_t[::step_t].tolist()

    pitches_detected = []

    rectified_audio = np.abs(audio_data.astype(np.float64))

    window_size = 1500
    window = np.ones(window_size) / window_size
    envelope = np.convolve(rectified_audio, window, mode='same')

    if volume_threshold < 0:
        noise_floor = np.percentile(envelope, 10)
        loud_level = np.percentile(envelope, 95)
        volume_threshold = float(max(4.0 * noise_floor, 0.08 * loud_level))
        settings["volume_threshold"] = volume_threshold

    bpm = settings.get("bpm", 80)

    if min_prominence < 0:
        active_env = envelope[envelope > volume_threshold]
        min_prominence = float(np.median(active_env) * 0.08) if len(active_env) else 200.0
        settings["min_prominence"] = min_prominence

    if bpm < 20:
        prelim_prom = np.clip(envelope * 0.25, min_prominence, None)
        prelim_peaks, _ = find_peaks(
            envelope, height=volume_threshold, distance=peak_distance, prominence=prelim_prom
        )
        if len(prelim_peaks) >= 3:
            bpm = analyze_tempo(
                np.diff(prelim_peaks), sample_rate, 1, settings.get("enable_sixteenths", True)
            )
        else:
            bpm = 80.0
        settings["bpm"] = bpm

    if prominence_factor < 0:
        prominence_factor = float(np.clip(29.3 / bpm, 0.10, 0.42))
        settings["prominence_factor"] = prominence_factor

    dynamic_prominence_array = envelope * prominence_factor

    dynamic_prominence_array = np.clip(dynamic_prominence_array, min_prominence, None)

    peak_volume, _ = find_peaks(envelope, height=volume_threshold, distance=peak_distance, prominence=dynamic_prominence_array)
    peak_volume_list = peak_volume.tolist()

    # Downsample the new arrays for the web graph
    sampled_envelope = envelope[::step_t].tolist()
    scaled_peak_indices = [int(p / step_t) for p in peak_volume_list]

    waveform_data = (sampled_data_t, sampled_envelope, scaled_peak_indices, freqs_list_t, amps_list_t)

    samples_per_segment = int(2048 * sample_rate / 48000) # Tweak this number if analasys is too inaccurate$

    # Adjust for human ears favouring high-pitched sounds
    fft_freqs = np.fft.rfftfreq(16384, d=1 / sample_rate)
    f2 = np.maximum(fft_freqs, 1.0) ** 2
    a_weights = (
        (12194.0 ** 2) * (f2 ** 2)
        / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194.0 ** 2))
        * (10 ** (2.0 / 20.0))  # normalize 1000 Hz to 0 dB
    )

    for i in range(0, len(audio_data) - samples_per_segment, sliding_window_size):
        audio_sliced = audio_data[i:i+samples_per_segment]
        if len(audio_sliced) < 512:
            continue

        volume = np.sqrt(np.mean(audio_sliced.astype(np.float64)**2))
        if volume < volume_threshold:
            pitches_detected.append(0)
            db_list.append(None)
            continue


        windowed_audio = audio_sliced * np.hanning(len(audio_sliced))

        frequencies = np.fft.rfftfreq(16384, d=1/sample_rate)
        amplitudes = np.abs(np.fft.rfft(windowed_audio, n=16384))

        mask = (frequencies >= 50) & (frequencies <= 10000)
        vis_freqs = frequencies[mask]
        vis_amps = amplitudes[mask]

        step = 1
        freqs_list = vis_freqs[::step].tolist()
        amps_list = vis_amps[::step].tolist()

        sampled_data = audio_sliced.tolist() #D
        pitch = analyze_segment(freqs_list, amps_list, alto_frequencies, alto_pitches, fft_peak_ratio)
        weighted_ratio = np.sqrt(
            np.sum((amplitudes * a_weights) ** 2) / max(np.sum(amplitudes ** 2), 1e-12)
        )
        db = 20 * np.log10(max(volume * weighted_ratio, 1e-6) / 32768.0)
        db_list.append(db)
        pitches_detected.append(pitch)

    for i in range(1, len(pitches_detected) - 1):
        if pitches_detected[i] != pitches_detected[i-1] and pitches_detected[i] != pitches_detected[i+1]:
            pitches_detected[i] = pitches_detected[i+1]

    structured_pitches, structured_lengths, structured_db = structure_data(pitches_detected, db_list, sliding_window_size, peak_volume_list, min_length, min_split_samples)

    return waveform_data, structured_pitches, structured_lengths, sample_rate, sliding_window_size, structured_db


# For optimization: look at input/output, what could be moved where, whats only needed for prints, etc.
def analyze_segment(freqs_list, amps_list, alto_frequencies, alto_pitches, fft_peak_ratio=0.15):
    # json_array = json.dumps(sampled_data)

    min_volume = np.max(amps_list) * fft_peak_ratio

    # Find the closest frequency to the target frequency
    freqs_list_arr = np.array(freqs_list)
    amps_list_arr = np.array(amps_list)
    #distance might be too big, still giving multiple values for same peek, doesnt matter for now js keep in mind
    peak_indices, _ = find_peaks(amps_list, height=min_volume, distance=20) 
    isolated_peak_freqs = freqs_list_arr[peak_indices]
    isolated_peak_amps = amps_list_arr[peak_indices]

    if len(peak_indices) > 0:
        target = isolated_peak_freqs[0]
    else:
        return(0)
    index = np.abs(alto_frequencies - target).argmin()

    return (alto_pitches[alto_frequencies[index]])


def structure_data(data, db_list, samples_per_segment, segmentation, min_length, min_split_samples):

    active_pitch = None
    pitches = []
    lengths = []
    db = []

    peak_segments = [int(p / samples_per_segment) for p in segmentation]
    peak_segments.append(float('inf'))
    j = 0

    min_split_segment = int(min_split_samples / samples_per_segment)

    for i, pitch in enumerate(data):
        peak_crossed = False
        while i >= peak_segments[j]:
            peak_crossed = True
            j += 1

        if pitch == 0:
            peak_crossed = False

        if active_pitch == pitch:
            if peak_crossed and active_pitch != 0 and lengths[-1] >= min_split_segment:
                pitches.append(active_pitch)
                lengths.append(1)
            else:
                if len(lengths) > 0:
                    lengths[-1] += 1
        else:
            active_pitch = pitch
            pitches.append(active_pitch)
            lengths.append(1)

    db_time_padding = int(26 * 256 / samples_per_segment) # kinda arbitrary number cos id have to reposition a whole lot of code to make this procedural. samples per segment is sliding window size. Ik im a genious wouldnt change a thing if i had to do it again.
    pos = 0
    for length in lengths:
        note_slice = [d for d in db_list[pos : min(pos + length, pos + db_time_padding * 2)] if d is not None]
        db.append(float(np.percentile(note_slice, 80)) if note_slice else None)
        pos += length


    if len(pitches) > 0 and pitches[0] == 0: 
        pitches.pop(0)
        lengths.pop(0)
        db.pop(0)
    if len(pitches) > 0 and pitches[-1] == 0:
        pitches.pop()
        lengths.pop()
        db.pop()

    filtered_pitches = []
    filtered_lengths = []
    filtered_db = []

    for p, l, d in zip(pitches, lengths, db):
        if l < min_length:
            if len(filtered_lengths) > 0:
                filtered_lengths[-1] += l
        else:
            filtered_pitches.append(p)
            filtered_lengths.append(l)
            filtered_db.append(d)

    return filtered_pitches, filtered_lengths, filtered_db