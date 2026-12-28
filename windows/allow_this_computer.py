# Adds THIS computer to allowed_computers.txt, so JARVIS may run here.
# Run it only on your own computer:
#   python\python.exe allow_this_computer.py
import hashlib
import winreg
from pathlib import Path

with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                    winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
    guid = winreg.QueryValueEx(key, "MachineGuid")[0]
code = hashlib.sha256(("JARVIS-" + guid).encode()).hexdigest()

f = Path(__file__).resolve().parent / "allowed_computers.txt"
lines = f.read_text(encoding="utf-8").splitlines() if f.is_file() else [
    "# Computers allowed to run JARVIS (one code per line). Made by allow_this_computer.py"]
if any(line.split("#")[0].strip() == code for line in lines):
    print("This computer is already allowed.")
else:
    lines.append(code + "  # " + __import__("platform").node())
    f.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("This computer is now allowed to run JARVIS.")
