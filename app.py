"""Step 4: home page + download manager."""
import boot  # noqa: F401  (must stay first)
import json
import sys
import time
import urllib.request
from pathlib import Path

from PySide6.QtCore import QDateTime, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QHBoxLayout, QLabel,
                               QLineEdit, QProgressBar, QPushButton, QVBoxLayout, QWidget,
                               QAbstractItemView, QCheckBox, QDateTimeEdit, QMenu, QStyle, QSystemTrayIcon, QHeaderView, QTableWidget, QTableWidgetItem)

import bridge
import engine
import files
import photos
import ui


MAX_ACTIVE = 2  # how many downloads run at the same time
HISTORY_FILE = Path.home() / ".idm_my_version" / "history.json"


CATEGORIES = {
    "Video": "mp4 mkv webm avi mov", "Music": "mp3 m4a wav flac ogg",
    "Pictures": "jpg jpeg png gif webp", "Documents": "pdf doc docx xls xlsx ppt pptx txt",
    "Compressed": "zip rar 7z tar gz", "Programs": "exe msi apk iso",
}


def category(choice, title):
    if choice >= 0:
        return "Video"
    if choice == -1:
        return "Music"
    if choice == -3:
        return "Pictures"
    extension = Path(title).suffix.lower().lstrip(".")
    return next((name for name, types in CATEGORIES.items() if extension in types.split()), "Other")


class CheckWorker(QThread):
    """Read video info in the background so the window does not freeze."""
    done = Signal(dict, bytes)
    failed = Signal(str)

    def __init__(self, url, playlist):
        super().__init__()
        self.url, self.playlist = url, playlist

    def run(self):
        try:
            info = None if self.playlist else files.probe(self.url)
            if info:
                info["direct"] = True
            elif self.playlist:
                info = engine.get_playlist(self.url)
            else:
                info = engine.get_info(self.url)
        except Exception as error:
            if not any(site in self.url for site in ("instagram.com", "facebook.com", "fb.")):
                self.failed.emit(str(error))
                return
            info = {"photo": True, "title": self.url}  # probably a picture post
        image = b""
        try:
            if info.get("thumbnail"):
                with urllib.request.urlopen(info["thumbnail"], timeout=10) as response:
                    image = response.read()
        except Exception:
            pass  # thumbnail is optional
        self.done.emit(info, image)


class DownloadWorker(QThread):
    progress = Signal(dict)
    ended = Signal(str, str)  # status, error message

    def __init__(self, job):
        super().__init__()
        self.job = job
        self.stop_as = ""  # "Paused" or "Cancelled"

    def hook(self, data):
        if self.stop_as:
            raise engine.yt_dlp.utils.DownloadCancelled()
        if data["status"] != "downloading":
            self.progress.emit({"status": "Processing", "speed": ""})
            return
        for name in (data.get("filename"), data.get("tmpfilename")):
            if name and name not in self.job["files"]:
                self.job["files"].append(name)
        total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
        done = data.get("downloaded_bytes") or 0
        self.progress.emit({
            "status": "Downloading",
            "percent": min(int(done * 100 / total), 100) if total else 0,
            "size": f"{total / 1_048_576:.1f} MB" if total else "?",
            "speed": f"{(data.get('speed') or 0) / 1_048_576:.2f} MB/s",
        })

    def run(self):
        job = self.job
        try:
            Path(job["folder"]).mkdir(parents=True, exist_ok=True)
            limit = job.get("limit")
            if job["choice"] == -3:
                photos.download(job["url"], job["folder"], self.hook)
            elif job["choice"] == -2:
                files.download(job["url"], job["folder"], self.hook, limit)
            else:
                engine.download(job["url"], height=job["choice"] if job["choice"] > 0 else None,
                                audio_only=job["choice"] == -1, folder=Path(job["folder"]),
                                hook=self.hook, tag=f" {job['label']}", limit=limit)
            self.ended.emit("Done", "")
        except Exception as error:
            if self.stop_as:
                self.ended.emit(self.stop_as, "")
            else:
                self.ended.emit("Failed", str(error))


