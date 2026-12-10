# Tuned to some Razer mic set at 50% Sensitivity, recorded with the Microsoft Recorder app

import json
import sys
import os
import time
from PySide6.QtWidgets import QWidget, QApplication, QVBoxLayout, QLabel, QPushButton, QMainWindow, QHBoxLayout
from PySide6.QtWebEngineWidgets import QWebEngineView 
from PySide6.QtCore import QUrl
from PySide6.QtWebEngineCore import QWebEngineSettings

from audio_analysis import analyze_audio_file
from note_transcription import data_to_notes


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
        self.setLayout(layout)

        self.browser = QWebEngineView()
        current_dir = os.path.dirname(os.path.abspath(__file__))
        html_file_path = os.path.join(current_dir, "audio_waveform_graph.html")

        self.browser.setUrl(QUrl.fromLocalFile(html_file_path))

        layout.addWidget(self.browser)
        layout.addWidget(button)

        central_widget.setLayout(layout)
        self.setCentralWidget(central_widget)

        button.clicked.connect(self.analyze_audio)

    def analyze_audio(self):
        start_time = time.perf_counter()

        current_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(current_dir)
        audio_file = os.path.join(project_root, "Recordings", "Careless Whisper 80bpm.wav") # Change this to the path of your audio file

        waveform_data, structured_pitches, structured_lengths, sample_rate, sliding_window_size = analyze_audio_file(audio_file)
        sampled_data_t, sampled_envelope, scaled_peak_indices, freqs_list_t, amps_list_t = waveform_data

        json_array = json.dumps(sampled_data_t)
        env_json = json.dumps(sampled_envelope)
        peaks_json = json.dumps(scaled_peak_indices)
        freqs_json = json.dumps(freqs_list_t)
        amps_json = json.dumps(amps_list_t)

        # Push all 5 arrays to the JS frontend
        js_code = f"updateWaveform({json_array}, {env_json}, {peaks_json}, {freqs_json}, {amps_json})"
        self.browser.page().runJavaScript(js_code)

        # Ensure we keep the second window alive
        self.notes_window = None 
        
        notes_zip, time_signature, pickup = data_to_notes(structured_pitches, structured_lengths, sample_rate, sliding_window_size)
        notes_list = list(notes_zip)
        
        notes_data = [{"length": l, "pitch": p, "legato": leg} for l, p, _, leg in notes_list]
        
        master_payload = {
            "notes": notes_data,
            "time_signature": time_signature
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
