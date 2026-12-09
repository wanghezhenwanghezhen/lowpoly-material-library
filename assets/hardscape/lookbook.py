"""Make the public selection sheet and browseable GitHub sample tables."""
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
from designs import FAMILIES,designs

root=Path(__file__).resolve().parent
font_paths=[os.environ.get("HARDSCAPE_FONT"),"C:/Windows/Fonts/msyh.ttc","/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]
fontfile=next((p for p in font_paths if p and Path(p).is_file()),None)
if not fontfile: raise RuntimeError("Set HARDSCAPE_FONT to a CJK font file")
font=lambda size:ImageFont.truetype(fontfile,size)
title,label,small=font(39),font(22),font(16)
samples=list(designs())
board=Image.new("RGB",(1400,1135),"#f3f2eb")
d=ImageDraw.Draw(board)
d.text((32,17),"硬质铺地材质选样",font=title,fill="#24392e")
d.text((35,78),"花砖、地砖、盲道、沙砾、鹅卵石路与石板　/　140 套新增 PBR 中的 24 个样本",font=small,fill="#3e5347")
lines=["# 硬质铺地全图鉴","","140 套材料按纹样和加工方式排列。点击缩略图查看对应的纹理及米制规格。",""]
select={"motif":[0,4,18,23],"paver":[1,12,16,26],"tactile":[0,6,12,17],"gravel":[0,6,11,15],"pebble":[0,6,10,22],"stone":[0,5,10,15]}
for g,(family,(name,patterns,finishes,mm)) in enumerate(FAMILIES.items()):
    rows=[s for s in samples if s["family"]==family]
    x=32+(g%2)*685;y=125+(g//2)*335
    d.text((x,y),name+"   "+str(len(rows))+" 套",font=label,fill="#283d31")
    for j,index in enumerate(select[family]):
        r=rows[index];xx=x+(j%2)*331;yy=y+40+j//2*143
        with Image.open(root/r["id"]/"preview.webp") as im:
            tile=ImageOps.fit(im,(320,105),method=Image.Resampling.LANCZOS)
        board.paste(tile,(xx,yy));d.text((xx,yy+108),r["name"],font=small,fill="#293b31")
    lines.extend(["## "+name,"","| 纹样 | "+" | ".join(finishes)+" |","|---|"+"---|"*len(finishes)])
    for p,pattern in enumerate(patterns):
        cells=[]
        for r in rows:
            if r["pattern"]==p:
                key=r["id"];cells.append(f'[<img src="{key}/preview.webp" width="116" alt="{r["name"]}"><br>{key}]({key}/)')
        lines.append("| "+pattern+" | "+" | ".join(cells)+" |")
    lines.append("")
board.save(root/"overview.jpg",quality=88)
(root/"lookbook.md").write_bytes(("\n".join(lines)+"\n").encode())
