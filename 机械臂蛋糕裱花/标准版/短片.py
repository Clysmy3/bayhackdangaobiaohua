from pathlib import Path
from film import Film

if __name__=='__main__':
    Film(Path(__file__).resolve().parent,rose=False).encode()
