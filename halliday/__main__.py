"""Command-line entry points for single texts, directories, and the searchable bilingual code catalogue."""
from __future__ import annotations
import argparse
import json
import logging
import sys
from pathlib import Path

from . import annotate, __version__
from .common import catalogue, DATA
from .io import input_text, save

LOG=logging.getLogger("halliday")


def parser() -> argparse.ArgumentParser:
    """Build explicit input modes; batch outputs preserve relative paths so equal basenames do not collide."""
    cli=argparse.ArgumentParser(prog="python -m halliday",description="English systemic-functional text annotation")
    cli.add_argument("--version",action="version",version=__version__)
    commands=cli.add_subparsers(dest="command",required=True)
    for cmd in ("annotate","batch"):
        p=commands.add_parser(cmd)
        if cmd=="annotate":
            g=p.add_mutually_exclusive_group(required=True)
            g.add_argument("--input",type=Path)
            g.add_argument("--text")
            g.add_argument("--stdin",action="store_true")
        else:
            p.add_argument("--input",type=Path,required=True,help="Recursively read *.txt")
            p.add_argument("--profiles",type=Path,help="Per-text JSON settings in a parallel directory with matching stems")
        p.add_argument("--output",type=Path,required=cmd=="batch")
        p.add_argument("--format",choices=("json","xml"))
        p.add_argument("--config",type=Path)
        p.add_argument("--model")
        p.add_argument("--systems",help="Comma-separated code families, e.g. C,D,F,G,JT")
        p.add_argument("--statuses",help="Comma-separated evidence statuses")
        p.add_argument("--overwrite",action="store_true",help="Replace existing derived outputs")
    p=commands.add_parser("catalogue")
    p.add_argument("--family",help="Optional code prefix, e.g. JT")
    p.add_argument("--code",help="Single stable code")
    p.add_argument("--output",type=Path)
    p=commands.add_parser("book")
    p.add_argument("--output",type=Path)
    return cli


def emit(path: Path | None, value: dict, fmt: str, overwrite: bool=False) -> None:
    """Write safely to disk or to UTF-8 stdout. Logs are always on stderr."""
    if path:
        save(path,value,fmt,overwrite)
        LOG.info("Saved %s",path.resolve())
    elif fmt=="json":
        print(json.dumps(value,ensure_ascii=False,indent=1))
    else:
        from xml.etree.ElementTree import tostring
        from .io import xml_node
        print(tostring(xml_node("halliday",value),encoding="unicode"))


def run(args) -> int:
    """Return a nonzero exit code on any failed file, preserving successful batch results."""
    if args.command in {"catalogue","book"}:
        if args.command=="book":
            result=json.loads((DATA/"book_sections.json").read_text(encoding="utf8"))
            from .semantics import theoretical_metadata
            result["framework_coordinates_and_scope"]=theoretical_metadata()
        else:
            result={k:v for k,v in catalogue().items() if (not args.family or k.split("-")[0]==args.family)
                    and (not args.code or k==args.code)}
            if not result:
                raise ValueError("No matching catalogue entries.")
        emit(args.output,result,"json")
        return 0
    cfg=json.loads(input_text(args.config)) if args.config else {}
    if not isinstance(cfg,dict):
        raise ValueError("Config must be a JSON object.")
    for key in ("model","systems","statuses"):
        arg=getattr(args,key)
        if arg is not None:
            cfg[key]=arg.split(",") if key!="model" else arg
    fmt=args.format or ("xml" if args.output and args.output.suffix.lower()==".xml" else "json")
    if args.command=="annotate":
        if args.output and any(x and x.resolve()==args.output.resolve() for x in (args.input,args.config)):
            raise ValueError("The annotation output must differ from the source and configuration.")
        source=input_text(args.input) if args.input else sys.stdin.buffer.read().decode("utf-8-sig") if args.stdin else args.text
        emit(args.output,annotate(source,cfg),fmt,args.overwrite)
        return 0
    if not args.input.is_dir():
        raise ValueError(f"Missing input directory: {args.input}")
    if args.profiles and not args.profiles.is_dir():
        raise ValueError(f"Missing profile directory: {args.profiles}")
    paths=sorted(args.input.rglob("*.txt"))
    if not paths:
        raise ValueError("Batch contains no .txt inputs.")
    success=0
    for path in paths:
        out=args.output/path.relative_to(args.input).with_suffix("."+fmt)
        try:
            if args.config and out.resolve()==args.config.resolve():
                raise ValueError("The target would replace the configuration.")
            if out.exists() and not args.overwrite:
                raise FileExistsError(f"Output already exists: {out}")
            settings=dict(cfg)
            if args.profiles:
                profile=args.profiles/path.relative_to(args.input).with_suffix(".json")
                if profile.exists():
                    extra=json.loads(input_text(profile))
                    if not isinstance(extra,dict):
                        raise ValueError("Profile must be a JSON object.")
                    settings={**settings,**extra}
                    for name in ("model","systems","statuses"):
                        if getattr(args,name) is not None:
                            settings[name]=cfg[name]
            emit(out,annotate(input_text(path),settings),fmt,args.overwrite)
            success+=1
        except Exception:
            # A parser/model failure on one input should leave subsequent texts processable.
            LOG.exception("Failed input %s",path)
    LOG.info("Batch: %d succeeded, %d failed; directory %s",success,len(paths)-success,args.output.resolve())
    return int(success!=len(paths))


def main() -> None:
    """Keep stdout machine-readable and report actionable input, I/O and model errors on stderr."""
    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO,format="%(levelname)s %(message)s")
    try:
        status=run(parser().parse_args())
    except (ValueError,OSError,ImportError,RuntimeError) as exc:
        LOG.error("%s",exc)
        status=2
    raise SystemExit(status)


if __name__=="__main__":
    main()
