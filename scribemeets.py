"""scribemeets — CLI para grabar, transcribir y resumir reuniones (uso personal)."""
import argparse
import sys
from pathlib import Path

import config
from core import naming


def _read_text(path):
    return Path(path).read_text(encoding="utf-8")


def cmd_record(args):
    from core import recorder
    out = naming.next_versioned_path(config.RECORDINGS_DIR, args.title, "wav")
    info = recorder.record(out, duration=args.duration)
    print(f"[OK] Grabacion: {info['path']}  ({info['seconds']}s)")
    print(f"     sistema={info['system_captured']}  microfono={info['mic_captured']}")
    if info["errors"]:
        print("     avisos:", "; ".join(info["errors"]))
    return out


def cmd_transcribe(args, wav=None):
    from core import transcriber
    wav = wav or args.wav
    title = args.title or Path(wav).stem
    print(f"[..] Transcribiendo {wav} (modelo={args.model or config.WHISPER_MODEL})...")
    result = transcriber.transcribe(wav, model_size=args.model, language=args.lang)
    md = transcriber.to_markdown(result, title)
    out = naming.next_versioned_path(config.OUTPUT_DIR, f"{title}_transcripcion", "md")
    out.write_text(md, encoding="utf-8")
    print(f"[OK] Transcripcion: {out}")
    return out


def cmd_summarize(args, transcript=None):
    from core import summarizer
    transcript = transcript or args.transcript
    title = args.title or Path(transcript).stem
    text = _read_text(transcript)
    print(f"[..] Resumiendo con {config.ANTHROPIC_MODEL}...")
    summary = summarizer.summarize(text, title=title)
    md = summarizer.to_markdown(summary, title)
    out = naming.next_versioned_path(config.OUTPUT_DIR, f"{title}_resumen", "md")
    out.write_text(md, encoding="utf-8")
    print(f"[OK] Resumen: {out}")
    return out


def cmd_run(args):
    wav = cmd_record(args)
    transcript = cmd_transcribe(args, wav=str(wav))
    cmd_summarize(args, transcript=str(transcript))


def cmd_verify(args):
    from tests import smoke_test
    return smoke_test.main()


def cmd_widget(args):
    from widget import main as widget_main
    widget_main()


def build_parser():
    p = argparse.ArgumentParser(prog="scribemeets", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("record", help="Graba loopback + microfono a WAV")
    pr.add_argument("--title", default="reunion")
    pr.add_argument("--duration", type=float, default=None, help="segundos (omitir = hasta ENTER)")
    pr.set_defaults(func=cmd_record)

    pt = sub.add_parser("transcribe", help="Transcribe un WAV")
    pt.add_argument("wav")
    pt.add_argument("--title", default=None)
    pt.add_argument("--model", default=None)
    pt.add_argument("--lang", default=None)
    pt.set_defaults(func=cmd_transcribe)

    ps = sub.add_parser("summarize", help="Resume una transcripcion")
    ps.add_argument("transcript")
    ps.add_argument("--title", default=None)
    ps.set_defaults(func=cmd_summarize)

    pa = sub.add_parser("run", help="Graba -> transcribe -> resume")
    pa.add_argument("--title", default="reunion")
    pa.add_argument("--duration", type=float, default=None)
    pa.add_argument("--model", default=None)
    pa.add_argument("--lang", default=None)
    pa.set_defaults(func=cmd_run)

    pv = sub.add_parser("verify", help="Corre el smoke test end-to-end")
    pv.set_defaults(func=cmd_verify)

    pw = sub.add_parser("widget", help="Abre el widget flotante (pastilla arrastrable)")
    pw.set_defaults(func=cmd_widget)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(0 if main() is not False else 1)
