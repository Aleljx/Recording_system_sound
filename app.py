"""
Десктопный интерфейс (PyQt5) для записи системного звука в MP3.

Особенности:
- Тёмная "стеклянная" тема с переключаемыми цветовыми акцентами.
- Фон: чёрный, с размытыми полупрозрачными цветными пятнами под цвет темы.
- Автоматическое имя файла вида "Автор - Название трека.mp3".
- Поля ввода и превью обложки подстраиваются под размер окна.
- Обратный отсчёт ("Приготовьтесь...") перед стартом записи.
- Выбранная тема сохраняется в settings.json и восстанавливается при запуске.
- Горячие клавиши: F5 — начать запись, F6 — остановить.

Запуск:  python app.py
Зависимости: см. requirements.txt
"""

import json
import os
import re
import sys
import threading

from PyQt5.QtCore import Qt, QThread, pyqtSignal, QUrl, QPointF, QTimer
from PyQt5.QtGui import (
    QPixmap,
    QDesktopServices,
    QPainter,
    QColor,
    QBrush,
    QRadialGradient,
)
from PyQt5.QtWidgets import (
    QApplication,
    QMainWindow,
    QDialog,
    QWidget,
    QFrame,
    QLabel,
    QLineEdit,
    QPushButton,
    QComboBox,
    QSpinBox,
    QCheckBox,
    QProgressBar,
    QFileDialog,
    QMessageBox,
    QGridLayout,
    QHBoxLayout,
    QVBoxLayout,
    QButtonGroup,
    QSizePolicy,
)

from recorder import record_system_audio_to_mp3, list_loopback_devices
from metadata import write_metadata

COVER_PREVIEW_SIZE = 110
SETTINGS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")
COUNTDOWN_SECONDS = 3

# ---------------------------------------------------------------- Темы ---

THEMES = {
    "Красная": {
        "accent": "#ff3b3b",
        "accent_hover": "#ff5c5c",
        "accent_pressed": "#e02f2f",
        "blobs": ["#ff3b3b", "#ff8a3b", "#ff3b8a", "#7a1a1a"],
    },
    "Зелёная": {
        "accent": "#2ecc71",
        "accent_hover": "#4cd787",
        "accent_pressed": "#25a85f",
        "blobs": ["#2ecc71", "#1abc9c", "#a3e635", "#0f5132"],
    },
    "Синяя": {
        "accent": "#3b82f6",
        "accent_hover": "#5c9bff",
        "accent_pressed": "#2f6fd6",
        "blobs": ["#3b82f6", "#8b5cf6", "#22d3ee", "#1e3a8a"],
    },
    "Фиолетовая": {
        "accent": "#a855f7",
        "accent_hover": "#bd7cf9",
        "accent_pressed": "#9333ea",
        "blobs": ["#a855f7", "#ec4899", "#6366f1", "#4c1d95"],
    },
    "Оранжевая": {
        "accent": "#f97316",
        "accent_hover": "#fb923c",
        "accent_pressed": "#ea660a",
        "blobs": ["#f97316", "#facc15", "#ef4444", "#7c2d12"],
    },
}

DEFAULT_THEME = "Синяя"


