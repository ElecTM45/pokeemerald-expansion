#!/usr/bin/env python3
"""Pasa un personaje del mapa de Platino (field_sprites/npc/*.png, 16 cuadros de 32x32) al orden
de 9 cuadros de este juego, sin tocar sus píxeles (el este es el oeste espejado, como en la GBA).

    platinum_overworld.py cynthia_platino.png graphics/object_events/pics/people/cynthia.png
"""
import sys
from PIL import Image

# sur, norte, oeste; y los dos pasos de cada uno (en Platino: norte 0-3, sur 4-7, oeste 8-11)
ORDER = [4, 0, 8, 5, 7, 1, 3, 9, 11]
DOWN = 1  # sus pies están un píxel más arriba que los de la GBA

src = Image.open(sys.argv[1])
assert src.mode == "P" and src.size == (32, 512)
out = Image.new("P", (32 * len(ORDER), 32), 0)
pal = (src.getpalette() + [0] * 48)[:48]
out.putpalette(pal)
for i, k in enumerate(ORDER):
    frame = src.crop((0, k * 32, 32, k * 32 + 32))
    assert not any(frame.crop((0, 32 - DOWN, 32, 32)).tobytes())
    out.paste(frame, (i * 32, DOWN))
out.save(sys.argv[2], bits=4)
