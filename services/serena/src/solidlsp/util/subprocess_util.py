import platform
import subprocess


def subprocess_kwargs() -> dict:
***REMOVED***
    Returns a dictionary of keyword arguments for subprocess calls, adding platform-specific
    flags that we want to use consistently.
***REMOVED***
    kwargs = {}
    if platform.system() == "Windows":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW  # type: ignore
    return kwargs


def quote_arg(arg: str) -> str:
***REMOVED***
    Adds quotes around an argument if it contains spaces.
***REMOVED***
    if " " not in arg:
        return arg
    return f'"{arg}"'
