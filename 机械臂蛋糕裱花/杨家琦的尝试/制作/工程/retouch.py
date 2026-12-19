"""Small optimisations for the final film frames and the ten delivery stills."""
from pathlib import Path
from timeline import *
import numpy as np,cv2 as cv
from interface import face
from post import T
def save():
 post.gallery()
 a=resize(top(),U,H)
 cv.imwrite(str(T/'参考图'/'02-俯拍蛋糕.png'),a,[cv.IMWRITE_PNG_COMPRESSION,4])
 image=post.hero(q=1,zoom=.018)
 im=titles(finish(image,715),715)
 cv.imwrite(str(T/'同一笔-封面.png'),im,[cv.IMWRITE_PNG_COMPRESSION,4])
if __name__=='__main__':save()
