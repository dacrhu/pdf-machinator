"""Oldalsáv a dokumentum megjegyzéseivel és javításaival."""
from html import escape

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import (QAbstractTextDocumentLayout, QColor, QPainter, QPainterPath, QPalette, QPen,
                           QTextDocument, QTextOption)
from PySide6.QtWidgets import (QDockWidget, QListView, QListWidget, QListWidgetItem, QStyle,
                               QStyledItemDelegate)

from .i18n import tr

KINDS = {
    "Text": tr("Megjegyzés"), "Highlight": tr("Filc"), "StrikeOut": tr("Áthúzás"),
    "Underline": tr("Aláhúzás"), "Squiggly": tr("Hullámos aláhúzás"), "FreeText": tr("Beírt szöveg"),
    "Circle": tr("Karika"), "Square": tr("Téglalap"), "Caret": tr("Beszúrás"), "Line": tr("Vonal"),
    "Ink": tr("Rajz"), "Stamp": tr("Pecsét"), "FileAttachment": tr("Csatolmány"),
}


CARD = Qt.ItemDataRole.UserRole + 1  # (Comment, mélység); fejlécnél nincs


def heading(c):
    return tr("Válasz") if c.reply_to else KINDS.get(c.kind, c.kind)


def label(c):
    """Egyszerű szöveges alak (akadálymentesség, keresés billentyűzettel)."""
    head = heading(c)
    lines = [f"{head} – {c.author}" if c.author else head]
    if c.quoted:
        lines.append(f"„{c.quoted}”")
    if c.text:
        lines.append(c.text)
    return "\n".join(lines)


def threaded(comments):
    """(megjegyzés, mélység) párok: a válaszok közvetlenül a megválaszolt alatt."""
    known = {c.xref for c in comments}
    replies = {}
    for c in comments:
        replies.setdefault(c.reply_to if c.reply_to in known else 0, []).append(c)
    stack = [(c, 0) for c in reversed(replies.get(0, []))]
    while stack:
        c, depth = stack.pop()
        yield c, depth
        stack += [(r, depth + 1) for r in reversed(replies.get(c.xref, []))]


def mix(a, b, t):
    """Két szín keveréke; így a kártyák világos és sötét témán is jól látszanak."""
    return QColor.fromRgbF(*(x + (y - x) * t for x, y in zip(a.getRgbF()[:3], b.getRgbF()[:3])))


