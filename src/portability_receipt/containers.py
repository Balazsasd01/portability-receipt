"""Run a committed snapshot in a local Linux Python image."""

import json
import subprocess
import uuid

from .cli import ALLOW_ENV, InputError

BOOTSTRAP = """
import os, shutil, sys
shutil.copytree('/snapshot', '/work/case')
os.chdir(sys.argv[1])
os.execvp(sys.argv[2], sys.argv[2:])
"""


def inspect_image(image):
    if not image or image.startswith("-"):
        raise InputError("Expected a local Docker image")
    try:
        info = subprocess.check_output(
            ["docker", "image", "inspect", image], stderr=subprocess.PIPE, timeout=30
        )
        record = json.loads(info)[0]
    except (OSError, subprocess.SubprocessError) as exc:
        raise InputError(
            "Start Docker and pull the selected Python image first"
        ) from exc
    if record["Os"] != "linux":
        raise InputError("Expected a Linux Python image")
    return {"id": record["Id"], "arch": record["Architecture"], "os": record["Os"]}


def invocation(image, work, cwd, checkout, env, command):
    def inside(value):
        return (
            value.replace(str(work), "/work/case").replace("\\", "/")
            if str(work) in value
            else value
        )

    name = "receipt-" + uuid.uuid4().hex
    args = [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--name",
        name,
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user=65534:65534",
        "--pids-limit=128",
        "--memory=1g",
        "--cpus=1",
        "--tmpfs",
        "/work:rw,exec,nosuid,size=512m,mode=1777",
        "--mount",
        f"type=bind,src={work},dst=/snapshot,readonly",
        "--entrypoint",
        "python",
    ]
    for key, value in env.items():
        if key not in ALLOW_ENV:
            args.extend(["--env", key + "=" + inside(value)])
    args.extend([image, "-c", BOOTSTRAP, inside(str(cwd))])
    args.extend(
        arg.replace("{python}", "python").replace("{repo}", inside(str(checkout)))
        for arg in command
    )
    return name, args


def cleanup(name):
    subprocess.run(
        ["docker", "rm", "-f", name], check=False, timeout=15, capture_output=True
    )
