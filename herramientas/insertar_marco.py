#!/usr/bin/env python3
"""Herramienta común de los portales de pliegos (Ministro al Día y GORE al Día).

Agrega el marco común (menú y efectos: herramientas/marco.css, portal.js y marco.js) a las páginas de una entidad y a la
portada, genera herramientas/portal.js desde herramientas/portal.json (identidad propia de cada portal) y agrega la vista
previa al compartir (imagen herramientas/compartir.png, título y descripción de cada página).

Uso: python herramientas/insertar_marco.py <id>
Las páginas del informe las genera el núcleo y se reemplazan en cada actualización; esta herramienta vuelve a poner esas
líneas en su <head>. Si una página ya las tiene, no la toca; si tiene la línea anterior del marco (sin portal.js), la
reemplaza. Se puede correr las veces que haga falta.
"""
import glob
import html
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIEJA = '<link rel="stylesheet" href="/herramientas/marco.css"><script src="/herramientas/marco.js"></script>'
LINEA = ('<link rel="stylesheet" href="/herramientas/marco.css"><script src="/herramientas/portal.js"></script>'
         '<script src="/herramientas/marco.js"></script>')


def escribir(ruta, texto):
    with open(ruta, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)


# portal.js: identidad del portal para el menú (nombre, sello, colores, repositorio), desde portal.json
P = {}
fp = os.path.join(RAIZ, "herramientas", "portal.json")
if os.path.isfile(fp):
    P = json.load(open(fp, encoding="utf-8"))
    js = "window.MC_PORTAL = " + json.dumps({k: v for k, v in P.items() if k != "commit"}, ensure_ascii=False) + ";\n"
    fj = os.path.join(RAIZ, "herramientas", "portal.js")
    if not os.path.isfile(fj) or open(fj, encoding="utf-8").read() != js:
        escribir(fj, js)
        print("portal.js actualizado")

URL = P.get("url", "").rstrip("/")
SITIO = re.sub(r"<[^>]+>", "", P.get("nombre", ""))

# Secciones de la portada que ofrece el menú propio del portal (portal.json «menu» con ruta «#presupuesto», «#nino»…).
# En la portada el menú las busca en la misma página; en las demás (informes, artículos, reportes) no puede verlas, así
# que se le dice con window.MC_SIN cuáles no tiene esta entidad (por ejemplo, El Niño solo donde existe ese módulo).
SECCIONES = [m["ruta"][1:] for m in P.get("menu", []) if str(m.get("ruta", "")).startswith("#") and len(m["ruta"]) > 1]
MARCA_SIN = re.compile(r"<script data-mc-sin>.*?</script>\n?", re.S)


def faltantes(eid):
    """Secciones del menú que la portada de la entidad no tiene; None si no hay menú con secciones o no hay portada."""
    fp = os.path.join(RAIZ, eid, "index.html")
    if not SECCIONES or not os.path.isfile(fp):
        return None
    s = open(fp, encoding="utf-8").read()
    return [x for x in SECCIONES if not re.search(r"(?<![\w-])id\s*=\s*[\"']?" + re.escape(x) + r"(?=[\"'\s>])", s)]


def con_sin(s, sin):
    """Pone (o quita) la lista de secciones que faltan, justo antes del marco. Si la página ya la declara (el día por
    día la trae del núcleo), se respeta la suya."""
    if sin is None:
        return s
    s = MARCA_SIN.sub("", s)
    if not sin or re.search(r"window\.MC_SIN\s*=", s) or LINEA not in s:
        return s
    return s.replace(LINEA, f"<script data-mc-sin>window.MC_SIN={json.dumps(sin)};</script>" + LINEA, 1)


def punto(s):
    """Dónde insertar en el <head>: antes de </head>; si la página no lo cierra (es opcional en HTML), antes de <body> o, si tampoco está, después de <title>."""
    m = re.search(r"</head\s*>", s, re.I) or re.search(r"<body[\s>]", s, re.I)
    if m:
        return m.start()
    t = re.search(r"</title\s*>", s, re.I)   # sin </head> ni <body> (ambos opcionales): justo después del título
    return t.end() if t else -1


def _esc(x):
    return html.escape(html.unescape(x or ""), quote=True)


def vista_previa(s, ruta):
    """Etiquetas para la vista previa al compartir (WhatsApp, redes). Necesita "url" en portal.json y compartir.png."""
    if not URL or 'property="og:image"' in s or not os.path.isfile(os.path.join(RAIZ, "herramientas", "compartir.png")):
        return s
    t = re.search(r"<title>(.*?)</title>", s, re.S)
    dsc = re.search(r'<meta name="description" content="([^"]*)"', s)
    rel = os.path.relpath(ruta, RAIZ).replace(os.sep, "/")
    rel = "" if rel == "index.html" else re.sub(r"index\.html$", "", rel)
    meta = ('<meta property="og:type" content="website">'
            f'<meta property="og:site_name" content="{_esc(SITIO)}">'
            f'<meta property="og:title" content="{_esc(t.group(1).strip() if t else SITIO)}">'
            f'<meta property="og:description" content="{_esc(dsc.group(1) if dsc else "")}">'
            f'<meta property="og:url" content="{URL}/{rel}">'
            f'<meta property="og:image" content="{URL}/herramientas/compartir.png">'
            '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
            '<meta property="og:locale" content="es_PE"><meta name="twitter:card" content="summary_large_image">\n')
    i = punto(s)
    return s if i < 0 else s[:i] + meta + s[i:]


eid = sys.argv[1] if len(sys.argv) > 1 else ""
if not eid or not os.path.isdir(os.path.join(RAIZ, eid)):
    sys.exit(f"Entidad desconocida: «{eid}»")
PORTADA = os.path.join(RAIZ, eid, "index.html")
SIN = faltantes(eid)
# Todas las páginas de la entidad, en cualquier subcarpeta (ro/, dia/, reportes/, informe/…), y la portada.
paginas = [os.path.join(RAIZ, "index.html")] + sorted(glob.glob(os.path.join(RAIZ, eid, "**", "*.html"), recursive=True))
for p in paginas:
    if not os.path.isfile(p):
        continue
    s0 = open(p, encoding="utf-8").read()
    s = vista_previa(s0, p)
    if LINEA not in s:
        if VIEJA in s:
            s = s.replace(VIEJA, LINEA)
        else:
            i = punto(s)
            if i < 0:
                print(f"sin <head>, no se cambia: {os.path.relpath(p, RAIZ)}")
                continue
            s = s[:i] + LINEA + "\n" + s[i:]
    if p not in (os.path.join(RAIZ, "index.html"), PORTADA):   # en la portada el menú ve sus propias secciones
        s = con_sin(s, SIN)
    if s != s0:
        escribir(p, s)
        print(f"marco y vista previa al día: {os.path.relpath(p, RAIZ)}")
