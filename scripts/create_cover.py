"""Cria a capa editorial do projeto (PNG, 1600 × 900)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SIZE = (1600, 900)
im = Image.new('RGB', SIZE, '#0B1120')
d = ImageDraw.Draw(im)
def font(n, bold=False):
    candidates = [
        Path('/usr/share/fonts/truetype/artifacts/inter') / f'Inter_{700 if bold else 400}{"Bold" if bold else "Regular"}.ttf',
        Path('/usr/share/fonts/truetype/dejavu') / f'DejaVuSans{"-Bold" if bold else ""}.ttf',
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), n)
    return ImageFont.load_default(size=n)
blue, green, red, amber, purple = '#38BDF8', '#10B981', '#F87171', '#FBBF24', '#A78BFA'
fg, muted, subtle = '#F8FAFC', '#A5B4CA', '#637892'
border, panel = '#26374B', '#151F30'
def label(x, y, text, fill=fg, n=22, bold=False):
    d.text((x,y), text, font=font(n,bold), fill=fill)
def line(x1,y1,x2,y2,fill=border,width=2):
    d.line((x1,y1,x2,y2), fill=fill, width=width)
def card(x,y,w,h,accent,num,title,detail):
    d.rounded_rectangle((x,y,x+w,y+h), radius=15, fill=panel, outline=border, width=2)
    d.rounded_rectangle((x+18,y+18,x+67,y+67), radius=10, fill='#172941', outline=accent, width=2)
    label(x+27,y+26,num,accent,24,True)
    label(x+87,y+19,title,fg,26,True)
    label(x+87,y+59,detail,muted,18)
# Structured editorial grid: left field with headline, right decision workflow.
for x in range(960, 1600, 40):
    line(x, 0, x, 900, fill='#0D1B2C',width=1)
for y in range(0, 900, 40):
    line(960,y,1600,y,fill='#0D1B2C',width=1)
line(72,70,1528,70,border,2)
d.rounded_rectangle((72,104,129,161),radius=12, fill='#164E63', outline=blue, width=2)
# CTI monogram, geometric arrow upward.
line(85,145,96,134,fg,5);line(96,134,104,140,fg,5);line(104,140,116,119,fg,5)
label(145,108,'CTI / PORTFÓLIO DE DADOS',fg,23,True)
label(145,137,'Data Science  •  Business Intelligence  •  SQL',muted,16)
d.rounded_rectangle((72,213,484,254),radius=20, fill='#13253C',outline=blue,width=1)
label(92,223,'DADOS SINTÉTICOS  /  EDUCACIONAL',fill='#7DD3FC',n=18,bold=True)
label(70,282,'Corporate',n=85,bold=True)
label(70,378,'Turnaround',n=85,bold=True)
label(70,474,'Intelligence',blue,n=85,bold=True)
label(76,616,'Análise empresarial e recuperação financeira',fg,27,True)
label(76,660,'2021–2026  |  Cenários experimentais para 2027',muted,22)
line(76,732,880,732)
label(76,756,'HEWERSON FRANCELINO',fg,24,True)
label(76,792,'Estudante de Data Science • Projeto assistido por IA',muted,20)
# schematic flow, not a numerical chart
label(980,120,'DA ANÁLISE À DECISÃO',fg,23,True)
label(980,158,'Fluxo analítico da plataforma',muted,18)
card(980,220,540,128,blue,'01','Diagnosticar','Receita, custos, margem e risco')
line(1250,350,1250,385,subtle,2);d.polygon([(1243,377),(1257,377),(1250,387)],fill=subtle)
card(980,390,540,128,amber,'02','Simular','Hipóteses e cenários de recuperação')
line(1250,520,1250,555,subtle,2);d.polygon([(1243,547),(1257,547),(1250,557)],fill=subtle)
card(980,560,540,128,green,'03','Decidir','Impacto estimado e limitações')
d.rounded_rectangle((980,733,1520,807),radius=12,outline=border,width=2)
label(1002,754,'EMPRESAS E RESULTADOS FICTÍCIOS',fg,19,True)
line(72,850,1528,850)
label(72,861,'CORPORATE TURNAROUND INTELLIGENCE',subtle,14,True)
label(1136,861,'PROJETO EDUCACIONAL  /  V1.0',subtle,14,True)
ROOT.joinpath('assets').mkdir(exist_ok=True)
im.save(ROOT/'assets/cover.png', optimize=True)
