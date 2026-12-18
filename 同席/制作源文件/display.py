from PIL import Image,ImageDraw,ImageFont
import math,os
folder=os.environ.get('TX_TEMP','/tmp/txfilm')
def font(sz,bold=False):return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if bold else 'Medium')+'.ttc',sz,index=2)
def display(task,target):
    img=Image.new("RGB",(1080,600),'#123933')
    d=ImageDraw.Draw(img)
    def tx(x,y,s,size,col='#fff8e4',b=False):d.text((x,y),s,col,font(size,b),anchor='lm')
    tx(62,78,'同 席',60,b=True);tx(860,76,'演示模式',38,'#eae4cb')
    d.line((60,142,1020,142),'#618075',3)
    n=task if type(task)==int else None
    title='正在涮茼蒿' if n is not None else task
    sub={'等你开口':'今天想吃什么？','是这篮吗？':'A 盘   /   茼蒿','正在取篮':'A 盘   /   茼蒿','准备入锅':'茼蒿   /   等待入水','正在沥水':'稍等一下','正在放篮':'稍等一下','可以取篮了':'请从托盘取走'}
    tx(62,300,title,92,b=True);tx(65,465,sub.get(title,'还需等待'),54,'#e6efbc')
    d.ellipse((666,177,1022,533),outline='#42675d',width=22)
    d.arc((666,177,1022,533),-90,270 if n==None else -90+int(n/12*360),fill='#ff9861',width=22)
    if task=='是这篮吗？':
        d.ellipse((665,176,1023,534),fill='#ec552b')
        d.text((844,346),'确认','white',font(94,True),anchor='mm')
    elif n is None:
        d.arc((737,295,949,437),0,180,fill='#fff5ce',width=14)
        for i in range(3):
            d.line([(797+i*48+math.sin(j/13)*8,263+j) for j in range(86)],'#ff9861',12)
        d.line((741,366,945,366),'#fff5ce',12)
    else:d.text((844,345),str(n),'#fff6e6',font(148,True),anchor='mm')
    img.save(f'{folder}/{target}.png')
if __name__=='__main__':
    for i,task in enumerate(['等你开口','是这篮吗？','正在取篮','准备入锅','正在沥水','正在放篮','可以取篮了']+list(range(1,13))):display(task,'screen'+str(i))
if __name__=='__main__':
    for n,st in enumerate((5,4,3,3,2,1)):
        img=Image.new('RGB',(1080,600),'#123933');d=ImageDraw.Draw(img)
        clear=n>2
        def tx(x,y,s,size,col='#fff8e4',b=False):d.text((x,y),s,col,font(size,b),anchor='lm')
        tx(62,78,'同 席',60,b=True);tx(860,76,'演示模式',38,'#eae4cb')
        d.line((60,142,1020,142),'#618075',3)
        tx(62,269,'动作已暂停' if not clear else '等待确认',89,'#ffb570',True)
        tx(62,409,'有人进入操作区' if not clear else '操作区已清空',50)
        tx(62,506,'浸泡仍在计时',42,'#e6efbc')
        d.ellipse((666,177,1022,533),outline='#42675d',width=22)
        d.arc((666,177,1022,533),-90,-90+int(st/12*360),fill='#ff9861',width=22)
        d.text((844,345),str(st),'#fff6e6',font(148,True),anchor='mm')
        img.save(f'{folder}/screen{n+19}.png')
