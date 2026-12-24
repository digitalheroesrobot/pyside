"""Reusable, project-independent HUD widgets."""
import math
import numpy as np
import pyqtgraph.opengl as gl
from PySide6.QtCore import Qt
from PySide6.QtGui import QVector3D
from PySide6.QtWidgets import QFrame, QLabel, QProgressBar, QPushButton, QVBoxLayout, QHBoxLayout


class HudButton(QPushButton):
    """Reusable action button. variant: default, primary, or danger."""
    def __init__(self, text, variant="default", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName({"primary":"PrimaryButton","danger":"DangerButton"}.get(variant, ""))


class StatusPill(QLabel):
    """Reusable compact connection/health indicator."""
    COLORS = {"online":("#123b38","#55e5d5"),"warning":("#40351c","#f1c76b"),
              "offline":("#3e2028","#f17d8d"),"neutral":("#1b2a35","#a8bfcc")}
    def __init__(self, text, state="neutral", parent=None):
        super().__init__(text.upper(), parent)
        self.set_state(state)
    def set_state(self, state):
        bg, fg = self.COLORS.get(state, self.COLORS["neutral"])
        self.setStyleSheet(f"QLabel{{background:{bg};color:{fg};border:1px solid {fg};border-radius:9px;padding:4px 9px;font-size:9px;font-weight:700;}}")


class TelemetryCard(QFrame):
    """Reusable metric card with optional progress bar."""
    def __init__(self, title, value="--", unit="", parent=None):
        super().__init__(parent)
        self.setObjectName("Panel")
        box = QVBoxLayout(self); box.setContentsMargins(12,10,12,10); box.setSpacing(4)
        name = QLabel(title.upper()); name.setObjectName("Eyebrow"); box.addWidget(name)
        row = QHBoxLayout()
        self.value_label = QLabel(str(value)); self.value_label.setObjectName("MetricValue")
        self.unit_label = QLabel(unit); self.unit_label.setObjectName("MetricUnit")
        row.addWidget(self.value_label); row.addWidget(self.unit_label); row.addStretch(1)
        box.addLayout(row)
        self.progress = QProgressBar(); self.progress.setRange(0,100); self.progress.setTextVisible(False); self.progress.hide()
        box.addWidget(self.progress)
    def set_value(self, value, unit=None):
        self.value_label.setText(str(value))
        if unit is not None: self.unit_label.setText(unit)
    def set_progress(self, value):
        self.progress.setValue(max(0,min(100,int(value)))); self.progress.show()


def _box(center, size):
    c=np.asarray(center,float); s=np.asarray(size,float)/2
    v=np.array([c+[-s[0],-s[1],-s[2]],c+[s[0],-s[1],-s[2]],c+[s[0],s[1],-s[2]],c+[-s[0],s[1],-s[2]],c+[-s[0],-s[1],s[2]],c+[s[0],-s[1],s[2]],c+[s[0],s[1],s[2]],c+[-s[0],s[1],s[2]]])
    f=np.array([[0,1,2],[0,2,3],[4,6,5],[4,7,6],[0,4,5],[0,5,1],[1,5,6],[1,6,2],[2,6,7],[2,7,3],[3,7,4],[3,4,0]],dtype=np.uint32)
    return v,f


def _rod(a,b,r=.07,n=16):
    a=np.asarray(a,float); b=np.asarray(b,float); d=b-a; d/=np.linalg.norm(d)
    h=np.array([0.,0.,1.]) if abs(d[2])<.9 else np.array([0.,1.,0.])
    u=np.cross(d,h); u/=np.linalg.norm(u); v=np.cross(d,u)
    verts=np.array([p+r*(math.cos(t)*u+math.sin(t)*v) for p in (a,b) for t in np.linspace(0,2*math.pi,n,endpoint=False)])
    faces=[]
    for i in range(n):
        j=(i+1)%n; faces.extend([[i,j,n+j],[i,n+j,n+i]])
    faces.extend([[0,i+1,i] for i in range(1,n-1)])
    faces.extend([[n,n+i,n+i+1] for i in range(1,n-1)])
    return verts,np.asarray(faces,dtype=np.uint32)


def _blade(center, angle):
    c=np.asarray(center,float); d=np.array([math.cos(angle),math.sin(angle)]); p=np.array([-d[1],d[0]])
    xy=[c[:2]-d*.39-p*.035,c[:2]+d*.39-p*.035,c[:2]+d*.39+p*.035,c[:2]-d*.39+p*.035]
    v=np.array([[x,y,z] for z in (c[2],c[2]+.025) for x,y in xy])
    f=np.array([[0,1,2],[0,2,3],[4,6,5],[4,7,6],[0,4,5],[0,5,1],[1,5,6],[1,6,2],[2,6,7],[2,7,3],[3,7,4],[3,4,0]],dtype=np.uint32)
    return v,f


class Drone3DView(QFrame):
    """Interactive orbit/pan/zoom viewport containing a real 3D quadcopter mesh."""
    def __init__(self,parent=None):
        super().__init__(parent); self.setObjectName("Panel")
        layout=QVBoxLayout(self); layout.setContentsMargins(2,2,2,2)
        self.view=gl.GLViewWidget(); self.view.setBackgroundColor((8,15,22,255))
        self.view.setCameraPosition(distance=7.5,elevation=24,azimuth=42)
        self.view.opts["center"]=QVector3D(0,0,0); layout.addWidget(self.view)
        grid=gl.GLGridItem(); grid.setSize(8,8,0); grid.setSpacing(0.5,0.5,0.5); self.view.addItem(grid)
        axes=gl.GLAxisItem(); axes.setSize(1.5,1.5,1.5); self.view.addItem(axes)
        self._build_model()
    def _mesh(self,v,f,color):
        self.view.addItem(gl.GLMeshItem(vertexes=v,faces=f,color=color,smooth=True,drawFaces=True,drawEdges=False,shader="shaded",glOptions="opaque"))
    def _build_model(self):
        v,f=_box((0,0,0),(0.95,.62,.28)); self._mesh(v,f,(.20,.29,.36,1))
        v,f=_box((0,0,.19),(.48,.42,.13)); self._mesh(v,f,(.35,.48,.54,1))
        for x,y in [(1.35,1.05),(1.35,-1.05),(-1.35,1.05),(-1.35,-1.05)]:
            v,f=_rod((0,0,0),(x,y,.02)); self._mesh(v,f,(.22,.34,.40,1))
            v,f=_rod((x,y,.02),(x,y,.22),.19); self._mesh(v,f,(.10,.16,.20,1))
            v,f=_blade((x,y,.25),math.radians(18)); self._mesh(v,f,(.25,.72,.69,1))
        v,f=_box((.48,0,-.13),(.22,.28,.18)); self._mesh(v,f,(.12,.20,.25,1))
        v,f=_rod((.58,0,-.13),(.70,0,-.13),.075); self._mesh(v,f,(.12,.72,.78,1))
