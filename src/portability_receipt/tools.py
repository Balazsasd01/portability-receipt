import argparse
import json
from pathlib import Path

from .analysis import brief
from .cli import InputError
from .reports import explain, read, render_saved, serve


def main():
    parser = argparse.ArgumentParser(
        description="Read a saved local Portability Receipt report."
    )
    parser.add_argument(
        "action", choices=["mcp", "explain", "brief", "tests", "render"]
    )
    parser.add_argument("path", type=Path)
    parser.add_argument("--output", type=Path, help="New .html file for render")
    parser.add_argument("--model")
    parser.add_argument("--stream", choices=["ollama", "lm-studio"])
    parser.add_argument("--change", default="differences")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    try:
        if args.action == "render":
            target = args.output or args.path.with_suffix(".html")
            if target.suffix.lower() != ".html":
                parser.error("Choose an .html output file")
            html = render_saved(args.path)
            with target.open("x", encoding="utf8") as stream:
                stream.write(html)
            print(target)
            return
        if args.output is not None:
            parser.error("--output requires render")
        report = read(args.path)
        if args.action == "tests":
            from .evidence import page

            if report["schema"] != "receipt-suite/v1":
                parser.error("tests requires a fixed-suite JSON report")
            print(
                json.dumps(page(report, args.change, args.offset, args.limit), indent=2)
            )
        elif args.action == "mcp":
            serve(report)
        elif args.action == "brief":
            print(brief(report))
        elif args.stream:
            from .local import stream

            for chunk in stream(args.path, args.stream, args.model):
                print(chunk, end="", flush=True)
            print()
        elif not args.model:
            parser.error("Specify --model for local generation")
        else:
            explain(args.path, args.model)
    except FileExistsError:
        parser.error("Output already exists. Choose a new path with --output")
    except ImportError:
        parser.error("Install the mcp extra first: pip install '.[mcp]'")
    except (OSError, ValueError, InputError, KeyError, AttributeError) as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()
