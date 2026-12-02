import sys
from pathlib import Path
import sounddevice as sd
from PySide6.QtWidgets import *
DARK="QMainWindow,QWidget{background:#151a21;color:#e7edf5;font-family:'Segoe UI'} QFrame#side{background:#10151b} QPushButton{background:#27313d;color:#e7edf5;border:1px solid #3a4655;border-radius:7px;padding:8px} QComboBox,QSpinBox{background:#202a35;color:#e7edf5;padding:6px} QTableWidget{background:#1b232d} QHeaderView::section{background:#293543;padding:7px}"
LIGHT="QMainWindow,QWidget{background:#f3f6fa;color:#202a35;font-family:'Segoe UI'} QFrame#side{background:#e8edf4} QPushButton{background:white;color:#253344;border:1px solid #cbd5e1;border-radius:7px;padding:8px} QComboBox,QSpinBox{background:white;color:#202a35;padding:6px} QTableWidget{background:white} QHeaderView::section{background:#e7edf4;padding:7px}"
class Window(QMainWindow):
 def __init__(self):
  super().__init__(); self.setWindowTitle("AwaveSQ — Automotive Audio Tuning"); self.resize(1180,760); self.dark=True
  root=QWidget(); outer=QHBoxLayout(root); side=QFrame(); side.setObjectName("side"); side.setFixedWidth(205); sl=QVBoxLayout(side)
  brand=QLabel("AwaveSQ"); brand.setStyleSheet("font-size:22pt;font-weight:700"); sl.addWidget(brand); sl.addWidget(QLabel("Automotive audio tuning"))
  lang=QComboBox(); lang.addItems(["Русский","English"]); sl.addWidget(lang); theme=QComboBox(); theme.addItems(["Тёмная / Dark","Светлая / Light"]); theme.currentIndexChanged.connect(self.set_theme); sl.addWidget(theme); sl.addStretch(); sl.addWidget(QLabel("Beta 0.5.1")); outer.addWidget(side)
  self.tabs=QTabWidget(); outer.addWidget(self.tabs,1); self.setCentralWidget(root)
  self.measure_tab(); self.mic_tab(); self.eq_tab(); self.phase_tab(); self.project_tab()
  self.setStatusBar(QStatusBar()); self.statusBar().showMessage("Визуальная бета: измерительный движок и расчёт AutoEQ ещё не интегрированы."); self.setStyleSheet(DARK)
 def addtab(self,title,widget): self.tabs.addTab(widget,title)
 def measure_tab(self):
  w=QWidget(); l=QVBoxLayout(w); l.addWidget(QLabel("Измерения / Measurements")); l.addWidget(QLabel("График появится после подключения измерительного движка."))
  self.device=QComboBox(); b=QPushButton("Обновить устройства / Refresh"); b.clicked.connect(self.refresh); l.addWidget(self.device); l.addWidget(b); self.addtab("Измерения",w); self.refresh()
 def mic_tab(self):
  w=QWidget(); l=QVBoxLayout(w); f=QFormLayout(); self.mic=QComboBox(); self.rate=QComboBox(); self.rate.addItems(["44100","48000","96000"]); self.channel=QComboBox(); self.channel.addItems(["1","2"]); self.orientation=QComboBox(); self.orientation.addItems(["0°","90°"])
  f.addRow("USB-микрофон / Input",self.mic); f.addRow("Sample rate",self.rate); f.addRow("Channel",self.channel); f.addRow("Orientation",self.orientation); l.addLayout(f)
  b=QPushButton("Загрузить калибровку / Load calibration"); b.clicked.connect(self.load_cal); l.addWidget(b); self.cal=QLabel("Калибровка не загружена / No calibration loaded"); l.addWidget(self.cal)
  t=QPushButton("Тест входа / Test input"); t.clicked.connect(lambda: QMessageBox.information(self,"AwaveSQ","Пока проверяется только обнаружение устройства. Запись сигнала будет реализована позже.")); l.addWidget(t); l.addStretch(); self.addtab("Микрофон",w)
 def eq_tab(self):
  w=QWidget(); l=QVBoxLayout(w); f=QFormLayout(); self.count=QSpinBox(); self.count.setRange(1,31); self.count.setValue(31); self.low=QSpinBox(); self.low.setRange(10,20000); self.low.setValue(400); self.high=QSpinBox(); self.high.setRange(100,30000); self.high.setValue(20000)
  f.addRow("Количество PEQ / PEQ count",self.count); f.addRow("Нижняя частота Hz",self.low); f.addRow("Верхняя частота Hz",self.high); l.addLayout(f); l.addWidget(QLabel("Алгоритм AutoEQ пока не подключён — параметры не являются результатом расчёта.")); self.addtab("AutoEQ",w)
  p=QWidget(); pl=QVBoxLayout(p); self.peq=QTableWidget(31,4); self.peq.setHorizontalHeaderLabels(["№","Frequency (Hz)","Gain (dB)","Q"])
  for r in range(31):
   self.peq.setItem(r,0,QTableWidgetItem(str(r+1)))
   for c in range(1,4): self.peq.setItem(r,c,QTableWidgetItem("0"))
  pl.addWidget(self.peq); self.addtab("PEQ",p)
 def phase_tab(self):
  w=QWidget(); l=QVBoxLayout(w); l.addWidget(QLabel("Фаза и задержки / Phase & delays")); l.addWidget(QLabel("Фазовый анализ и временное сведение запланированы, но ещё не реализованы.")); self.addtab("Фаза",w)
 def project_tab(self):
  w=QWidget(); l=QVBoxLayout(w); l.addWidget(QLabel("Проект / Project")); l.addWidget(QLabel("Сохранение проекта и экспорт DSP будут добавлены после реализации формата проекта.")); self.addtab("Проект",w)
 def refresh(self):
  try:
   self.device.clear(); self.mic.clear()
   for i,d in enumerate(sd.query_devices()):
    if d["max_input_channels"]>0: self.device.addItem(f'{i}: {d["name"]}',i); self.mic.addItem(f'{i}: {d["name"]}',i)
  except Exception as e: self.statusBar().showMessage("Ошибка списка аудиоустройств: "+str(e))
 def load_cal(self):
  p,_=QFileDialog.getOpenFileName(self,"Calibration file","","Text/CSV (*.txt *.csv *.frd);;All files (*.*)")
  if p: self.cal.setText(Path(p).name+" (файл выбран; коррекция ещё не применяется)")
 def set_theme(self,i): self.dark=(i==0); self.setStyleSheet(DARK if self.dark else LIGHT)
if __name__=="__main__":
 app=QApplication(sys.argv); win=Window(); win.show(); sys.exit(app.exec())
