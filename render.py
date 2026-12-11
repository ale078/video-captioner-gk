import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path


# Ejemplo: combinar todos los recursos y generar el MP4 final.
# python render.py --voice input/Audio.aac --music input/musica.mp3
#   --video input/fondo.mp4 --subtitles output/subtitulos.srt
#   --output output/video_final.mp4 --music-volume 0.12


def existing_file(value: str) -> Path:
    """Convierte una ruta recibida por consola en una ruta absoluta existente."""
    path = Path(value).resolve()

    if not path.is_file():
        raise argparse.ArgumentTypeError(
            f"No existe el archivo: {path}"
        )

    return path


def music_volume(value: str) -> float:
    """Valida que el nivel de música esté entre cero y uno."""
    try:
        volume = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "El volumen debe ser un número."
        )

    if not 0 <= volume <= 1:
        raise argparse.ArgumentTypeError(
            "El volumen debe estar entre 0 y 1."
        )

    return volume


def render(
    voice: Path,
    music: Path,
    video: Path,
    subtitles: Path,
    output: Path,
    volume: float,
) -> None:
    """Combina video, voz, música y subtítulos mediante FFmpeg."""
    ffmpeg = shutil.which("ffmpeg")

    if not ffmpeg:
        raise RuntimeError(
            "No se encuentra FFmpeg. "
            "Comprueba que 'ffmpeg -version' funcione."
        )

    output = output.resolve()

    if output.suffix.lower() != ".mp4":
        raise ValueError(
            "El archivo de salida debe terminar en .mp4."
        )

    if output in {voice, music, video, subtitles}:
        raise ValueError(
            "La salida no puede sobrescribir un archivo de entrada."
        )

    output.parent.mkdir(parents=True, exist_ok=True)

    # Copiamos los subtítulos a una ruta temporal sencilla.
    # Así evitamos problemas de escape con rutas de Windows
    # dentro del filtro de subtítulos.
    with tempfile.TemporaryDirectory(prefix="captioner_") as temp:
        temp_dir = Path(temp)
        shutil.copyfile(subtitles, temp_dir / "captions.srt")

        # Encadenamos los filtros de video y audio que leerá FFmpeg.
        filters = (
            # Escala el video sin cambiar su relación de aspecto y agrega subtítulos.
            "[0:v:0]"
            "setpts=PTS-STARTPTS,"
            "scale=trunc(iw/2)*2:trunc(ih/2)*2,"
            "subtitles=filename=captions.srt:"
            "force_style='FontName=Arial,FontSize=20,"
            "Outline=2,Shadow=0,MarginV=24'"
            "[video_out];"

            # Normaliza los tiempos de inicio de la voz.
            "[1:a:0]"
            "asetpts=PTS-STARTPTS"
            "[voice];"

            # Ajusta el volumen de la música antes de mezclarla.
            "[2:a:0]"
            "asetpts=PTS-STARTPTS,"
            f"volume={volume}"
            "[music];"

            # Mezcla ambos audios y limita el pico para evitar distorsión.
            "[voice][music]"
            "amix=inputs=2:duration=first:"
            "dropout_transition=0:normalize=0,"
            "alimiter=limit=0.95:level=0:latency=1"
            "[audio_out]"
        )

        command = [
            ffmpeg,
            "-hide_banner",
            "-y",

            # Entrada 0: el video de fondo se puede repetir hasta que termine el audio.
            "-stream_loop", "-1",
            "-i", str(video),

            # Entrada 1: voz sin repetir.
            "-i", str(voice),

            # Entrada 2: la música se repite mientras dure el contenido.
            "-stream_loop", "-1",
            "-i", str(music),

            "-filter_complex", filters,

            # Cada salida se toma de los nombres definidos en filter_complex.
            "-map", "[video_out]",
            "-map", "[audio_out]",

            # Configuración compatible con reproductores web y móviles.
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "23",
            "-pix_fmt", "yuv420p",

            "-c:a", "aac",
            "-b:a", "192k",

            "-shortest",
            "-movflags", "+faststart",

            str(output),
        ]

        print("Generando video...")
        print(f"Voz: {voice.name}")
        print(f"Música: {music.name}")
        print(f"Video: {video.name}")
        print(f"Factor de volumen de música: {volume}")
        print(f"Salida: {output}\n")

        subprocess.run(
            command,
            cwd=temp_dir,
            check=True,
        )

    print(f"\nVideo generado: {output}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Combina voz, música, video y subtítulos "
            "para generar un MP4 localmente."
        )
    )

    parser.add_argument(
        "--voice", type=existing_file, required=True
    )
    parser.add_argument(
        "--music", type=existing_file, required=True
    )
    parser.add_argument(
        "--video", type=existing_file, required=True
    )
    parser.add_argument(
        "--subtitles", type=existing_file, required=True
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output/video_final.mp4"),
    )
    parser.add_argument(
        "--music-volume",
        type=music_volume,
        default=0.12,
        help="Factor de volumen de música entre 0 y 1.",
    )

    args = parser.parse_args()

    try:
        render(
            voice=args.voice,
            music=args.music,
            video=args.video,
            subtitles=args.subtitles,
            output=args.output,
            volume=args.music_volume,
        )
    except subprocess.CalledProcessError as error:
        raise SystemExit(
            f"\nFFmpeg falló con código {error.returncode}. "
            "Revisa el mensaje de error mostrado arriba."
        )
    except (RuntimeError, ValueError, OSError) as error:
        raise SystemExit(f"\nError: {error}")


if __name__ == "__main__":
    main()