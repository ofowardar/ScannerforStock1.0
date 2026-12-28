from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math
import argparse

W, H = 800, 440
BG, PANEL, GRID = "#101722", "#141e2b", "#253244"
WHITE, MUTED = "#edf3fa", "#9daec2"
CYAN, GOLD = "#42d5dc", "#f3b954"
UP, DOWN = "#34d399", "#f07887"
STATES = {
    "early": ("ERKEN SİNYAL", GOLD, "Açık mum • Kapanış bekleniyor"),
    "confirmed": ("ONAYLANMIŞ", UP, "Kapanışta koşul sağlandı"),
    "invalidated": ("GEÇERSİZ", DOWN, "Kapanışta koşul sağlanmadı"),
}
HISTORY = [115-i*.5 for i in range(50)] + [
    90,89.5,89,88.5,87,86.5,85.5,85,84.9,84.5,85,85.4,86,86.2,86.5
]

def font(size, bold=False):
    names = [
        Path("/usr/share/fonts/truetype/dejavu") / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"),
        Path("C:/Windows/Fonts") / ("segoeuib.ttf" if bold else "segoeui.ttf"),
        Path("/System/Library/Fonts/Supplemental") / ("Arial Bold.ttf" if bold else "Arial.ttf"),
    ]
    for path in names:
        if path.exists():
            return ImageFont.truetype(str(path), size)
    raise RuntimeError("Install DejaVu Sans or use a supported system font.")

def ema(values, n):
    k=2/(n+1)
    out=[values[0]]
    for v in values[1:]:
        out.append(v*k+out[-1]*(1-k))
    return out

def wma(values, n=20):
    return [None if i+1<n else sum((j+1)*v for j,v in enumerate(values[i-n+1:i+1]))/(n*(n+1)/2) for i in range(len(values))]

def ease(t):
    t=max(0,min(1,t))
    return t*t*(3-2*t)

def last_price(kind, state, frame):
    base=HISTORY[-1]
    peak=100 if kind=="ema" else 90
    if frame<8:
        return base
    if frame<24:
        return base+(peak-base)*ease((frame-8)/15)
    if state=="invalidated":
        return peak+(83-peak)*ease((frame-24)/12)
    return peak

def render(kind, state, frame):
    title, accent, description=STATES[state]
    img=Image.new("RGB",(W,H),BG)
    d=ImageDraw.Draw(img)
    small=font(16); medium=font(19); bold=font(27,True); badge=font(17,True)
    d.text((34,19),"BIST SCANNER", font=font(15,True),fill=CYAN)
    d.text((34,42),"EMA (5/21)  /  Yukarı kesişim" if kind=="ema" else "WMA (20)  /  Yukarı kesişim",font=bold,fill=WHITE)
    tw=d.textlength(title,font=badge)
    d.rounded_rectangle((W-34-tw-33,21,W-34,53),radius=8,fill=PANEL,outline=accent,width=1)
    d.ellipse((W-34-tw-23,33,W-34-tw-14,42),fill=accent)
    d.text((W-34-tw-9,26),title,font=badge,fill=accent)
    d.rounded_rectangle((34,91,766,356),radius=12,fill=PANEL,outline=GRID,width=1)
    x0,x1,y0,y1=61,737,133,327
    # Axis values are intentionally omitted: this is a schematic, not a ticker chart.
    for j in range(5):
        y=y0+(y1-y0)*j/4
        d.line((x0,y,x1,y),fill=GRID,width=1)
    for j in range(0,16,3):
        x=x0+(x1-x0)*j/15
        d.line((x,y0,x,y1),fill=GRID,width=1)
    v=last_price(kind,state,frame)
    values=HISTORY+[v]
    closes=values[-16:]
    # The last candle changes in place until finalization.
    low,high=(84,96) if kind=="ema" else (81.5,94.5)
    def xy(i,val):
        return (round(x0+(x1-x0)*i/15),round(y1-(val-low)/(high-low)*(y1-y0)))
    def line(arr,color,width=4):
        d.line([xy(i,val) for i,val in enumerate(arr)],fill=color,width=width,joint="curve")
    if kind=="ema":
        a,b=ema(values,5)[-16:],ema(values,21)[-16:]
        line(b,GOLD); line(a,CYAN)
        labels=[("EMA 5",CYAN),("EMA 21",GOLD)]
    else:
        a,b=closes,wma(values)[-16:]
        line(b,GOLD,4)
        for i,c in enumerate(closes):
            op=closes[i-1] if i else c+.4
            hi=max(op,c)+(.40 if i!=15 else .35)
            lo=min(op,c)-(.32 if i!=15 else .35)
            x,y=xy(i,c); _,yo=xy(i,op)
            color=UP if c>=op else DOWN
            d.line((x,xy(i,hi)[1],x,xy(i,lo)[1]),fill=color,width=2)
            d.rounded_rectangle((x-8,min(y,yo),x+8,max(y,yo)+max(0,3-abs(y-yo))),radius=2,fill=color)
        labels=[("Fiyat",UP),("WMA 20",GOLD)]
    x=51
    for name,color in labels:
        d.line((x,110,x+19,110),fill=color,width=4)
        d.text((x+26,100),name,font=small,fill=WHITE)
        x+=142
    crossed=a[-1]>b[-1]
    lx,ly=xy(15,a[-1])
    if frame>=8:
        r=9+int(3*(1+math.sin(frame*.65))/2)
        d.ellipse((lx-r,ly-r,lx+r,ly+r),outline=accent,width=2)
        if crossed:
            phrase="Kesişim"
        elif state=="invalidated" and frame>=32:
            phrase="Koşul bozuldu"
        else:
            phrase="Son mum"
        pw=d.textlength(phrase,font=small)
        tx=max(40,min(lx-pw-24,730-pw))
        ty=max(127,min(ly-35,298))
        d.rounded_rectangle((tx-7,ty-3,tx+pw+7,ty+21),radius=5,fill=BG)
        d.text((tx,ty),phrase,font=small,fill=accent)
    d.ellipse((35,376,45,386),fill=accent)
    d.text((54,368),description,font=medium,fill=WHITE)
    d.text((34,405),"ŞEMATİK GÖSTERİM  •  Gerçek hisse grafiği değildir",font=small,fill=MUTED)
    return img

def generate(output):
    output.mkdir(parents=True,exist_ok=True)
    for kind, stem in [("ema","ema_5_21_crossover"),("wma","wma_20_crossover")]:
        for state in STATES:
            frames=[render(kind,state,i).quantize(colors=128) for i in range(38)]
            path=output/f"{stem}_{state}.gif"
            frames[0].save(path,save_all=True,append_images=frames[1:],
                duration=[90]*37+[950],loop=0,optimize=True,disposal=2)
            with Image.open(path) as im:
                assert im.is_animated and im.size==(W,H)
            print(f"{path.name}: {path.stat().st_size:,} bytes")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1]/"assets"/"animations")
    generate(parser.parse_args().output)
