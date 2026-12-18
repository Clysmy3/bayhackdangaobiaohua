from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'标准版'))
from film import Film

if __name__=='__main__':
    Film(HERE,rose=True).encode()
