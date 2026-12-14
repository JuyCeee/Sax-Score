import numpy as np
from collections import Counter


def data_to_notes(pitches, lengths, dbs, sample_rate, sliding_window_size, settings=None):
    if settings is None:
        settings = {}

    enable_sixteenths = settings.get("enable_sixteenths", True)
    enable_dotted = settings.get("enable_dotted", False)
    bpm = settings.get("bpm", 80)
    if bpm < 20:
        bpm = analyze_tempo(lengths, sample_rate, sliding_window_size, enable_sixteenths)
    # Tolerance settings at line 44
    pickup_length = settings.get("pickup_length", "none")

    note_lengths = {
        "eighth": 2,
        "quarter": 4,
        "half": 8,
        "whole": 16
    }

    if enable_dotted:
        for name in ["eighth", "quarter", "half"]:
            note_lengths[f"dotted {name}"] = note_lengths[name] * 1.5

    if enable_sixteenths:
        note_lengths["sixteenth"] = 1

    note_lengths = dict(sorted(note_lengths.items(), key=lambda item: item[1]))

    multiplier = (sample_rate * 60) / (bpm * 4 * sliding_window_size)  # Cos 1 is a sixteenth, also we skip a lot cos of the sliding window

    for name, duration in list(note_lengths.items()):
        note_lengths[name] = duration * multiplier

    n_lengths = []
    n_pitches = []
    n_accents = []
    n_legato = [] # Backwards: If Element is True, its legato with the note before
    n_db = []

    sorted_lengths = list(note_lengths.values())
    smallest_note = sorted_lengths[0]
    added_length = 0

    tolerance = settings.get("tolerance", -1)
    if tolerance < 0:
        tolerance = smallest_note * 0.4
        settings["tolerance"] = tolerance

    time_signature, signature_length = analyze_time_signature(
        lengths,
        settings.get("time_sig_top", 4),
        settings.get("time_sig_bottom", 4)
    )
    signature_length *= note_lengths["whole"]

    selected_key = settings.get("key_signature", "Auto")
    if selected_key.lower() == "auto":
        key_signature = analyze_key_signature(pitches)
    else:
        key_signature = selected_key
    settings["key_signature"] = key_signature

    pickup_units = {
        "none": 0,
        "sixteenth": 1,
        "eighth": 2,
        "dotted eighth": 3,
        "quarter": 4,
        "dotted quarter": 6,
        "half": 8
    }
    pickup = pickup_units.get(pickup_length, 0) * multiplier

    splitting_length = note_lengths["quarter"]

    remaining_length = pickup if pickup > 0 else signature_length

    note_names = list(note_lengths.keys())
    eps = 1e-6

    db_signatures = ["ppp", "pp", "p", "mp", "mf", "f", "ff", "fff"]
    db_base = -45
    db_step = 5  # the numbers are "calculated" by trial and error
    hysteresis = 2.5

    converted_db = []
    index = None

    for pitch, db in zip(pitches, dbs):
        if pitch == 0 or db is None:
            converted_db.append(None)
            continue

        if index is None:
            index = int(np.clip(round((db - db_base) / db_step), 0, len(db_signatures) - 1))
        else:
            center = db_base + index * db_step
            while index < len(db_signatures) - 1 and db > center + (db_step / 2) + hysteresis:
                index += 1
                center = db_base + index * db_step
            while index > 0 and db < center - (db_step / 2) - hysteresis:
                index -= 1
                center = db_base + index * db_step
        
        converted_db.append(db_signatures[index])


    for pitch, length, db in zip(pitches, lengths, converted_db):
        accumulated_length = 0.0
        total_length = length + added_length + tolerance

        while total_length - accumulated_length >= smallest_note - eps:
            max_chunk = min(total_length - accumulated_length, remaining_length)

            index = np.searchsorted(sorted_lengths, max_chunk + eps, side='right')
            if index == 0:
                break

            chosen_val = sorted_lengths[index - 1]

            n_lengths.append(note_names[index - 1])
            n_pitches.append(pitch)
            n_accents.append(None) #Placeholder for now, will prolly move this elsewhere
            n_legato.append(accumulated_length != 0)
            n_db.append(db)

            accumulated_length += chosen_val
            remaining_length -= chosen_val

            if remaining_length <= eps:
                remaining_length = signature_length

        added_length = length + added_length - accumulated_length

    return zip(n_lengths, n_pitches, n_accents, n_legato, n_db), time_signature, key_signature, pickup_length


def analyze_tempo(lengths, sample_rate, step_size, enable_sixteenths):

    if len(lengths) < 2:
        return 80.0

    starts = np.cumsum([0] + list(lengths[:-1])).astype(np.float64)
    intervals = np.concatenate([starts[k:] - starts[:-k] for k in range(1, min(5, len(starts)))])

    
    bpms = np.arange(20, 400, 1.0)
    scores = np.zeros(len(bpms))
    for i, bpm in enumerate(bpms):
        beat = (60.0 * sample_rate) / (bpm * step_size)
        ratios = intervals / beat
        r = ratios[(ratios >= 0.35) & (ratios <= 4.5)]
        if len(r) == 0:
            continue
        dist_beat = np.abs(r - np.round(r))
        dist_half = np.abs(2 * r - np.round(2 * r)) / 2.0
        s_beat = np.exp(-0.5 * (dist_beat / 0.08) ** 2) * (np.round(r) >= 1)
        s_half = np.exp(-0.5 * (dist_half / 0.07) ** 2)
        scores[i] = np.mean(0.7 * s_beat + 0.3 * s_half)

    best_bpm = float(bpms[int(np.argmax(scores))])

    if enable_sixteenths and best_bpm >= 140:
        half_idx = int(round(best_bpm / 2)) - int(bpms[0])
        if 0 <= half_idx < len(scores) and scores[half_idx] >= 0.75 * np.max(scores):
            best_bpm = float(bpms[half_idx])

    return best_bpm


def analyze_time_signature(lengths, top_num=4, bottom_num=4):
    # Insert logic to determine time signature

    return f"{top_num}/{bottom_num}", top_num / bottom_num


def analyze_key_signature(pitches):

    notes = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "H"]
    major_steps = (0, 2, 4, 5, 7, 9, 11)

    key_roots = {
        "C": 0,

        "G": 7, "F": 5,
        "D": 2, "B": 10,
        "A": 9, "Eb": 3,
        "E": 4, "Ab": 8,
        "H": 11, "Db": 1,
        "F#": 6,
    }

    counts = Counter(p[:-1] for p in pitches if p != 0)

    scores = {}
    for key, root in key_roots.items():
        total = 0
        for step in major_steps:
            note_index = (root + step) % 12
            note_name = notes[note_index]
            total += counts[note_name]
        scores[key] = total
    
    best_key = max(scores, key=scores.get)

    return best_key
