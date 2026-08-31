"""
Запись ID3-метаданных (название, исполнитель, альбом, год, жанр)
и обложки в уже сохранённый MP3-файл.
"""

from mutagen.id3 import ID3, ID3NoHeaderError, TIT2, TPE1, TALB, TDRC, TCON, APIC


def write_metadata(mp3_path, title="", artist="", album="", year="", genre="", cover_path=None):
    try:
        tags = ID3(mp3_path)
    except ID3NoHeaderError:
        tags = ID3()

    if title:
        tags.setall("TIT2", [TIT2(encoding=3, text=title)])
    if artist:
        tags.setall("TPE1", [TPE1(encoding=3, text=artist)])
    if album:
        tags.setall("TALB", [TALB(encoding=3, text=album)])
    if year:
        tags.setall("TDRC", [TDRC(encoding=3, text=str(year))])
    if genre:
        tags.setall("TCON", [TCON(encoding=3, text=genre)])

    if cover_path:
        with open(cover_path, "rb") as f:
            cover_data = f.read()
        mime = "image/png" if cover_path.lower().endswith(".png") else "image/jpeg"
        tags.delall("APIC")
        tags.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=cover_data))

    tags.save(mp3_path, v2_version=3)