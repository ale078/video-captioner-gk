import argparse
import shutil
import subprocess
import sys
from pathlib import Path


# Todos los scripts auxiliares se resuelven desde la carpeta de este archivo.
PROJECT_DIR = Path(__file__).resolve().parent


# Ejemplo: generación completa con transcripción automática.
# python main.py --voice input/Audio.aac --music input/musica.mp3 --video input/fondo.mp4 --output output/video_final.mp4 --language es
#
# Ejemplo: uso de subtítulos SRT existentes sin ejecutar la transcripción.
# python main.py --voice input/Audio.aac --music input/musica.mp3
#   --video input/fondo.mp4 --subtitles output/subtitulos.srt
#   --output output/video_final1.mp4 --music-volume 0.12


def existing_file(value: str) -> Path:
    """Convierte una ruta recibida por consola en una ruta absoluta existente."""
    path = Path(value).resolve()

    if not path.is_file():
        raise argparse.ArgumentTypeError(
            f"No existe el archivo: {path}"
        )

    return path


def volume_value(value: str) -> float:
    """Valida que el volumen sea un número dentro del rango admitido."""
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


def run_script(script_name: str, arguments: list[str]) -> None:
    """Ejecuta un script Python auxiliar con los argumentos indicados."""
    script_path = PROJECT_DIR / script_name

    if not script_path.is_file():
        raise FileNotFoundError(
            f"No se encuentra el script: {script_path}"
        )

    subprocess.run(
        [sys.executable, str(script_path), *arguments],
        check=True,
    )


def main() -> None:
    """Coordina la transcripción opcional y la generación del video final."""
    parser = argparse.ArgumentParser(
        description=(
            "Genera un video con voz, música y subtítulos "
            "mediante transcripción local."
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
        "--output",
        type=Path,
        default=Path("output/video_final.mp4"),
    )
    parser.add_argument(
        "--model",
        default="small",
    )
    parser.add_argument(
        "--language",
        default=None,
        help="Idioma de la voz: en, es, etc. Omitir para detectar.",
    )
    parser.add_argument(
        "--music-volume",
        type=volume_value,
        default=0.12,
    )
    parser.add_argument(
        "--subtitles",
        type=existing_file,
        default=None,
        help="Usar un SRT existente y omitir la transcripción.",
    )

    args = parser.parse_args()

    if not shutil.which("ffmpeg"):
        parser.error(
            "FFmpeg no está disponible. "
            "Comprueba que 'ffmpeg -version' funcione."
        )

    # Resolver la salida evita compararla con rutas relativas o rutas diferentes.
    output = args.output.resolve()

    if output.suffix.lower() != ".mp4":
        parser.error("La salida debe terminar en .mp4.")

    # Evitar sobrescribir archivos de entrada.
    inputs = {args.voice, args.music, args.video}

    if args.subtitles:
        inputs.add(args.subtitles)

    if output in inputs:
        parser.error(
            "El archivo de salida no puede ser una entrada."
        )

    # Cada video tendrá sus propios subtítulos:
    # video_final.mp4 -> video_final.srt
    subtitles = args.subtitles or output.with_suffix(".srt")

    if not args.subtitles:
        transcript = subtitles.with_suffix(".txt")

        if subtitles in inputs or transcript in inputs:
            parser.error(
                "Los archivos de transcripción sobrescribirían "
                "una entrada. Elige otro nombre de salida."
            )

    output.parent.mkdir(parents=True, exist_ok=True)

    try:
        if args.subtitles:
            # Si se entrega un SRT, se omite por completo la etapa de transcripción.
            print(
                f"\n[1/2] Usando subtítulos existentes: {subtitles}",
                flush=True,
            )
        else:
            print(
                "\n[1/2] Transcribiendo la voz...",
                flush=True,
            )

            transcription_arguments = [
                "--audio", str(args.voice),
                "--output", str(subtitles),
                "--model", args.model,
            ]

            # Solo se pasa el idioma cuando el usuario lo indicó explícitamente.
            if args.language:
                transcription_arguments.extend(
                    ["--language", args.language]
                )

            run_script(
                "transcribe.py",
                transcription_arguments,
            )

        print(
            "\n[2/2] Generando el video...",
            flush=True,
        )

        run_script(
            "render.py",
            [
                "--voice", str(args.voice),
                "--music", str(args.music),
                "--video", str(args.video),
                "--subtitles", str(subtitles),
                "--output", str(output),
                "--music-volume", str(args.music_volume),
            ],
        )

        print("\nProceso completado.")
        print(f"Video: {output}")
        print(f"Subtítulos: {subtitles}")

    except subprocess.CalledProcessError as error:
        raise SystemExit(
            f"\nSe detuvo el proceso: una etapa falló "
            f"con código {error.returncode}. "
            "Revisa el error mostrado arriba."
        )
    except OSError as error:
        raise SystemExit(f"\nError: {error}")


if __name__ == "__main__":
    main()