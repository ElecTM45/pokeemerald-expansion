---
name: pokemon-pixel-animator
description: Reglas obligatorias para crear o modificar cualquier animación de sprites GBA del proyecto (sprites de entrenador, overworld, Pokémon). Usar siempre que se genere, redibuje o retoque un cuadro de animación en graphics/.
---

# Pokémon Pixel Animator

Reglas obligatorias para todas las animaciones de sprites GBA de este repositorio. Si una regla no se
puede cumplir, se dice explícitamente antes de entregar, nunca se omite en silencio.

## 1. Estilo
- Referencia: Pokémon Blanco y Negro (Gen 5). Movimiento articulado y orgánico.
- **Nunca** cortar, rotar ni pegar bloques sueltos de píxeles para mover una parte del cuerpo.
  Cada extremidad que se mueve se **redibuja** a partir de su articulación (hombro → codo → mano,
  cadera → rodilla → pie) con volumen, luz y sombra propios.
- Lo que no se mueve (cara, torso, piernas) se conserva exactamente igual que en el sprite base.

## 2. Fluidez
- 8 cuadros por acción, a 60 FPS.
- Duraciones cortas: 3 a 4 ticks por cuadro (`ANIMCMD_FRAME(n, 3..4)`).
- El último cuadro vuelve exactamente a la pose base para que el ciclo empalme sin salto.

## 3. Principios de animación
- **Anticipación**: antes de la acción el torso baja 1–2 píxeles (y la extremidad retrocede).
- **Arcos de movimiento**: las extremidades recorren arcos, no líneas rectas. En acciones rápidas se
  usa un *smear frame*: estela del arco de 2 píxeles y/o la extremidad estirada.
- **Sub-pixeling**: para movimientos menores a 1 píxel se desplazan 1 píxel las luces y sombras
  internas, sin mover el contorno.
- **Follow-through / overlapping action**: el cabello largo, el abrigo y la ropa suelta reaccionan con
  retraso e inercia (se elevan después del impulso, ondean hacia afuera y caen después).

## 4. Construcción precisa
- Redibujar siempre un contorno negro de 1 píxel alrededor de cada extremidad en movimiento.
- Nunca dejar píxeles huérfanos, huecos, manos flotando ni articulaciones desconectadas.
- Al quitar una extremidad de su posición original, reparar el contorno del torso que queda expuesto.
- Revisar cada cuadro ampliado (x6 o más) antes de entregar.

## 5. Formato GBA
- PNG indexado (modo P), máximo 16 colores, color de fondo en el índice 0.
- Cuadros apilados verticalmente (64x64 por cuadro para sprites de entrenador).
- Usar solo la paleta del sprite base; no agregar colores nuevos.
- Entregar siempre una vista previa GIF ampliada x6 a velocidad real.
