import numpy as np


def data_to_notes(pitches, lengths, sample_rate, sliding_window_size):

    bpm = analyze_tempo(lengths, sample_rate)

    note_lengths = {
        "sixteenth": 1,
        "eighth": 2,
        "quarter": 4,
        "half": 8,
        "whole": 16
    }

    note_lengths = dict(sorted(note_lengths.items(), key=lambda item: item[1]))

    multiplier = (sample_rate * 60) / (bpm * 4 * sliding_window_size)  # Cos 1 is a sixteenth, also we skip a lot cos of the sliding window

    for name, duration in list(note_lengths.items()):
        note_lengths[name] = duration * multiplier

    n_lengths = []
    n_pitches = []
    n_accents = []
    n_legato = [] # Backwards: If Element is True, its legato with the note before

    tolerance = 10
    sorted_lengths = list(note_lengths.values())
    added_length = 0

    print(note_lengths)
    print(25 * "-")


    time_signature, signature_length = analyze_time_signature(lengths)
    signature_length *= note_lengths["whole"]

    remaining_length = signature_length


    for pitch, length in zip(pitches, lengths):
        accumulated_length = 0
        total_length = length + added_length + tolerance
        print("Total length:", total_length, "Pitch:", pitch, "Remaining Length:", remaining_length)

        while accumulated_length <= total_length:
            max_chunk = min(total_length - accumulated_length, remaining_length)
            if pitch == "C5":
                print(max_chunk)
            
            index = np.searchsorted(sorted_lengths, max_chunk, side='right')

            n_lengths.append(list(note_lengths.keys())[index - 1])
            n_pitches.append(pitch)
            n_accents.append(None) #Placeholder for now, will prolly move this elsewhere
            n_legato.append(accumulated_length != 0)

            accumulated_length += list(note_lengths.values())[index - 1]
            remaining_length -= list(note_lengths.values())[index - 1]

            remaining_temp = remaining_length
            if remaining_length <= note_lengths["sixteenth"]:
                remaining_length = signature_length

        accumulated_length -= list(note_lengths.values())[index - 1]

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

    pickup = note_lengths["eighth"]

    return zip(n_lengths, n_pitches, n_accents, n_legato), time_signature, pickup


def analyze_tempo(lengths, sample_rate):
    # Insert logic to determine tempo

    return 80 #189 for "Alle meine Entchen", 80 for "Careless Whisper"


def analyze_time_signature(lengths):
    # Insert logic to determine time signature

    top_num = 4
    bottom_num = 4

    return f"{top_num}/{bottom_num}", top_num / bottom_num
