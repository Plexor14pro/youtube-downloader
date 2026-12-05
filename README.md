<p align="center">
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-0078D4?style=for-the-badge&logo=windows&logoColor=white" alt="Platform"/>
  <img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="License"/>
</p>

<h1 align="center">YouTube Downloader</h1>

<p align="center">
  Descarga videos, playlists y audio con una GUI limpia o por CLI. Hecho en Python con yt-dlp.
</p>

---

### Acerca de

Aplicacion de escritorio ligera para descargar videos rapidamente. Funciona con YouTube y con cualquier sitio soportado por yt-dlp. Incluye interfaz grafica (Tkinter) y una interfaz de linea de comandos para automatizacion.

### Funciones

- Descarga de video en varias calidades (360p a 2160p o la mejor disponible)
- Descarga solo de audio en M4A, MP3, OPUS o WAV
- Soporte de playlists completas (con subcarpeta por playlist)
- Cola de descargas en la GUI
- Boton de cancelar descargas en curso
- Deteccion automatica de ffmpeg/ffprobe/deno (PATH, WinGet, variables de entorno)
- Barra de progreso con velocidad y tiempo estimado
- Verificacion del archivo final (video + audio) con ffprobe
- Reanudacion de descargas parciales
- Funciona en Windows, Linux y macOS

### Tecnologias

- **Python 3.10+**
- **Tkinter** - interfaz grafica
- **yt-dlp** - extraccion y descarga
- **ffmpeg** - fusion de pistas y conversion de audio

### Instalacion

    git clone https://github.com/Plexor14pro/youtube-downloader.git
    cd youtube-downloader
    pip install -r requirements.txt

Necesitas ffmpeg instalado y disponible en el PATH (o en una variable de entorno FFMPEG_DIR).

### Uso

Modo GUI (sin argumentos):

    python main.py

Modo CLI:

    python main.py "https://youtube.com/watch?v=..."
    python main.py "https://url" -q 720 -o C:\Videos
    python main.py "https://url" -a -f mp3
    python main.py "https://url/playlist" -p
    python main.py "https://url1" "https://url2" --playlist
    python main.py "https://url" --list-formats
    python main.py "https://url" -F 137

Opciones principales:

- -q, --quality: best, 2160p, 1440p, 1080p, 720p, 480p, 360p
- -o, --output: carpeta de destino
- -a, --audio-only: descargar solo audio
- -f, --audio-format: m4a, mp3, opus, wav
- -p, --playlist: descargar la playlist completa
- -u, --url: URL adicional (se puede repetir)
- -F, --format: ID de formato exacto (se combina con el mejor audio)
- --list-formats: mostrar los formatos disponibles

### Estructura

    config.py      Configuracion, calidades, formatos y deteccion de dependencias
    downloader.py  Logica de descarga, cancelacion y verificacion
    gui.py         Interfaz grafica con cola
    main.py        Punto de entrada GUI/CLI
    utils.py       Utilidades compartidas
    tests/         Pruebas con pytest

### Tests

    pip install -r requirements-dev.txt
    python -m pytest

### Roadmap

- [x] Soporte de playlists
- [x] Extraccion de audio en varios formatos
- [x] Cola de descargas
- [x] Seleccion de calidad
- [x] Cancelar descargas
- [x] Selector de formatos por video
- [ ] Historial de descargas

### Licencia

Distribuido bajo licencia MIT. Ver el archivo LICENSE.
