# Tuned to some Razer mic set at 50% Sensitivity, recorded with the Microsoft Recorder app

import json
import sys
import os
import time
from PySide6.QtWidgets import (
    QWidget, QApplication, QVBoxLayout, QLabel, QPushButton, QMainWindow,
    QHBoxLayout, QTabWidget, QFormLayout, QSpinBox, QDoubleSpinBox,
    QCheckBox, QComboBox, QGroupBox
)
from PySide6.QtWebEngineWidgets import QWebEngineView 
from PySide6.QtCore import QUrl
from PySide6.QtWebEngineCore import QWebEngineSettings

from audio_analysis import analyze_audio_file
from note_transcription import data_to_notes, analyze_tempo


class NotesWindow(QMainWindow):
    def __init__(self, notes_json):
        super().__init__()
        self.setWindowTitle("Visual Sheet Music")
        self.setGeometry(150, 150, 1100, 450)

        self.browser = QWebEngineView()
        
        self.browser.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        
        current_dir = os.path.dirname(os.path.abspath(__file__))
        html_file_path = os.path.join(current_dir, "notes_visualizer.html")
        
        self.notes_json = notes_json
        
        self.browser.loadFinished.connect(self.on_load_finished)
        self.browser.setUrl(QUrl.fromLocalFile(html_file_path))
        
        self.setCentralWidget(self.browser)

    def on_load_finished(self):
        js_code = f"renderNotes({self.notes_json})"
        self.browser.page().runJavaScript(js_code)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Sax Score")
        self.setGeometry(100, 100, 970, 600)

        layout = QVBoxLayout()
        label = QLabel("Welcome to Sax Score!")
        central_widget = QWidget()
        button = QPushButton("Analyze Audio")
        layout.addWidget(label)

        self.tabs = QTabWidget()

        self.browser = QWebEngineView()
        current_dir = os.path.dirname(os.path.abspath(__file__))
        html_file_path = os.path.join(current_dir, "audio_waveform_graph.html")
        self.browser.setUrl(QUrl.fromLocalFile(html_file_path))

        self.tabs.addTab(self.browser, "Analyzer")
        self.tabs.addTab(self.create_settings_tab(), "Settings")

        layout.addWidget(self.tabs)
        layout.addWidget(button)

        central_widget.setLayout(layout)
        self.setCentralWidget(central_widget)

        self.notes_window = None
        button.clicked.connect(self.analyze_audio)

    def create_settings_tab(self):
        settings_widget = QWidget()
        main_layout = QVBoxLayout()
        columns_layout = QHBoxLayout()

        # --- Left Group: Transcription & Rhythm ---
        rhythm_group = QGroupBox("Transcription & Rhythm")
        rhythm_form = QFormLayout()

        self.file_combo = QComboBox()
        current_dir = os.path.dirname(os.path.abspath(__file__))
        recordings_dir = os.path.join(os.path.dirname(current_dir), "Recordings")
        if os.path.isdir(recordings_dir):
            wav_files = sorted(f for f in os.listdir(recordings_dir) if f.lower().endswith(".wav"))
            self.file_combo.addItems(wav_files)
        default_idx = self.file_combo.findText("Careless Whisper 80bpm.wav")
        if default_idx >= 0:
            self.file_combo.setCurrentIndex(default_idx)
        rhythm_form.addRow("Recording File:", self.file_combo)
        self.file_combo.currentIndexChanged.connect(self.reset_auto_labels)

        self.bpm_spin = QSpinBox()
        self.bpm_spin.setRange(19, 400)
        self.bpm_spin.setSpecialValueText("Auto")
        rhythm_form.addRow("BPM:", self.bpm_spin)

        time_sig_widget = QWidget()
        time_sig_layout = QHBoxLayout(time_sig_widget)
        time_sig_layout.setContentsMargins(0, 0, 0, 0)
        self.time_sig_top_spin = QSpinBox()
        self.time_sig_top_spin.setRange(1, 16)
        self.time_sig_bottom_combo = QComboBox()
        self.time_sig_bottom_combo.addItems(["2", "4", "8", "16"])
        time_sig_layout.addWidget(self.time_sig_top_spin)
        time_sig_layout.addWidget(QLabel("/"))
        time_sig_layout.addWidget(self.time_sig_bottom_combo)
        rhythm_form.addRow("Time Signature:", time_sig_widget)

        self.key_sig_combo = QComboBox()
        key_signatures = [
            ("Auto", "Auto"),
            ("C / Am (0)", "C"),
            ("G / Em (1#)", "G"),
            ("D / Hm (2#)", "D"),
            ("A / F#m (3#)", "A"),
            ("E / C#m (4#)", "E"),
            ("H / G#m (5#)", "H"),
            ("F# / D#m (6#)", "F#"),
            ("C# / A#m (7#)", "C#"),
            ("F / Dm (1b)", "F"),
            ("B / Gm (2b)", "B"),
            ("Eb / Cm (3b)", "Eb"),
            ("Ab / Fm (4b)", "Ab"),
            ("Db / Bm (5b)", "Db"),
            ("Gb / Ebm (6b)", "Gb"),
            ("Cb / Abm (7b)", "Cb"),
        ]
        for label, abc_key in key_signatures:
            self.key_sig_combo.addItem(label, abc_key)
        rhythm_form.addRow("Key Signature:", self.key_sig_combo)

        self.pickup_combo = QComboBox()
        self.pickup_combo.addItems([
            "none", "sixteenth", "eighth", "dotted eighth",
            "quarter", "dotted quarter", "half"
        ])
        rhythm_form.addRow("Pickup Length:", self.pickup_combo)

        self.sixteenths_check = QCheckBox("Enable 16th notes")
        rhythm_form.addRow("Sixteenths:", self.sixteenths_check)

        self.dotted_check = QCheckBox("Enable dotted notes")
        rhythm_form.addRow("Dotted Notes:", self.dotted_check)

        self.tolerance_spin = QSpinBox()
        self.tolerance_spin.setRange(-1, 100)
        self.tolerance_spin.setSpecialValueText("Auto")
        rhythm_form.addRow("Length Tolerance:", self.tolerance_spin)

        rhythm_group.setLayout(rhythm_form)

        # --- Right Group: Audio Analysis ---
        audio_group = QGroupBox("Audio Analysis")
        audio_form = QFormLayout()

        self.volume_threshold_spin = QSpinBox()
        self.volume_threshold_spin.setRange(-50, 10000)
        self.volume_threshold_spin.setSingleStep(50)
        self.volume_threshold_spin.setSpecialValueText("Auto")
        audio_form.addRow("Volume Threshold:", self.volume_threshold_spin)

        self.min_length_spin = QSpinBox()
        self.min_length_spin.setRange(1, 100)
        audio_form.addRow("Min Note Length (segments):", self.min_length_spin)

        self.peak_distance_spin = QSpinBox()
        self.peak_distance_spin.setRange(500, 30000)
        self.peak_distance_spin.setSingleStep(100)
        audio_form.addRow("Attack Peak Distance (samples):", self.peak_distance_spin)

        self.min_split_samples_spin = QSpinBox()
        self.min_split_samples_spin.setRange(500, 30000)
        self.min_split_samples_spin.setSingleStep(500)
        audio_form.addRow("Min Split Samples:", self.min_split_samples_spin)

        self.prominence_factor_spin = QDoubleSpinBox()
        self.prominence_factor_spin.setDecimals(3)
        self.prominence_factor_spin.setRange(-0.005, 0.5)
        self.prominence_factor_spin.setSingleStep(0.005)
        self.prominence_factor_spin.setSpecialValueText("Auto")
        audio_form.addRow("Prominence Factor:", self.prominence_factor_spin)

        self.min_prominence_spin = QSpinBox()
        self.min_prominence_spin.setRange(-25, 5000)
        self.min_prominence_spin.setSingleStep(25)
        self.min_prominence_spin.setSpecialValueText("Auto")
        audio_form.addRow("Min Prominence:", self.min_prominence_spin)

        self.fft_peak_ratio_spin = QDoubleSpinBox()
        self.fft_peak_ratio_spin.setDecimals(2)
        self.fft_peak_ratio_spin.setRange(0.01, 1.0)
        self.fft_peak_ratio_spin.setSingleStep(0.01)
        audio_form.addRow("FFT Peak Ratio:", self.fft_peak_ratio_spin)

        self.sliding_window_combo = QComboBox()
        self.sliding_window_combo.addItems(["64", "128", "256", "512", "1024"])
        audio_form.addRow("Sliding Window Size:", self.sliding_window_combo)

        audio_group.setLayout(audio_form)

        columns_layout.addWidget(rhythm_group)
        columns_layout.addWidget(audio_group)
        main_layout.addLayout(columns_layout)

        reset_button = QPushButton("Reset to Defaults")
        reset_button.clicked.connect(self.reset_settings)
        main_layout.addWidget(reset_button)

        settings_widget.setLayout(main_layout)
        self.reset_settings()
        return settings_widget

    def reset_settings(self):
        self.bpm_spin.setValue(-1)
        self.time_sig_top_spin.setValue(4)
        self.time_sig_bottom_combo.setCurrentText("4")
        self.key_sig_combo.setCurrentIndex(0)
        self.pickup_combo.setCurrentText("eighth")
        self.sixteenths_check.setChecked(True)
        self.dotted_check.setChecked(False)
        self.tolerance_spin.setValue(-1)

        self.volume_threshold_spin.setValue(-50)
        self.min_length_spin.setValue(10)
        self.peak_distance_spin.setValue(5604)
        self.min_split_samples_spin.setValue(7000)
        self.prominence_factor_spin.setValue(-0.005)
        self.min_prominence_spin.setValue(-25)
        self.fft_peak_ratio_spin.setValue(0.15)
        self.sliding_window_combo.setCurrentText("256")
        self.reset_auto_labels()

    def reset_auto_labels(self):
        for spin in (
            self.bpm_spin,
            self.tolerance_spin,
            self.volume_threshold_spin,
            self.prominence_factor_spin,
            self.min_prominence_spin,
        ):
            spin.setSpecialValueText("Auto")
        self.key_sig_combo.setItemText(0, "Auto")

    def update_auto_labels(self, settings):
        auto_fields = [
            (self.bpm_spin, "bpm", ".0f"),
            (self.tolerance_spin, "tolerance", ".1f"),
            (self.volume_threshold_spin, "volume_threshold", ".0f"),
            (self.prominence_factor_spin, "prominence_factor", ".3f"),
            (self.min_prominence_spin, "min_prominence", ".0f"),
        ]
        for spin, key, fmt in auto_fields:
            if spin.value() == spin.minimum() and key in settings:
                spin.setSpecialValueText(f"Auto ({settings[key]:{fmt}})")
            else:
                spin.setSpecialValueText("Auto")
                
        if self.key_sig_combo.currentData() == "Auto" and "key_signature" in settings:
            self.key_sig_combo.setItemText(0, f"Auto ({settings['key_signature']})")
        else:
            self.key_sig_combo.setItemText(0, "Auto")

    def get_settings(self):
        return {
            "bpm": self.bpm_spin.value(),
            "time_sig_top": self.time_sig_top_spin.value(),
            "time_sig_bottom": int(self.time_sig_bottom_combo.currentText()),
            "key_signature": self.key_sig_combo.currentData(),
            "pickup_length": self.pickup_combo.currentText(),
            "enable_sixteenths": self.sixteenths_check.isChecked(),
            "enable_dotted": self.dotted_check.isChecked(),
            "tolerance": self.tolerance_spin.value(),
            "volume_threshold": self.volume_threshold_spin.value(),
            "min_length": self.min_length_spin.value(),
            "peak_distance": self.peak_distance_spin.value(),
            "min_split_samples": self.min_split_samples_spin.value(),
            "prominence_factor": self.prominence_factor_spin.value(),
            "min_prominence": self.min_prominence_spin.value(),
            "fft_peak_ratio": self.fft_peak_ratio_spin.value(),
            "sliding_window_size": int(self.sliding_window_combo.currentText()),
        }

    def analyze_audio(self):
        start_time = time.perf_counter()

        settings = self.get_settings()

        current_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(current_dir)
        selected_file = self.file_combo.currentText() or "Careless Whisper 80bpm.wav"
        audio_file = os.path.join(project_root, "Recordings", selected_file)

        waveform_data, structured_pitches, structured_lengths, sample_rate, sliding_window_size, structured_db = analyze_audio_file(audio_file, settings)
        sampled_data_t, sampled_envelope, scaled_peak_indices, freqs_list_t, amps_list_t = waveform_data


        json_array = json.dumps(sampled_data_t)
        env_json = json.dumps(sampled_envelope)
        peaks_json = json.dumps(scaled_peak_indices)
        freqs_json = json.dumps(freqs_list_t)
        amps_json = json.dumps(amps_list_t)

        # Push all 5 arrays to the JS frontend
        js_code = f"updateWaveform({json_array}, {env_json}, {peaks_json}, {freqs_json}, {amps_json})"
        self.browser.page().runJavaScript(js_code)

        # Close previous sheet music window if still open
        if self.notes_window is not None:
            self.notes_window.close()
        self.notes_window = None 
        
        notes_zip, time_signature, key_signature, pickup = data_to_notes(structured_pitches, structured_lengths, structured_db, sample_rate, sliding_window_size, settings)
        notes_list = list(notes_zip)
        self.update_auto_labels(settings)
        
        notes_data = [
            {"length": l, "pitch": p, "legato": leg, "dynamic": dyn}
            for l, p, _, leg, dyn in notes_list
        ]
        
        master_payload = {
            "notes": notes_data,
            "time_signature": time_signature,
            "key_signature": key_signature,
            "pickup": pickup
        }
        
        notes_json = json.dumps(master_payload)
 
        self.notes_window = NotesWindow(notes_json)
        self.notes_window.show()

        end_time = time.perf_counter()
        elapsed_time = end_time - start_time
        print(f"Completed in {elapsed_time:.3f} seconds")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()  
    window.show()
    sys.exit(app.exec())
