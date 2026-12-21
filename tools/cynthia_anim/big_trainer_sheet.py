#!/usr/bin/env python3
"""Arma la hoja de un sprite de entrenador de 80x80 (más grande que el máximo de 64x64 de la GBA).

Entrada:  PNG indexado de 80x(80*N), un cuadro debajo del otro: el que se edita a mano.
Salida:   los mismos tiles, en el orden en que los usan las piezas de sTrainerSubsprites_80x80
          (src/data/trainer_graphics/front_pic_anims.h). No se edita: se regenera.

  tools/cynthia_anim/big_trainer_sheet.py entrada.png salida.png
"""
import sys
from PIL import Image

# x, y, ancho, alto de cada pieza, en el orden de sus tiles
PIECES = [(0, 0, 64, 64), (0, 64, 32, 16), (32, 64, 32, 16), (64, 0, 16, 32), (64, 32, 16, 32), (64, 64, 16, 16)]

src = Image.open(sys.argv[1])
assert src.mode == "P" and src.width == 80 and src.height % 80 == 0
out = Image.new("P", src.size)
out.putpalette(src.getpalette())
n = 0
for top in range(0, src.height, 80):
    for px, py, w, h in PIECES:
        for y in range(py, py + h, 8):
            for x in range(px, px + w, 8):
                out.paste(src.crop((x, top + y, x + 8, top + y + 8)), (n % 10 * 8, n // 10 * 8))
                n += 1
out.save(sys.argv[2], bits=4)
