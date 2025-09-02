import os
import tempfile
from flask import Flask, request, send_file, jsonify
from werkzeug.utils import secure_filename
import yt_dlp

app = Flask(__name__)

@app.get("/")
def root():
    return jsonify({"status": "ok"}), 200

@app.post("/descargar")
def descargar_mp3():
    data = request.get_json(silent=True) or {}
    url = data.get("url")
    if not url or not isinstance(url, str):
        return jsonify({"error": "Falta 'url' en JSON"}), 400

    # Directorio temporal (Render permite escritura en /var/tmp o /tmp)
    base_tmp = "/var/tmp" if os.path.isdir("/var/tmp") else "/tmp"
    tmpdir = tempfile.mkdtemp(prefix="ytmp3_", dir=base_tmp)

    # Plantilla de salida y opciones de yt-dlp
    outtmpl = os.path.join(tmpdir, "%(title).200s.%(ext)s")
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": outtmpl,
        "extract_audio": True,
        "audio_format": "mp3",
        "cookiefile": "cookies.txt",  # ← Aquí se usa el archivo de cookies
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "0"},
            {"key": "FFmpegMetadata"},
            {"key": "EmbedThumbnail"},
        ],
        "writethumbnail": True,
        "addmetadata": True,
        "prefer_ffmpeg": True,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            title = info.get("title", "audio")
            safe_title = secure_filename(title)
            mp3_path = os.path.join(tmpdir, f"{safe_title}.mp3")

            # Si el nombre final no coincide exactamente, busca el archivo .mp3 en la carpeta
            if not os.path.isfile(mp3_path):
                for f in os.listdir(tmpdir):
                    if f.lower().endswith(".mp3"):
                        mp3_path = os.path.join(tmpdir, f)
                        break

            if not os.path.isfile(mp3_path):
                return jsonify({"error": "No se generó el MP3"}), 500

        # Enviar como archivo adjunto
        return send_file(
            mp3_path,
            mimetype="audio/mpeg",
            as_attachment=True,
            download_name=os.path.basename(mp3_path)
        )

    except yt_dlp.utils.DownloadError as e:
        return jsonify({"error": "Error descargando", "detalle": str(e)[:300]}), 400
    except Exception as e:
        return jsonify({"error": "Fallo interno", "detalle": str(e)[:300]}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=port)
