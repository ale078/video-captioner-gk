import argparse
from pathlib import Path

from faster_whisper import WhisperModel


# Ejemplo: transcribir un audio y generar el SRT en la carpeta de salida.
# python transcribe.py --audio input/Audio.aac
#   --output output/subtitulos.srt --model small --language es


def srt_timestamp(seconds: float) -> str:
    """Convierte segundos a la marca de tiempo usada por los archivos SRT."""
    milliseconds = max(0, round(seconds * 1000))

    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    seconds, milliseconds = divmod(milliseconds, 1_000)

    return (
        f"{hours:02d}:{minutes:02d}:{seconds:02d},"
        f"{milliseconds:03d}"
    )


def transcribe(audio_path: Path, output_path: Path,
               model_name: str, language: str | None) -> None:
    """Transcribe el audio y crea archivos SRT y TXT con el texto detectado."""
    if not audio_path.is_file():
        raise FileNotFoundError(f"No existe el audio: {audio_path}")

    # Crear el directorio antes de guardar evita errores al usar rutas nuevas.
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Cargando modelo local: {model_name}")

    # CPU e int8 permiten ejecutar Whisper sin requerir una GPU de NVIDIA.
    model = WhisperModel(
        model_name,
        device="cpu",
        compute_type="int8",
    )

    segments, info = model.transcribe(
        str(audio_path),
        language=language,
        beam_size=5,
    )

    print(f"Idioma detectado: {info.language}")

    # Los bloques alimentan el SRT; las líneas forman el texto plano.
    subtitle_blocks = []
    transcript_lines = []

    for segment in segments:
        # Normalizar espacios elimina saltos y espacios redundantes del segmento.
        text = " ".join(segment.text.split())

        if not text:
            continue

        index = len(subtitle_blocks) + 1

        subtitle_blocks.append(
            f"{index}\n"
            f"{srt_timestamp(segment.start)} --> "
            f"{srt_timestamp(segment.end)}\n"
            f"{text}\n\n"
        )
        transcript_lines.append(text)

        print(f"[{segment.start:.1f}s] {text}")

    if not subtitle_blocks:
        raise RuntimeError(
            "No se detectó texto. Revisa la grabación."
        )

    # Escribir ambos formatos permite reutilizar los subtítulos o solo su texto.
    output_path.write_text(
        "".join(subtitle_blocks),
        encoding="utf-8",
    )

    output_path.with_suffix(".txt").write_text(
        "\n".join(transcript_lines),
        encoding="utf-8",
    )

    print(f"\nSubtítulos guardados en: {output_path}")


def main():
    """Define y procesa los parámetros de la línea de comandos."""
    parser = argparse.ArgumentParser(
        description="Transcribe voz localmente y genera subtítulos SRT."
    )
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output/subtitulos.srt"),
    )
    parser.add_argument("--model", default="small")
    parser.add_argument(
        "--language",
        default=None,
        help="Por ejemplo: es o en. Omitir para detectar.",
    )

    args = parser.parse_args()

    transcribe(
        args.audio,
        args.output,
        args.model,
        args.language,
    )


if __name__ == "__main__":
    main()