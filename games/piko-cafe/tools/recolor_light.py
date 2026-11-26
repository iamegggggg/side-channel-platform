"""一次性工具：把遊戲 CSS 的深色配色換成 SCA Monitor 主站的淺色配色。

**已在 #50 套用過一次，不要對已轉換的 CSS 再跑**（轉換後的來源檔就是淺色版；以後改樣式直接寫淺色）。
留在這裡只是記錄當時的轉換規則。

用法：python recolor_light.py 檔案1.css 檔案2.css ...（直接改寫檔案）
規則：
- 深色底（亮度 < 0.30）→ 主站的淺色底（#dfe5ec／#f3f6f9／白）
- 中間色（0.30–0.50，多為框線）→ 主站淺灰框線
- 淺色文字（亮度 > 0.80 或低飽和）→ 主站墨色 #111b26／次要灰 #566474
- 亮色強調：綠 → #0b7a60、金黃 → #9a6200、紅橘 → #c4432b、藍 → #2f63c8
- 序章「模擬電腦視窗」內部本來就是淺色，整條規則不轉換（見 KEEP）
"""
import re, colorsys, sys
KEEP = re.compile(r'(#desktop-error|\.(desktop-status|friend-message|my-message|os-window|desktop-application|contacts?\b|contact[-.a-z]|chat-|desktop-search|web-|video-(app|playing|label)|search-brand|os-titlebar svg))')
def hx(s): return tuple(int(s[i:i+2], 16) / 255 for i in (1, 3, 5))
TEAL, AMBER, CLAY, BLUE, INK, MUTED = hx('#0b7a60'), hx('#9a6200'), hx('#c4432b'), hx('#2f63c8'), hx('#111b26'), hx('#566474')
def mapc(r, g, b):
    h, l, s = colorsys.rgb_to_hls(r, g, b); deg = h * 360
    if l < 0.10: return hx('#dfe5ec')
    if l < 0.15: return hx('#f3f6f9')
    if l < 0.30: return colorsys.hls_to_rgb(210 / 360, 1 - (l - 0.15) * 0.12, 0.3)
    if l < 0.50: return colorsys.hls_to_rgb(210 / 360, 0.87 - (l - 0.30) * 0.25, 0.22)
    if l > 0.80 or s < 0.28: return INK if l > 0.74 else MUTED
    if 125 <= deg < 190: return TEAL
    if 30 <= deg < 70: return AMBER
    if deg < 30 or deg >= 330: return CLAY
    if 190 <= deg < 260: return BLUE
    return MUTED
def tohex(r, g, b, a=''): return '#%02x%02x%02x%s' % (round(r * 255), round(g * 255), round(b * 255), a)
def rep_hex(m):
    h = m.group(0)[1:]
    if len(h) in (3, 4): h = ''.join(c * 2 for c in h)
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return tohex(*mapc(r, g, b), h[6:8] if len(h) == 8 else '')
def rep_rgba(m):
    p = [x.strip() for x in m.group(1).split(',')]
    nr, ng, nb = mapc(*(float(x) / 255 for x in p[:3]))
    return ('rgba(' if p[3:] else 'rgb(') + ','.join([str(round(nr * 255)), str(round(ng * 255)), str(round(nb * 255))] + p[3:]) + ')'
def fixdecl(d):
    d = re.sub(r'#[0-9a-fA-F]{8}\b|#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b', rep_hex, d)
    return re.sub(r'rgba?\(([^)]*)\)', rep_rgba, d)
def fix(css):
    css = re.sub(r'([^{}]*)\{([^{}]*)\}', lambda m: m.group(0) if KEEP.search(m.group(1)) else m.group(1) + '{' + fixdecl(m.group(2)) + '}', css)
    return css.replace('color-scheme:dark', 'color-scheme:light')
if __name__ == '__main__':
    for f in sys.argv[1:]:
        s = open(f, encoding='utf-8').read(); open(f, 'w', encoding='utf-8').write(fix(s)); print('recolored', f)
