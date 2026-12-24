#!/usr/bin/env python3
"""Gen5 OZ935: kayıtlı PF bayrağı ve RAM mandalı (0x20000030) temizlenir. Koda dokunulmaz."""
from pf_reset import main

if __name__ == "__main__":
    raise SystemExit(main("gen5"))
