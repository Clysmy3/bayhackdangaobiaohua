from pathlib import Path
import os,base64
from playwright.sync_api import sync_playwright
from markdown_it import MarkdownIt
root=Path.cwd()
doc=(root/'同席-项目方案.md').read_text()
md=MarkdownIt('commonmark',{'html':True}).enable('table')
temp=Path(os.environ.get('TX_TEMP','/tmp/txfilm'))
style="""
@page {size:A4;margin:0}
*{box-sizing:border-box}
body{margin:0;color:#203d34;font:16.1px/1.73 'Noto Sans CJK SC';background:#fffdf7;print-color-adjust:exact;-webkit-print-color-adjust:exact}
article{position:relative;break-after:page;padding:43px 54px 0;width:210mm;height:296.8mm}
article:last-of-type{break-after:auto}
header,footer{display:flex;align-items:center;justify-content:space-between;font-size:13px;letter-spacing:1.4px;font-weight:500;color:#507368}
header{border-bottom:1px solid #a3b7a9;padding-bottom:14px}
header b{font-size:16px;letter-spacing:2px;color:#193e37}
i{color:#d24928;font:700 15px Arial}
footer{position:absolute;bottom:31px;left:54px;right:54px;border-top:1px solid #d9d9ce;padding-top:12px}
h1{font:900 33px/1.35 'Noto Serif CJK SC';margin:29px 0 24px;letter-spacing:.4px}
h2{font-size:21px;line-height:1.4;margin:24px 0 12px;display:flex;align-items:center}
h2:before{content:"";width:18px;height:5px;background:#df5c37;margin-right:10px}
h1+h2{margin-top:0}
p{margin:11px 0;text-align:justify}
strong{color:#105045}
blockquote{margin:17px 0 19px;padding:15px 24px;border-left:4px solid #e65f39;background:#f6eedf;font:700 18px/1.8 'Noto Serif CJK SC'}
blockquote p{margin:0}
img{width:100%;display:block}
table{width:100%;border-collapse:collapse;font-size:15.2px;line-height:1.6}
td,th{text-align:left;vertical-align:top;border-bottom:1px solid #d4ddd0;padding:11px 12px}
th{background:#1d4c40;color:white;padding-top:8px;padding-bottom:8px;white-space:nowrap}
td:first-child,th:first-child{width:22%;font-weight:700;color:#1d4c40}
th:first-child{color:white}
td:nth-child(2){width:42%}
tr:nth-child(even){background:#f4f4e9}
.n3 td:first-child,.n4 td:first-child{width:18%}.n3 td:nth-child(2),.n4 td:nth-child(2){width:42%}
.n5 td:nth-child(2){width:23%}.n6 td:first-child{width:29%}
ol{padding:0;list-style:none;counter-reset:step}li{counter-increment:step;position:relative;padding-left:41px;margin-bottom:13px;text-align:justify}
li:before{content:'0'counter(step);color:#c74928;display:block;position:absolute;left:0;top:3px;font:700 19px Arial}
.n1 h1{margin-bottom:10px;font-size:36px}.n1 h1+p{font-weight:600}
.n1 h1+p+p{font-size:14px;color:#536c64}
.n1 main>img{border-radius:14px;margin:20px auto;width:91%;border:1px solid #eee4d0}
.n1 main>p:last-child{font-size:14px;color:#536c64;border-top:1px solid #d9ded2;padding-top:13px}
"""
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox'])
 pg=b.new_page(viewport={'width':1600,'height':900})
 pg.goto((root/'同席-桌边屏.html').as_uri())
 pg.evaluate('document.fonts.ready');pg.wait_for_timeout(350)
 hero=base64.b64encode(pg.screenshot(clip={'x':0,'y':125,'width':1600,'height':644})).decode()
 html=f'<!doctype html><html lang="zh-CN"><meta charset=utf-8><title>同席 · 智能餐桌机械臂 | D17 莫比乌斯队</title><style>{style}</style><body>'
 for k,(section,part) in enumerate(zip(['产品提案','交互体验','硬件设计','软件与规则','团队协作','路演与验证'],doc.split('\n---\n')),1):
    inner=md.render(part)
    if k==1:inner=inner[:inner.index('<blockquote>')]+f'<img src="data:image/png;base64,{hero}">'+inner[inner.index('</blockquote>')+13:]
    if k==3:inner=inner[:inner.index('<img ')]+(root/'制作源文件/工位示意.svg').read_text()+inner[inner.index('>',inner.index('<img '))+1:]
    html+=f'<article class="n{k}"><header><b>同席　TONGXI</b> <span>智能餐桌机械臂　 /　 {section}</span></header><main>{inner}</main><footer><span>D17　莫比乌斯队　·　生活方式主题　 /　 硬件赛道</span><i>0{k}　/　06</i></footer></article>'
 pg.set_content(html+'</body></html>')
 pg.evaluate('document.fonts.ready')
 print(pg.evaluate("""Array.from(document.querySelectorAll('article'),el=>{let m=el.querySelector('main'),f=el.querySelector('footer'),pad=()=>f.getBoundingClientRect().y-m.getBoundingClientRect().bottom;let k=1;while(pad()<20&&k>.871){k-=.01;m.style.zoom=k}return [k,pad()]})"""))
 out=root/'output/pdf';out.mkdir(exist_ok=True,parents=True)
 pg.pdf(path=out/'同席-项目方案.pdf',print_background=True,prefer_css_page_size=True)
 b.close()
