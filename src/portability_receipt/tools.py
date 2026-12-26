import argparse
from pathlib import Path

from .analysis import brief
from .cli import InputError
from .reports import explain, read, serve


def main():
    parser = argparse.ArgumentParser(
        description="Read a saved local Portability Receipt report."
    )
    parser.add_argument("action", choices=["mcp", "explain", "brief"])
    parser.add_argument("path", type=Path)
    parser.add_argument("--model")
    parser.add_argument("--stream", choices=["ollama", "lm-studio"])
    args = parser.parse_args()
    try:
        read(args.path)
        if args.action == "mcp":
            serve(args.path.resolve())
        elif args.action == "brief":
            print(brief(read(args.path)))
        elif args.stream:
            from .local import stream

            for chunk in stream(args.path, args.stream, args.model):
                print(chunk, end="", flush=True)
            print()
        elif not args.model:
            parser.error("Specify --model for local generation")
        else:
            explain(args.path, args.model)
    except ImportError:
        parser.error("Install the mcp extra first: pip install '.[mcp]'")
    except (OSError, ValueError, InputError, KeyError, AttributeError) as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()
