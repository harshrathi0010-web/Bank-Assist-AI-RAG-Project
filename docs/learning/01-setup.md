# 01 · What happens when setup runs?

[Phase 2 plan](../phase-2-plan.md) · [Project guide](../README.md)

Imagine two Python projects need different package versions. Each can have its own interpreter and installed libraries in a virtual environment. Our setup script creates one inside this project.

Read this lesson before running anything. In a clean clone, the Windows command `py scripts\setup.py --collect` asks Python to run this script and additionally collect the registered PDFs. Leaving off the last word skips the PDF step.

**Read in execution order.** Python first loads lines 1–11, remembers the function definitions and reaches line 44. Line 46 calls the function defined at line 18, which starts work on line 19. Calls named `run` execute the helper body on line 15. A definition describes future work. A call starts that work.

Each table uses the line numbers of version `54e35f0`. Blank lines separate blocks. Read the linked source for the original indentation.

## [scripts/setup.py](https://github.com/harshrathi0010-web/Bank-Assist-AI-RAG-Project/blob/54e35f033f0c33028e14ee4f0cb195f6f49f5822/scripts/setup.py)

### Imports and folder paths

| Line | Code | What it does |
| ---: | --- | --- |
| 1 | `"""Set up the repository with the selected Python interpreter on Windows or Linux."""` | This module description doubles as the text printed by the help command. |
| 3 | `import argparse` | Load Python's argument parser so we can recognise a flag such as `--collect`. |
| 4 | `import os` | Read the operating system family. Windows uses a different interpreter location. |
| 5 | `import subprocess` | Let Python launch separate programs, much as you would from a terminal. |
| 6 | `import sys` | Access the Python version, running interpreter and exit function. |
| 7 | `from pathlib import Path` | Import the Path class to build file paths while handling Windows or Linux separators. |
| 9 | `ROOT = Path(__file__).resolve().parents[1]` | Start from the setup file itself. Resolve it to an absolute path. Parent zero is the scripts folder. Parent one is the repository root. |
| 10 | `ENV = ROOT / ".venv"` | Join the root with the name of the project environment. Here the slash joins paths. It does not divide numbers. |
| 11 | `PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")` | Choose the Windows executable under Scripts when the OS name is nt. Otherwise use bin/python. Building this path creates no files. |

### A helper for commands

| Line | Code | What it does |
| ---: | --- | --- |
| 14 | `def run(*args):` | Define a function that can receive any number of positional arguments. Python gathers them into a tuple named args. |
| 15 | `subprocess.run(args, cwd=ROOT, check=True)` | Run the tuple as a command from the repository root. If it exits with an error, raise an exception so later steps do not continue. |

### Parse the command and check Python

| Line | Code | What it does |
| ---: | --- | --- |
| 18 | `def main():` | Define the function that coordinates setup. |
| 19 | `parser = argparse.ArgumentParser(description=__doc__)` | Create the parser. The double-underscore name refers back to the description on line 1. |
| 20 | `parser.add_argument(` | Begin describing a command-line option. |
| 21 | `"--collect", action="store_true", help="Also collect registered PDF snapshots"` | A flag with store_true is false when omitted and true when present. The help text describes what the switch changes. |
| 22 | `)` | Finish registering the option. |
| 23 | `options = parser.parse_args()` | Turn the command-line words into an object. Read the flag later as `options.collect`. |
| 24 | `if not (3, 11) <= sys.version_info[:2] < (3, 15):` | Slice out the first two version numbers and compare tuples. Python 3.12 passes, while 3.10 and 3.15 fail. |
| 25 | `sys.exit("Use Python 3.11 through 3.14. Python 3.12 is recommended.")` | Stop with a message when the interpreter is outside the supported range. |

### Create or reuse the environment

| Line | Code | What it does |
| ---: | --- | --- |
| 26 | `if not PYTHON.exists():` | Check whether the interpreter we constructed on line 11 is missing. |
| 27 | `if ENV.exists() and any(ENV.iterdir()):` | If its folder already exists and contains something, avoid building over an unknown environment. |
| 28 | `sys.exit("Existing .venv is incomplete. Move it aside before setup.")` | Explain why setup stopped. The script does not delete that directory. |
| 29 | `run(sys.executable, "-m", "venv", str(ENV))` | Use the current Python to run the venv module and create the project environment. An existing valid interpreter skips this call. |
| 30 | `run(` | Begin a separate command to check the environment itself. |
| 31 | `PYTHON,` | Use the virtual environment interpreter. It may differ from the Python that started setup. |
| 32 | `"-c",` | The Python option -c means the next argument is a short program. |
| 33 | `"import sys; sys.exit(0 if (3,11)<=sys.version_info[:2]<(3,15) else 'Incompatible .venv')",` | Run that program in the environment. Exit with zero for a supported version or an error message otherwise. |
| 34 | `)` | End the child command. The helper on line 15 checks its outcome. |

### Install, verify and optionally collect

| Line | Code | What it does |
| ---: | --- | --- |
| 35 | `run(PYTHON, "-m", "pip", "install", "--only-binary=:all:", "-r", "requirements-dev.txt")` | Run pip inside the project environment. Install the versions in the requirements file using prebuilt packages only. A missing compatible package stops setup. |
| 36 | `run(PYTHON, "-m", "pip", "check")` | Ask pip whether the installed dependencies have compatible requirements. |
| 37 | `run(PYTHON, "-m", "bankassist", "catalog")` | Run the bankassist package with the catalog command. It validates and lists the registered sources. |
| 38 | `run(PYTHON, "-m", "pytest", "-q")` | Run pytest in quiet mode. A failed test stops the script before PDF collection. |
| 39 | `if options.collect:` | Check the Boolean set on line 23. Only the next indented line depends on this flag. |
| 40 | `run(PYTHON, "-m", "bankassist", "collect")` | Run the package again, this time to collect PDFs. This can contact the publishers and write under data/local. |
| 41 | `print("Ready. Start the local API with", PYTHON.relative_to(ROOT), "-m bankassist serve")` | Print the command for starting the API. The server has not started yet. |

### Where execution begins

| Line | Code | What it does |
| ---: | --- | --- |
| 44 | `if __name__ == "__main__":` | Test whether Python is running this file as a script. Importing the file leaves the setup function uncalled. |
| 45 | `try:` | Start a block where we expect a possible failure from a child command. |
| 46 | `main()` | Invoke main. Follow the code back to line 18. |
| 47 | `except subprocess.CalledProcessError as exc:` | Catch a nonzero child command result raised by the helper and bind the exception to exc. |
| 48 | `sys.exit(exc.returncode)` | Return the child's exit code to the terminal so an automated build can recognise a failure. |

## Try it

**Predict first.** If you omit `--collect`, will the tests run? Will the script start the API?

**Check.** Line 38 still runs the tests. Line 40 is skipped. Line 41 only prints a command. The dependency installer can still need internet access.

**Read-only practice in a clean copy** — Run `py scripts\setup.py --help`. The parser prints its options and stops before creating an environment. Then explain why line 9 still finds the right folder if you run the script from a different directory.

[Back to the plan](../phase-2-plan.md) · [Next lesson](02-commands.md)