class HomePage(QWidget):
    link_received = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Internet Downloader My Version")
        self.resize(900, 820)
        self.folder = engine.DOWNLOAD_DIR
        self.url = ""

        self.link = QLineEdit(placeholderText="Paste video link here")
        self.check_button = QPushButton("Check")
        self.playlist = QCheckBox("Download whole playlist")
        self.limit = QComboBox()
        for text, value in (("Speed: Unlimited", None), ("256 KB/s", 262_144),
                            ("512 KB/s", 524_288), ("1 MB/s", 1_048_576), ("5 MB/s", 5_242_880)):
            self.limit.addItem(text, value)
        self.entries = []  # (url, title) of playlist videos
        self.catch = QCheckBox("Catch copied video links")
        self.catch.setChecked(True)
        self.sort = QCheckBox("Sort into folders (Video, Music, Documents...)")
        self.sort.setChecked(True)
        self.later = QCheckBox("Start later at:")
        self.start_time = QDateTimeEdit(QDateTime.currentDateTime().addSecs(3600),
                                        displayFormat="dd MMM yyyy  hh:mm AP", calendarPopup=True)
        self.thumbnail = QLabel(alignment=Qt.AlignCenter)
        self.title = QLabel(wordWrap=True, alignment=Qt.AlignCenter)
        self.quality = QComboBox()
        self.folder_label = QLabel(f"Save to: {self.folder}")
        self.folder_button = QPushButton("Change folder")
        self.download_button = QPushButton("Download", enabled=False)
        self.jobs = self.load_history()
        self.workers = {}  # id(job) -> running worker
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Name", "Size", "Speed", "Progress", "Status"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.status = QLabel("Ready", wordWrap=True)

        ui.build(self, (("Pause", self.pause), ("Resume", self.resume),
                        ("Cancel", self.cancel), ("Remove from list", self.remove)))

        self.check_button.clicked.connect(self.check)
        self.link.returnPressed.connect(self.check)
        self.link.textChanged.connect(lambda: self.download_button.setEnabled(False))
        self.download_button.clicked.connect(self.start_download)
        self.folder_button.clicked.connect(self.change_folder)
        self.refresh()
        self.setup_tray()
        self.link_received.connect(self.take_link)
        QApplication.clipboard().dataChanged.connect(self.clipboard_changed)
        try:
            bridge.start(self.link_received.emit)
        except OSError:
            self.status.setText("Browser link is off: is the app already running?")
        self.timer = QTimer(self, interval=5000)
        self.timer.timeout.connect(self.check_schedule)
        self.timer.start()

    def set_busy(self, busy):
        for widget in (self.link, self.check_button, self.quality,
                       self.folder_button, self.download_button):
            widget.setEnabled(not busy)

    def check(self):
        self.url = self.link.text().strip()
        if not self.url:
            return
        self.set_busy(True)
        self.quality.clear()
        self.status.setText("Checking...")
        self.worker = CheckWorker(self.url, self.playlist.isChecked())
        self.worker.done.connect(self.show_info)
        self.worker.failed.connect(self.show_error)
        self.worker.start()

    def show_info(self, info, image):
        self.set_busy(False)
        self.title.setText(info.get("title") or "Untitled")
        pixmap = QPixmap()
        if image and pixmap.loadFromData(image):
            self.thumbnail.setPixmap(pixmap.scaled(360, 200, Qt.KeepAspectRatio,
                                                   Qt.SmoothTransformation))
        else:
            self.thumbnail.clear()
        self.quality.clear()
        self.entries = []
        if info.get("photo"):
            self.quality.addItem("Photos", -3)
            self.status.setText("No video found. Click Download to get the photos.")
            return
        if info.get("direct"):
            self.quality.addItem(f"File ({info['size'] / 1_048_576:.1f} MB)", -2)
            self.status.setText("Click Download")
            return
        if "entries" in info:
            self.entries = [(e["url"], e.get("title") or e["url"])
                            for e in info["entries"] if e and e.get("url")]
            for text, value in (("Best", 0), ("1080p", 1080), ("720p", 720),
                                ("480p", 480), ("Audio only (MP3)", -1)):
                self.quality.addItem(text, value)
            self.status.setText(f"{len(self.entries)} videos found")
            return
        heights = engine.get_qualities(info)
        for height in heights:
            self.quality.addItem(engine.quality_label(info, height)
                                 + engine.quality_size(info, height), height)
        if not heights:
            self.quality.addItem("Best available", 0)
        self.quality.addItem("Audio only (MP3)" + engine.quality_size(info, -1), -1)
        self.status.setText("Choose a quality and click Download")

    def change_folder(self):
        chosen = QFileDialog.getExistingDirectory(self, "Select folder", str(self.folder))
        if chosen:
            self.folder = Path(chosen)
            self.folder_label.setText(f"Save to: {self.folder}")

    def start_download(self):
        choice = self.quality.currentData()
        label = {-2: "File", -1: "MP3"}.get(choice, self.quality.currentText().split("  (")[0])
        start_at = self.start_time.dateTime().toSecsSinceEpoch() if self.later.isChecked() else 0
        added = 0
        for url, title in self.entries or [(self.url, self.title.text())]:
            folder = str(self.folder / category(choice, title)
                         if self.sort.isChecked() else self.folder)
            if any(j["url"] == url and j["label"] == label and j["folder"] == folder
                   and j["status"] not in ("Done", "Cancelled") for j in self.jobs):
                continue
            self.jobs.append({"url": url, "choice": choice, "label": label, "folder": folder,
                              "title": title, "percent": 0, "size": "", "speed": "",
                              "status": "Scheduled" if start_at > time.time() else "Queued",
                              "start_at": start_at, "files": [],
                              "limit": self.limit.currentData()})
            added += 1
        self.status.setText(f"Added {added} download(s).")
        if added:
            self.show_page(1)
        self.start_queued()

    def clipboard_changed(self):
        text = QApplication.clipboard().text().strip()
        sites = ("youtube.com/watch", "youtube.com/shorts", "youtu.be/", "facebook.com/reel",
                 "facebook.com/watch", "/videos/", "fb.watch", "instagram.com/reel",
                 "instagram.com/p/")
        if (self.catch.isChecked() and text.startswith("http") and len(text.split()) == 1
                and any(site in text for site in sites) and text != self.link.text()):
            self.take_link(text)

    def take_link(self, url):
        self.open_window()
        if not self.check_button.isEnabled():
            self.status.setText("Busy checking. Send the link again in a moment.")
            return
        self.show_page(0)
        self.link.setText(url)
        self.check()

    def check_schedule(self):
        due = [j for j in self.jobs
               if j["status"] == "Scheduled" and j["start_at"] <= time.time()]
        for job in due:
            job["status"] = "Queued"
        if due:
            self.start_queued()

    def setup_tray(self):
        self.quitting = False
        icon = self.style().standardIcon(QStyle.SP_ArrowDown)
        self.setWindowIcon(icon)
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip(self.windowTitle())
        menu = QMenu(self)
        menu.addAction("Open", self.open_window)
        menu.addAction("Quit", self.quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: reason == QSystemTrayIcon.Trigger and self.open_window())
        self.tray.show()

    def open_window(self):
        self.showNormal()
        self.activateWindow()

    def quit_app(self):
        self.quitting = True
        self.close()
        QApplication.quit()

    def start_queued(self):
        for job in self.jobs:
            if len(self.workers) >= MAX_ACTIVE:
                break
            if job["status"] == "Queued":
                job["status"] = "Starting"
                worker = DownloadWorker(job)
                self.workers[id(job)] = worker
                worker.progress.connect(lambda data, j=job: self.on_progress(j, data))
                worker.ended.connect(lambda state, msg, j=job: self.on_ended(j, state, msg))
                worker.start()
        self.refresh()
        self.save_history()

    def on_progress(self, job, data):
        job.update(data)
        self.refresh()

    def on_ended(self, job, state, message):
        worker = self.workers.pop(id(job))
        worker.wait()
        job["status"], job["speed"] = state, ""
        if state == "Done":
            job["percent"] = 100
        elif state == "Cancelled":
            self.delete_partial(job)
        elif state == "Failed":
            self.status.setText(message[:300])
        if state in ("Done", "Failed"):
            self.tray.showMessage(f"Download {state.lower()}", job["title"][:100])
        self.start_queued()

    def selected(self):
        row = self.table.currentRow()
        return self.jobs[row] if 0 <= row < len(self.jobs) else None

    def stop(self, state):
        job = self.selected()
        if not job or job["status"] in ("Done", "Cancelled"):
            return
        if id(job) in self.workers:
            self.workers[id(job)].stop_as = state
        else:
            job["status"] = state
            if state == "Cancelled":
                self.delete_partial(job)
            self.start_queued()

    def pause(self):
        self.stop("Paused")

    def cancel(self):
        self.stop("Cancelled")

    def resume(self):
        job = self.selected()
        if job and job["status"] in ("Paused", "Failed"):
            job["status"] = "Queued"
            self.start_queued()

    def remove(self):
        job = self.selected()
        if job and id(job) not in self.workers:
            self.jobs.remove(job)  # downloaded files stay on disk
            self.refresh()
            self.save_history()

    def delete_partial(self, job):
        for name in job["files"]:
            for path in (Path(name), Path(name + ".part"), Path(name + ".ytdl")):
                path.unlink(missing_ok=True)
        job["files"] = []

    def refresh(self):
        self.table.setRowCount(len(self.jobs))
        for row, job in enumerate(self.jobs):
            texts = {0: f"{job['title']} [{job['label']}]", 1: job["size"],
                     2: job["speed"], 4: job["status"]}
            for column, text in texts.items():
                self.table.setItem(row, column, QTableWidgetItem(text))
            bar = QProgressBar()
            bar.setValue(job["percent"])
            self.table.setCellWidget(row, 3, bar)

    def load_history(self):
        try:
            jobs = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        for job in jobs:
            if job["status"] not in ("Done", "Cancelled", "Failed", "Scheduled"):
                job["status"], job["speed"] = "Paused", ""
        return jobs

    def save_history(self):
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        HISTORY_FILE.write_text(json.dumps(self.jobs), encoding="utf-8")

    def closeEvent(self, event):
        if not self.quitting and QSystemTrayIcon.isSystemTrayAvailable():
            event.ignore()  # keep running in the tray
            self.hide()
            self.tray.showMessage(self.windowTitle(), "Still running here. Right-click to Quit.")
            return
        for worker in self.workers.values():
            worker.stop_as = "Paused"
        self.save_history()
        for worker in list(self.workers.values()):
            worker.wait(5000)
        event.accept()

    def show_error(self, message):
        self.set_busy(False)
        self.download_button.setEnabled(self.quality.count() > 0)
        self.status.setText(message[:300])


if __name__ == "__main__":
    import signal
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # let Ctrl+C stop the app
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    window = HomePage()
    window.show()
    sys.exit(app.exec())