class CardDelegate(QStyledItemDelegate):
    """Megjegyzés = kártya a jelölés színével a bal szélén; oldalszám = elválasztó vonalas fejléc."""
    OUTER, PAD, STRIPE, INDENT = 6, 8, 4, 18

    def _document(self, c, width, palette):
        base, fg = palette.color(QPalette.ColorRole.Base), palette.color(QPalette.ColorRole.Text)
        muted = mix(base, fg, 0.65).name()
        html = f"<b>{escape(heading(c))}</b>"
        if c.author:
            html += f"<span style='color:{muted}'> · {escape(c.author)}</span>"
        for text, style in ((f"„{c.quoted}”" if c.quoted else "", f"color:{muted}; font-style:italic"),
                            (c.text, "")):
            if text:
                body = escape(text.strip()).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")
                html += f"<div style='margin-top:4px; {style}'>{body}</div>"
        doc = QTextDocument()
        doc.setDocumentMargin(0)
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        doc.setDefaultTextOption(option)
        doc.setDefaultFont(self.parent().font())
        doc.setHtml(html)
        doc.setTextWidth(max(width, 50))
        return doc

    def _geometry(self, depth):
        """A kártya bal behúzása és a szöveg bal széle."""
        left = self.OUTER + self.INDENT * min(depth, 3)
        return left, left + self.STRIPE + self.PAD

    def sizeHint(self, option, index):
        width = self.parent().viewport().width()
        card = index.data(CARD)
        if card is None:
            return QSize(width, option.fontMetrics.height() + 18)
        c, depth = card
        doc = self._document(c, width - self._geometry(depth)[1] - self.PAD - self.OUTER, option.palette)
        return QSize(width, int(doc.size().height()) + 2 * self.PAD + (3 if depth else 8))

    def paint(self, painter, option, index):
        pal = QPalette(option.palette)
        pal.setCurrentColorGroup(QPalette.ColorGroup.Active)  # a fejléc "letiltott" elem, de ne legyen halvány
        base, fg = pal.color(QPalette.ColorRole.Base), pal.color(QPalette.ColorRole.Text)
        hi = pal.color(QPalette.ColorRole.Highlight)
        r = QRectF(option.rect)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        card = index.data(CARD)
        if card is None:
            font = painter.font()
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(mix(base, fg, 0.75))
            text = index.data(Qt.ItemDataRole.DisplayRole)
            area = r.adjusted(self.OUTER, 6, -self.OUTER, 0)
            used = painter.drawText(area, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
            if area.right() - used.right() > 12:
                painter.setPen(QPen(mix(base, fg, 0.22), 1))
                y = used.center().y()
                painter.drawLine(int(used.right() + 8), int(y), int(area.right()), int(y))
            painter.restore()
            return
        c, depth = card
        left, text_left = self._geometry(depth)
        # a válasz szorosabban tapad a fölötte lévő kártyához
        box = r.adjusted(left, 1 if depth else 6, -self.OUTER, -2)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        path = QPainterPath()
        path.addRoundedRect(box, 6, 6)
        painter.fillPath(path, mix(base, hi, 0.28) if selected else mix(base, fg, 0.11 if hover else 0.06))
        painter.save()
        painter.setClipPath(path)
        stripe = QColor.fromRgbF(*c.color) if c.color else mix(base, fg, 0.4)
        painter.fillRect(QRectF(box.left(), box.top(), self.STRIPE, box.height()), stripe)
        painter.restore()
        painter.setPen(QPen(hi if selected else mix(base, fg, 0.16), 1.5 if selected else 1))
        painter.drawPath(path)
        doc = self._document(c, r.width() - text_left - self.PAD - self.OUTER, pal)
        painter.translate(r.left() + text_left, box.top() + self.PAD - 1)
        context = QAbstractTextDocumentLayout.PaintContext()
        context.palette.setColor(QPalette.ColorRole.Text, fg)
        doc.documentLayout().draw(painter, context)
        painter.restore()


class CommentsPanel(QDockWidget):
    selected = Signal(int, int)   # oldalszám, xref
    activated = Signal(int, int)  # dupla kattintás

    def __init__(self, parent=None):
        super().__init__(tr("Megjegyzések"), parent)
        self.setObjectName("comments")
        self.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        self.list = QListWidget()
        self.list.setItemDelegate(CardDelegate(self.list))
        self.list.setMouseTracking(True)
        self.list.setResizeMode(QListView.ResizeMode.Adjust)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.list.setMinimumWidth(250)
        self.list.currentItemChanged.connect(lambda item, _: self._emit(self.selected, item))
        self.list.itemClicked.connect(lambda item: self._emit(self.selected, item))
        # a dupla kattintás párbeszédablakot nyit, ami után a lista újraépül
        self.list.itemDoubleClicked.connect(lambda item: self._emit(self.activated, item))
        self.setWidget(self.list)

    def _emit(self, signal, item):
        key = item.data(Qt.ItemDataRole.UserRole) if item else None
        if key:
            signal.emit(*key)

    def set_comments(self, comments):
        current = self.list.currentItem()
        current = current.data(Qt.ItemDataRole.UserRole) if current else None
        scroll = self.list.verticalScrollBar().value()
        self.list.blockSignals(True)
        self.list.clear()
        self.setWindowTitle(tr("Megjegyzések ({n})", n=len(comments)))
        if not comments:
            self._header(tr("Nincs megjegyzés a dokumentumban."))
        for pno in sorted({c.pno for c in comments}):
            self._header(tr("{n}. oldal", n=pno + 1))
            for c, depth in threaded([c for c in comments if c.pno == pno]):
                item = QListWidgetItem(label(c), self.list)
                item.setData(CARD, (c, depth))
                item.setData(Qt.ItemDataRole.UserRole, (c.pno, c.xref))
                if (c.pno, c.xref) == tuple(current or ()):
                    self.list.setCurrentItem(item)
        self.list.doItemsLayout()
        self.list.verticalScrollBar().setValue(scroll)
        self.list.blockSignals(False)

    def _header(self, text):
        item = QListWidgetItem(text, self.list)
        item.setFlags(Qt.ItemFlag.NoItemFlags)