def build_stylesheet(accent, accent_hover, accent_pressed):
    """Собирает QSS для всего окна под выбранный акцентный цвет."""
    return f"""
    QWidget {{
        color: #ececef;
        font-family: 'Segoe UI', Arial, sans-serif;
        font-size: 13px;
    }}
    QLabel {{
        background: transparent;
    }}
    QLabel#heading {{
        font-size: 18px;
        font-weight: 600;
        color: #ffffff;
    }}
    QLabel#cardTitle {{
        font-size: 12px;
        font-weight: 600;
        color: {accent};
        letter-spacing: 1px;
        text-transform: uppercase;
    }}
    QFrame#card {{
        background-color: rgba(255, 255, 255, 16);
        border: 1px solid rgba(255, 255, 255, 28);
        border-radius: 16px;
    }}
    QLineEdit, QComboBox, QSpinBox {{
        background-color: rgba(0, 0, 0, 110);
        border: 1px solid rgba(255, 255, 255, 35);
        border-radius: 8px;
        padding: 6px 8px;
        selection-background-color: {accent};
    }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{
        border: 1px solid {accent};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 20px;
    }}
    QComboBox QAbstractItemView {{
        background-color: #1c1c22;
        border: 1px solid rgba(255,255,255,35);
        selection-background-color: {accent};
        outline: none;
    }}
    QPushButton {{
        background-color: rgba(255, 255, 255, 22);
        border: 1px solid rgba(255, 255, 255, 35);
        border-radius: 8px;
        padding: 8px 16px;
        font-weight: 500;
    }}
    QPushButton:hover {{
        background-color: rgba(255, 255, 255, 34);
    }}
    QPushButton:disabled {{
        color: rgba(255,255,255,80);
        background-color: rgba(255,255,255,10);
    }}
    QPushButton#primary {{
        background-color: {accent};
        border: none;
        color: white;
        font-weight: 600;
    }}
    QPushButton#primary:hover {{
        background-color: {accent_hover};
    }}
    QPushButton#primary:pressed {{
        background-color: {accent_pressed};
    }}
    QPushButton#primary:disabled {{
        background-color: rgba(255,255,255,20);
        color: rgba(255,255,255,70);
    }}
    QPushButton#danger {{
        border: 1px solid #ff5c5c;
        color: #ff8080;
        background-color: rgba(255, 60, 60, 30);
    }}
    QPushButton#danger:hover {{
        background-color: rgba(255, 60, 60, 55);
    }}
    QPushButton#danger:disabled {{
        border: 1px solid rgba(255,255,255,30);
        color: rgba(255,255,255,60);
        background-color: transparent;
    }}
    QProgressBar {{
        background-color: rgba(0, 0, 0, 110);
        border: 1px solid rgba(255,255,255,25);
        border-radius: 8px;
        text-align: center;
        color: #ececef;
        height: 18px;
    }}
    QProgressBar::chunk {{
        background-color: {accent};
        border-radius: 7px;
    }}
    QCheckBox::indicator {{
        width: 15px;
        height: 15px;
        border-radius: 4px;
        border: 1px solid rgba(255,255,255,45);
        background: rgba(0,0,0,110);
    }}
    QCheckBox::indicator:checked {{
        background-color: {accent};
        border: 1px solid {accent};
    }}
    QSpinBox::up-button, QSpinBox::down-button {{
        width: 14px;
    }}
    """


# ----------------------------------------------------------- Фон-пятна ---


class BlobBackground(QWidget):
    """Чёрный фон с размытыми полупрозрачными цветными пятнами."""

    # (доля по X, доля по Y, доля радиуса от большей стороны окна)
    BLOB_LAYOUT = [
        (0.12, 0.10, 0.55),
        (0.88, 0.20, 0.45),
        (0.20, 0.90, 0.50),
        (0.85, 0.88, 0.42),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.blob_colors = []

    def set_blob_colors(self, hex_colors):
        self.blob_colors = [QColor(c) for c in hex_colors]
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor("#08080a"))

        w, h = self.width(), self.height()
        base = max(w, h)

        for (fx, fy, fr), color in zip(self.BLOB_LAYOUT, self.blob_colors):
            cx, cy = w * fx, h * fy
            radius = base * fr

            gradient = QRadialGradient(cx, cy, radius)
            c1 = QColor(color)
            c1.setAlpha(95)
            c2 = QColor(color)
            c2.setAlpha(0)
            gradient.setColorAt(0.0, c1)
            gradient.setColorAt(1.0, c2)

            painter.setBrush(QBrush(gradient))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QPointF(cx, cy), radius, radius)

        painter.end()


def make_card(title_text):
    """Создаёт полупрозрачную 'стеклянную' карточку с заголовком."""
    card = QFrame()
    card.setObjectName("card")
    outer = QVBoxLayout(card)
    outer.setContentsMargins(16, 14, 16, 14)
    outer.setSpacing(10)

    title = QLabel(title_text)
    title.setObjectName("cardTitle")
    outer.addWidget(title)

    return card, outer


# --------------------------------------------------------- Фоновый поток ---


