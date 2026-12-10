import numpy as np


def data_to_notes(pitches, lengths, sample_rate, sliding_window_size, settings=None):
    if settings is None:
        settings = {}

    bpm = analyze_tempo(lengths, sample_rate, settings.get("bpm", 80))
    enable_sixteenths = settings.get("enable_sixteenths", True)
    enable_dotted = settings.get("enable_dotted", False)
    tolerance = settings.get("tolerance", 10)
    pickup_length = settings.get("pickup_length", "none")

    note_lengths = {
        "eighth": 2,
        "quarter": 4,
        "half": 8,
        "whole": 16
    }

    if enable_sixteenths:
        note_lengths["sixteenth"] = 1

    if enable_dotted:
        for name, duration in list(note_lengths.items()):
            note_lengths[f"dotted {name}"] = duration * 1.5

    note_lengths = dict(sorted(note_lengths.items(), key=lambda item: item[1]))

    multiplier = (sample_rate * 60) / (bpm * 4 * sliding_window_size)  # Cos 1 is a sixteenth, also we skip a lot cos of the sliding window

    for name, duration in list(note_lengths.items()):
        note_lengths[name] = duration * multiplier

    n_lengths = []
    n_pitches = []
    n_accents = []
    n_legato = [] # Backwards: If Element is True, its legato with the note before

    sorted_lengths = list(note_lengths.values())
    smallest_note = sorted_lengths[0]
    added_length = 0

    print(note_lengths)
    print(25 * "-")

    time_signature, signature_length = analyze_time_signature(
        lengths,
        settings.get("time_sig_top", 4),
        settings.get("time_sig_bottom", 4)
    )
    signature_length *= note_lengths["whole"]

    key_signature = analyze_key_signature(
        pitches,
        settings.get("key_signature", "C")
    )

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
    remaining_small_length = pickup if pickup > 0 and pickup < splitting_length else signature_length


    for pitch, length in zip(pitches, lengths):
        accumulated_length = 0
        total_length = length + added_length + tolerance

        accumulated_small_length = 0
        total_small_length = splitting_length

        print("Total length:", total_length, "Pitch:", pitch, "Remaining Length:", remaining_length)

        while accumulated_length <= total_length:
            max_chunk = min(total_length - accumulated_length, remaining_length)
            max_small_chunk = min(total_small_length - accumulated_small_length, remaining_small_length)
            if pitch == "C5":
                print(max_chunk)

            index = np.searchsorted(sorted_lengths, max_chunk, side='right') if(max_chunk >= total_small_length) else np.searchsorted(sorted_lengths, max_small_chunk, side='right')

            n_lengths.append(list(note_lengths.keys())[index - 1])
            n_pitches.append(pitch)
            n_accents.append(None) #Placeholder for now, will prolly move this elsewhere
            n_legato.append(accumulated_length != 0)

            accumulated_length += list(note_lengths.values())[index - 1]
            remaining_length -= list(note_lengths.values())[index - 1]
            remaining_small_length -= list(note_lengths.values())[index - 1]

            remaining_temp = remaining_length
            if remaining_length <= smallest_note:
                remaining_length = signature_length

        accumulated_length -= list(note_lengths.values())[index - 1]
        accumulated_small_length -= list(note_lengths.values())[index - 1]

        if remaining_length != signature_length:
            remaining_length += list(note_lengths.values())[index - 1]

        if remaining_length > signature_length:
            remaining_length = remaining_temp
            remaining_length += list(note_lengths.values())[index - 1]
        

        n_lengths.pop()
        n_pitches.pop()
        n_accents.pop()
        n_legato.pop()

        added_length = length + added_length - accumulated_length
        print("Accumulated Length:", accumulated_length)
        print("Carried Length:", added_length)

    print(list(zip(n_lengths, n_pitches, n_legato)))

    return zip(n_lengths, n_pitches, n_accents, n_legato), time_signature, key_signature, pickup_length


def analyze_tempo(lengths, sample_rate, bpm=80):
    # Insert logic to determine tempo

    return bpm #189 for "Alle meine Entchen", 80 for "Careless Whisper"


def analyze_time_signature(lengths, top_num=4, bottom_num=4):
    # Insert logic to determine time signature

    return f"{top_num}/{bottom_num}", top_num / bottom_num


def analyze_key_signature(pitches, key_signature="C"):
    # Insert logic to determine key signature

    return key_signature
