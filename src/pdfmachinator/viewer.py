import pymupdf
from PySide6.QtCore import Qt, QPointF, QRectF, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QFrame, QGraphicsScene, QGraphicsView, QWidget

from .i18n import tr


class Viewer(QGraphicsView):
    """Egy oldalt mutat; az egéreseményeket PDF-koordinátákra váltja."""
    drag_done = Signal(object)                 # pdf Rect
    clicked = Signal(object)                   # pdf Point
    zoom_changed = Signal(float)
    wants_drag = False                         # a főablak állítja az eszköz szerint
    drag_shape = "rect"                        # "rect" | "ellipse"

    def __init__(self):
        super().__init__()
        self.setScene(QGraphicsScene(self))
        self.setBackgroundBrush(Qt.GlobalColor.lightGray)
        self.zoom = 1.5
        self.page = None
        self._start = None
        self._rubber = None
        self._mark = None
        self.hits = []        # a keresés találatai az aktuális oldalon (PDF-téglalapok)
        self.hit_current = None
        self.setFrameShape(QFrame.Shape.NoFrame)
        t = self.scene().addText(tr("Nyiss meg egy PDF-et\n(Ctrl+O), vagy húzd ide a fájlt"))
        t.setDefaultTextColor(Qt.GlobalColor.gray)
        f = t.font()
        f.setPointSize(16)
        t.setFont(f)

    def show_page(self, page):
        self.page = page
        self.render_page()

    def render_page(self):
        if self.page is None:
            return
        pix = self.page.get_pixmap(matrix=pymupdf.Matrix(self.zoom, self.zoom), alpha=False, annots=True)
        img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888).copy()
        self.scene().clear()
        self._rubber = self._mark = None
        self.scene().addPixmap(QPixmap.fromImage(img))
        self.scene().setSceneRect(QRectF(0, 0, pix.width, pix.height))
        self._draw_hits()

    def _scene_rect(self, rect):
        r = rect * self.page.rotation_matrix * pymupdf.Matrix(self.zoom, self.zoom)
        return QRectF(r.x0, r.y0, r.width, r.height)

    def _draw_hits(self):
        for h in self.hits:
            cur = h is self.hit_current
            fill = QColor(255, 140, 0, 110) if cur else QColor(255, 220, 0, 90)
            pen = QPen(QColor("#1f6feb"), 2) if cur else QPen(Qt.PenStyle.NoPen)
            self.scene().addRect(self._scene_rect(h), pen, fill)

    def center_on_hit(self):
        if self.hit_current is not None and self.page is not None:
            self.centerOn(self._scene_rect(self.hit_current).center())

    def mark(self, rect):
        """Keretet rajzol a PDF-téglalap köré és a nézet közepére görgeti."""
        if self._mark is not None:
            self.scene().removeItem(self._mark)
        r = rect * self.page.rotation_matrix * pymupdf.Matrix(self.zoom, self.zoom)
        box = QRectF(r.x0, r.y0, r.width, r.height).adjusted(-4, -4, 4, 4)
        self._mark = self.scene().addRect(box, QPen(QColor("#1f6feb"), 3))
        self.centerOn(box.center())

    def set_zoom(self, z):
        self.zoom = max(0.3, min(6.0, z))
        self.render_page()
        self.zoom_changed.emit(self.zoom)

    def fit_width(self):
        if self.page is not None:
            avail = self.viewport().width() - 24
            self.set_zoom(avail / self.page.rect.width)

    def to_pdf(self, sp):
        p = pymupdf.Point(sp.x() / self.zoom, sp.y() / self.zoom)
        return p * self.page.derotation_matrix

    def wheelEvent(self, e):
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.set_zoom(self.zoom * (1.1 if e.angleDelta().y() > 0 else 1 / 1.1))
        else:
            super().wheelEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.page is not None:
            self._start = self.mapToScene(e.position().toPoint())
            return
        super().mousePressEvent(e)

    def _shape_rect(self, a, b, square):
        if square:
            d = max(abs(b.x() - a.x()), abs(b.y() - a.y()))
            b = QPointF(a.x() + (d if b.x() >= a.x() else -d), a.y() + (d if b.y() >= a.y() else -d))
        return QRectF(a, b).normalized()

    def mouseMoveEvent(self, e):
        if self._start is None or not self.wants_drag:
            return super().mouseMoveEvent(e)
        cur = self.mapToScene(e.position().toPoint())
        square = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier) and self.drag_shape == "ellipse"
        r = self._shape_rect(self._start, cur, square)
        if self._rubber is not None:
            self.scene().removeItem(self._rubber)
        pen = QPen(Qt.GlobalColor.blue, 1, Qt.PenStyle.DashLine)
        add = self.scene().addEllipse if self.drag_shape == "ellipse" else self.scene().addRect
        self._rubber = add(r, pen)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton or self._start is None:
            return super().mouseReleaseEvent(e)
        start, self._start = self._start, None
        end = self.mapToScene(e.position().toPoint())
        if self._rubber is not None:
            self.scene().removeItem(self._rubber)
            self._rubber = None
        if self.wants_drag and (end - start).manhattanLength() > 6:
            shift = bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            r = self._shape_rect(start, end, shift and self.drag_shape == "ellipse")
            a = self.to_pdf(r.topLeft())
            b = self.to_pdf(r.bottomRight())
            self.drag_done.emit(pymupdf.Rect(a, b).normalize())
        else:
            self.clicked.emit(self.to_pdf(end))


class HitStrip(QWidget):
    """Keskeny sáv a nézet mellett: az egész dokumentumot ábrázolja, a találatok színes jelölők.
    Kattintásra a legközelebbi találatra ugrik."""
    picked = Signal(int)  # találat indexe

    def __init__(self):
        super().__init__()
        self.setFixedWidth(14)
        self.fracs = []      # találatonként 0..1: hol van a dokumentumban
        self.current = -1
        self.view = (0.0, 0.0)  # az éppen látott oldal sávja (0..1)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hide()

    def set_data(self, fracs, current, view):
        self.fracs, self.current, self.view = fracs, current, view
        self.setVisible(bool(fracs))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        h = self.height()
        p.fillRect(self.rect(), QColor(128, 128, 128, 30))
        p.fillRect(0, int(self.view[0] * h), self.width(), max(2, int((self.view[1] - self.view[0]) * h)),
                   QColor(128, 128, 128, 55))
        for i, f in enumerate(self.fracs):
            if i != self.current:
                p.fillRect(2, min(h - 3, int(f * h)), self.width() - 4, 3, QColor("#f0a500"))
        if 0 <= self.current < len(self.fracs):
            p.fillRect(0, min(h - 4, int(self.fracs[self.current] * h)), self.width(), 4, QColor("#1f6feb"))

    def mousePressEvent(self, e):
        if self.fracs and e.button() == Qt.MouseButton.LeftButton:
            f = e.position().y() / max(1, self.height())
            self.picked.emit(min(range(len(self.fracs)), key=lambda i: abs(self.fracs[i] - f)))