class RecordWorker(QThread):
    """Выполняет запись + запись метаданных в отдельном потоке, не блокируя UI."""

    progress = pyqtSignal(float, float)  # elapsed, total
    finished_ok = pyqtSignal(str)  # filepath
    failed = pyqtSignal(str)  # текст ошибки

    def __init__(self, duration, filepath, bitrate, device_index, meta, cover_path, stop_event):
        super().__init__()
        self.duration = duration
        self.filepath = filepath
        self.bitrate = bitrate
        self.device_index = device_index
        self.meta = meta
        self.cover_path = cover_path
        self.stop_event = stop_event

    def run(self):
        try:
            record_system_audio_to_mp3(
                duration=self.duration,
                filename=self.filepath,
                bitrate=self.bitrate,
                device_index=self.device_index,
                progress_callback=lambda e, t: self.progress.emit(e, t),
                stop_event=self.stop_event,
            )
            write_metadata(
                self.filepath,
                title=self.meta.get("title", ""),
                artist=self.meta.get("artist", ""),
                album=self.meta.get("album", ""),
                year=self.meta.get("year", ""),
                genre=self.meta.get("genre", ""),
                cover_path=self.cover_path,
            )
            self.finished_ok.emit(self.filepath)
        except Exception as exc:
            self.failed.emit(str(exc))


def sanitize_filename(name):
    """Убирает символы, недопустимые в именах файлов Windows."""
    name = re.sub(r'[\\/:*?"<>|]', "", name).strip()
    return name or "system_audio"


# -------------------------------------------------------------- Настройки ---


def load_settings():
    """Читает settings.json. Если файла нет или он повреждён — возвращает {}."""
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


def save_settings(data):
    """Сохраняет словарь настроек в settings.json рядом с приложением."""
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


# --------------------------------------------------------- Обратный отсчёт ---


