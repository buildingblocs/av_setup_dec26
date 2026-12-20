"""Voice preset controls in the RoomCast panel. Previews play the synthetic sample, not the mic."""
import json
import subprocess

from PyQt6.QtGui import QFontMetrics
from PyQt6.QtCore import QProcess, QTimer, Qt
from PyQt6.QtWidgets import (
    QButtonGroup, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget
)
from . import DEFAULT, NAMES, exchange, preview


def desktop_silent():
    """Only check the selected output when the user requests a sample."""
    try:
        name = subprocess.check_output(["pactl", "get-default-sink"], text=True, timeout=.4).strip()
        sinks = json.loads(subprocess.check_output(["pactl", "-f", "json", "list", "sinks"], timeout=.4))
        for sink in sinks:
            if sink["name"] == name:
                return sink["mute"] or not any(ch["value"] for ch in sink["volume"].values())
    except (OSError, subprocess.SubprocessError, KeyError, ValueError):
        pass
    return False


class VoicePanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.offline = True
        self.obs_open = False
        self.mode, self.amount = DEFAULT
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        header = QHBoxLayout()
        header.addWidget(QLabel("<b>Voice modulator</b>"))
        header.addStretch()
        self.status = QLabel()
        self.status.setObjectName("hint")
        header.addWidget(self.status)
        layout.addLayout(header)
        presets = QGridLayout()
        presets.setSpacing(5)
        self.buttons = QButtonGroup(self)
        self.buttons.setExclusive(True)
        tips = ("Return to your normal voice", "Lower the pitch", "Raise the pitch",
                "Metallic ring modulation", "Wobbly space voice", "Narrow radio sound",
                "Cartman-style impression with a sharp, nasal pitch lift",
                "Homer-style impression with rounded vowels and animated pitch",
                "Peter-style impression with a reedy voice and punchy syllables",
                "Kermit-style raised vowels and soft quaver",
                "Vader-style low pitch and a metallic mask sound",
                "Punchy stadium announcer with no added echo",
                "Warm, close nature documentary narration")
        for i, name in enumerate(NAMES):
            btn = QPushButton(name, self)
            btn.ensurePolished()
            font = btn.font()
            font.setBold(True)
            btn.setMinimumWidth(QFontMetrics(font).horizontalAdvance(name) + 26)
            btn.setCheckable(True)
            btn.setToolTip(tips[i])
            btn.setObjectName("natural" if not i else "effect")
            self.buttons.addButton(btn, i)
            if i < 9:
                presets.addWidget(btn, i // 3, 2 * (i % 3), 1, 2)
            else:
                presets.addWidget(btn, 3 + (i-9) // 2, 3 * ((i-9) % 2), 1, 3)
        for column in range(6):
            presets.setColumnStretch(column, 1)
        self.buttons.idClicked.connect(self.select)
        layout.addLayout(presets)
        self.setStyleSheet("""
            QPushButton#natural, QPushButton#effect { padding: 7px 9px; }
            QPushButton#effect:checked { background: #6944ac; color: white;
                border: 1px solid #805ec1; border-radius: 5px; font-weight: 600; }
            QPushButton#natural:checked { background: #126459; color: white;
                border: 1px solid #218474; border-radius: 5px; font-weight: 600; }
        """)
        controls = QHBoxLayout()
        label = QLabel("Strength")
        controls.addWidget(label)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(1, 100)
        self.slider.setAccessibleName("Voice effect strength")
        self.slider.setValue(self.amount)
        self.slider.valueChanged.connect(self.adjust)
        label.setBuddy(self.slider)
        controls.addWidget(self.slider, 1)
        self.value = QLabel()
        self.value.setMinimumWidth(45)
        controls.addWidget(self.value)
        self.play = QPushButton("Play sample")
        self.play.setToolTip("Hear a synthetic voice on this PC without using the mic")
        self.play.setMinimumWidth(124)
        controls.addWidget(self.play)
        self.play.clicked.connect(self.toggle_sample)
        self.scope = QLabel("USB mic only")
        self.scope.setObjectName("hint")
        controls.addWidget(self.scope)
        layout.addLayout(controls)
        self.player = QProcess(self)
        self.player.finished.connect(self.finished)
        self.player.errorOccurred.connect(self.failed)
        self.stopping = False
        self.error = ""
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.sync)
        self.timer.start(200)
        self.sync()

    def update_context(self, obs_open):
        self.obs_open = obs_open
        self.sync()

    def sync(self, change=None):
        try:
            state = exchange(change)
        except OSError:
            state = None
            self.obs_open = True
        offline = not self.obs_open and state is None
        if offline != self.offline:
            self.stop_sample()
            self.mode, self.amount = DEFAULT
            self.offline = offline
            self.error = ""
        if offline:
            message = self.error or "Sample only · OBS starts on Normal"
        elif state is None:
            self.mode, self.amount = DEFAULT
            message = "Waiting for the RoomCast mic filter"
        else:
            self.mode, self.amount = state.mode, state.strength
            if not state.receiving:
                message = "No mic audio · Check the input and filter"
            elif state.pending:
                message = "Switching voice…"
            elif state.effect_count < len(NAMES):
                message = "New voices available next time OBS opens"
            else:
                message = "All rooms and recording"
        self.status.setText(message)
        ready = offline or (state is not None and state.receiving)
        for i in range(len(NAMES)):
            supported = state is None or i < state.effect_count
            self.buttons.button(i).setEnabled((ready and supported) or (i == 0 and state is not None))
        self.buttons.button(self.mode).setChecked(True)
        self.slider.setEnabled(ready and bool(self.mode))
        self.slider.blockSignals(True)
        self.slider.setValue(self.amount)
        self.slider.blockSignals(False)
        self.value.setText(f"{self.amount}%" if self.mode else "Off")
        self.play.setVisible(offline)
        self.scope.setVisible(not offline)

    def select(self, mode):
        self.stop_sample()
        self.error = ""
        self.change(mode, self.amount)

    def adjust(self, value):
        self.stop_sample()
        self.change(self.mode, value)

    def change(self, mode, amount):
        # Never transfer an offline choice into a newly started OBS session.
        if self.offline:
            self.mode, self.amount = mode, amount
            self.sync()
        else:
            self.sync((mode, amount))

    def toggle_sample(self):
        if self.player.state() != QProcess.ProcessState.NotRunning:
            self.stop_sample()
            return
        self.error = ""
        self.stopping = False
        self.sync()
        if not self.offline:
            return
        if desktop_silent():
            self.error = "PC volume is off · Raise it to hear the sample"
            self.status.setText(self.error)
            return
        try:
            pcm = preview(self.mode, self.amount)
        except OSError:
            self.failed()
            return
        self.play.setText("Stop sample")
        self.player.start("paplay", ["--raw", "--format=float32le", "--rate=48000",
                           "--channels=1", "--client-name=RoomCast", "--stream-name=Voice sample"])
        self.player.write(pcm)
        self.player.closeWriteChannel()

    def stop_sample(self):
        if self.player.state() != QProcess.ProcessState.NotRunning:
            self.stopping = True
            self.player.kill()
            self.player.waitForFinished(250)

    def finished(self, code, _status):
        self.play.setText("Play sample")
        if code and not self.stopping:
            self.failed()

    def failed(self, *_):
        self.play.setText("Play sample")
        if not self.stopping:
            self.error = "Check this PC’s audio output"
            self.status.setText(self.error)
