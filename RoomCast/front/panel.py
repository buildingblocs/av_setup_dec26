from PyQt6.QtCore import Qt,QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QLabel,
                            QPushButton,QLineEdit,QMessageBox,QFrame)
import sys
from settings import read_status
from control import service,launch_obs,obs_running,standby,audio_standby
from slides import standby_mode
from health import Health
import sonobus_sender as sono
from voice.widget import VoicePanel

class Panel(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('RoomCast • MediaMTX')
        self.setWindowIcon(QIcon.fromTheme('video-display'))
        self.setMinimumWidth(560)
        self.setStyleSheet("""
          QWidget { font-size: 14px; }
          QLabel#title { font-size: 24px; font-weight: 700; }
          QLabel#hint { font-size: 13px; }
          QLineEdit { font-family: monospace; padding: 7px; }
          QPushButton { padding: 7px 14px; }
          QPushButton#start:enabled { background: #126459; color: white; border: none; border-radius: 5px; font-weight: 600; }
          QPushButton#start:hover { background: #137869; }
        """)
        root=QVBoxLayout(self)
        root.setContentsMargins(24,22,24,22)
        root.setSpacing(12)
        def row():
            h=QHBoxLayout()
            root.addLayout(h)
            return h
        def button(parent,name,action):
            b=QPushButton(name)
            b.clicked.connect(action)
            parent.addWidget(b)
            return b
        head=row()
        self.state=QLabel()
        self.state.setObjectName('title')
        self.count=QLabel()
        head.addWidget(self.state)
        head.addStretch()
        head.addWidget(self.count)
        self.info=QLabel()
        self.info.setWordWrap(True)
        self.info.setMinimumHeight(42)
        root.addWidget(self.info)
        a=row()
        self.live=button(a,'Launch OBS and go live',lambda:self.run('live'))
        self.live.setObjectName('start')
        self.stop=button(a,'Stop server',lambda:self.run('stop'))
        self.start=button(a,'Start server',lambda:self.run('start'))
        audio=row()
        audio.addWidget(QLabel('SonoBus'))
        self.audio_state=QLabel()
        self.audio_state.setObjectName('hint')
        self.bus_check=button(audio,'Start SonoBus',lambda:self.run('soundcheck'))
        self.bus_check.setToolTip('Start the local group and video standby. Leave mic capture and OBS off.')
        audio.addStretch()
        audio.addWidget(self.audio_state)
        b=row()
        b.addWidget(QLabel('Dec Conf slide'))
        self.standby={}
        for key,label in [('auto','Automatic'),('on','Full slide'),('half','Halfslide'),('off','Live only')]:
            btn=button(b,label,lambda checked=False,key=key:self.run('slide-'+key))
            btn.setCheckable(True)
            self.standby[key]=btn
        sep=QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        root.addWidget(sep)
        self.voice=VoicePanel(self)
        root.addWidget(self.voice)
        divider=QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        root.addWidget(divider)
        root.addWidget(QLabel('<b>Receiver link</b>'))
        link=row()
        self.url=QLineEdit()
        self.url.setReadOnly(True)
        link.addWidget(self.url)
        self.copy=button(link,'Copy link',self.copylink)
        self.web=button(link,'Copy controller link',self.copyweb)
        self.web.setToolTip('Open the controls from another device on this LAN')
        self.hint=QLabel()
        self.hint.setObjectName('hint')
        self.hint.setWordWrap(True)
        root.addWidget(self.hint)
        self.route=QLabel()
        root.addWidget(self.route)
        self.route.setObjectName('hint')
        self.route.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.health=Health()
        self.network=QLabel()
        self.network.setObjectName('hint')
        root.addWidget(self.network)
        self.players=QLabel()
        self.players.setObjectName('hint')
        root.addWidget(self.players)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(750)
        self.refresh()

    def closeEvent(self,event):
        self.voice.stop_sample()
        super().closeEvent(event)

    def copyweb(self):
        host=read_status().get('ip')
        if host:
            QApplication.clipboard().setText(f'http://{host}:8891/')
            self.web.setText('Copied')
            QTimer.singleShot(1500,lambda:self.web.setText('Copy controller link'))

    def copylink(self):
        QApplication.clipboard().setText(self.url.text())
        self.copy.setText('Copied')
        QTimer.singleShot(1500,lambda:self.copy.setText('Copy link'))

    def run(self,action):
        try:
            if action in ['start','stop']: service(action)
            elif action=='soundcheck':
                self.voice.stop_sample()
                audio_standby()
            elif action.startswith('slide-'):standby(action.split('-')[1])
            else:
                self.voice.stop_sample()
                launch_obs()
        except Exception as e: QMessageBox.warning(self,'RoomCast',str(e))
        self.refresh()

    def refresh(self):
        s=read_status()
        state=s['state']
        online='ip' in s
        self.state.setText('OBS · Live' if state=='Live' else state)
        self.count.setText(('%d connected'%s['readers']) if online else '')
        self.start.setVisible(state=='Stopped')
        self.stop.setVisible(state!='Stopped')
        for mode,btn in self.standby.items():
            btn.setChecked(mode==standby_mode())
            btn.setEnabled(online)
        opened=obs_running()
        self.voice.update_context(opened or state=='Live')
        self.bus_check.setVisible(not opened and not sono.READY.exists() and state!='Live')
        if sono.receiving():
            self.audio_state.setText('Receive only' if sono.READY.exists() else 'Middle receiver idle')
            self.hint.setText('Middle hosts the mic. The Dell records it in OBS.\nKeep local sources and monitoring muted.')
        else:
            self.audio_state.setText('Stereo mix linked' if sono.READY.exists() else
                'Check SonoBus sender' if opened else 'Starts with OBS')
            self.hint.setText('Video only in the browser. Both receivers use SonoBus for sound.\nSelect each room’s PA output and keep microphone sending off.')
        self.live.setEnabled(not opened and state not in ('Live','Waiting for Ethernet'))
        self.stop.setEnabled(state!='Live')
        info={'Live':'OBS mixes HDMI audio and the USB mic and sends the sound to the AUX and the LAN. Stopping the stream leaves local monitoring on.',
              'Standby':'The video relay is on standby. Connect the receivers once the stereo mix is linked.',
              'Waiting for Ethernet':'Connect Ethernet on the 192.168.10.0/24 network. The relay will start automatically.',
              'Stopped':'Start SonoBus for a silent connection check, or launch OBS to send the live picture and sound.'}
        if sono.receiving():
            info['Live']='Video to both receivers. Check the Middle Mic - SonoBus meter in OBS to confirm sound.'
            info['Standby']='Waiting for OBS video. Middle is the SonoBus host.'
            info['Stopped']='Launch OBS to send video and receive the middle room microphone.'
        self.info.setText(info.get(state,'Starting the relay…'))
        url=f"http://{s['ip']}:8890/screen/" if online else ''
        if self.url.text()!=url: self.url.setText(url)
        self.copy.setEnabled(online)
        self.web.setEnabled(online)
        if sono.receiving():
            self.route.setText(f'Middle   {sono.MIDDLE}:10999  ·  Group   {sono.GROUP}')
        else:
            self.route.setText((f"Local server   {s['ip']}:10999" if online else "Wired LAN only")+'  ·  Group   '+sono.GROUP)
        link,players=self.health.update(s)
        self.network.setText(link)
        self.network.setVisible(bool(link))
        self.players.setText(players)
        self.players.setVisible(bool(players))
        self.adjustSize()

def launch():
    app=QApplication(sys.argv)
    app.setDesktopFileName('local.roomcast')
    app.setApplicationName('RoomCast')
    window=Panel()
    window.show()
    sys.exit(app.exec())