class CountdownDialog(QDialog):
    """Модальное окно 'Приготовиться' с обратным отсчётом перед началом записи."""

    def __init__(self, seconds=COUNTDOWN_SECONDS, accent="#3b82f6", parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setModal(True)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(260, 260)

        self.remaining = seconds
        self.accent = accent

        self._build_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(1000)

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        card = QFrame()
        card.setObjectName("countdownCard")
        card.setStyleSheet(
            f"""
            QFrame#countdownCard {{
                background-color: rgba(12, 12, 15, 235);
                border: 2px solid {self.accent};
                border-radius: 130px;
            }}
            """
        )
        inner = QVBoxLayout(card)
        inner.setSpacing(6)

        title = QLabel("Приготовьтесь...")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: #ececef; font-size: 14px; font-weight: 600; background: transparent;")

        self.number_label = QLabel(str(self.remaining))
        self.number_label.setAlignment(Qt.AlignCenter)
        self.number_label.setStyleSheet(
            f"color: {self.accent}; font-size: 96px; font-weight: 700; background: transparent;"
        )

        cancel_btn = QPushButton("Отмена")
        cancel_btn.setCursor(Qt.PointingHandCursor)
        cancel_btn.setFixedWidth(100)
        cancel_btn.setStyleSheet(
            """
            QPushButton {
                background-color: rgba(255,255,255,25);
                border: 1px solid rgba(255,255,255,45);
                border-radius: 8px;
                padding: 6px 10px;
                color: #ececef;
            }
            QPushButton:hover { background-color: rgba(255,255,255,40); }
            """
        )
        cancel_btn.clicked.connect(self.reject)

        inner.addStretch()
        inner.addWidget(title)
        inner.addWidget(self.number_label)
        inner.addWidget(cancel_btn, alignment=Qt.AlignCenter)
        inner.addStretch()

        outer.addWidget(card)

    def _tick(self):
        self.remaining -= 1
        if self.remaining <= 0:
            self.timer.stop()
            self.accept()
        else:
            self.number_label.setText(str(self.remaining))

    def reject(self):
        self.timer.stop()
        super().reject()


# --------------------------------------------------------------- Окно ---


class AudioRecorderApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Запись системного звука")
        self.setMinimumSize(620, 640)

        self.stop_event = None
        self.worker = None
        self.cover_path = None
        self.theme_buttons = {}

        self.settings = load_settings()
        saved_theme = self.settings.get("theme")
        self.current_theme = saved_theme if saved_theme in THEMES else DEFAULT_THEME

        self.devices = list_loopback_devices()

        self._build_ui()
        self.apply_theme(self.current_theme)

    # ---------------------------------------------------------------- UI ---

    def _build_ui(self):
        self.background = BlobBackground()
        self.setCentralWidget(self.background)

        root = QVBoxLayout(self.background)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(14)

        heading = QLabel("Запись системного звука")
        heading.setObjectName("heading")
        root.addWidget(heading)

        root.addLayout(self._build_theme_row())
        root.addWidget(self._build_recording_card())
        root.addWidget(self._build_file_card())
        root.addWidget(self._build_metadata_card())
        root.addWidget(self._build_status_card())
        root.addLayout(self._build_buttons())
        root.addStretch()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._rescale_cover_preview()

    def _build_theme_row(self):
        row = QHBoxLayout()
        label = QLabel("Тема:")
        row.addWidget(label)

        group = QButtonGroup(self)
        group.setExclusive(True)

        for name, cfg in THEMES.items():
            btn = QPushButton()
            btn.setCheckable(True)
            btn.setFixedSize(26, 26)
            btn.setToolTip(name)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(
                f"""
                QPushButton {{
                    background-color: {cfg['accent']};
                    border-radius: 13px;
                    border: 2px solid transparent;
                }}
                QPushButton:checked {{
                    border: 2px solid white;
                }}
                """
            )
            btn.clicked.connect(lambda _checked, n=name: self.apply_theme(n))
            group.addButton(btn)
            row.addWidget(btn)
            self.theme_buttons[name] = btn

        row.addStretch()
        return row

    def _build_recording_card(self):
        card, layout = make_card("Запись")

        device_row = QHBoxLayout()
        device_label = QLabel("Устройство:")
        device_label.setMinimumWidth(100)
        device_row.addWidget(device_label)

        self.device_combo = QComboBox()
        self.device_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        if self.devices:
            for d in self.devices:
                label = d["name"] + (" (по умолчанию)" if d["is_default"] else "")
                self.device_combo.addItem(label)
        else:
            self.device_combo.addItem("Loopback-устройства не найдены")
            self.device_combo.setEnabled(False)
        device_row.addWidget(self.device_combo)
        layout.addLayout(device_row)

        duration_row = QHBoxLayout()
        duration_label = QLabel("Длительность:")
        duration_label.setMinimumWidth(100)
        duration_row.addWidget(duration_label)

        self.minutes_spin = QSpinBox()
        self.minutes_spin.setRange(0, 180)
        self.minutes_spin.setSuffix(" мин")
        self.seconds_spin = QSpinBox()
        self.seconds_spin.setRange(0, 59)
        self.seconds_spin.setValue(10)
        self.seconds_spin.setSuffix(" сек")
        duration_row.addWidget(self.minutes_spin)
        duration_row.addWidget(self.seconds_spin)

        duration_row.addStretch()

        duration_row.addWidget(QLabel("Битрейт:"))
        self.bitrate_combo = QComboBox()
        self.bitrate_combo.addItems(["128", "192", "256", "320"])
        self.bitrate_combo.setCurrentText("192")
        duration_row.addWidget(self.bitrate_combo)

        layout.addLayout(duration_row)

        return card

    def _build_file_card(self):
        card, layout = make_card("Файл")

        row = QHBoxLayout()
        self.filepath_edit = QLineEdit()
        self.filepath_edit.textEdited.connect(self._on_filepath_edited_manually)
        browse_btn = QPushButton("Обзор...")
        browse_btn.clicked.connect(self._choose_output_path)
        row.addWidget(QLabel("Сохранить как:"))
        row.addWidget(self.filepath_edit)
        row.addWidget(browse_btn)
        layout.addLayout(row)

        self.auto_name_checkbox = QCheckBox("Автоматически: «Автор - Название трека.mp3»")
        self.auto_name_checkbox.setChecked(True)
        self.auto_name_checkbox.stateChanged.connect(self._update_auto_filename)
        layout.addWidget(self.auto_name_checkbox)

        # Директория и имя по умолчанию
        self.output_dir = os.getcwd()
        self.filepath_edit.setText(os.path.join(self.output_dir, "system_audio.mp3"))

        return card

    def _build_metadata_card(self):
        card, layout = make_card("Метаданные")

        row = QHBoxLayout()
        row.setSpacing(16)
        layout.addLayout(row)

        # --- Левая колонка: текстовые поля, растягиваются по ширине окна ---
        fields_col = QVBoxLayout()
        fields_col.setSpacing(8)

        self.title_edit = QLineEdit()
        self.artist_edit = QLineEdit()
        self.album_edit = QLineEdit()
        self.year_edit = QLineEdit()
        self.genre_edit = QLineEdit()

        self.title_edit.textChanged.connect(self._update_auto_filename)
        self.artist_edit.textChanged.connect(self._update_auto_filename)

        fields = [
            ("Название:", self.title_edit),
            ("Исполнитель:", self.artist_edit),
            ("Альбом:", self.album_edit),
            ("Год:", self.year_edit),
            ("Жанр:", self.genre_edit),
        ]
        for label_text, widget in fields:
            field_row = QHBoxLayout()
            label = QLabel(label_text)
            label.setMinimumWidth(90)
            widget.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            field_row.addWidget(label)
            field_row.addWidget(widget)
            fields_col.addLayout(field_row)

        row.addLayout(fields_col, 3)

        # --- Правая колонка: обложка, масштабируется вместе с окном ---
        cover_col = QVBoxLayout()
        cover_col.setSpacing(8)

        self.cover_original_pixmap = None
        self.cover_label = QLabel("Нет\nобложки")
        self.cover_label.setAlignment(Qt.AlignCenter)
        self.cover_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.cover_label.setMinimumSize(90, 90)
        self.cover_label.setStyleSheet(
            "border: 1px dashed rgba(255,255,255,60); border-radius: 10px; color: rgba(255,255,255,120);"
        )
        cover_col.addWidget(self.cover_label, 1)

        cover_btns = QHBoxLayout()
        choose_cover_btn = QPushButton("Выбрать...")
        choose_cover_btn.clicked.connect(self._choose_cover)
        clear_cover_btn = QPushButton("Убрать")
        clear_cover_btn.clicked.connect(self._clear_cover)
        cover_btns.addWidget(choose_cover_btn)
        cover_btns.addWidget(clear_cover_btn)
        cover_col.addLayout(cover_btns)

        row.addLayout(cover_col, 1)

        return card

    def _build_status_card(self):
        card, layout = make_card("Статус")

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        self.status_label = QLabel("Готово к записи")
        layout.addWidget(self.status_label)

        return card

    def _build_buttons(self):
        layout = QHBoxLayout()

        self.start_btn = QPushButton("●  Начать запись  (F5)")
        self.start_btn.setObjectName("primary")
        self.start_btn.setCursor(Qt.PointingHandCursor)
        self.start_btn.setShortcut("F5")
        self.start_btn.setToolTip("Горячая клавиша: F5")
        self.start_btn.clicked.connect(self._start_recording)
        layout.addWidget(self.start_btn)

        self.stop_btn = QPushButton("■  Остановить  (F6)")
        self.stop_btn.setObjectName("danger")
        self.stop_btn.setEnabled(False)
        self.stop_btn.setCursor(Qt.PointingHandCursor)
        self.stop_btn.setShortcut("F6")
        self.stop_btn.setToolTip("Горячая клавиша: F6")
        self.stop_btn.clicked.connect(self._stop_recording)
        layout.addWidget(self.stop_btn)

        layout.addStretch()

        self.open_folder_btn = QPushButton("Открыть папку")
        self.open_folder_btn.setEnabled(False)
        self.open_folder_btn.clicked.connect(self._open_folder)
        layout.addWidget(self.open_folder_btn)

        return layout

    # -------------------------------------------------------------- Темы ---

    def apply_theme(self, name):
        cfg = THEMES[name]
        self.current_theme = name
        self.setStyleSheet(build_stylesheet(cfg["accent"], cfg["accent_hover"], cfg["accent_pressed"]))
        self.background.set_blob_colors(cfg["blobs"])

        btn = self.theme_buttons.get(name)
        if btn is not None:
            btn.setChecked(True)

        self.settings["theme"] = name
        save_settings(self.settings)

    # ------------------------------------------------------ Автоимя файла ---

    def _build_filename(self, artist, title):
        artist = artist.strip()
        title = title.strip()
        if artist and title:
            name = f"{artist} - {title}"
        elif title:
            name = title
        elif artist:
            name = artist
        else:
            name = "system_audio"
        return sanitize_filename(name) + ".mp3"

    def _update_auto_filename(self):
        if not self.auto_name_checkbox.isChecked():
            return
        directory = os.path.dirname(self.filepath_edit.text()) or self.output_dir
        filename = self._build_filename(self.artist_edit.text(), self.title_edit.text())
        self.filepath_edit.setText(os.path.join(directory, filename))

    def _on_filepath_edited_manually(self, _text):
        # Пользователь сам печатает путь — выключаем автогенерацию, чтобы не затирать его правки.
        self.auto_name_checkbox.setChecked(False)

    # ---------------------------------------------------------- Обложка ---

    def _choose_cover(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите изображение обложки", "", "Изображения (*.jpg *.jpeg *.png)"
        )
        if not path:
            return
        self.cover_path = path

        pixmap = QPixmap(path)
        if not pixmap.isNull():
            self.cover_original_pixmap = pixmap
            self.cover_label.setStyleSheet("border-radius: 10px;")
            self._rescale_cover_preview()
        else:
            self.cover_original_pixmap = None
            self.cover_label.setText(os.path.basename(path))

    def _clear_cover(self):
        self.cover_path = None
        self.cover_original_pixmap = None
        self.cover_label.setPixmap(QPixmap())
        self.cover_label.setText("Нет\nобложки")
        self.cover_label.setStyleSheet(
            "border: 1px dashed rgba(255,255,255,60); border-radius: 10px; color: rgba(255,255,255,120);"
        )

    def _rescale_cover_preview(self):
        """Пересчитывает превью обложки под текущий размер окна, без потери качества."""
        if not getattr(self, "cover_original_pixmap", None):
            return
        if self.cover_original_pixmap.isNull():
            return
        scaled = self.cover_original_pixmap.scaled(
            self.cover_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        self.cover_label.setPixmap(scaled)

    # -------------------------------------------------------------- Файл ---

    def _choose_output_path(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить запись как", self.filepath_edit.text(), "MP3 (*.mp3)"
        )
        if path:
            if not path.lower().endswith(".mp3"):
                path += ".mp3"
            self.output_dir = os.path.dirname(path) or self.output_dir
            self.filepath_edit.setText(path)
            self.auto_name_checkbox.setChecked(False)

    def _open_folder(self):
        folder = os.path.dirname(self.filepath_edit.text()) or os.getcwd()
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    # -------------------------------------------------------------- Запись ---

    def _selected_device_index(self):
        if not self.devices:
            return None
        idx = self.device_combo.currentIndex()
        if idx < 0 or idx >= len(self.devices):
            return None
        return self.devices[idx]["index"]

    def _start_recording(self):
        duration = self.minutes_spin.value() * 60 + self.seconds_spin.value()
        if duration <= 0:
            QMessageBox.warning(self, "Длительность", "Укажите длительность записи больше 0.")
            return

        filepath = self.filepath_edit.text().strip()
        if not filepath:
            QMessageBox.warning(self, "Файл", "Укажите путь для сохранения файла.")
            return

        accent = THEMES[self.current_theme]["accent"]
        countdown = CountdownDialog(seconds=COUNTDOWN_SECONDS, accent=accent, parent=self)
        countdown.move(self.frameGeometry().center() - countdown.rect().center())
        if countdown.exec_() != QDialog.Accepted:
            return  # пользователь отменил отсчёт

        self._launch_recording(duration, filepath)

    def _launch_recording(self, duration, filepath):
        self.stop_event = threading.Event()
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.open_folder_btn.setEnabled(False)
        self.progress_bar.setMaximum(duration)
        self.progress_bar.setValue(0)
        self.status_label.setText("Идёт запись...")

        meta = {
            "title": self.title_edit.text().strip(),
            "artist": self.artist_edit.text().strip(),
            "album": self.album_edit.text().strip(),
            "year": self.year_edit.text().strip(),
            "genre": self.genre_edit.text().strip(),
        }

        self.worker = RecordWorker(
            duration=duration,
            filepath=filepath,
            bitrate=int(self.bitrate_combo.currentText()),
            device_index=self._selected_device_index(),
            meta=meta,
            cover_path=self.cover_path,
            stop_event=self.stop_event,
        )
        self.worker.progress.connect(self._on_progress)
        self.worker.finished_ok.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _stop_recording(self):
        if self.stop_event:
            self.stop_event.set()
        self.status_label.setText("Останавливаю запись...")
        self.stop_btn.setEnabled(False)

    # ------------------------------------------------------------ Слоты ---

    def _on_progress(self, elapsed, total):
        self.progress_bar.setValue(int(elapsed))
        self.status_label.setText(f"Идёт запись... {elapsed:.1f} / {total:.0f} сек")

    def _on_finished(self, filepath):
        self.progress_bar.setValue(self.progress_bar.maximum())
        self.status_label.setText(f"Готово: {filepath}")
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.open_folder_btn.setEnabled(True)

    def _on_failed(self, error_text):
        self.status_label.setText("Ошибка записи")
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        QMessageBox.critical(self, "Ошибка", error_text)


def main():
    app = QApplication(sys.argv)
    window = AudioRecorderApp()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()