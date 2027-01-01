import math
from PySide6.QtCore import Qt, QTimer, QPointF
from PySide6.QtGui import QColor, QPainter, QPen, QRadialGradient, QPixmap, QIcon
from PySide6.QtWidgets import QApplication, QWidget

def tray_icon():
    pix=QPixmap(64,64)
    pix.fill(Qt.GlobalColor.transparent)
    p=QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#191020"))
    p.setPen(QPen(QColor("#c795ff"),3))
    p.drawEllipse(4,4,56,56)
    p.setPen(QColor("#e5c7ff"))
    f=p.font()
    f.setBold(True)
    f.setPixelSize(32)
    p.setFont(f)
    p.drawText(pix.rect(),Qt.AlignmentFlag.AlignCenter,"E")
    p.end()
    return QIcon(pix)

class VoiceIndicator(QWidget):
    def __init__(self):
        flags=(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
               Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        super().__init__(None,flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(180,185)
        self.level=self.target=self.phase=0.0
        self.caption="Слушаю"
        self.timer=QTimer(self)
        self.timer.setInterval(30)
        self.timer.timeout.connect(self.animate)
    def set_level(self,level):
        self.target=max(0.0,min(1.0,float(level)*12))
    def present(self,caption):
        self.caption=caption
        screen=QApplication.primaryScreen()
        if screen:
            r=screen.availableGeometry()
            self.move(r.right()-self.width()-15,r.bottom()-self.height()-15)
        self.show()
        self.timer.start()
        self.update()
    def dismiss(self):
        self.timer.stop()
        self.level=self.target=0.0
        self.hide()
    def animate(self):
        self.phase+=0.11
        self.level+=(self.target-self.level)*0.32
        self.target*=0.88
        self.update()
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c=QPointF(90,78)
        radius=52+self.level*6
        glow=QRadialGradient(c,74)
        glow.setColorAt(0,QColor(153,77,228,155))
        glow.setColorAt(0.65,QColor(111,53,177,95))
        glow.setColorAt(1,QColor(100,40,170,0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(c,74,74)
        p.setBrush(QColor(21,13,30,230))
        p.setPen(QPen(QColor("#c99bff"),2))
        p.drawEllipse(c,radius,radius)
        for i in range(64):
            angle=i*math.tau/64
            length=2+(math.sin(angle*5+self.phase*2)+1)/2*(3+15*self.level)
            a=radius-5
            p.setPen(QPen(QColor(197,149,255,190),2))
            p.drawLine(QPointF(90+math.cos(angle)*a,78+math.sin(angle)*a),
                       QPointF(90+math.cos(angle)*(a-length),78+math.sin(angle)*(a-length)))
        p.setPen(QColor("#ead7ff"))
        f=p.font()
        f.setBold(True)
        f.setPixelSize(15)
        p.setFont(f)
        p.drawText(0,64,180,28,Qt.AlignmentFlag.AlignCenter,"Eidos")
        f.setBold(False)
        f.setPixelSize(13)
        p.setFont(f)
        p.drawText(0,151,180,25,Qt.AlignmentFlag.AlignCenter,self.caption)
        p.end()
