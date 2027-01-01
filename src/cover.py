"""Original inline artwork. Coordinates intentionally extend past the crop of the masthead."""


def artwork():
    # Layers of paper on a slanted hardback. The fine marks suggest lines of type.
    edges = ''.join(f'<path d="M-172 {i} Q-108 {i-21} 0 {i+2} Q86 {i-21} 178 {i}" fill="none" stroke="#9e8057" stroke-width=".7"/>' for i in range(118,134,2))
    lines = []
    for side in (-1,1):
        for x in range(25,165,9):
            start = -83 + (x-90)**2/290
            for j in range(19):
                if (j*x+side*4)%29<2 or (x==25 and j<3):
                    continue
                lines.append(f'M{x*side} {start+j*9:.1f}v{5+j%3}')
    grooves = ''.join(f'<circle r="{r}" stroke="{("#b5bec2" if r%3 else "#05090b")}" stroke-opacity="{.16 if r%19 else .52}" stroke-width=".85"/>' for r in range(87,226,2))
    return f"""<div class="art" aria-hidden="true">
<svg class="book-art" viewBox="0 0 500 320" focusable="false">
<defs>
  <linearGradient id="paper" x1="0" x2="1"><stop stop-color="#b89c77"/><stop offset=".14" stop-color="#f0dcba"/><stop offset=".39" stop-color="#fff2d1"/><stop offset=".496" stop-color="#ad875b"/><stop offset=".51" stop-color="#d6bd95"/><stop offset=".76" stop-color="#f5e4c7"/><stop offset="1" stop-color="#c3a67c"/></linearGradient>
</defs>
<g transform="translate(128 170) rotate(-24) scale(1.22)">
<path fill="#101417" opacity=".7" d="M-196 -118H190V158H-196Z"/>
<path fill="#b14d30" d="M-192 -132H192V145H-192Z"/>
<path fill="#c9ae7c" d="M-177 -115H178V134Q80 114 0 138Q-95 114 -177 134Z"/>
{edges}
<path fill="#e24e29" d="M18 86L32 83V170L24 162L18 172Z"/>
<path fill="url(#paper)" d="M-177 -116Q-95 -144 0 -108Q84 -144 177 -116V118Q85 94 0 122Q-96 94 -177 118Z"/>
<path d="{' '.join(lines)}" fill="none" stroke="#3d2a1b" stroke-width="2.7" opacity=".58"/>
<path d="M0 -106V121" stroke="#a88357" stroke-width="1.8"/>
<path d="M178 118Q159 110 138 110L177 75" fill="#ffdba0"/>
</g></svg>
<svg class="record-art" viewBox="0 0 500 320" focusable="false">
<defs>
  <linearGradient id="lacquer" x1="0" y1=".2" x2="1" y2=".85"><stop stop-color="#5f6061"/><stop offset=".14" stop-color="#1c1b1b"/><stop offset=".38" stop-color="#06080a"/><stop offset=".63" stop-color="#34363a"/><stop offset=".8" stop-color="#080909"/><stop offset="1" stop-color="#2e3234"/></linearGradient>
</defs>
<g transform="translate(382 166) rotate(25)">
<rect x="-240" y="-239" width="480" height="478" fill="#cc643e"/>
<path fill="#ebaa56" d="M-240 -239H240L-240 239Z"/>
<circle r="232" fill="url(#lacquer)" stroke="#111" stroke-width="3"/>
<g fill="none">{grooves}</g>
<path d="M0 0L-195 -118A228 228 0 0 1 -150 -172ZM0 0L195 118A228 228 0 0 1 150 172Z" fill="#ffebce" opacity=".13"/>
<circle r="81" fill="#0b0d10"/><circle r="73" fill="#ec6d45"/>
<path d="M-69 23A73 73 0 0 0 69 23Z" fill="#f7d6a4"/>
<circle r="68" fill="none" stroke="#6d321d" opacity=".5"/>
<circle r="5" fill="#262627" stroke="#c5a979"/>
<path stroke="#331d17" stroke-width="2" d="M-32 -35H32M-20 -28H20M-23 38H23M-16 43H16M-29 48H29"/>
</g></svg></div>"""
