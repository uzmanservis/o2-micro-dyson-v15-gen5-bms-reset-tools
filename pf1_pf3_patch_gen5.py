#!/usr/bin/env python3
"""Gen5 OZ935: stok kod restore, sonra PF1+PF3 yaması. Profil NVM yazılmaz."""
from oz_family import GEN5
from oz_patch import run

if __name__ == "__main__":
    raise SystemExit(run(GEN5))
